import json
import os
import re
import time
import urllib.error
import urllib.request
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

DEFAULT_OPENROUTER_MODELS: list[str] = [
    "google/gemini-2.0-flash-exp:free",
    "meta-llama/llama-3.3-70b-instruct:free",
    "qwen/qwen-2.5-72b-instruct:free",
    "openrouter/free",
]

# 新規記事メタデータ用の基準カテゴリタグ（偏り防止のため1〜2個を選択）
CANONICAL_ARTICLE_TAGS: list[str] = [
    "IT・Web",
    "20代・第二新卒",
    "未経験",
    "年収アップ",
    "天神・博多",
]


def _get_config_value(name: str, default: Any) -> Any:
    """configモジュールから安全に属性を取得する。"""
    return getattr(config, name, default)


def _get_openrouter_api_key() -> str:
    """OPENROUTER_API_KEYをconfigまたは環境変数から取得する。"""
    return (
        str(_get_config_value("OPENROUTER_API_KEY", "") or "").strip()
        or os.environ.get("OPENROUTER_API_KEY", "").strip()
    )


def _get_openrouter_models() -> list[str]:
    """OpenRouterのフォールバックモデル一覧を取得する。"""
    raw = _get_config_value("OPENROUTER_MODELS", DEFAULT_OPENROUTER_MODELS)
    models: list[str] = []
    if isinstance(raw, list):
        for m in raw:
            name = str(m or "").strip()
            if name and name not in models:
                models.append(name)
    for m in DEFAULT_OPENROUTER_MODELS:
        if m not in models:
            models.append(m)
    return models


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

    raise ValueError("LLMレスポンスをJSONオブジェクトとしてパースできませんでした。")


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


def _extract_openrouter_content(payload: dict[str, Any]) -> str:
    """OpenRouter APIのレスポンスJSONからテキスト本文を抽出する。"""
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise RuntimeError("OpenRouterレスポンスに choices が含まれていません。")

    first = choices[0] if isinstance(choices[0], dict) else {}
    message = first.get("message") if isinstance(first.get("message"), dict) else {}
    content = message.get("content")

    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text") or ""))
        return "\n".join(p for p in parts if p).strip()
    return ""


def _post_openrouter_request(
    api_key: str,
    model_name: str,
    messages: list[dict[str, str]],
    *,
    temperature: float,
    timeout_sec: float,
    use_json_format: bool,
) -> str:
    """OpenRouter Chat Completions APIへ単発リクエストを送信し、テキストを返す。"""
    endpoint = str(
        _get_config_value("OPENROUTER_API_URL", "https://openrouter.ai/api/v1/chat/completions")
        or "https://openrouter.ai/api/v1/chat/completions"
    ).strip()

    body: dict[str, Any] = {
        "model": model_name,
        "messages": messages,
        "temperature": temperature,
    }
    if use_json_format:
        body["response_format"] = {"type": "json_object"}

    def _to_ascii_header(value: str, fallback: str = "", max_len: int = 120) -> str:
        cleaned = re.sub(r"[\r\n]+", " ", value).encode("ascii", "ignore").decode("ascii").strip()
        if not cleaned:
            cleaned = fallback
        return cleaned[:max_len] if max_len > 0 else cleaned

    site_url = str(_get_config_value("SITE_URL", "") or "").strip()
    site_name = str(_get_config_value("SITE_NAME", "") or "").strip()
    headers: dict[str, str] = {
        "Authorization": _to_ascii_header(f"Bearer {api_key}", max_len=0),
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    safe_site_url = _to_ascii_header(site_url, max_len=512)
    if safe_site_url:
        headers["HTTP-Referer"] = safe_site_url
    headers["X-Title"] = _to_ascii_header(site_name, fallback="Fukuoka Career Navi", max_len=120)

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            raw_bytes = resp.read()
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:400]
        except Exception:
            detail = ""
        raise RuntimeError(f"OpenRouter HTTP {exc.code} ({model_name}): {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"OpenRouter 通信エラー ({model_name}): {exc.reason}") from exc

    try:
        parsed = json.loads(raw_bytes.decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"OpenRouter JSONデコード失敗 ({model_name}): {exc}") from exc

    if not isinstance(parsed, dict):
        raise RuntimeError(f"OpenRouter 不正なレスポンス形式 ({model_name})")
    if parsed.get("error"):
        raise RuntimeError(f"OpenRouter APIエラー ({model_name}): {parsed['error']}")

    text = _extract_openrouter_content(parsed)
    if not text:
        raise RuntimeError(f"OpenRouter モデル {model_name} から空のレスポンスが返されました。")
    return text


def _call_openrouter(
    prompt: str,
    *,
    response_mime_type: str = "text/plain",
    system_instruction: str | None = None,
    temperature: float = 0.7,
) -> Any:
    """OpenRouter の無料モデル群を順次試行し、JSON辞書または文字列を返す。"""
    api_key = _get_openrouter_api_key()
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY が未設定のためフォールバックできません。")

    messages: list[dict[str, str]] = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})
    messages.append({"role": "user", "content": prompt})

    want_json = response_mime_type == "application/json"
    timeout_sec = float(_get_config_value("API_TIMEOUT_SECONDS", 120))
    models = _get_openrouter_models()
    errors: list[str] = []

    for model_name in models:
        try:
            text = _post_openrouter_request(
                api_key,
                model_name,
                messages,
                temperature=temperature,
                timeout_sec=timeout_sec,
                use_json_format=want_json,
            )
            if want_json:
                return _parse_json_response(text)
            return _strip_code_fences(text)
        except Exception as exc:
            # response_format 非対応や JSON パース失敗時は json_object 指定なしで再試行
            if want_json:
                try:
                    text = _post_openrouter_request(
                        api_key,
                        model_name,
                        messages,
                        temperature=temperature,
                        timeout_sec=timeout_sec,
                        use_json_format=False,
                    )
                    return _parse_json_response(text)
                except Exception as retry_exc:
                    errors.append(f"{model_name}: {retry_exc}")
                    continue
            errors.append(f"{model_name}: {exc}")

    raise RuntimeError(f"OpenRouter 全モデル呼び出しに失敗しました: {' | '.join(errors)}")


def call_gemini_with_retry(
    prompt: str,
    *,
    response_mime_type: str = "text/plain",
    system_instruction: str | None = None,
    temperature: float = 0.7,
) -> Any:
    """Gemini APIを指数バックオフ付きで呼び出し、失敗時はOpenRouterへフォールバックする。"""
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
    gemini_key_missing = False

    try:
        client = _create_genai_client()
    except RuntimeError as exc:
        last_error = exc
        gemini_key_missing = True
        client = None

    if client is not None:
        for attempt in range(max_retries):
            hit_rate_limit = False
            non_retryable_exc: Exception | None = None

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
                        non_retryable_exc = exc
                        break

            if non_retryable_exc is not None:
                break

            if attempt < max_retries - 1:
                sleep_sec = backoff_base * (2 ** attempt)
                if hit_rate_limit:
                    sleep_sec = max(sleep_sec, 10.0 * (attempt + 1))
                time.sleep(sleep_sec)

    # Gemini 未設定または全リトライ失敗時は OpenRouter 無料モデルへ自動フォールバック
    if _get_openrouter_api_key():
        try:
            return _call_openrouter(
                prompt,
                response_mime_type=response_mime_type,
                system_instruction=system_instruction,
                temperature=temperature,
            )
        except Exception as fallback_exc:
            raise RuntimeError(
                f"Gemini API呼び出しに失敗し、OpenRouterフォールバックも失敗しました。"
                f" (Gemini: {last_error} / OpenRouter: {fallback_exc})"
            ) from fallback_exc

    if gemini_key_missing:
        raise RuntimeError(str(last_error))
    raise RuntimeError(f"Gemini API呼び出しに失敗しました（最大リトライ到達）: {last_error}")


def _extract_plain_text_len(html_text: str) -> int:
    """HTMLタグを除去した本文の文字数を算出する。"""
    plain = re.sub(r"<[^>]+>", "", html_text)
    plain = re.sub(r"\s+", "", plain)
    return len(plain)


def _normalize_article_tags(raw_tags: Any, title: str = "", body_html: str = "") -> list[str]:
    """
    記事タグを CANONICAL_ARTICLE_TAGS（1〜2個）へ正規化する。
    特定タグへの偏りを防ぎつつ、関連性の高いタグを優先する。
    """
    allowed_set = set(CANONICAL_ARTICLE_TAGS)
    normalized: list[str] = []

    if isinstance(raw_tags, list):
        for t in raw_tags:
            tag_str = str(t or "").strip()
            if tag_str in allowed_set and tag_str not in normalized:
                normalized.append(tag_str)
            if len(normalized) >= 2:
                break

    if not normalized:
        haystack = f"{title} {re.sub(r'<[^>]+>', ' ', body_html or '')}".lower()
        keyword_map: list[tuple[str, tuple[str, ...]]] = [
            ("IT・Web", ("it", "web", "エンジニア", "開発", "システム", "dx", "ai")),
            ("20代・第二新卒", ("20代", "第二新卒", "新卒", "若手")),
            ("未経験", ("未経験", "異業種", "初心者", "リスキリング")),
            ("年収アップ", ("年収", "給与", "待遇", "昇給", "交渉")),
            ("天神・博多", ("天神", "博多", "駅周辺", "オフィス街")),
        ]
        for tag, kws in keyword_map:
            if any(kw in haystack for kw in kws):
                normalized.append(tag)
            if len(normalized) >= 2:
                break

    if not normalized:
        normalized.append(CANONICAL_ARTICLE_TAGS[0])

    return normalized[:2]


def _normalize_article_payload(data: dict[str, Any], fallback_title: str = "") -> dict[str, Any]:
    """記事JSONデータの必須キーと型を正規化する。"""
    title = str(data.get("title") or fallback_title or "").strip()
    meta_description = str(data.get("meta_description") or "").strip()
    body_html = _strip_code_fences(str(data.get("body_html") or ""))
    tags = _normalize_article_tags(data.get("tags"), title=title, body_html=body_html)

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
    min_chars = int(_get_config_value("MIN_ARTICLE_CHARS", 3500))

    existing = [str(t).strip() for t in (existing_titles or []) if str(t).strip()]
    existing_text = "\n".join(f"- {t}" for t in existing[:50]) if existing else "なし"
    hint_text = f"希望テーマ: {theme_hint}\n" if theme_hint else ""
    canonical_tags_json = json.dumps(CANONICAL_ARTICLE_TAGS, ensure_ascii=False)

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
        f"- カテゴリタグ（tags）の選択ルール: 必ず {canonical_tags_json} の中から、"
        "記事のメインテーマに最も関連性の高いものを **1〜2個だけ** 選んでください。"
        "「天神・博多」や「年収アップ」だけに偏らず、IT/Web・20代/第二新卒・未経験の該当度も厳密に判定してください。\n\n"
        "【出力JSONスキーマ】\n"
        '{"title":"記事タイトル","meta_description":"120文字前後の要約","tags":["タグ1"],'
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
