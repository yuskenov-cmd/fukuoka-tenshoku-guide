import json
import os
import re
import time
from typing import Any

from google import genai
from google.genai import types

import config

# 福岡・九州エリア向けの安全なビジネス画像プール（出典情報付き）
BUSINESS_IMAGES: list[dict[str, str]] = [
    {
        "keyword": "fukuoka",
        "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/3/34/Tenjin_Fukuoka_2022.jpg/1280px-Tenjin_Fukuoka_2022.jpg",
        "source_name": "Wikimedia Commons",
        "source_url": "https://commons.wikimedia.org/",
    },
    {
        "keyword": "hakata",
        "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/8/8c/JR_Hakata_City_2019.jpg/1280px-JR_Hakata_City_2019.jpg",
        "source_name": "Wikimedia Commons",
        "source_url": "https://commons.wikimedia.org/",
    },
    {
        "keyword": "office",
        "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/4/45/Modern_office_interior.jpg/1280px-Modern_office_interior.jpg",
        "source_name": "Wikimedia Commons",
        "source_url": "https://commons.wikimedia.org/",
    },
    {
        "keyword": "meeting",
        "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/0/0b/Business_meeting_in_office.jpg/1280px-Business_meeting_in_office.jpg",
        "source_name": "Wikimedia Commons",
        "source_url": "https://commons.wikimedia.org/",
    },
]

# デフォルトのフォールバックモデル群
DEFAULT_MODEL_CANDIDATES: list[str] = [
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
]


def _get_config_value(name: str, default: Any) -> Any:
    """configモジュールから安全に属性を取得する。"""
    return getattr(config, name, default)


def _create_genai_client() -> genai.Client:
    """GEMINI_API_KEYを検証してgenai.Clientを初期化する。"""
    api_key = (
        str(_get_config_value("GEMINI_API_KEY", "") or "").strip()
        or os.environ.get("GEMINI_API_KEY", "").strip()
    )
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY が未設定です。環境変数または config.py に設定してください。"
        )
    timeout_ms = int(_get_config_value("API_TIMEOUT_MS", 60000))
    http_options = types.HttpOptions(timeout=timeout_ms)
    return genai.Client(api_key=api_key, http_options=http_options)


def _strip_code_fences(text: str) -> str:
    """Markdownのコードブロック（```json ... ``` 等）を除去する。"""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json|html|markdown)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _parse_json_response(raw_text: str) -> dict[str, Any]:
    """コードブロック除去とJSON抽出を行い、辞書としてパースする。"""
    cleaned = _strip_code_fences(raw_text)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match:
        parsed = json.loads(match.group(0))
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("GeminiレスポンスをJSONオブジェクトとしてパースできませんでした。")


def _is_retryable_error(err: Exception) -> bool:
    """一時的なAPIエラー・レート制限・タイムアウトかどうかを判定する。"""
    err_str = str(err).lower()
    retry_tokens = (
        "429",
        "resource_exhausted",
        "rate limit",
        "quota",
        "500",
        "502",
        "503",
        "504",
        "deadline",
        "timeout",
        "timed out",
        "unavailable",
        "connection",
        "temporarily",
    )
    return any(tok in err_str for tok in retry_tokens)


def call_gemini_with_retry(
    prompt: str,
    *,
    response_mime_type: str = "text/plain",
    system_instruction: str | None = None,
    temperature: float = 0.7,
) -> Any:
    """Gemini APIを指数バックオフ付きで呼び出し、JSON辞書または文字列を返す。"""
    client = _create_genai_client()

    primary_model = str(_get_config_value("GEMINI_MODEL", "") or "").strip()
    models: list[str] = []
    if primary_model:
        models.append(primary_model)
    for m in DEFAULT_MODEL_CANDIDATES:
        if m not in models:
            models.append(m)

    max_retries = max(1, int(_get_config_value("MAX_RETRIES", 3)))
    backoff_base = float(_get_config_value("RETRY_BACKOFF_SECONDS", 2.0))

    last_error: Exception | None = None

    for attempt in range(max_retries):
        hit_rate_limit = False

        for model_name in models:
            try:
                cfg = types.GenerateContentConfig(
                    response_mime_type=response_mime_type,
                    temperature=temperature,
                    system_instruction=system_instruction,
                )
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=cfg,
                )
                text = (response.text or "").strip() if response else ""
                if not text:
                    raise RuntimeError(f"モデル {model_name} から空のレスポンスが返されました。")

                if response_mime_type == "application/json":
                    return _parse_json_response(text)
                return _strip_code_fences(text)

            except Exception as exc:
                last_error = exc
                err_lower = str(exc).lower()
                if "429" in err_lower or "resource_exhausted" in err_lower:
                    hit_rate_limit = True
                if not _is_retryable_error(exc) and response_mime_type != "application/json":
                    raise

        if attempt < max_retries - 1:
            sleep_sec = backoff_base * (2 ** attempt)
            if hit_rate_limit:
                sleep_sec = max(sleep_sec, 10.0 * (attempt + 1))
            time.sleep(sleep_sec)

    raise RuntimeError(f"Gemini API呼び出しに失敗しました（最大リトライ到達）: {last_error}")


def _extract_plain_text_len(html_text: str) -> int:
    """HTMLタグを除去した本文の文字数を算出する。"""
    plain = re.sub(r"<[^>]+>", "", html_text)
    plain = re.sub(r"\s+", "", plain)
    return len(plain)


def _normalize_article_payload(data: dict[str, Any], fallback_title: str = "") -> dict[str, Any]:
    """記事JSONデータの必須キーと型を正規化する。"""
    title = str(data.get("title") or fallback_title or "").strip()
    meta_description = str(data.get("meta_description") or "").strip()

    raw_tags = data.get("tags")
    if isinstance(raw_tags, list):
        tags = [str(t).strip() for t in raw_tags if str(t).strip()]
    else:
        tags = []

    body_html = _strip_code_fences(str(data.get("body_html") or ""))

    raw_faq = data.get("faq")
    faq: list[dict[str, str]] = []
    if isinstance(raw_faq, list):
        for item in raw_faq:
            if isinstance(item, dict):
                q = str(item.get("question") or "").strip()
                a = str(item.get("answer") or "").strip()
                if q and a:
                    faq.append({"question": q, "answer": a})

    return {
        "title": title,
        "meta_description": meta_description,
        "tags": tags,
        "body_html": body_html,
        "faq": faq,
    }


def _has_required_article_fields(article: dict[str, Any]) -> bool:
    """記事データの必須項目が揃っているか検証する。"""
    return bool(
        article.get("title")
        and article.get("meta_description")
        and isinstance(article.get("tags"), list)
        and len(article["tags"]) >= 1
        and "<h2>" in article.get("body_html", "")
        and isinstance(article.get("faq"), list)
        and len(article["faq"]) >= 1
    )


def generate_article_data(
    existing_titles: list[str] | None = None,
    *,
    theme_hint: str | None = None,
) -> dict[str, Any]:
    """重複を避けた福岡・九州特化の転職記事JSONを生成し、品質ゲートを満たすまで補正する。"""
    area_name = str(_get_config_value("AREA_NAME", "福岡・九州（天神・博多・北九州）"))
    tags_list = list(_get_config_value("TAGS_LIST", ["転職", "年収相場", "面接対策", "エージェント"]))
    min_chars = int(_get_config_value("MIN_ARTICLE_CHARS", 3500))

    existing = [str(t).strip() for t in (existing_titles or []) if str(t).strip()]
    existing_text = "\n".join(f"- {t}" for t in existing[:50]) if existing else "なし"
    hint_text = f"希望テーマ: {theme_hint}\n" if theme_hint else ""

    prompt = (
        f"{area_name}（天神・博多・北九州）の転職市場・年収相場・キャリア支援に精通した編集者として、"
        "求職者が実際に検索して役立つ転職記事データをJSON形式で生成してください。\n"
        f"{hint_text}"
        "【重複回避ルール】以下の既存タイトル・切り口と重複しない新しいテーマ・視点を選んでください:\n"
        f"{existing_text}\n\n"
        "【コンテンツ制約】\n"
        "- プログラミングコードや自動化ツールの解説、架空の特定企業求人は含めないこと。\n"
        "- body_html は <h2>, <h3>, <p>, <ul>, <li>, <blockquote>, <div>（インラインCSS可）で構成すること。\n"
        "- 3ステップ図解、編集部アドバイス吹き出し、メリット・デメリット比較表、会話吹き出し、横棒グラフ風比較を含めること。\n"
        "- 監修・執筆ブロックはテンプレート側で挿入するため本文に含めないこと。\n"
        f"- 推奨タグ候補: {', '.join(tags_list[:12])}\n\n"
        "【出力JSONスキーマ】\n"
        '{"title":"記事タイトル","meta_description":"120文字前後の要約","tags":["タグ1","タグ2"],'
        '"body_html":"<h2>...</h2>...","faq":[{"question":"質問","answer":"回答"}]}'
    )

    article = _normalize_article_payload(
        call_gemini_with_retry(prompt, response_mime_type="application/json", temperature=0.75)
    )

    # 必須項目欠損時の再生成（最大2回）
    for _ in range(2):
        if _has_required_article_fields(article):
            break
        retry_prompt = (
            f"{prompt}\n\n"
            "前回の出力で必須項目（title, meta_description, tags, body_html, faq）が不足していました。"
            "すべての項目を漏れなくJSONで出力してください。"
        )
        article = _normalize_article_payload(
            call_gemini_with_retry(retry_prompt, response_mime_type="application/json", temperature=0.6)
        )

    # 文字数ゲート（MIN_ARTICLE_CHARS 未満なら加筆リクエスト）
    for _ in range(2):
        current_len = _extract_plain_text_len(article.get("body_html", ""))
        if current_len >= min_chars:
            break
        deficit = min_chars - current_len + 500
        expand_prompt = (
            f"以下の転職記事の本文を、{area_name}の求職者向けに約{deficit}文字分加筆してください。\n"
            "既存の構成やトーンを維持し、加筆分のHTMLセクション（<h2>/<h3>/<p>/<ul>）と追加FAQをJSONで返してください。\n"
            f"タイトル: {article.get('title', '')}\n"
            f"現在の本文（抜粋）: {article.get('body_html', '')[-1800:]}\n"
            '出力形式: {"append_html":"<h2>...</h2>...","extra_faq":[{"question":"...","answer":"..."}]}'
        )
        try:
            addon = call_gemini_with_retry(
                expand_prompt, response_mime_type="application/json", temperature=0.65
            )
            if isinstance(addon, dict):
                append_html = _strip_code_fences(str(addon.get("append_html") or ""))
                if append_html:
                    article["body_html"] = f"{article['body_html']}\n{append_html}".strip()
                extra_faq = addon.get("extra_faq")
                if isinstance(extra_faq, list):
                    for item in extra_faq:
                        if isinstance(item, dict) and item.get("question") and item.get("answer"):
                            article["faq"].append(
                                {
                                    "question": str(item["question"]).strip(),
                                    "answer": str(item["answer"]).strip(),
                                }
                            )
        except Exception:
            break

    article["char_count"] = _extract_plain_text_len(article.get("body_html", ""))
    return article


def generate_dict_term(
    dict_type: str,
    existing_terms: list[str] | None = None,
    *,
    count: int = 1,
    context_title: str = "",
) -> list[dict[str, str]]:
    """dict_1 / dict_2 向けの用語辞典エントリ（1〜2件）を重複除外して生成する。"""
    area_name = str(_get_config_value("AREA_NAME", "福岡・九州（天神・博多・北九州）"))
    target_count = max(1, min(2, int(count)))

    if dict_type == "dict_1":
        role_desc = "転職活動・履歴書・職務経歴書・面接対策・オファー面談のノウハウ辞典"
        default_cat = "転職ノウハウ"
    elif dict_type == "dict_2":
        role_desc = "業界構造・キャリアパス・労働法・雇用形態・福利厚生の用語辞典"
        default_cat = "労働法・キャリア"
    else:
        raise ValueError(f"未対応の辞典種別です: {dict_type}")

    known_list = [str(t).strip() for t in (existing_terms or []) if str(t).strip()]
    known_lower = {t.lower() for t in known_list}
    known_preview = ", ".join(known_list[:40]) if known_list else "なし"

    prompt = (
        f"{role_desc}として、{area_name}の求職者に役立つ用語を{target_count}件選定し、"
        "JSON形式で出力してください。\n"
        f"既存用語（重複禁止）: {known_preview}\n"
        f"参考記事タイトル: {context_title or '福岡エリアの転職ガイド'}\n"
        '出力形式: {"terms":[{"term":"用語名","cat":"分類","kw":"検索語","desc":"80文字程度のわかりやすい解説"}]}'
    )

    payload = call_gemini_with_retry(prompt, response_mime_type="application/json", temperature=0.6)
    raw_items = payload.get("terms") if isinstance(payload, dict) else None
    if not isinstance(raw_items, list):
        return []

    results: list[dict[str, str]] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        term = str(item.get("term") or "").strip()
        cat = str(item.get("cat") or default_cat).strip()
        kw = str(item.get("kw") or term).strip() or term
        desc = str(item.get("desc") or "").strip()
        if not term or not desc:
            continue
        if term.lower() in known_lower:
            continue
        known_lower.add(term.lower())
        results.append({"term": term, "cat": cat, "kw": kw, "desc": desc})
        if len(results) >= target_count:
            break

    return results


def select_article_image(title: str, tags: list[str] | None = None) -> dict[str, str]:
    """記事タイトルやタグに合う安全な画像URLと出典情報を返す。"""
    text = f"{title} {' '.join(tags or [])}".lower()

    if "博多" in text or "hakata" in text or "駅" in text:
        selected = BUSINESS_IMAGES[1]
        query_kw = "JR Hakata City"
    elif "天神" in text or "tenjin" in text or "福岡" in text or "北九州" in text:
        selected = BUSINESS_IMAGES[0]
        query_kw = "Tenjin Fukuoka"
    elif "面接" in text or "相談" in text or "エージェント" in text or "面談" in text:
        selected = BUSINESS_IMAGES[3]
        query_kw = "Business meeting office"
    else:
        selected = BUSINESS_IMAGES[2]
        query_kw = "Modern office interior"

    return {
        "url": selected["url"],
        "keyword": query_kw,
        "source_name": selected["source_name"],
        "source_url": selected["source_url"],
    }
