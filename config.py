"""
config.py - サイト設定管理・定数・E-E-A-T著者プロフィール定義モジュール

Cloudflare Pages（非公開GitHubリポジトリ運用）前提で、Python標準ライブラリのみで
設定読み込み、パス定数、API/生成パラメータ、E-E-A-T情報、エージェント情報を提供する。
"""

from __future__ import annotations

import json
import os
from typing import Any

# =====================================================================
# パス定数（github.io 依存の owner_slug / repo_slug は廃止）
# =====================================================================
CONFIG_PATH: str = "config.json"
DOCS_DIR: str = "docs"
ARTICLES_DIR: str = os.path.join(DOCS_DIR, "articles")
DB_PATH: str = "articles_db.json"

# =====================================================================
# デフォルト設定値
# =====================================================================
DEFAULT_SITE_URL: str = "https://fukuoka-tenshoku-guide.pages.dev"
DEFAULT_SITE_NAME: str = "福岡エージェントリスト｜福岡・九州特化の転職エージェント比較"
DEFAULT_SITE_LOGO: str = "images/logo-banner.png"
DEFAULT_SITE_DESC: str = (
    "福岡県（天神・博多）の優良求人・IT転職・20代〜30代向けおすすめ転職エージェントを"
    "徹底比較＆最新キャリア情報を毎日更新。"
)
DEFAULT_AREA_NAME: str = "福岡県（天神・博多・北九州）"
DEFAULT_ADMIN_NAME: str = "福岡エージェントリスト編集部"
DEFAULT_ADMIN_BIO: str = (
    "福岡市（天神・博多エリア）を中心に、地元優良企業・ITベンチャーへの転職事情や"
    "エージェントの活用法を徹底調査。「後悔しない福岡転職」をテーマに実践的なノウハウを発信中。"
)
DEFAULT_TAGS: list[str] = [
    "IT・Web",
    "20代・第二新卒",
    "未経験",
    "年収アップ",
    "天神・博多",
]
DEFAULT_DICT_1: dict[str, Any] = {
    "db_file": "glossary_db.json",
    "html_file": "glossary.html",
    "title": "⚙️ 転職活動・面接ノウハウ辞典",
    "desc": "職務経歴書、非公開求人、スカウト、逆質問、内定承諾などの転職活動専門用語",
    "init": [
        {
            "term": "非公開求人",
            "cat": "求人・応募",
            "kw": "非公開求人",
            "desc": "企業の採用戦略や応募殺到を防ぐため、一般の求人サイトには公開されず転職エージェントの登録者のみに紹介される好条件求人。",
        }
    ],
}
DEFAULT_DICT_2: dict[str, Any] = {
    "db_file": "ai_dict_db.json",
    "html_file": "ai-dict.html",
    "title": "💼 業界・キャリア・労働法用語辞典",
    "desc": "みなし残業、フレックス、SaaS、SES、リスキリング等の業界・働き方基礎用語",
    "init": [
        {
            "term": "固定残業代（みなし残業）",
            "cat": "給与・制度",
            "kw": "年収",
            "desc": "あらかじめ一定時間分の残業代が基本給に含まれて支払われる制度。超過分は別途支給される必要がある。",
        }
    ],
}
DEFAULT_AGENTS: list[dict[str, Any]] = [
    {
        "rank": 1,
        "name": "doda（デューダ）福岡",
        "catch": "福岡県内の求人数がトップクラス！地元優良企業からITまで網羅",
        "area_spec": "福岡オフィス（天神駅 徒歩3分）／オンライン面談OK",
        "job_count": "福岡県内 約4,500件以上",
        "strong": "20代〜30代・全職種対応・土曜面談OK",
        "url": "https://doda.jp",
        "btn": "【完全無料】dodaで福岡の非公開求人を見る →",
    },
    {
        "rank": 2,
        "name": "リクルートエージェント 福岡支社",
        "catch": "転職支援実績No.1！博多駅直結で手厚い書類・面接対策",
        "area_spec": "福岡支社（博多駅 徒歩2分）／Web・電話面談OK",
        "job_count": "福岡県内 約5,000件以上",
        "strong": "年収アップ交渉・ハイクラス〜未経験まで対応",
        "url": "https://r-agent.com",
        "btn": "【完全無料】リクルートエージェントに相談する →",
    },
]

# =====================================================================
# API・生成パラメータ定数
# =====================================================================
GEMINI_API_KEY: str = os.environ.get("GEMINI_API_KEY", "").strip()
DEFAULT_GEMINI_MODEL: str = "gemini-2.5-flash"

OPENROUTER_API_KEY: str = os.environ.get("OPENROUTER_API_KEY", "").strip()
OPENROUTER_API_URL: str = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODELS: list[str] = [
    "google/gemini-2.0-flash-exp:free",
    "meta-llama/llama-3.3-70b-instruct:free",
    "qwen/qwen-2.5-72b-instruct:free",
    "openrouter/free",
]

MIN_ARTICLE_CHARS: int = 3500
MAX_RETRIES: int = 3
RETRY_BACKOFF_SECONDS: float = 2.0
API_TIMEOUT_SECONDS: int = 120
API_TIMEOUT_MS: int = API_TIMEOUT_SECONDS * 1000


def get_default_config() -> dict[str, Any]:
    """config.json が読み込めない場合に使用する安全なデフォルト設定を返す。"""
    return {
        "site_url": DEFAULT_SITE_URL,
        "site_name": DEFAULT_SITE_NAME,
        "site_logo": DEFAULT_SITE_LOGO,
        "site_desc": DEFAULT_SITE_DESC,
        "area_name": DEFAULT_AREA_NAME,
        "admin_name": DEFAULT_ADMIN_NAME,
        "admin_bio": DEFAULT_ADMIN_BIO,
        "gemini_model": DEFAULT_GEMINI_MODEL,
        "tags": list(DEFAULT_TAGS),
        "agents": [dict(a) for a in DEFAULT_AGENTS],
        "dict_1": dict(DEFAULT_DICT_1),
        "dict_2": dict(DEFAULT_DICT_2),
        "business_images": [],
    }


def load_config(config_path: str = CONFIG_PATH) -> dict[str, Any]:
    """config.json をUTF-8で読み込み、辞書として返す。欠損・破損時はデフォルトへフォールバック。"""
    defaults = get_default_config()
    if not config_path or not os.path.exists(config_path):
        return defaults

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return defaults

    if not isinstance(loaded, dict):
        return defaults

    # トップレベルキーをデフォルト値とマージして欠損を防ぐ
    merged = dict(defaults)
    for key, value in loaded.items():
        if value is not None:
            merged[key] = value
    return merged


def _normalize_site_url(raw_url: Any) -> str:
    """site_url を正規化し、末尾のスラッシュを除去する。"""
    if not isinstance(raw_url, str) or not raw_url.strip():
        return DEFAULT_SITE_URL.rstrip("/")
    return raw_url.strip().rstrip("/")


def _merge_dict_config(raw_dict: Any, fallback: dict[str, Any]) -> dict[str, Any]:
    """辞典設定をデフォルト値と安全にマージする。"""
    result = dict(fallback)
    if isinstance(raw_dict, dict):
        for k, v in raw_dict.items():
            if v is not None:
                result[k] = v
    return result


def get_agents(config_data: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """config.json 由来の agents リストを安全に取得する（PR表記・順位・訴求ポイントを保持）。"""
    source = CONFIG if config_data is None else config_data
    raw_agents = source.get("agents") if isinstance(source, dict) else None
    if not isinstance(raw_agents, list) or not raw_agents:
        return [dict(a) for a in DEFAULT_AGENTS]

    agents: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_agents, start=1):
        if isinstance(item, dict):
            entry = dict(item)
            entry.setdefault("rank", idx)
            entry.setdefault("name", "")
            entry.setdefault("catch", "")
            entry.setdefault("area_spec", "")
            entry.setdefault("job_count", "")
            entry.setdefault("strong", "")
            entry.setdefault("url", "#")
            entry.setdefault("btn", "公式サイトで詳細を見る →")
            agents.append(entry)
    return agents if agents else [dict(a) for a in DEFAULT_AGENTS]


# =====================================================================
# 読み込み済み設定と公開定数
# =====================================================================
CONFIG: dict[str, Any] = load_config(CONFIG_PATH)

SITE_URL: str = _normalize_site_url(CONFIG.get("site_url"))
SITE_NAME: str = str(CONFIG.get("site_name") or DEFAULT_SITE_NAME)
SITE_LOGO: str = str(CONFIG.get("site_logo") or DEFAULT_SITE_LOGO)
SITE_DESC: str = str(CONFIG.get("site_desc") or DEFAULT_SITE_DESC)
AREA_NAME: str = str(CONFIG.get("area_name") or DEFAULT_AREA_NAME)
ADMIN_NAME: str = str(CONFIG.get("admin_name") or DEFAULT_ADMIN_NAME)
ADMIN_BIO: str = str(CONFIG.get("admin_bio") or DEFAULT_ADMIN_BIO)

GEMINI_MODEL: str = str(
    os.environ.get("GEMINI_MODEL")
    or CONFIG.get("gemini_model")
    or DEFAULT_GEMINI_MODEL
).strip()

TAGS_LIST: list[str] = (
    [str(t) for t in CONFIG["tags"] if str(t).strip()]
    if isinstance(CONFIG.get("tags"), list) and CONFIG["tags"]
    else list(DEFAULT_TAGS)
)

DICT_1: dict[str, Any] = _merge_dict_config(CONFIG.get("dict_1"), DEFAULT_DICT_1)
DICT_2: dict[str, Any] = _merge_dict_config(CONFIG.get("dict_2"), DEFAULT_DICT_2)

AGENTS: list[dict[str, Any]] = get_agents(CONFIG)

BUSINESS_IMAGES: list[str] = (
    [str(u) for u in CONFIG["business_images"] if isinstance(u, str) and u.strip()]
    if isinstance(CONFIG.get("business_images"), list)
    else []
)

# =====================================================================
# E-E-A-T（専門性・権威性・信頼性）用 運営者・監修者プロフィール
# =====================================================================
AUTHOR_PROFILE: dict[str, Any] = {
    "name": ADMIN_NAME,
    "type": "Organization",
    "url": SITE_URL,
    "area": AREA_NAME,
    "specialty": "福岡・九州エリアの転職市場・地元企業調査・キャリア支援",
    "description": ADMIN_BIO,
    "editorial_policy": (
        "福岡市（天神・博多）および北九州エリアの公開求人動向、採用トレンド、公的統計・"
        "各社公式情報をもとに一次情報を確認し、転職者の意思決定に役立つ比較・解説を作成しています。"
    ),
    "pr_disclosure": (
        "当サイトの一部リンクにはアフィリエイトプログラム（PR）が含まれます。"
        "掲載順位や紹介内容は提携の有無のみで決定せず、対応エリア・求人数・サポート体制を比較しています。"
    ),
    "disclaimer": (
        "求人数・年収相場・選考条件・拠点情報は変動します。応募や契約の際は必ず各サービス・企業の"
        "公式情報をご確認ください。最終的なキャリア選択はご自身の判断と責任で行ってください。"
    ),
    "last_reviewed_note": "掲載情報は定期的な見直しと最新データの反映を行っています。",
}


def ensure_directories() -> None:
    """出力に必要なディレクトリを安全に作成する。"""
    os.makedirs(DOCS_DIR, exist_ok=True)
    os.makedirs(ARTICLES_DIR, exist_ok=True)
