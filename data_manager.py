"""
data_manager.py - DB読み込み・保存・自動バックアップ・重複/手動編集保護モジュール

Python標準ライブラリのみを使用し、config.py の定数をもとに
articles_db.json および2大用語辞典DB（glossary_db.json / ai_dict_db.json）を
安全に管理する。
"""

from __future__ import annotations

import datetime
import difflib
import json
import os
import re
import shutil
import tempfile
from typing import Any
from urllib.parse import urlparse

from config import DB_PATH, DICT_1, DICT_2

BACKUP_DIR: str = "backups"
MAX_BACKUP_GENERATIONS: int = 10
DEFAULT_SIMILARITY_THRESHOLD: float = 0.52

_PROTECTED_FIELDS: tuple[str, ...] = ("title", "body", "content", "html", "summary", "desc")


class DataShrinkageError(ValueError):
    """既存記事数より減少する上書き保存をブロックした際に送出する例外。"""


def _jst_now() -> datetime.datetime:
    jst = datetime.timezone(datetime.timedelta(hours=9))
    return datetime.datetime.now(jst)


def _normalize_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    if parsed.scheme and parsed.netloc:
        path = parsed.path.rstrip("/")
        query = f"?{parsed.query}" if parsed.query else ""
        return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{path}{query}"
    return raw.rstrip("/").lower()


def _normalize_title(title: str) -> str:
    t = re.sub(r"\s+", " ", (title or "").strip().lower())
    t = re.sub(r"[【】\[\]（）()「」『』｜|・!！?？。、,.:：\-‐—]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _atomic_write_json(path: str, payload: Any) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def _prune_backups(prefix: str, backup_dir: str = BACKUP_DIR, keep: int = MAX_BACKUP_GENERATIONS) -> None:
    if keep < 0 or not os.path.isdir(backup_dir):
        return
    pattern = re.compile(rf"^{re.escape(prefix)}_\d{{8}}_\d{{6}}_\d{{6}}\.json$")
    candidates = sorted(
        name for name in os.listdir(backup_dir)
        if pattern.match(name) and os.path.isfile(os.path.join(backup_dir, name))
    )
    excess = len(candidates) - keep
    if excess > 0:
        for old_name in candidates[:excess]:
            try:
                os.remove(os.path.join(backup_dir, old_name))
            except OSError:
                pass


def create_backup(
    db_path: str,
    backup_dir: str = BACKUP_DIR,
    keep: int = MAX_BACKUP_GENERATIONS,
) -> str | None:
    """既存DBファイルのタイムスタンプ付きバックアップを作成し、直近N世代を保持する。"""
    if not db_path or not os.path.exists(db_path):
        return None
    try:
        if os.path.getsize(db_path) == 0:
            return None
    except OSError:
        return None

    os.makedirs(backup_dir, exist_ok=True)
    base_name = os.path.basename(db_path)
    stem, _ = os.path.splitext(base_name)
    stamp = _jst_now().strftime("%Y%m%d_%H%M%S_%f")
    backup_path = os.path.join(backup_dir, f"{stem}_{stamp}.json")
    shutil.copy2(db_path, backup_path)
    _prune_backups(stem, backup_dir=backup_dir, keep=keep)
    return backup_path


def _load_json_list_safe(
    db_path: str,
    fallback_items: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    fallback = [dict(x) for x in (fallback_items or []) if isinstance(x, dict)]
    if not db_path or not os.path.exists(db_path):
        return fallback

    try:
        if os.path.getsize(db_path) == 0:
            return fallback
        with open(db_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return fallback

    if not isinstance(data, list):
        return fallback
    return [item for item in data if isinstance(item, dict)]


def load_articles_db(db_path: str = DB_PATH) -> list[dict[str, Any]]:
    """articles_db.json を安全に読み込む（破損・空・欠損時は空リスト）。"""
    return _load_json_list_safe(db_path, fallback_items=[])


def _dict_config_by_key(dict_key: str) -> dict[str, Any]:
    key = (dict_key or "").strip().lower()
    if key in ("dict_2", "ai_dict", "ai_dict_db", "ai-dict"):
        return DICT_2
    return DICT_1


def _resolve_dict_path(dict_key: str, db_path: str | None = None) -> tuple[str, list[dict[str, Any]]]:
    cfg = _dict_config_by_key(dict_key)
    resolved_path = db_path or str(cfg.get("db_file") or "glossary_db.json")
    init_items = cfg.get("init") or cfg.get("init_data") or []
    if not isinstance(init_items, list):
        init_items = []
    return resolved_path, [x for x in init_items if isinstance(x, dict)]


def load_dict_db(dict_key: str = "dict_1", db_path: str | None = None) -> list[dict[str, Any]]:
    """用語辞典DB（glossary_db.json / ai_dict_db.json）を安全に読み込む。"""
    resolved_path, init_items = _resolve_dict_path(dict_key, db_path=db_path)
    return _load_json_list_safe(resolved_path, fallback_items=init_items)


def save_dict_db(
    entries: list[dict[str, Any]],
    dict_key: str = "dict_1",
    db_path: str | None = None,
    backup_dir: str = BACKUP_DIR,
    keep: int = MAX_BACKUP_GENERATIONS,
) -> str:
    """用語辞典DBをバックアップ作成後にアトミック保存する。"""
    if not isinstance(entries, list):
        raise TypeError("entries は list[dict] である必要があります。")
    resolved_path, _ = _resolve_dict_path(dict_key, db_path=db_path)
    create_backup(resolved_path, backup_dir=backup_dir, keep=keep)
    sanitized = [dict(x) for x in entries if isinstance(x, dict)]
    _atomic_write_json(resolved_path, sanitized)
    return resolved_path


def load_all_dicts(
    dict_1_path: str | None = None,
    dict_2_path: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """2大用語辞典DBを一括で安全に読み込む。"""
    return (
        load_dict_db("dict_1", db_path=dict_1_path),
        load_dict_db("dict_2", db_path=dict_2_path),
    )


def is_manually_edited(article: dict[str, Any] | None) -> bool:
    """記事エントリに manual_edit: true が設定されているかを判定する。"""
    if not isinstance(article, dict):
        return False
    return article.get("manual_edit") is True


def protect_manual_edits(
    new_articles: list[dict[str, Any]],
    existing_articles: list[dict[str, Any]] | None = None,
    db_path: str = DB_PATH,
) -> list[dict[str, Any]]:
    """
    manual_edit: true の記事について、自動生成や一括リビルドによる
    本文・タイトル等のAI上書きを防止する。
    """
    base_list = existing_articles if existing_articles is not None else load_articles_db(db_path)
    by_path: dict[str, dict[str, Any]] = {}
    by_url: dict[str, dict[str, Any]] = {}
    by_title: dict[str, dict[str, Any]] = {}

    for old in base_list:
        if not is_manually_edited(old):
            continue
        p = str(old.get("path") or "").strip()
        u = _normalize_url(str(old.get("repo_url") or old.get("url") or ""))
        t = _normalize_title(str(old.get("title") or ""))
        if p:
            by_path[p] = old
        if u:
            by_url[u] = old
        if t:
            by_title[t] = old

    protected_result: list[dict[str, Any]] = []
    for item in new_articles:
        if not isinstance(item, dict):
            continue
        candidate = dict(item)
        p = str(candidate.get("path") or "").strip()
        u = _normalize_url(str(candidate.get("repo_url") or candidate.get("url") or ""))
        t = _normalize_title(str(candidate.get("title") or ""))

        matched_old = (
            (by_path.get(p) if p else None)
            or (by_url.get(u) if u else None)
            or (by_title.get(t) if t else None)
        )

        if matched_old is not None or is_manually_edited(candidate):
            merged = dict(candidate)
            if matched_old is not None:
                for field in _PROTECTED_FIELDS:
                    if field in matched_old:
                        merged[field] = matched_old[field]
                for meta_key in ("path", "repo_url", "url", "date"):
                    if meta_key in matched_old and not merged.get(meta_key):
                        merged[meta_key] = matched_old[meta_key]
            merged["manual_edit"] = True
            protected_result.append(merged)
        else:
            protected_result.append(candidate)

    return protected_result


def is_duplicate_article(
    title: str,
    url: str = "",
    existing_articles: list[dict[str, Any]] | None = None,
    db_path: str = DB_PATH,
    similarity_threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
) -> bool:
    """
    既存記事のタイトルやURLと重複しているかを判定する。
    - 正規化URLの完全一致
    - 正規化タイトルの完全一致
    - SequenceMatcher による類似度判定
    """
    pool = existing_articles if existing_articles is not None else load_articles_db(db_path)
    norm_url = _normalize_url(url)
    norm_title = _normalize_title(title)

    for art in pool:
        if not isinstance(art, dict):
            continue
        existing_url = _normalize_url(str(art.get("repo_url") or art.get("url") or ""))
        if norm_url and existing_url and norm_url == existing_url:
            return True

        existing_title = _normalize_title(str(art.get("title") or ""))
        if norm_title and existing_title:
            if norm_title == existing_title:
                return True
            ratio = difflib.SequenceMatcher(None, norm_title, existing_title).ratio()
            if ratio > similarity_threshold:
                return True

    return False


def save_articles_db(
    articles: list[dict[str, Any]],
    db_path: str = DB_PATH,
    backup_dir: str = BACKUP_DIR,
    keep: int = MAX_BACKUP_GENERATIONS,
    allow_decrease: bool = False,
) -> str:
    """
    articles_db.json を安全に保存する。
    1. 既存DBの自動バックアップ（直近10世代保持）
    2. 記事消失・減少防止ガード（既存件数より少ない場合は例外送出）
    3. manual_edit: true 記事の手動編集保護
    """
    if not isinstance(articles, list):
        raise TypeError("articles は list[dict] である必要があります。")

    existing = load_articles_db(db_path)
    existing_count = len(existing)
    sanitized = [dict(a) for a in articles if isinstance(a, dict)]
    new_count = len(sanitized)

    if not allow_decrease and new_count < existing_count:
        raise DataShrinkageError(
            f"記事数減少ガードが作動しました: 既存 {existing_count} 件 -> 保存予定 {new_count} 件 "
            f"({db_path} の上書きをブロックしました)"
        )

    create_backup(db_path, backup_dir=backup_dir, keep=keep)
    protected = protect_manual_edits(sanitized, existing_articles=existing, db_path=db_path)
    _atomic_write_json(db_path, protected)
    return db_path
