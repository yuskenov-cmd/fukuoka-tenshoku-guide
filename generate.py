"""
generate.py - 全体オーケストレーション（制御）モジュール

config / llm_client / html_builder / data_manager を統合し、
記事生成・辞典更新・全HTML再構築・sitemap.xml / robots.txt 生成を行う。
"""

from __future__ import annotations

import argparse
import datetime
import html as html_lib
import os
import re
import sys
from typing import Any
from urllib.parse import urljoin

from config import (
    ARTICLES_DIR,
    DB_PATH,
    DICT_1,
    DICT_2,
    DOCS_DIR,
    SITE_URL,
    ensure_directories,
)
from data_manager import (
    is_duplicate_article,
    is_manually_edited,
    load_all_dicts,
    load_articles_db,
    save_articles_db,
    save_dict_db,
)
from html_builder import (
    build_article_page,
    build_dictionary_page,
    build_index_page,
    build_privacy_page,
    deduplicate_articles,
)
from llm_client import (
    generate_article_data,
    generate_dict_term,
)


def _jst_today_str() -> str:
    jst = datetime.timezone(datetime.timedelta(hours=9))
    return datetime.datetime.now(jst).strftime("%Y-%m-%d")


def _atomic_write_text(path: str, content: str) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    tmp_path = f"{path}.tmp.{os.getpid()}"
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, path)


def _normalize_rel_path(rel_path: str) -> str:
    clean = (rel_path or "").strip().replace("\\", "/").lstrip("/")
    if clean.startswith("docs/"):
        clean = clean[5:]
    return clean


def _resolve_doc_file_path(rel_path: str) -> str:
    clean = _normalize_rel_path(rel_path)
    return os.path.join(DOCS_DIR, *clean.split("/")) if clean else os.path.join(DOCS_DIR, "index.html")


def _allocate_new_article_path(date_str: str, existing_articles: list[dict[str, Any]]) -> str:
    """同日の既存記事と衝突しない新規記事パス（articles/YYYY-MM-DD-N.html）を採番する。"""
    used: set[str] = set()
    for art in existing_articles:
        p = _normalize_rel_path(str(art.get("path") or ""))
        if p:
            used.add(p)
        if os.path.exists(_resolve_doc_file_path(p)):
            used.add(p)

    seq = 1
    while True:
        candidate = f"articles/{date_str}-{seq}.html"
        if candidate not in used:
            return candidate
        seq += 1


def _extract_body_from_existing_html(file_path: str) -> str:
    """既存HTMLファイルから <div class="article-body">...</div> の中身を抽出する。"""
    if not file_path or not os.path.exists(file_path):
        return ""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            raw = f.read()
    except OSError:
        return ""

    match = re.search(
        r'<div\b[^>]*class=["\'][^"\']*\barticle-body\b[^"\']*["\'][^>]*>(.*?)</div>\s*(?:<section|<div\b[^>]*class=["\'][^"\']*\b(?:faq-section|author-policy-box|ad-box|back-link)\b)',
        raw,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if match:
        return match.group(1).strip()

    match_fallback = re.search(
        r'<div\b[^>]*class=["\'][^"\']*\barticle-body\b[^"\']*["\'][^>]*>(.*?)</main>',
        raw,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if match_fallback:
        chunk = match_fallback.group(1)
        last_div = chunk.rfind("</div>")
        if last_div != -1:
            return chunk[:last_div].strip()
    return ""


def _extract_title_from_existing_html(file_path: str) -> str:
    """既存HTMLファイルから <h1> のテキストを抽出する。"""
    if not file_path or not os.path.exists(file_path):
        return ""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            raw = f.read()
    except OSError:
        return ""

    match = re.search(r"<h1\b[^>]*>(.*?)</h1>", raw, flags=re.DOTALL | re.IGNORECASE)
    if not match:
        return ""
    text = re.sub(r"<[^>]+>", "", match.group(1))
    return html_lib.unescape(text).strip()


def _extract_faq_items(article: dict[str, Any]) -> list[dict[str, str]] | None:
    raw_faq = article.get("faq")
    if not isinstance(raw_faq, list):
        return None
    items: list[dict[str, str]] = []
    for entry in raw_faq:
        if not isinstance(entry, dict):
            continue
        q = str(entry.get("question") or entry.get("q") or "").strip()
        a = str(entry.get("answer") or entry.get("a") or "").strip()
        if q and a:
            items.append({"q": q, "a": a})
    return items or None


def _get_article_body_html(article: dict[str, Any], out_path: str) -> str:
    for key in ("body_html", "body", "content", "html"):
        val = article.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return _extract_body_from_existing_html(out_path)


def _update_dictionaries(context_title: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """2大用語辞典DBを読み込み、合計1〜2語を重複除外して追加保存する。"""
    dict_1_items, dict_2_items = load_all_dicts()

    existing_1 = [str(x.get("term") or "") for x in dict_1_items if isinstance(x, dict)]
    added_1 = generate_dict_term("dict_1", existing_1, count=1, context_title=context_title)
    if added_1:
        dict_1_items.extend(added_1)
        save_dict_db(dict_1_items, dict_key="dict_1")

    existing_2 = [str(x.get("term") or "") for x in dict_2_items if isinstance(x, dict)]
    added_2 = generate_dict_term("dict_2", existing_2, count=1, context_title=context_title)
    if added_2:
        dict_2_items.extend(added_2)
        save_dict_db(dict_2_items, dict_key="dict_2")

    return dict_1_items, dict_2_items


def _render_all_article_pages(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    articles_db.json に記録された元の date / path を絶対に変更せず、
    全記事HTMLを書き出す。manual_edit: true の記事は本文・タイトルを保持し外枠のみ更新する。
    """
    deduped = deduplicate_articles(articles)
    updated_records: list[dict[str, Any]] = []

    for art in deduped:
        record = dict(art)
        rel_path = _normalize_rel_path(str(record.get("path") or ""))
        if not rel_path:
            continue
        record["path"] = rel_path
        out_file = _resolve_doc_file_path(rel_path)

        date_str = str(record.get("date") or _jst_today_str()).strip()
        record["date"] = date_str
        update_str = str(record.get("updated_at") or record.get("update_date") or "").strip()

        if is_manually_edited(record):
            preserved_title = _extract_title_from_existing_html(out_file) or str(record.get("title") or "").strip()
            preserved_body = _extract_body_from_existing_html(out_file) or _get_article_body_html(record, out_file)
            record["title"] = preserved_title
            if preserved_body:
                record["body_html"] = preserved_body
            page_html = build_article_page(
                title=preserved_title,
                body_html=preserved_body,
                date_str=date_str,
                rel_path=rel_path,
                db=deduped,
                meta_desc=str(record.get("meta_description") or record.get("desc") or ""),
                update_str=update_str,
                faq_items=_extract_faq_items(record),
            )
        else:
            title = str(record.get("title") or "").strip()
            body_html = _get_article_body_html(record, out_file)
            page_html = build_article_page(
                title=title,
                body_html=body_html,
                date_str=date_str,
                rel_path=rel_path,
                db=deduped,
                meta_desc=str(record.get("meta_description") or record.get("desc") or ""),
                update_str=update_str,
                faq_items=_extract_faq_items(record),
            )

        _atomic_write_text(out_file, page_html)
        updated_records.append(record)

    return updated_records


def _build_sitemap_xml(articles: list[dict[str, Any]], fallback_date: str) -> str:
    base = SITE_URL.rstrip("/") + "/"
    d1_file = _normalize_rel_path(str(DICT_1.get("html_file") or "glossary.html"))
    d2_file = _normalize_rel_path(str(DICT_2.get("html_file") or "ai-dict.html"))

    entries: list[tuple[str, str, str]] = [
        (urljoin(base, "index.html"), fallback_date, "daily"),
        (urljoin(base, d1_file), fallback_date, "weekly"),
        (urljoin(base, d2_file), fallback_date, "weekly"),
        (urljoin(base, "privacy.html"), fallback_date, "monthly"),
    ]

    seen_locs = {loc for loc, _, _ in entries}
    for art in deduplicate_articles(articles):
        rel_path = _normalize_rel_path(str(art.get("path") or ""))
        if not rel_path:
            continue
        loc = urljoin(base, rel_path)
        if loc in seen_locs:
            continue
        seen_locs.add(loc)
        lastmod = str(art.get("updated_at") or art.get("date") or fallback_date).strip()
        entries.append((loc, lastmod, "weekly"))

    url_blocks = "\n".join(
        "  <url>\n"
        f"    <loc>{html_lib.escape(loc, quote=True)}</loc>\n"
        f"    <lastmod>{html_lib.escape(lastmod, quote=True)}</lastmod>\n"
        f"    <changefreq>{freq}</changefreq>\n"
        "  </url>"
        for loc, lastmod, freq in entries
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{url_blocks}\n"
        "</urlset>\n"
    )


def _build_robots_txt() -> str:
    sitemap_url = urljoin(SITE_URL.rstrip("/") + "/", "sitemap.xml")
    return f"User-agent: *\nAllow: /\n\nSitemap: {sitemap_url}\n"


def _write_site_pages_and_seo(
    articles: list[dict[str, Any]],
    dict_1_items: list[dict[str, Any]],
    dict_2_items: list[dict[str, Any]],
) -> None:
    deduped = deduplicate_articles(articles)
    sorted_articles = sorted(
        deduped,
        key=lambda a: (str(a.get("date") or ""), str(a.get("path") or "")),
        reverse=True,
    )

    index_html = build_index_page(sorted_articles)
    _atomic_write_text(os.path.join(DOCS_DIR, "index.html"), index_html)

    d1_file = _normalize_rel_path(str(DICT_1.get("html_file") or "glossary.html"))
    _atomic_write_text(_resolve_doc_file_path(d1_file), build_dictionary_page(DICT_1, dict_1_items))

    d2_file = _normalize_rel_path(str(DICT_2.get("html_file") or "ai-dict.html"))
    _atomic_write_text(_resolve_doc_file_path(d2_file), build_dictionary_page(DICT_2, dict_2_items))

    privacy_html = build_privacy_page()
    _atomic_write_text(os.path.join(DOCS_DIR, "privacy.html"), privacy_html)

    latest_date = (
        str(sorted_articles[0].get("date") or _jst_today_str())
        if sorted_articles
        else _jst_today_str()
    )
    sitemap_xml = _build_sitemap_xml(sorted_articles, latest_date)
    _atomic_write_text(os.path.join(DOCS_DIR, "sitemap.xml"), sitemap_xml)

    robots_txt = _build_robots_txt()
    _atomic_write_text(os.path.join(DOCS_DIR, "robots.txt"), robots_txt)


def run_rebuild() -> None:
    """API通信を行わず、既存DBから全HTMLとsitemap.xml / robots.txtを一括再生成する。"""
    ensure_directories()
    articles = load_articles_db(DB_PATH)
    dict_1_items, dict_2_items = load_all_dicts()

    rendered_articles = _render_all_article_pages(articles)
    _write_site_pages_and_seo(rendered_articles, dict_1_items, dict_2_items)


def run_generate() -> None:
    """新規記事を1本生成し、用語辞典を更新したうえで全HTMLとSEOファイルを出力する。"""
    ensure_directories()
    existing_articles = load_articles_db(DB_PATH)
    existing_titles = [str(a.get("title") or "") for a in existing_articles if isinstance(a, dict)]

    article_data: dict[str, Any] | None = None
    for attempt in range(3):
        candidate = generate_article_data(existing_titles=existing_titles)
        cand_title = str(candidate.get("title") or "").strip()
        if not cand_title:
            continue
        if is_duplicate_article(cand_title, existing_articles=existing_articles):
            existing_titles.append(cand_title)
            continue
        article_data = candidate
        break

    if article_data is None:
        raise RuntimeError("重複しない新規記事の生成に失敗しました。")

    today_str = _jst_today_str()
    rel_path = _allocate_new_article_path(today_str, existing_articles)

    new_record: dict[str, Any] = {
        "title": str(article_data.get("title") or "").strip(),
        "date": today_str,
        "path": rel_path,
        "meta_description": str(article_data.get("meta_description") or "").strip(),
        "tags": list(article_data.get("tags") or []),
        "body_html": str(article_data.get("body_html") or "").strip(),
        "faq": list(article_data.get("faq") or []),
        "manual_edit": False,
    }

    merged_articles = list(existing_articles) + [new_record]
    save_articles_db(merged_articles, db_path=DB_PATH)

    dict_1_items, dict_2_items = _update_dictionaries(context_title=new_record["title"])

    rendered_articles = _render_all_article_pages(merged_articles)
    _write_site_pages_and_seo(rendered_articles, dict_1_items, dict_2_items)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="記事生成・サイト再構築オーケストレータ")
    parser.add_argument(
        "--mode",
        choices=["generate", "rebuild"],
        default="generate",
        help="実行モード（generate: 新規記事生成+再構築 / rebuild: APIなしで再構築）",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="リビルド専用モード（API通信を行わず既存DBから全HTML・sitemap・robotsを再生成）",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.rebuild or args.mode == "rebuild":
        run_rebuild()
    else:
        run_generate()
    return 0


if __name__ == "__main__":
    sys.exit(main())
