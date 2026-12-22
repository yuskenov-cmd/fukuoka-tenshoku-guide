import os, time, re, json, difflib, random, datetime, urllib.request, hashlib, ssl, html
from urllib.parse import quote
from google import genai
from google.genai import types

CONFIG_FILE = "config.json"
if not os.path.exists(CONFIG_FILE):
    raise FileNotFoundError("config.json が見つかりません。同一ディレクトリに配置してください。")

with open(CONFIG_FILE, "r", encoding="utf-8") as f:
    config = json.load(f)

SITE_URL         = config.get("site_url", "https://yuskenov-cmd.github.io/ai-agent-recipe").rstrip("/")
SITE_NAME        = config.get("site_name", "AI Agent Lab JP")
SITE_LOGO        = config.get("site_logo", "🧪 AI Agent Lab JP")
SITE_DESC        = config.get("site_desc", "海外の最新AIエージェント・n8n・MCP自動化ワークフローを毎日自動解析＆日本語化する技術メディア")
AREA_NAME        = config.get("area_name", "AIエージェント・自動化")
ADMIN_NAME       = config.get("admin_name", "Yuske")
ADMIN_BIO        = config.get("admin_bio", "海外の最新AIエージェント・n8n・MCP・Dify等の自動化ワークフローを毎日収集・検証・日本語解説。実務即戦力のノウハウを配信中。")
TAGS_LIST        = config.get("tags", ["n8n", "MCP", "Dify", "Gemini", "AIエージェント", "自動化", "ワークフロー"])
DICT_1           = config.get("dict_1", {
    "db_file": "glossary_db.json",
    "html_file": "glossary.html",
    "title": "⚙️ AI自動化・MCP用語辞典",
    "desc": "n8n、MCP、Dify、LangGraph等の自動化・エージェント構築に必須の専門用語を網羅",
    "init": [{"term": "MCP (Model Context Protocol)", "cat": "プロトコル", "kw": "MCP", "desc": "LLMと外部ツール・データを標準化して接続するプロトコル。"}]
})
DICT_2           = config.get("dict_2", {
    "db_file": "ai_dict_db.json",
    "html_file": "ai-dict.html",
    "title": "🧠 最新AI・LLM基礎用語辞典",
    "desc": "RAG、ファインチューニング、プロンプトエンジニアリング等のAI・LLM基礎用語を解説",
    "init": [{"term": "RAG (Retrieval-Augmented Generation)", "cat": "手法", "kw": "RAG", "desc": "検索拡張生成。外部知識を取り込み幻覚を抑制する手法。"}]
})
AGENTS           = config.get("agents", [
    {"rank":1,"name":"ミライサーバー","catch":"コスパ最強・高速NVMe","area_spec":"全国対応","job_count":"無制限","strong":"月額462円〜・初期費用0円","url":"https://px.a8.net/svt/ejp?a8mat=ZYP6S4+8Q7Q9M+2N40+BWDT","btn":"公式サイトで詳細を見る →"},
    {"rank":2,"name":"お名前.com レンタルサーバー","catch":"国内シェアNo.1・安心サポート","area_spec":"全国対応","job_count":"無制限","strong":"月額990円〜・独自ドメイン永久無料","url":"https://px.a8.net/svt/ejp?a8mat=ZYP6S4+8Q7Q9M+2N40+BWDT","btn":"公式サイトで詳細を見る →"}
])

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(timeout=120000))
os.makedirs("docs/articles", exist_ok=True)
DB_FILE = "articles_db.json"

raw_db = json.load(open(DB_FILE, encoding="utf-8")) if os.path.exists(DB_FILE) else []
articles_db, seen_t, seen_u = [], [], set()

def is_dup(t):
    return any(difflib.SequenceMatcher(None, t.lower(), x.lower()).ratio() > 0.52 for x in seen_t)

NG_WORDS = [
    "宇宙", "デブリ", "衛星", "発電所", "原子力", "クリーンルーム", "半導体製造装置",
    "手術", "臨床試験", "治験", "スマートシティ", "交通信号", "都市ガス", "港湾クレーン",
    "軌道制御", "スマートグリッド", "蓄電池", "反社", "反社会的勢力", "闇バイト",
    "治療", "診断", "医薬品", "農業", "プラント", "金融", "医療", "病院"
]

def is_valid_content(text):
    if not text:
        return True
    t = str(text).lower()
    return not any(word.lower() in t for word in NG_WORDS)

def esc_attr(s):
    return str(s).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")

# ===================== 共通ヘルパー =====================
SVG_FAVICON = (
    '<link rel="icon" type="image/svg+xml" '
    'href="data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' viewBox=\'0 0 64 64\'%3E'
    '%3Crect width=\'64\' height=\'64\' rx=\'16\' fill=\'%231e3a8a\'/%3E'
    '%3Crect x=\'14\' y=\'36\' width=\'9\' height=\'14\' rx=\'2\' fill=\'%23ffffff\' opacity=\'0.85\'/%3E'
    '%3Crect x=\'27\' y=\'28\' width=\'9\' height=\'22\' rx=\'2\' fill=\'%23ffffff\'/%3E'
    '%3Crect x=\'40\' y=\'18\' width=\'9\' height=\'32\' rx=\'2\' fill=\'%23ffffff\'/%3E'
    '%3Ccircle cx=\'44.5\' cy=\'12\' r=\'4.5\' fill=\'%2316a34a\'/%3E'
    '%3C/svg%3E">'
)

def build_ogp_tags(title, desc, rel_path="", is_article=False):
    sl = "/"
    u = f"{SITE_URL}{sl}{rel_path.lstrip(sl)}" if rel_path else f"{SITE_URL}{sl}"
    og_type = "article" if is_article else "website"
    t, d = esc_attr(title), esc_attr(desc[:120])
    return f'<meta property="og:title" content="{t}"><meta property="og:description" content="{d}"><meta property="og:type" content="{og_type}"><meta property="og:url" content="{esc_attr(u)}">'

def build_json_ld(title, date_str, url_str):
    data = {"@context": "https://schema.org", "@type": "Article", "headline": title, "datePublished": date_str, "url": url_str}
    js = json.dumps(data, ensure_ascii=False)
    return f'<script type="application/ld+json">{js}</script>'

def get_related_html(curr_title, curr_path, db, prefix="../"):
    words = [t.lower() for t in TAGS_LIST] + [AREA_NAME.lower(), "n8n", "MCP", "Dify", "Gemini", "ワークフロー", "自動化"]
    hits = [w for w in words if w in curr_title.lower()]
    pool = [x for x in db if x.get("path") != curr_path]
    scored = []
    for x in pool:
        tl = x.get("title", "").lower()
        sc = sum(1 for w in hits if w in tl)
        scored.append((sc, x))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    picks = [x for _, x in scored[:3]]
    if not picks:
        return ""
    lis = "".join([
        f'<li style="margin-bottom:8px;"><a href="{prefix}{x["path"]}" style="color:#2563eb;text-decoration:none;">{esc_attr(x["title"])}</a></li>'
        for x in picks
    ])
    return f'<div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:16px;margin:20px 0;box-shadow:0 1px 3px rgba(0,0,0,0.05);"><h3 style="margin:0 0 10px;font-size:1rem;color:#1e3a8a;">🔗 関連記事</h3><ul style="margin:0;padding-left:18px;">{lis}</ul></div>'

# ===================== 会話吹き出しUI =====================
def generate_speech_bubble_dialogue() -> str:
    seeker_icon = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="48" height="48" style="flex-shrink:0;border-radius:50%;background:#f1f5f9;border:2px solid #cbd5e1;">
  <circle cx="32" cy="28" r="18" fill="#fde68a"/>
  <circle cx="25" cy="24" r="3" fill="#374151"/><circle cx="39" cy="24" r="3" fill="#374151"/>
  <path d="M22 38 Q32 46 42 38" stroke="#374151" stroke-width="2.5" fill="none" stroke-linecap="round"/>
  <path d="M26 32 Q32 30 38 32" stroke="#374151" stroke-width="1.5" fill="none" stroke-linecap="round" opacity="0.5"/>
</svg>'''
    advisor_icon = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="48" height="48" style="flex-shrink:0;border-radius:50%;background:#dcfce7;border:2px solid #16a34a;">
  <circle cx="32" cy="26" r="16" fill="#86efac"/>
  <path d="M16 52 Q32 38 48 52 Z" fill="#1e3a8a"/>
  <circle cx="26" cy="22" r="2.5" fill="#166534"/><circle cx="38" cy="22" r="2.5" fill="#166534"/>
  <path d="M24 34 Q32 38 40 34" stroke="#166534" stroke-width="2.5" fill="none" stroke-linecap="round"/>
</svg>'''
    label_style = 'style="font-size:0.72rem;font-weight:bold;color:#475569;text-align:center;margin-top:4px;display:block;"'
    return f'''<div class="dialogue-block" style="margin:28px 0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;">
  <div style="display:flex;gap:12px;align-items:flex-start;margin-bottom:18px;">
    <div style="width:48px;display:flex;flex-direction:column;align-items:center;">
      <div style="width:48px;height:48px;display:flex;align-items:center;justify-content:center;">{seeker_icon}</div>
      <span {label_style}>求職者</span>
    </div>
    <div style="flex:1;background:#f8fafc;border:1px solid #e2e8f0;border-radius:16px;padding:14px 16px;position:relative;box-shadow:0 2px 8px rgba(0,0,0,0.04);">
      <div style="position:absolute;left:-10px;top:18px;width:0;height:0;border:10px solid transparent;border-right-color:#f8fafc;border-left:0;"></div>
      <strong style="color:#475569;font-size:0.85rem;display:block;margin-bottom:4px;">🧑 求職者（20代・転職活動中）</strong>
      <p style="margin:0;color:#1e293b;font-size:0.9rem;line-height:1.7;">【ここに悩み・疑問文をGeminiが記述】</p>
    </div>
  </div>
  <div style="display:flex;gap:12px;align-items:flex-start;flex-direction:row-reverse;">
    <div style="width:48px;display:flex;flex-direction:column;align-items:center;">
      <div style="width:48px;height:48px;display:flex;align-items:center;justify-content:center;">{advisor_icon}</div>
      <span {label_style}>編集部アドバイザー</span>
    </div>
    <div style="flex:1;background:#f0f9ff;border:1px solid #bae6fd;border-left:4px solid #1e3a8a;border-radius:16px;padding:14px 16px;position:relative;box-shadow:0 2px 8px rgba(30,58,138,0.06);">
      <div style="position:absolute;right:-10px;top:18px;width:0;height:0;border:10px solid transparent;border-left-color:#f0f9ff;border-right:0;"></div>
      <strong style="color:#1e3a8a;font-size:0.85rem;display:block;margin-bottom:4px;">👨‍💼 編集部アドバイザー</strong>
      <p style="margin:0;color:#1e293b;font-size:0.9rem;line-height:1.7;">【ここにプロ視点の具体的アドバイスをGeminiが記述】</p>
    </div>
  </div>
</div>'''

def generate_comparison_bar_chart(title: str, items: list[tuple[str, int, str]]) -> str:
    bars = ""
    for label, pct, note in items:
        pct = max(0, min(100, int(pct)))
        bars += f'''
    <div style="margin-bottom:14px;">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
        <span style="font-weight:bold;color:#1e293b;font-size:0.9rem;">{esc_attr(label)}</span>
        <span style="color:#1e3a8a;font-weight:bold;font-size:0.9rem;">{pct}%</span>
      </div>
      <div style="height:14px;background:#e2e8f0;border-radius:7px;overflow:hidden;box-shadow:inset 0 1px 2px rgba(0,0,0,0.05);">
        <div style="width:{pct}%;height:100%;background:linear-gradient(90deg, #1e3a8a 0%, #2563eb 100%);border-radius:7px;transition:width 0.6s ease-out;"></div>
      </div>
      <p style="margin:4px 0 0;font-size:0.78rem;color:#64748b;">{esc_attr(note)}</p>
    </div>'''
    return f'''<div class="comparison-chart" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;padding:20px;margin:24px 0;box-shadow:0 2px 8px rgba(0,0,0,0.04);">
  <h3 style="margin:0 0 16px;font-size:1.05rem;color:#1e3a8a;border-bottom:2px solid #e2e8f0;padding-bottom:10px;">📊 {esc_attr(title)}</h3>
  {bars}
</div>'''

# ===================== カテゴリ判定（記事メタバー用） =====================
def get_category_label(title: str) -> str:
    t = title.lower()
    if any(w in t for w in ["n8n", "workflow", "ワークフロー", "自動化", "ノード"]):
        return "n8n・ワークフロー"
    if any(w in t for w in ["mcp", "model context protocol", "プロトコル", "ツール連携"]):
        return "MCP・プロトコル"
    if any(w in t for w in ["dify", "アプリ", "チャットボット", "ノーコード"]):
        return "Dify・ノーコード"
    if any(w in t for w in ["gemini", "llm", "プロンプト", "モデル", "生成ai"]):
        return "Gemini・LLM"
    if any(w in t for w in ["エージェント", "agent", "自律", "マルチエージェント"]):
        return "AIエージェント"
    return "AI自動化・ノウハウ"

# ===================== 記事メタ情報バー生成 =====================
def build_article_meta_bar(title: str, date_str: str, body_html: str, update_str: str = "") -> str:
    cat = get_category_label(title)
    # 読了目安：本文テキスト抽出して600文字/分
    text_only = re.sub(r"<[^>]+>", "", body_html)
    text_len = len(text_only)
    read_min = max(1, (text_len + 599) // 600)
    update_part = f" / 更新日: {update_str}" if update_str else ""
    return f'''<div class="article-meta-bar" style="display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-bottom:16px;padding:12px 16px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;font-size:0.85rem;color:#475569;">
  <span style="background:#1e3a8a;color:#fff;padding:4px 10px;border-radius:4px;font-size:0.75rem;font-weight:bold;">{esc_attr(cat)}</span>
  <span>公開日: {date_str}{update_part}</span>
  <span>読了目安: 約{read_min}分</span>
</div>'''

# ===================== 監修表記 =====================
SUPERVISOR_HTML = '''<div style="margin-top:8px;margin-bottom:24px;padding:12px 16px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;font-size:0.85rem;color:#475569;line-height:1.6;">
  <strong style="color:#1e3a8a;">監修・執筆：</strong>AI Agent Lab JP編集部（海外最新AIエージェント・n8n・MCP自動化ワークフローの実務検証チーム）
</div>'''

# ===================== ランキング順位バッジ =====================
RANK_BADGES = {
    1: '<span style="background:linear-gradient(135deg,#fbbf24 0%,#f59e0b 100%);color:#fff;font-weight:bold;font-size:0.7rem;padding:2px 8px;border-radius:999px;box-shadow:0 2px 4px rgba(251,191,36,0.4);">1位</span>',
    2: '<span style="background:linear-gradient(135deg,#94a3b8 0%,#64748b 100%);color:#fff;font-weight:bold;font-size:0.7rem;padding:2px 8px;border-radius:999px;box-shadow:0 2px 4px rgba(148,163,184,0.4);">2位</span>',
    3: '<span style="background:linear-gradient(135deg,#d97706 0%,#b45309 100%);color:#fff;font-weight:bold;font-size:0.7rem;padding:2px 8px;border-radius:999px;box-shadow:0 2px 4px rgba(217,119,6,0.4);">3位</span>',
}
def get_rank_badge(idx: int) -> str:
    if idx in RANK_BADGES:
        return RANK_BADGES[idx]
    return '<span style="background:#e2e8f0;color:#64748b;font-weight:bold;font-size:0.7rem;padding:2px 8px;border-radius:999px;">{idx}位</span>'.format(idx=idx)

# ===================== Wikimedia Commons 画像取得（厳格フィルタ） =====================
BANNED_WORDS = [
    "book", "page", "scan", "vol", "manuscript", "diary", "letter",
    "17", "18", "19", "pdf", "logo", "icon", "diagram", "illustration",
    "drawing", "sketch", "map", "chart", "graph", "document", "text",
    "title", "cover", "frontispiece", "engraving", "etching", "lithograph"
]
ALLOWED_EXTS = (".jpg", ".jpeg")

def fetch_auto_image(keyword: str) -> str | None:
    ua = "AI-Agent-Lab-JP/1.0 (https://github.com/yuskenov-cmd/ai-agent-recipe; contact: yuskenov-cmd@github)"
    api_url = (
        "https://commons.wikimedia.org/w/api.php?"
        f"action=query&list=search&srsearch={urllib.parse.quote(keyword)}"
        "&srnamespace=6&srlimit=20&format=json"
    )
    req = urllib.request.Request(api_url, headers={"User-Agent": ua})
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(req, timeout=15, context=ctx) as res:
            data = json.load(res)
    except Exception:
        return None

    pages = data.get("query", {}).get("search", [])
    if not pages:
        return None

    for page in pages:
        title = page.get("title", "")
        tl = title.lower()
        if any(bw in tl for bw in BANNED_WORDS):
            continue
        if not tl.endswith(ALLOWED_EXTS):
            continue

        img_api = (
            "https://commons.wikimedia.org/w/api.php?"
            f"action=query&titles={urllib.parse.quote(title)}"
            "&prop=imageinfo&iiprop=url|extmetadata&iiurlwidth=1200&format=json"
        )
        req2 = urllib.request.Request(img_api, headers={"User-Agent": ua})
        try:
            with urllib.request.urlopen(req2, timeout=15, context=ctx) as res2:
                img_data = json.load(res2)
        except Exception:
            continue

        pages_info = img_data.get("query", {}).get("pages", {})
        for page_info in pages_info.values():
            for ii in page_info.get("imageinfo", []):
                url = ii.get("thumburl") or ii.get("url")
                if not url:
                    continue
                if not url.lower().endswith(ALLOWED_EXTS):
                    continue
                meta = ii.get("extmetadata", {})
                w = int(meta.get("ImageWidth", {}).get("value", "0"))
                h = int(meta.get("ImageHeight", {}).get("value", "0"))
                if w >= 600 and w > h:
                    return url
    return None

def get_search_keyword(title: str) -> str:
    t = title.lower()
    if any(w in t for w in ["n8n", "workflow", "ワークフロー", "自動化", "ノード", "ノーコード"]):
        return "modern office business meeting"
    if any(w in t for w in ["mcp", "protocol", "プロトコル", "ツール連携", "function calling"]):
        return "software developer coding laptop"
    if any(w in t for w in ["dify", "chatbot", "ノーコード", "アプリ構築"]):
        return "team collaboration office workspace"
    if any(w in t for w in ["gemini", "llm", "プロンプト", "生成ai", "モデル"]):
        return "data scientist AI development"
    if any(w in t for w in ["エージェント", "agent", "自律", "マルチエージェント"]):
        return "corporate team discussion office"
    return "modern office business meeting"

# ===================== エージェントランキング（CTA） =====================
def get_agent_ranking_html(is_article_page=False):
    if not AGENTS:
        return ""
    cards = []
    for ag in AGENTS:
        rank = ag.get("rank", 1)
        badge = get_rank_badge(rank)
        name = esc_attr(ag.get("name", ""))
        catch = esc_attr(ag.get("catch", ""))
        area_spec = esc_attr(ag.get("area_spec", ""))
        job_count = esc_attr(ag.get("job_count", ""))
        strong = esc_attr(ag.get("strong", ""))
        url = esc_attr(ag.get("url", "#"))
        btn = esc_attr(ag.get("btn", "公式サイトで詳細を見る →"))
        c = f'''<div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:18px;margin-bottom:16px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
  <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:8px;">
    {badge}
    <h4 style="margin:0;font-size:1.15rem;"><a href="{url}" target="_blank" rel="nofollow sponsored noopener" style="color:#1e3a8a;text-decoration:none;">{name}</a></h4>
  </div>
  <p style="margin:0 0 10px;font-size:0.9rem;color:#0f172a;font-weight:bold;">{catch}</p>
  <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:6px;padding:10px 12px;font-size:0.85rem;line-height:1.6;margin-bottom:12px;">
    <div style="color:#475569;"><strong style="color:#1e293b;">📍 対応：</strong> {area_spec}</div>
    <div style="color:#475569;"><strong style="color:#1e293b;">💼 プラン：</strong> {job_count}</div>
    <div style="color:#475569;"><strong style="color:#1e293b;">✨ 強み：</strong> {strong}</div>
  </div>
  <p style="margin:0;text-align:center;">
    <a href="{url}" target="_blank" rel="nofollow sponsored noopener" style="display:inline-block;width:100%;box-sizing:border-box;background:#16a34a;color:#fff;text-decoration:none;font-weight:bold;font-size:0.92rem;padding:10px 16px;border-radius:6px;text-align:center;box-shadow:0 2px 4px rgba(22,163,74,0.2);">{btn}</a>
  </p>
</div>'''
        cards.append(c)
    cards_html = "\n".join(cards)
    title_text = "🏆 おすすめレンタルサーバー比較ランキング（PR）"
    return f'''<div class="ad-box agent-ranking-box" style="background:#ffffff;border:2px solid #cbd5e1;border-radius:10px;padding:20px;margin:24px 0;box-shadow:0 4px 6px -1px rgba(0,0,0,0.05);">
  <p style="margin:0 0 8px;font-size:0.75rem;color:#64748b;text-align:right;">※本ページはプロモーションが含まれています（PR）</p>
  <h3 style="margin:0 0 14px;font-size:1.15rem;color:#1e3a8a;border-bottom:2px solid #e2e8f0;padding-bottom:10px;">{title_text}</h3>
  {cards_html}
</div>'''

# ===================== 既存記事DBロード & クリーン =====================
for a in raw_db:
    if a.get("repo_url") in seen_u or is_dup(a["title"]) or not is_valid_content(a["title"]):
        if os.path.exists(f"docs/{a['path']}"):
            os.remove(f"docs/{a['path']}")
        continue
    seen_u.add(a.get("repo_url", a["title"]))
    seen_t.append(a["title"])
    articles_db.append(a)

# 既存記事のCTAボックスを最新版で上書き（初回ロード時）
agent_box_html = get_agent_ranking_html(is_article_page=True)
for art in articles_db:
    p = f"docs/{art['path']}"
    if os.path.exists(p):
        txt = open(p, encoding="utf-8").read()
        s = txt.find('<div class="ad-box')
        e = txt.find('<div class="back-link">')
        if s != -1 and e != -1:
            txt = txt[:s] + agent_box_html + "\n" + txt[e:]
            open(p, "w", encoding="utf-8").write(txt)
        elif e != -1:
            txt = txt[:e] + agent_box_html + "\n" + txt[e:]
            open(p, "w", encoding="utf-8").write(txt)

# ===================== Gemini呼び出し =====================
def ask_gemini(prompt, max_retries=2):
    models = ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.6-flash"]
    for attempt in range(max_retries):
        hit_429 = False
        for m in models:
            try:
                r = client.models.generate_content(model=m, contents=prompt)
                text = (r.text or "").strip() if r else ""
                if text:
                    return text
            except Exception as e:
                err_str = str(e)
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    hit_429 = True
        if attempt < max_retries - 1:
            time.sleep(15 * (attempt + 1) if hit_429 else 3)
    raise RuntimeError("AI生成エラー")

# ===================== 記事実用スコア（役立ち度pt代替・内部用） =====================
def calc_practical_score(title, body):
    text = (title + body).lower()
    h3_cnt = body.count("<h3>")
    ul_cnt = body.count("<ul>")
    tag_cnt = sum(1 for w in TAGS_LIST if w.lower() in text)
    area_cnt = text.count(AREA_NAME.lower()[:2])
    len_score = min(15, len(body) // 300)
    raw = 60 + min(10, h3_cnt * 2) + min(10, ul_cnt * 3) + min(8, tag_cnt * 2) + min(6, area_cnt) + len_score
    return max(70, min(98, raw))

# ===================== ランキング用キー =====================
JST = datetime.timezone(datetime.timedelta(hours=9))
now_jst = datetime.datetime.now(JST)
today = now_jst.strftime("%Y-%m-%d")
today_str = today

recent_blob = " ".join([(a.get("title") or "") for a in articles_db[:4]]).lower()
trend_keywords = [w.lower() for w in TAGS_LIST] + ["n8n", "mcp", "dify", "gemini", "ワークフロー", "自動化", "エージェント"]

def rank_key(art):
    try:
        dt = datetime.datetime.strptime(art.get("date", "2026-01-01"), "%Y-%m-%d").replace(tzinfo=JST)
        days = max(0, (now_jst - dt).days)
    except Exception:
        days = 30
    freshness_penalty = min(15, days * 0.4)
    t_low = (art.get("title") or "").lower()
    trend_boost = min(6, sum(2 for w in trend_keywords if w in t_low))
    utility_boost = min(4, sum(2 for w in ["完全ガイド", "徹底比較", "コツ", "対策", "実践", "失敗", "成功", "チュートリアル"] if w in t_low))
    seed_src = f"{art.get('title', '')}:{today_str}".encode("utf-8")
    daily_jitter = (int(hashlib.md5(seed_src).hexdigest()[:8], 16) % 100) / 100.0
    base_stars = art.get("stars")
    stars_val = base_stars if isinstance(base_stars, (int, float)) and not isinstance(base_stars, bool) else 70
    return stars_val - freshness_penalty + trend_boost + utility_boost + daily_jitter

# ===================== 新規記事生成（2本） =====================
def get_topics():
    items = []
    past = "\n".join(seen_t[:40]) if seen_t else "なし"
    prompt = (
        f"{AREA_NAME}の最新動向・実装ノウハウ・自動化ワークフローに精通したテクニカルライターとして、"
        f"エンジニア・自動化担当者が実際に検索して役立つ記事テーマを4個考案してください。\n"
        f"【条件】架空の特定企業案件は作らず、汎用的な実装ノウハウ・技術解説にすること。\n"
        f"1行1テーマのみ出力（番号不要・解説不要）。\n既存テーマ:\n{past}"
    )
    ideas = ask_gemini(prompt)
    for line in ideas.split("\n"):
        t = line.strip().lstrip("-・0123456789. ")
        if t and not is_dup(t) and is_valid_content(t):
            kw = " ".join([w for w in TAGS_LIST if w.lower() in t.lower()]) or AREA_NAME
            items.append({
                "name": t,
                "desc": f"{AREA_NAME}における実装ノウハウ・技術解説：{t}",
                "url": f"index.html?q={quote(kw)}",
                "stars": 80
            })
            seen_t.append(t)
        if len(items) >= 2:
            break
    return items[:2]

for repo in get_topics():
    p_txt = f"あなたは{AREA_NAME}の最新技術動向・実装ノウハウ・自動化ワークフロー構築に精通したシニアエンジニア兼テクニカルライターです。\n"
    p_txt += f"テーマ: {repo['name']}\n対象領域: {AREA_NAME}\n"
    p_txt += "1行目に検索キーワード入り日本語タイトルのみ(<h2>不要)。2行目以降にHTMLタグ(<h2><h3><p><ul><li><blockquote><div><pre><code>)のみで本文出力(<html><body>```不要)。\n"
    p_txt += "【厳守ルール】\n"
    p_txt += f"1. {AREA_NAME}の最新技術動向・実務現場での実装パターン・ハマりどころを織り込んだ具体的で実践的な解説にすること。\n"
    p_txt += "2. 架空の特定企業案件・求人票は絶対に作成しないこと（汎用的な技術解説・実装パターンにする）。\n"
    p_txt += "3. 非エンジニアでも視覚的に理解できるよう、本文中の適切な箇所に以下のカスタムUIパーツを必ずHTML形式（インラインCSS）で自然に挿入してください：\n"
    p_txt += "   (A) CSS図解ステップボックス（実装成功までの3ステップを番号付きカード＋矢印デザインで表現）\n"
    p_txt += "   (B) 編集部アドバイス吹き出しUI（ロゴ画像付き）\n"
    p_txt += "   (C) メリット・デメリット比較表（白背景・薄グレー枠線）\n"
    p_txt += "   (D) 人物イラスト付き会話吹き出しUI（必ず1〜2回挿入）：\n"
    p_txt += "       - 左側：悩むエンジニア（薄グレー吹き出し・SVGアイコン＝丸顔・困り眉）\n"
    p_txt += "       - 右側：AI Agent Lab JPアドバイザー（スーツ・薄青枠吹き出し・SVGアイコン＝ネクタイ・自信の笑顔）\n"
    p_txt += "       会話例：「エンジニア：n8nで複数APIを連携させるときのエラーハンドリングが難しい」「アドバイザー：Try-CatchノードとError Triggerを組み合わせると、失敗したワークフロー単位でリトライ・通知が可能です」\n"
    p_txt += "   (E) 横棒グラフ風ビジュアルバー比較チャート（必ず1箇所挿入・実装工数・保守性・拡張性・コスト等をCSS幅バー＋数値で視覚化）\n"
    p_txt += "4. 見出しや表のタイトルに `(A)` `(B)` `(C)` `(D)` `(E)` などの記号を絶対に含めないこと。\n"
    p_txt += "5. **Mermaid.js フローチャート図解を必ず1箇所以上挿入すること**（```mermaid コードブロック形式・darkテーマ対応）。\n"
    p_txt += "6. 参照元URL・タイトルを正確に記載した <blockquote> 形式の出典欄を文末付近に配置すること。\n"
    p_txt += "構成:\n"
    p_txt += f"<h2>① {AREA_NAME}における最新動向と課題</h2>\n"
    p_txt += "<h2>② 実装の重要ポイント・アーキテクチャ選定</h2>\n"
    p_txt += "<h2>③ 実践的なワークフロー構築手順・コード例</h2>\n"
    p_txt += "<h2>④ 運用・保守・スケーリングのコツ</h2>\n"
    p_txt += "<h2>⑤ まとめと次のアクション</h2>\n"
    p_txt += f"最後に <h2>📚 参考情報・公式ドキュメント</h2> を作り、実務者への実践的なアドバイスを<blockquote>でまとめてください。"

    raw = ask_gemini(p_txt)
    
    t_line, _, body = raw.partition("\n")
    title = t_line.replace("#", "").strip()
    body = body.replace("```html", "").replace("```", "").strip()
    
    if not is_valid_content(title + body) or "<h2>" not in body:
        continue

    # 画像取得（厳格フィルタ適用）
    search_kw = get_search_keyword(title)
    photo_url = fetch_auto_image(search_kw)
    
    if photo_url:
        photo_html = f'''<div style="margin:20px 0 28px 0;text-align:center;">
  <figure style="margin:0;">
    <img src="{esc_attr(photo_url)}" alt="{esc_attr(title)}" loading="lazy"
         style="width:100%;max-width:800px;height:auto;max-height:340px;border-radius:12px;box-shadow:0 4px 16px rgba(0,0,0,0.08);background:#f8fafc;object-fit:cover;aspect-ratio:16/9;">
    <figcaption style="margin-top:8px;font-size:0.82rem;color:#64748b;text-align:center;">
      画像出典: <a href="https://commons.wikimedia.org/" target="_blank" rel="noopener noreferrer" style="color:#2563eb;text-decoration:underline;">Wikimedia Commons</a>（{esc_attr(search_kw)}）
    </figcaption>
  </figure>
</div>'''
    else:
        # フォールバック：プロフェッショナルなSVGプレースホルダー
        photo_html = f'''<div style="margin:20px 0 28px 0;text-align:center;">
  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 450" width="100%" height="auto" style="border-radius:12px;box-shadow:0 4px 16px rgba(0,0,0,0.08);background:#f8fafc;">
    <rect width="800" height="450" fill="#e2e8f0"/>
    <text x="400" y="210" fill="#94a3b8" font-family="system-ui, sans-serif" font-size="18" font-weight="500" text-anchor="middle">AI Agent Lab JP</text>
    <text x="400" y="240" fill="#cbd5e1" font-family="system-ui, sans-serif" font-size="14" text-anchor="middle">ビジネスワークスペース イメージ</text>
  </svg>
  <figcaption style="margin-top:8px;font-size:0.82rem;color:#64748b;text-align:center;">
    画像出典: <a href="https://commons.wikimedia.org/" target="_blank" rel="noopener noreferrer" style="color:#2563eb;text-decoration:underline;">Wikimedia Commons</a>（プレースホルダー）
  </figcaption>
</div>'''

    # 最初の <h2> 直前に写真を挿入
    h2_pos = body.find("<h2>")
    if h2_pos != -1:
        insert_pos = body.find(">", h2_pos) + 1
        body = body[:insert_pos] + photo_html + body[insert_pos:]

    fname = f"articles/{today}-{len(articles_db)+1}.html"
    ad_block = get_agent_ranking_html(is_article_page=True)
    notice_html = f'<div style="background:#ffffff;border-left:4px solid #d97706;border:1px solid #e2e8f0;padding:12px 16px;margin:20px 0;font-size:0.84rem;color:#475569;line-height:1.6;box-shadow:0 1px 2px rgba(0,0,0,0.03);"><strong>※ 免責・注意事項：</strong>本記事は{AREA_NAME}の公開技術情報・公式ドキュメント・実務検証結果をもとに構成した情報です。各ツール・サービスの仕様やAPIはバージョンにより変動するため、最新情報は必ず各公式ドキュメントをご確認ください。</div>'
    
    sl = "/"
    h_head = f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>{esc_attr(title)} | {esc_attr(SITE_NAME)}</title>{SVG_FAVICON}<link rel="stylesheet" href="..{sl}style.css"></head>'
    og_art = build_ogp_tags(title, repo["desc"], fname, True)
    ld_art = build_json_ld(title, today, f"{SITE_URL}{sl}{fname}")
    h_head = h_head[:-7] + og_art + ld_art + h_head[-7:]
    
    idx_lnk = ".." + sl + "index.html"
    repo["stars"] = calc_practical_score(title, body)
    
    h_body = f'''<body><header><div class="container"><a href="{idx_lnk}" class="logo">{esc_attr(SITE_LOGO)}</a></div></header>
<div class="container" style="display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;margin-top:24px;">
<main class="article-content" style="flex:1;min-width:300px;line-height:1.85;letter-spacing:0.04em;">
{build_article_meta_bar(title, today, body)}
<h1 style="color:#1e3a8a;font-size:1.8rem;margin-bottom:14px;line-height:1.3;">{esc_attr(title)}</h1>
{SUPERVISOR_HTML}'''
    
    # タイポグラフィ調整
    body = body.replace('<p>', '<p style="margin-bottom:20px;line-height:1.85;letter-spacing:0.04em;">')
    body = body.replace('<h2>', '<h2 style="margin-top:44px;margin-bottom:16px;line-height:1.4;letter-spacing:0.02em;">')
    body = body.replace('<h3>', '<h3 style="margin-top:32px;margin-bottom:12px;line-height:1.4;letter-spacing:0.02em;">')
    body = body.replace('<ul>', '<ul style="margin-bottom:20px;line-height:1.85;letter-spacing:0.04em;">')
    body = body.replace('<ol>', '<ol style="margin-bottom:20px;line-height:1.85;letter-spacing:0.04em;">')
    body = body.replace('<blockquote>', '<blockquote style="margin:24px 0;padding:16px 20px;background:#f8fafc;border-left:4px solid #2563eb;border-radius:0 8px 8px 0;line-height:1.85;letter-spacing:0.04em;">')
    body = body.replace('<pre>', '<pre style="margin:20px 0;padding:16px;background:#0f172a;border-radius:8px;overflow-x:auto;line-height:1.6;">')
    body = body.replace('<code>', '<code style="background:#f1f5f9;padding:2px 6px;border-radius:4px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:0.9em;">')
    
    h_body += f'{body}{ad_block}{notice_html}'
    
    # 関連記事挿入
    rel_art = get_related_html(title, fname, articles_db, ".." + sl)
    h_body = h_body.replace(notice_html, rel_art + notice_html, 1)
    
    h_body += f'<div class="back-link" style="margin:24px 0;"><a href="{idx_lnk}" style="color:#2563eb;text-decoration:none;font-weight:bold;">← 技術ノウハウ・記事一覧へ戻る</a></div>'
    
    # Utterancesコメント欄
    repo_slug = SITE_URL.split("github.io/")[-1].strip("/") if "github.io" in SITE_URL else "ai-agent-recipe"
    owner_slug = SITE_URL.split(".github.io")[0].split("://")[-1] if "github.io" in SITE_URL else "yuskenov-cmd"
    giscus_html = f'<div style="margin-top:32px;padding-top:20px;border-top:1px solid #e2e8f0;"><h3 style="font-size:1.1rem;margin-bottom:14px;color:#1e3a8a;">💬 技術相談・質問コメント</h3><script src="https://utteranc.es{sl}client.js" repo="{owner_slug}{sl}{repo_slug}" issue-term="pathname" theme="github-light" crossorigin="anonymous" async></script></div>'
    h_body += giscus_html
    
    h_body += '</main>'
    
    # サイドバー（記事ページ用）
    top5 = sorted(articles_db, key=rank_key, reverse=True)[:5]
    art_rank_html = "".join([
        f'<li style="margin-bottom:10px;padding-bottom:8px;border-bottom:1px solid #e2e8f0;">'
        f'{get_rank_badge(idx)}'
        f'<a href="..{sl}{a["path"]}" style="color:#1e293b;text-decoration:none;font-size:0.88rem;font-weight:bold;display:block;margin-top:4px;">{esc_attr(a["title"])}</a>'
        f'</li>'
        for idx, a in enumerate(top5, 1)
    ])
    
    art_sidebar_html = f'''<aside class="sidebar" style="width:310px;flex-shrink:0;">
  <div class="widget" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;margin-bottom:20px;text-align:center;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
    <img src="..{sl}logo.png" alt="{esc_attr(SITE_NAME)}" style="width:84px;height:84px;border-radius:50%;border:2px solid #2563eb;object-fit:cover;margin-bottom:10px;">
    <h3 style="margin:0 0 4px;font-size:1.1rem;color:#1e3a8a;">{esc_attr(SITE_NAME)}</h3>
    <p style="margin:0 0 10px;font-size:0.8rem;color:#2563eb;font-weight:bold;">運営：{esc_attr(ADMIN_NAME)}</p>
    <p style="font-size:0.84rem;color:#475569;line-height:1.6;margin:0 0 14px;text-align:left;">{esc_attr(ADMIN_BIO)}</p>
    <a href="..{sl}{DICT_1['html_file']}" style="display:block;background:#2563eb;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;margin-bottom:8px;">{esc_attr(DICT_1['title'])}</a>
    <a href="..{sl}{DICT_2['html_file']}" style="display:block;background:#16a34a;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;">{esc_attr(DICT_2['title'])}</a>
  </div>
  <div class="widget" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
    <h3 style="margin:0 0 14px;font-size:1.05rem;color:#1e3a8a;border-bottom:2px solid #e2e8f0;padding-bottom:8px;">🏆 人気記事ランキング TOP5</h3>
    <ul style="list-style:none;padding:0;margin:0;">{art_rank_html}</ul>
  </div>
</aside>'''
    h_body += art_sidebar_html
    h_body += '</div>'
    
    html = h_head + h_body + f'<footer><div class="container">© 2026 {esc_attr(SITE_NAME)}</div></footer></body></html>'
    
    open(f"docs/{fname}", "w", encoding="utf-8").write(html)
    articles_db.insert(0, {"title": title, "date": today, "stars": repo["stars"], "repo_name": AREA_NAME, "repo_url": repo["url"], "path": fname})

json.dump(articles_db, open(DB_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

# ===================== 2大用語辞典生成 =====================
def build_dict(db_file, html_file, page_title, role_desc, init_data, other_file, other_title):
    raw_db = json.load(open(db_file, encoding="utf-8")) if os.path.exists(db_file) else init_data
    db = []
    known = set()

    for x in raw_db:
        term = str(x.get("term", "")).strip()
        cat = str(x.get("cat", "用語")).strip()
        kw = str(x.get("kw", term)).strip() or term
        desc = str(x.get("desc", "")).strip()
        if not term or not is_valid_content(f"{term} {cat} {kw} {desc}"):
            continue
        tl = term.lower()
        if tl in known or any(difflib.SequenceMatcher(None, tl, k).ratio() > 0.85 for k in known):
            continue
        db.append({"term": term, "cat": cat, "kw": kw, "desc": desc})
        known.add(tl)

    for art in articles_db[:2]:
        try:
            raw = ask_gemini(
                f"{role_desc}の中からエンジニア・自動化担当者に役立つ専門用語を1つ選びJSONのみ出力(```不要)。既存({','.join(list(known)[:25])})除外。"
                f'形式:{{"term":"用語","cat":"分類","kw":"検索語","desc":"80文字程度のわかりやすい解説"}}\n記事タイトル:{art["title"]}'
            )
            cleaned = raw.replace("```json", "").replace("```", "").strip()
            item = json.loads(cleaned)
            term = str(item.get("term", "")).strip()
            cat = str(item.get("cat", "用語")).strip()
            kw = str(item.get("kw", term)).strip() or term
            desc = str(item.get("desc", "")).strip()
            if term and is_valid_content(f"{term} {cat} {kw} {desc}"):
                tl = term.lower()
                if tl not in known and not any(difflib.SequenceMatcher(None, tl, k).ratio() > 0.85 for k in known):
                    db.append({"term": term, "cat": cat, "kw": kw, "desc": desc})
                    known.add(tl)
        except Exception:
            pass

    json.dump(db, open(db_file, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    c_html = "".join([
        f'<div class="g-card" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:16px;margin-bottom:14px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px;">'
        f'<a href="index.html?q={quote(x["kw"])}" style="color:#1e3a8a;font-weight:bold;text-decoration:none;font-size:1.02rem;" title="「{esc_attr(x["kw"])}」の記事を検索">{esc_attr(x["term"])}</a>'
        f'<span style="background:#f1f5f9;color:#475569;font-size:0.75rem;padding:2px 8px;border-radius:10px;border:1px solid #cbd5e1;">{esc_attr(x["cat"])}</span>'
        f'</div>'
        f'<p style="margin:0 0 8px;color:#334155;font-size:0.9rem;">{esc_attr(x["desc"])}</p>'
        f'<a href="index.html?q={quote(x["kw"])}" style="font-size:0.82rem;color:#2563eb;text-decoration:none;font-weight:bold;">🔍 「{esc_attr(x["kw"])}」の関連ノウハウを見る →</a>'
        f'</div>'
        for x in reversed(db)
    ])

    search_box_html = (
        '<div style="margin-bottom:16px;">'
        '<input id="gq" type="text" placeholder="用語・解説・カテゴリで絞り込み..." '
        'style="width:100%;box-sizing:border-box;padding:10px 12px;border-radius:6px;border:1px solid #cbd5e1;background:#ffffff;color:#1e293b;font-size:0.95rem;">'
        f'<a id="olink" href="{esc_attr(other_file)}" style="display:none;margin-top:8px;font-size:0.85rem;color:#2563eb;text-decoration:none;font-weight:bold;"></a>'
        '</div>'
    )

    tabs = (
        f'<div style="display:flex;gap:8px;margin-bottom:14px;flex-wrap:wrap;">'
        f'<span style="background:#1e3a8a;color:#fff;padding:6px 12px;border-radius:6px;font-size:0.85rem;font-weight:bold;">表示中: {esc_attr(page_title)}</span>'
        f'<a href="{esc_attr(other_file)}" style="background:#ffffff;color:#2563eb;border:1px solid #cbd5e1;padding:6px 12px;border-radius:6px;font-size:0.85rem;text-decoration:none;font-weight:bold;">⇄ {esc_attr(other_title)}へ切替</a>'
        f'</div>'
    )

    s_end = "</script>"
    d_js = (
        f'<script>'
        f'const gq=document.getElementById("gq"),ol=document.getElementById("olink");'
        f'function df(){{const v=(gq?gq.value:"").toLowerCase().trim();'
        f'document.querySelectorAll(".g-card").forEach(c=>c.style.display=!v||c.innerText.toLowerCase().includes(v)?"":"none");'
        f'if(ol){{ol.style.display=v?"block":"none";'
        f'ol.href="{esc_attr(other_file)}?q="+encodeURIComponent(gq?gq.value:"");'
        f'ol.textContent="🔍 {esc_attr(other_title)} で「"+(gq?gq.value:"")+"」を検索する →"}}}}'
        f'if(gq){{gq.oninput=df;}}'
        f'const p=new URLSearchParams(location.search).get("q");'
        f'if(p&&gq){{gq.value=p;df()}}'
        f'{s_end}'
    )

    sl = "/"
    og_d = build_ogp_tags(page_title, role_desc, html_file, False)
    h = (
        f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8">'
        f'<meta name="viewport" content="width=device-width, initial-scale=1.0">'
        f'<title>{esc_attr(page_title)} | {esc_attr(SITE_NAME)}</title>{og_d}'
        f'{SVG_FAVICON}<link rel="stylesheet" href="style.css">{sl}head>'
        f'<body><header><div class="container"><a href="index.html" class="logo">{esc_attr(SITE_LOGO)}<{sl}a><{sl}div><{sl}header>'
        f'<main class="container" style="margin-top:24px;line-height:1.85;letter-spacing:0.04em;"><h1 style="color:#1e3a8a;margin-bottom:10px;">{esc_attr(page_title)}<{sl}h1><p style="color:#475569;margin-bottom:20px;">{esc_attr(role_desc)}<{sl}p>{tabs}{search_box_html}{c_html}<{sl}main>'
        f'<footer><div class="container">© 2026 {esc_attr(SITE_NAME)} | <a href="privacy.html" style="color:#94a3b8;">プライバシーポリシー・運営者情報<{sl}a><{sl}div><{sl}footer>{d_js}<{sl}body><{sl}html>'
    )
    open(f"docs/{html_file}", "w", encoding="utf-8").write(h)
    return db

g_db = build_dict(
    DICT_1["db_file"], DICT_1["html_file"], DICT_1["title"], DICT_1["desc"],
    DICT_1.get("init", DICT_1.get("init_data", [])), DICT_2["html_file"], DICT_2["title"]
)
a_db = build_dict(
    DICT_2["db_file"], DICT_2["html_file"], DICT_2["title"], DICT_2["desc"],
    DICT_2.get("init", DICT_2.get("init_data", [])), DICT_1["html_file"], DICT_1["title"]
)

# ===================== 横断検索用用語データ =====================
all_terms = [{"t": x["term"], "d": x["desc"], "u": f"{DICT_1['html_file']}?q=" + quote(x["term"])} for x in g_db] + \
            [{"t": x["term"], "d": x["desc"], "u": f"{DICT_2['html_file']}?q=" + quote(x["term"])} for x in a_db]

# ===================== トップページ用ランキングHTML =====================
top5_idx = sorted(articles_db, key=rank_key, reverse=True)[:5]
rank_html = "".join([
    f'<li style="margin-bottom:10px;padding-bottom:8px;border-bottom:1px solid #e2e8f0;">'
    f'{get_rank_badge(idx)}'
    f'<a href="{esc_attr(a["path"])}" style="color:#1e293b;text-decoration:none;font-size:0.88rem;font-weight:bold;display:block;margin-top:4px;">{esc_attr(a["title"])}</a></li>'
    for idx, a in enumerate(top5_idx, 1)
])

sidebar_html = f'''<aside class="sidebar" style="width:310px;flex-shrink:0;">
  <div class="widget" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;margin-bottom:20px;text-align:center;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
    <img src="logo.png" alt="{esc_attr(SITE_NAME)}" style="width:84px;height:84px;border-radius:50%;border:2px solid #2563eb;object-fit:cover;margin-bottom:10px;">
    <h3 style="margin:0 0 4px;font-size:1.1rem;color:#1e3a8a;">{esc_attr(SITE_NAME)}</h3>
    <p style="margin:0 0 10px;font-size:0.8rem;color:#2563eb;font-weight:bold;">運営：{esc_attr(ADMIN_NAME)}</p>
    <p style="font-size:0.84rem;color:#475569;line-height:1.6;margin:0 0 14px;text-align:left;">{esc_attr(ADMIN_BIO)}</p>
    <a href="{DICT_1['html_file']}" style="display:block;background:#2563eb;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;margin-bottom:8px;">{esc_attr(DICT_1['title'])}</a>
    <a href="{DICT_2['html_file']}" style="display:block;background:#16a34a;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;">{esc_attr(DICT_2['title'])}</a>
  </div>
  <div class="widget" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
    <h3 style="margin:0 0 14px;font-size:1.05rem;color:#1e3a8a;border-bottom:2px solid #e2e8f0;padding-bottom:8px;">🏆 人気記事ランキング TOP5</h3>
    <ul style="list-style:none;padding:0;margin:0;">{rank_html}</ul>
  </div>
</aside>'''

# ===================== 記事カード生成 =====================
def make_card(i, a):
    b = "".join([f'<span style="background:#f1f5f9;color:#2563eb;border:1px solid #cbd5e1;font-size:0.72rem;padding:1px 7px;border-radius:4px;">{t}</span>' for t in TAGS_LIST if t.lower() in (a["title"] + a.get("repo_name", "")).lower()])
    # サムネイルSVGは生成せず、写真プレースホルダーを使用（シンプル化）
    return f'''<article class="card" data-s="{a["stars"]}" data-i="{i}" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:16px;margin-bottom:14px;box-shadow:0 1px 3px rgba(0,0,0,0.05);line-height:1.85;letter-spacing:0.04em;">
  <div style="display:flex;gap:16px;align-items:flex-start;flex-wrap:wrap;">
    <div style="flex:1;min-width:220px;">
      <div class="meta" style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px;color:#64748b;font-size:0.82rem;"><span>📅 {a["date"]}</span>{b}</div>
      <h2 style="margin:0;font-size:1.12rem;line-height:1.45;"><a href="{a["path"]}" style="color:#1e3a8a;text-decoration:none;font-weight:bold;">{esc_attr(a["title"])}</a></h2>
    </div>
  </div>
</article>'''

cards = "\n".join([make_card(i, a) for i, a in enumerate(articles_db)])
fallback_cards = "\n".join([make_card(i, a) for i, a in enumerate(top5_idx[:3])])

tag_btns_html = "".join([
    f'<button type="button" class="tb" data-t="{esc_attr(t)}" style="background:#f8fafc;color:#334155;border:1px solid #cbd5e1;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;">{esc_attr(t)}</button>'
    for t in TAGS_LIST
])

ui = (
    '<div style="background:#ffffff;padding:16px;border-radius:10px;border:1px solid #e2e8f0;margin-bottom:20px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">'
    f'<input id="q" autocomplete="off" placeholder="🔍 記事＆2大用語辞典を横断検索 ({", ".join(TAGS_LIST[:3])}...)" style="width:100%;box-sizing:border-box;padding:10px;background:#ffffff;color:#1e293b;border:1px solid #cbd5e1;border-radius:6px;margin-bottom:10px;">'
    '<div id="dhit" style="display:none;margin-bottom:10px;"></div>'
    '<div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:space-between;align-items:center;">'
    '<div style="display:flex;flex-wrap:wrap;gap:6px;">'
    '<button type="button" class="tb" data-t="" style="background:#1e3a8a;color:#fff;border:1px solid #1e3a8a;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;font-weight:bold;">すべて</button>'
    f'{tag_btns_html}'
    '</div>'
    '<div style="display:flex;align-items:center;gap:6px;">'
    '<span id="cnt" style="font-size:0.85rem;color:#64748b;margin-right:4px;"></span>'
    '<button type="button" id="sN" style="background:#1e3a8a;color:#fff;border:1px solid #1e3a8a;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;font-weight:bold;">新着順</button>'
    '<button type="button" id="sH" style="background:#f8fafc;color:#334155;border:1px solid #cbd5e1;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;">人気順</button>'
    '</div>'
    '</div></div>'
)

no_res_html = (
    f'<div id="nores" style="display:none;background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;margin-bottom:20px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">'
    f'<p style="margin:0 0 10px;color:#1e293b;font-weight:bold;">🔍 「<span id="qword" style="color:#2563eb;"></span>」に完全一致するノウハウは見つかりませんでした。</p>'
    f'<button type="button" id="clrBtn" style="background:#f8fafc;color:#2563eb;border:1px solid #cbd5e1;padding:6px 12px;border-radius:6px;cursor:pointer;font-size:0.85rem;margin-bottom:16px;font-weight:bold;">✕ 検索をクリアして全記事を表示</button>'
    f'<div id="nearBox" style="display:none;border-top:1px solid #e2e8f0;padding-top:16px;margin-bottom:16px;">'
    f'<h3 style="margin:0 0 12px;font-size:1rem;color:#1e3a8a;">💡 もしかしてこちらの記事？（関連・近い記事）</h3>'
    f'<div id="nearList"></div>'
    f'</div>'
    f'<div id="popBox" style="border-top:1px solid #e2e8f0;padding-top:16px;">'
    f'<h3 style="margin:0 0 12px;font-size:1rem;color:#1e3a8a;">🏆 代わりに人気の高い注目ノウハウ TOP3</h3>'
    f'<div>{fallback_cards}</div>'
    f'</div>'
    f'</div>'
)

t_json = json.dumps(all_terms, ensure_ascii=False)
s_end = "</script>"
js = (
    f'<script>'
    f'const TD={t_json},dh=document.getElementById("dhit"),q=document.getElementById("q"),l=document.getElementById("list"),'
    f'cs=[...l.querySelectorAll(".card")],cnt=document.getElementById("cnt"),nr=document.getElementById("nores"),qw=document.getElementById("qword"),'
    f'nb=document.getElementById("nearBox"),nl=document.getElementById("nearList"),pb=document.getElementById("popBox"),'
    f'sN=document.getElementById("sN"),sH=document.getElementById("sH"),tbs=[...document.querySelectorAll(".tb")];'
    f'function setBtn(el,on){{el.style.background=on?"#1e3a8a":"#f8fafc";el.style.color=on?"#fff":"#334155";el.style.borderColor=on?"#1e3a8a":"#cbd5e1";el.style.fontWeight=on?"bold":"normal"}}'
    f'function syncTb(){{const v=q.value.trim().toLowerCase();tbs.forEach(b=>setBtn(b,b.dataset.t.toLowerCase()===v))}}'
    f'function f(){{const rawV=q.value.trim(),v=rawV.toLowerCase();let n=0;'
    f'cs.forEach(c=>{{const m=c.innerText.toLowerCase().includes(v);c.style.display=m?"":"none";if(m)n++}});'
    f'cnt.textContent=n+"件";syncTb();'
    f'if(nr){{if(v&&n===0){{nr.style.display="block";if(qw)qw.textContent=rawV;'
    f'const ws=v.split(/[\\s\\u3000・、,/]+/).filter(w=>/[^\\x00-\\x7F]/.test(w)?w.length>=1:w.length>=2);'
    f'const scored=ws.length?cs.map(c=>{{const t=c.innerText.toLowerCase();const sc=ws.reduce((a,w)=>a+(t.includes(w)?1:0),0);return{{c,sc}}}}).filter(x=>x.sc>0).sort((a,b)=>b.sc-a.sc).slice(0,3):[];'
    f'if(scored.length>0){{nb.style.display="block";pb.style.display="none";nl.innerHTML=scored.map(x=>x.c.outerHTML.replace(\'style="display: none;"\',\'\').replace(\'style="display:none"\',\'\')).join("")}}'
    f'else{{nb.style.display="none";pb.style.display="block"}}}}else{{nr.style.display="none"}}}}'
    f'const hs=v?TD.filter(x=>(x.t+x.d).toLowerCase().includes(v)).slice(0,3):[];'
    f'dh.style.display=hs.length?"block":"none";'
    f'dh.innerHTML=hs.map(x=>`<a href="${{x.u}}" style="display:block;background:#ffffff;border:1px solid #e2e8f0;border-left:4px solid #2563eb;padding:10px 12px;margin-bottom:6px;border-radius:6px;text-decoration:none;box-shadow:0 1px 2px rgba(0,0,0,0.03);"><strong style="color:#1e3a8a;font-size:0.88rem;">📖 用語解説: ${{x.t}}</strong><div style="color:#475569;font-size:0.82rem;margin-top:2px;">${{x.d}}</div></a>`).join("")}}'
    f'q.oninput=f;'
    f'document.getElementById("clrBtn").onclick=()=>{{q.value="";f();q.focus()}};'
    f'tbs.forEach(b=>b.onclick=()=>{{q.value=b.dataset.t;f()}});'
    f'sN.onclick=()=>{{cs.sort((a,b)=>a.dataset.i-b.dataset.i).forEach(c=>l.appendChild(c));setBtn(sN,true);setBtn(sH,false)}};'
    f'sH.onclick=()=>{{cs.sort((a,b)=>b.dataset.s-a.dataset.s).forEach(c=>l.appendChild(c));setBtn(sN,false);setBtn(sH,true)}};'
    f'const p=new URLSearchParams(location.search).get("q");if(p){{q.value=p;f()}}else{{f()}}'
    f'{s_end}'
)

sl = "/"
top_ranking_html = get_agent_ranking_html(is_article_page=False)

idx_body = (
    f'<body><header><div class="container"><a href="index.html" class="logo">{esc_attr(SITE_LOGO)}</a>'
    f'<p style="margin:6px 0 0;font-size:0.9rem;color:#cbd5e1;">{esc_attr(SITE_DESC)}</p></div></header>'
    f'<div class="container" style="display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;margin-top:24px;">'
    f'<main style="flex:1;min-width:300px;line-height:1.85;letter-spacing:0.04em;">{ui}{top_ranking_html}{no_res_html}<div id="list">{cards}</div></main>{sidebar_html}</div>'
    f'<footer><div class="container">© 2026 {esc_attr(SITE_NAME)} | <a href="privacy.html" style="color:#94a3b8;">プライバシーポリシー・運営者情報<{sl}a><{sl}div><{sl}footer>{js}<{sl}body><{sl}html>'
)

idx_og = build_ogp_tags(SITE_NAME, SITE_DESC, "", False)
idx_h = (
    f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8">'
    f'<meta name="viewport" content="width=device-width, initial-scale=1.0">'
    f'<title>{esc_attr(SITE_NAME)} | {esc_attr(AREA_NAME)}の技術ノウハウ＆自動化ワークフロー解説</title>{idx_og}'
    f'{SVG_FAVICON}<link rel="stylesheet" href="style.css">{sl}head>'
)

open("docs/index.html", "w", encoding="utf-8").write(idx_h + idx_body)

# ===================== プライバシーポリシー =====================
privacy_title = "プライバシーポリシー・運営者情報"
privacy_og = build_ogp_tags(privacy_title, SITE_DESC, "privacy.html", False)
github_profile_url = f"https://github.com/{owner_slug}"
privacy_html = f'''<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>{esc_attr(privacy_title)} | {esc_attr(SITE_NAME)}</title>{privacy_og}{SVG_FAVICON}<link rel="stylesheet" href="style.css"></head><body><header><div class="container"><a href="index.html" class="logo">{esc_attr(SITE_LOGO)}</a><p style="margin:6px 0 0;font-size:0.9rem;color:#cbd5e1;">{esc_attr(SITE_DESC)}</p></div></header><main class="container" style="margin-top:24px;line-height:1.85;letter-spacing:0.04em;"><div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:24px;box-shadow:0 1px 3px rgba(0,0,0,0.05);"><h1 style="color:#1e3a8a;margin:0 0 16px;font-size:1.6rem;">{esc_attr(privacy_title)}</h1><p style="color:#475569;margin:0 0 24px;line-height:1.7;">本サイト「{esc_attr(SITE_NAME)}」における運営者情報、個人情報の取り扱い、広告配信、免責事項および著作権について定めます。</p><section style="margin-bottom:24px;"><h2 style="color:#1e3a8a;font-size:1.2rem;border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin:0 0 12px;">1. 運営者情報</h2><table style="width:100%;border-collapse:collapse;font-size:0.92rem;"><tr><th style="width:180px;text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">サイト名</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;">{esc_attr(SITE_NAME)}</td></tr><tr><th style="text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">サイトURL</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;"><a href="{esc_attr(SITE_URL)}/" style="color:#2563eb;text-decoration:none;">{esc_attr(SITE_URL)}/</a></td></tr><tr><th style="text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">運営者</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;">{esc_attr(ADMIN_NAME)}</td></tr><tr><th style="text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">サイト内容</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;">{esc_attr(SITE_DESC)}</td></tr><tr><th style="text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">お問い合わせ</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;">ご連絡は <a href="{esc_attr(github_profile_url)}" target="_blank" rel="noopener noreferrer" style="color:#2563eb;text-decoration:none;">GitHubプロフィール（@{esc_attr(owner_slug)}）</a> または各記事下部のコメントフォームよりお願いいたします。</td></tr></table></section><section style="margin-bottom:24px;"><h2 style="color:#1e3a8a;font-size:1.2rem;border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin:0 0 12px;">2. 広告の配信・アフィリエイトプログラムについて</h2><p style="color:#334155;line-height:1.75;margin:0 0 10px;">当サイトは、もしもアフィリエイト等の第三者配信アフィリエイトプログラムを利用しています。これらの広告配信事業者は、ユーザーの興味に応じた商品やサービスを表示するため、Cookie（クッキー）を使用することがあります。</p><p style="color:#334155;line-height:1.75;margin:0;">Cookieを無効にする設定や、アフィリエイトプログラムに関する詳細は各ASPおよびブラウザの設定をご確認ください。なお、Cookieによって個人を特定する情報は収集されません。</p></section><section style="margin-bottom:24px;"><h2 style="color:#1e3a8a;font-size:1.2rem;border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin:0 0 12px;">3. 免責事項</h2><p style="color:#334155;line-height:1.75;margin:0 0 10px;">当サイトに掲載する記事・比較情報・用語解説は、公開時点の情報をもとに作成していますが、正確性や完全性を保証するものではありません。特に各ツール・サービスの仕様やAPI、料金プラン等は随時変動するため、お申し込みやご利用の際は必ず各公式サイトにて最新情報をご確認ください。</p><p style="color:#334155;line-height:1.75;margin:0;">当サイトの利用や外部リンク先での取引・契約等によって生じたいかなる損害についても、運営者は一切の責任を負いかねます。</p></section><section style="margin-bottom:8px;"><h2 style="color:#1e3a8a;font-size:1.2rem;border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin:0 0 12px;">4. 著作権・リンクについて</h2><p style="color:#334155;line-height:1.75;margin:0 0 10px;">当サイトに掲載されている文章、SVGバナー、構成その他のコンテンツの著作権は、{esc_attr(SITE_NAME)}（運営：{esc_attr(ADMIN_NAME)}）または正当な権利を有する第三者に帰属します。法的に認められる引用の範囲を超えて無断転載・複製・再配布することを禁じます。</p><p style="color:#334155;line-height:1.75;margin:0;">当サイトへのリンクは原則として自由ですが、公序良俗に反するサイトやインラインフレーム等による表示はお控えください。</p></section><div style="margin-top:24px;"><a href="index.html" style="color:#2563eb;text-decoration:none;font-weight:bold;">← トップページへ戻る</a></div></div></main><footer><div class="container">© 2026 {esc_attr(SITE_NAME)} | <a href="privacy.html" style="color:#94a3b8;">プライバシーポリシー・運営者情報</a></div></footer></body></html>'''
open("docs/privacy.html", "w", encoding="utf-8").write(privacy_html)

# ===================== sitemap.xml =====================
urls = [
    f"<url><loc>{SITE_URL}/</loc></url>",
    f"<url><loc>{SITE_URL}/privacy.html</loc></url>",
    f"<url><loc>{SITE_URL}/{DICT_1['html_file']}</loc></url>",
    f"<url><loc>{SITE_URL}/{DICT_2['html_file']}</loc></url>",
] + [f"<url><loc>{SITE_URL}/{a['path']}</loc></url>" for a in articles_db]
sm_u = "http://www.sitemaps.org/schemas/sitemap/0.9"
open("docs/sitemap.xml", "w", encoding="utf-8").write(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="{sm_u}">' + "".join(urls) + "</urlset>")

# ===================== 【改修5】過去記事一括リビルド =====================
def rebuild_existing_articles():
    """docs/articles/ 内の既存HTMLを最新テンプレート・デザイン・画像で再生成"""
    articles_dir = "docs/articles"
    if not os.path.exists(articles_dir):
        return
    
    for fname in os.listdir(articles_dir):
        if not fname.endswith(".html"):
            continue
        fpath = os.path.join(articles_dir, fname)
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                html_content = f.read()
        except Exception:
            continue
        
        # タイトル抽出
        title_match = re.search(r"<title>([^<]+)\s*\|\s*[^<]+</title>", html_content)
        if not title_match:
            title_match = re.search(r"<h1[^>]*>([^<]+)</h1>", html_content)
        title = title_match.group(1).strip() if title_match else fname.replace(".html", "")
        
        # 日付抽出
        date_match = re.search(r'公開日[:：]\s*(\d{4}[-.\/]\d{2}[-.\/]\d{2})', html_content)
        if not date_match:
            date_match = re.search(r'(\d{4}-\d{2}-\d{2})', fname)
        date_str = date_match.group(1).replace(".", "-").replace("/", "-") if date_match else today
        
        # 本文抽出（main タグ内または article-content 内）
        body_match = re.search(r'<main[^>]*class="article-content"[^>]*>(.*?)</main>', html_content, re.DOTALL)
        if not body_match:
            body_match = re.search(r'<div[^>]*class="article-content"[^>]*>(.*?)</div>\s*</div>\s*</div>', html_content, re.DOTALL)
        body = body_match.group(1).strip() if body_match else ""
        
        # 古いメタバー・役立ち度・アイキャッチ・重複タイトルバナーを除去
        body = re.sub(r'<div class="article-meta-bar"[^>]*>.*?</div>', '', body, flags=re.DOTALL)
        body = re.sub(r'<div class="meta"[^>]*>.*?役立ち度.*?</div>', '', body, flags=re.DOTALL)
        body = re.sub(r'🔥\s*役立ち度\s*\d+pt', '', body)
        body = re.sub(r'<div[^>]*style="[^"]*background:#1e3a8a[^"]*"[^>]*>.*?</div>', '', body, flags=re.DOTALL)  # 旧アイキャッチ
        body = re.sub(r'<svg[^>]*viewBox="0 0 800 420"[^>]*>.*?</svg>', '', body, flags=re.DOTALL)  # 旧SVGアイキャッチ
        body = re.sub(r'<h1[^>]*>.*?</h1>', '', body, count=1)  # 重複h1除去
        
        # 画像差し替え：古い画像タグを削除、新しいビジネス写真を最初のh2前に挿入
        body = re.sub(r'<div[^>]*style="[^"]*margin:20px 0 28px[^"]*"[^>]*>.*?</div>', '', body, flags=re.DOTALL)
        body = re.sub(r'<figure[^>]*>.*?Wikimedia Commons.*?</figure>', '', body, flags=re.DOTALL)
        
        # 新しい写真を取得
        search_kw = get_search_keyword(title)
        photo_url = fetch_auto_image(search_kw)
        if photo_url:
            photo_html = f'''<div style="margin:20px 0 28px 0;text-align:center;">
  <figure style="margin:0;">
    <img src="{esc_attr(photo_url)}" alt="{esc_attr(title)}" loading="lazy"
         style="width:100%;max-width:800px;height:auto;max-height:340px;border-radius:12px;box-shadow:0 4px 16px rgba(0,0,0,0.08);background:#f8fafc;object-fit:cover;aspect-ratio:16/9;">
    <figcaption style="margin-top:8px;font-size:0.82rem;color:#64748b;text-align:center;">
      画像出典: <a href="https://commons.wikimedia.org/" target="_blank" rel="noopener noreferrer" style="color:#2563eb;text-decoration:underline;">Wikimedia Commons</a>（{esc_attr(search_kw)}）
    </figcaption>
  </figure>
</div>'''
        else:
            photo_html = f'''<div style="margin:20px 0 28px 0;text-align:center;">
  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 450" width="100%" height="auto" style="border-radius:12px;box-shadow:0 4px 16px rgba(0,0,0,0.08);background:#f8fafc;">
    <rect width="800" height="450" fill="#e2e8f0"/>
    <text x="400" y="210" fill="#94a3b8" font-family="system-ui, sans-serif" font-size="18" font-weight="500" text-anchor="middle">AI Agent Lab JP</text>
    <text x="400" y="240" fill="#cbd5e1" font-family="system-ui, sans-serif" font-size="14" text-anchor="middle">ビジネスワークスペース イメージ</text>
  </svg>
  <figcaption style="margin-top:8px;font-size:0.82rem;color:#64748b;text-align:center;">
    画像出典: <a href="https://commons.wikimedia.org/" target="_blank" rel="noopener noreferrer" style="color:#2563eb;text-decoration:underline;">Wikimedia Commons</a>（プレースホルダー）
  </figcaption>
</div>'''
        
        # 最初の <h2> 直前に写真挿入
        h2_pos = body.find("<h2>")
        if h2_pos != -1:
            insert_pos = body.find(">", h2_pos) + 1
            body = body[:insert_pos] + photo_html + body[insert_pos:]
        elif body and not body.startswith("<h2"):
            # h2が見つからない場合は先頭に挿入
            body = photo_html + body
        
        # スコア再計算
        stars = calc_practical_score(title, body)
        
        # 新テンプレートで再生成
        ad_block = get_agent_ranking_html(is_article_page=True)
        notice_html = f'<div style="background:#ffffff;border-left:4px solid #d97706;border:1px solid #e2e8f0;padding:12px 16px;margin:20px 0;font-size:0.84rem;color:#475569;line-height:1.6;box-shadow:0 1px 2px rgba(0,0,0,0.03);"><strong>※ 免責・注意事項：</strong>本記事は{AREA_NAME}の公開技術情報・公式ドキュメント・実務検証結果をもとに構成した情報です。各ツール・サービスの仕様やAPIはバージョンにより変動するため、最新情報は必ず各公式ドキュメントをご確認ください。</div>'
        
        rel_art = get_related_html(title, f"articles/{fname}", articles_db, ".." + sl)
        
        giscus_html = f'<div style="margin-top:32px;padding-top:20px;border-top:1px solid #e2e8f0;"><h3 style="font-size:1.1rem;margin-bottom:14px;color:#1e3a8a;">💬 技術相談・質問コメント</h3><script src="https://utteranc.es{sl}client.js" repo="{owner_slug}{sl}{repo_slug}" issue-term="pathname" theme="github-light" crossorigin="anonymous" async></script></div>'
        
        # サイドバー用ランキング
        top5_rebuild = sorted(articles_db, key=rank_key, reverse=True)[:5]
        art_rank_html = "".join([
            f'<li style="margin-bottom:10px;padding-bottom:8px;border-bottom:1px solid #e2e8f0;">'
            f'{get_rank_badge(idx)}'
            f'<a href="..{sl}{a["path"]}" style="color:#1e293b;text-decoration:none;font-size:0.88rem;font-weight:bold;display:block;margin-top:4px;">{esc_attr(a["title"])}</a>'
            f'</li>'
            for idx, a in enumerate(top5_rebuild, 1)
        ])
        
        art_sidebar_html = f'''<aside class="sidebar" style="width:310px;flex-shrink:0;">
  <div class="widget" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;margin-bottom:20px;text-align:center;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
    <img src="..{sl}logo.png" alt="{esc_attr(SITE_NAME)}" style="width:84px;height:84px;border-radius:50%;border:2px solid #2563eb;object-fit:cover;margin-bottom:10px;">
    <h3 style="margin:0 0 4px;font-size:1.1rem;color:#1e3a8a;">{esc_attr(SITE_NAME)}</h3>
    <p style="margin:0 0 10px;font-size:0.8rem;color:#2563eb;font-weight:bold;">運営：{esc_attr(ADMIN_NAME)}</p>
    <p style="font-size:0.84rem;color:#475569;line-height:1.6;margin:0 0 14px;text-align:left;">{esc_attr(ADMIN_BIO)}</p>
    <a href="..{sl}{DICT_1['html_file']}" style="display:block;background:#2563eb;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;margin-bottom:8px;">{esc_attr(DICT_1['title'])}</a>
    <a href="..{sl}{DICT_2['html_file']}" style="display:block;background:#16a34a;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;">{esc_attr(DICT_2['title'])}</a>
  </div>
  <div class="widget" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
    <h3 style="margin:0 0 14px;font-size:1.05rem;color:#1e3a8a;border-bottom:2px solid #e2e8f0;padding-bottom:8px;">🏆 人気記事ランキング TOP5</h3>
    <ul style="list-style:none;padding:0;margin:0;">{art_rank_html}</ul>
  </div>
</aside>'''
        
        h_head = f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>{esc_attr(title)} | {esc_attr(SITE_NAME)}</title>{SVG_FAVICON}<link rel="stylesheet" href="..{sl}style.css"></head>'
        og_art = build_ogp_tags(title, f"{AREA_NAME}における実装ノウハウ・技術解説：{title}", f"articles/{fname}", True)
        ld_art = build_json_ld(title, date_str, f"{SITE_URL}{sl}articles/{fname}")
        h_head = h_head[:-7] + og_art + ld_art + h_head[-7:]
        
        idx_lnk = ".." + sl + "index.html"
        
        h_body = f'''<body><header><div class="container"><a href="{idx_lnk}" class="logo">{esc_attr(SITE_LOGO)}</a></div></header>
<div class="container" style="display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;margin-top:24px;">
<main class="article-content" style="flex:1;min-width:300px;line-height:1.85;letter-spacing:0.04em;">
{build_article_meta_bar(title, date_str, body)}
<h1 style="color:#1e3a8a;font-size:1.8rem;margin-bottom:14px;line-height:1.3;">{esc_attr(title)}</h1>
{SUPERVISOR_HTML}'''
        
        # タイポグラフィ再適用
        body = body.replace('<p>', '<p style="margin-bottom:20px;line-height:1.85;letter-spacing:0.04em;">')
        body = body.replace('<h2>', '<h2 style="margin-top:44px;margin-bottom:16px;line-height:1.4;letter-spacing:0.02em;">')
        body = body.replace('<h3>', '<h3 style="margin-top:32px;margin-bottom:12px;line-height:1.4;letter-spacing:0.02em;">')
        body = body.replace('<ul>', '<ul style="margin-bottom:20px;line-height:1.85;letter-spacing:0.04em;">')
        body = body.replace('<ol>', '<ol style="margin-bottom:20px;line-height:1.85;letter-spacing:0.04em;">')
        body = body.replace('<blockquote>', '<blockquote style="margin:24px 0;padding:16px 20px;background:#f8fafc;border-left:4px solid #2563eb;border-radius:0 8px 8px 0;line-height:1.85;letter-spacing:0.04em;">')
        body = body.replace('<pre>', '<pre style="margin:20px 0;padding:16px;background:#0f172a;border-radius:8px;overflow-x:auto;line-height:1.6;">')
        body = body.replace('<code>', '<code style="background:#f1f5f9;padding:2px 6px;border-radius:4px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:0.9em;">')
        
        h_body += f'{body}{ad_block}{notice_html}'
        h_body = h_body.replace(notice_html, rel_art + notice_html, 1)
        h_body += f'<div class="back-link" style="margin:24px 0;"><a href="{idx_lnk}" style="color:#2563eb;text-decoration:none;font-weight:bold;">← 技術ノウハウ・記事一覧へ戻る</a></div>'
        h_body += giscus_html
        h_body += '</main>'
        h_body += art_sidebar_html
        h_body += '</div>'
        
        html = h_head + h_body + f'<footer><div class="container">© 2026 {esc_attr(SITE_NAME)}</div></footer></body></html>'
        
        # 上書き保存
        with open(fpath, "w", encoding="utf-8") as f:
            f.write(html)
        
        # DB更新
        for art in articles_db:
            if art["path"] == f"articles/{fname}":
                art["title"] = title
                art["date"] = date_str
                art["stars"] = stars
                break
    
    # DB保存
    json.dump(articles_db, open(DB_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"[Rebuild] {len([f for f in os.listdir(articles_dir) if f.endswith('.html')])} articles rebuilt.")


# ===================== メイン実行関数（従来のグローバル処理をすべて内包） =====================
def main():
    """新規記事生成 → 辞典更新 → トップ/プライバシー/サイトマップ生成 → 既存記事リビルド の順で実行"""
    global articles_db, seen_t, seen_u  # リビルドで更新されるため global 宣言

    # --------------------------------------------------
    # 1. 新規記事の生成（2本）
    # --------------------------------------------------
    def get_topics():
        items = []
        past = "\n".join(seen_t[:40]) if seen_t else "なし"
        prompt = (
            f"{AREA_NAME}の最新動向・実装ノウハウ・自動化ワークフローに精通したテクニカルライターとして、"
            f"エンジニア・自動化担当者が実際に検索して役立つ記事テーマを4個考案してください。\n"
            f"【条件】架空の特定企業案件は作らず、汎用的な実装ノウハウ・技術解説にすること。\n"
            f"1行1テーマのみ出力（番号不要・解説不要）。\n既存テーマ:\n{past}"
        )
        ideas = ask_gemini(prompt)
        for line in ideas.split("\n"):
            t = line.strip().lstrip("-・0123456789. ")
            if t and not is_dup(t) and is_valid_content(t):
                kw = " ".join([w for w in TAGS_LIST if w.lower() in t.lower()]) or AREA_NAME
                items.append({
                    "name": t,
                    "desc": f"{AREA_NAME}における実装ノウハウ・技術解説：{t}",
                    "url": f"index.html?q={quote(kw)}",
                    "stars": 80
                })
                seen_t.append(t)
            if len(items) >= 2:
                break
        return items[:2]

    for repo in get_topics():
        p_txt = f"あなたは{AREA_NAME}の最新技術動向・実装ノウハウ・自動化ワークフロー構築に精通したシニアエンジニア兼テクニカルライターです。\n"
        p_txt += f"テーマ: {repo['name']}\n対象領域: {AREA_NAME}\n"
        p_txt += "1行目に検索キーワード入り日本語タイトルのみ(<h2>不要)。2行目以降にHTMLタグ(<h2><h3><p><ul><li><blockquote><div><pre><code>)のみで本文出力(<html><body>```不要)。\n"
        p_txt += "【厳守ルール】\n"
        p_txt += f"1. {AREA_NAME}の最新技術動向・実務現場での実装パターン・ハマりどころを織り込んだ具体的で実践的な解説にすること。\n"
        p_txt += "2. 架空の特定企業案件・求人票は絶対に作成しないこと（汎用的な技術解説・実装パターンにする）。\n"
        p_txt += "3. 非エンジニアでも視覚的に理解できるよう、本文中の適切な箇所に以下のカスタムUIパーツを必ずHTML形式（インラインCSS）で自然に挿入してください：\n"
        p_txt += "   (A) CSS図解ステップボックス（実装成功までの3ステップを番号付きカード＋矢印デザインで表現）\n"
        p_txt += "   (B) 編集部アドバイス吹き出しUI（ロゴ画像付き）\n"
        p_txt += "   (C) メリット・デメリット比較表（白背景・薄グレー枠線）\n"
        p_txt += "   (D) 人物イラスト付き会話吹き出しUI（必ず1〜2回挿入）：\n"
        p_txt += "       - 左側：悩むエンジニア（薄グレー吹き出し・SVGアイコン＝丸顔・困り眉）\n"
        p_txt += "       - 右側：AI Agent Lab JPアドバイザー（スーツ・薄青枠吹き出し・SVGアイコン＝ネクタイ・自信の笑顔）\n"
        p_txt += "       会話例：「エンジニア：n8nで複数APIを連携させるときのエラーハンドリングが難しい」「アドバイザー：Try-CatchノードとError Triggerを組み合わせると、失敗したワークフロー単位でリトライ・通知が可能です」\n"
        p_txt += "   (E) 横棒グラフ風ビジュアルバー比較チャート（必ず1箇所挿入・実装工数・保守性・拡張性・コスト等をCSS幅バー＋数値で視覚化）\n"
        p_txt += "4. 見出しや表のタイトルに `(A)` `(B)` `(C)` `(D)` `(E)` などの記号を絶対に含めないこと。\n"
        p_txt += "5. **Mermaid.js フローチャート図解を必ず1箇所以上挿入すること**（```mermaid コードブロック形式・darkテーマ対応）。\n"
        p_txt += "6. 参照元URL・タイトルを正確に記載した <blockquote> 形式の出典欄を文末付近に配置すること。\n"
        p_txt += "構成:\n"
        p_txt += f"<h2>① {AREA_NAME}における最新動向と課題</h2>\n"
        p_txt += "<h2>② 実装の重要ポイント・アーキテクチャ選定</h2>\n"
        p_txt += "<h2>③ 実践的なワークフロー構築手順・コード例</h2>\n"
        p_txt += "<h2>④ 運用・保守・スケーリングのコツ</h2>\n"
        p_txt += "<h2>⑤ まとめと次のアクション</h2>\n"
        p_txt += f"最後に <h2>📚 参考情報・公式ドキュメント</h2> を作り、実務者への実践的なアドバイスを<blockquote>でまとめてください。"

        raw = ask_gemini(p_txt)
        
        t_line, _, body = raw.partition("\n")
        title = t_line.replace("#", "").strip()
        body = body.replace("```html", "").replace("```", "").strip()
        
        if not is_valid_content(title + body) or "<h2>" not in body:
            continue

        search_kw = get_search_keyword(title)
        photo_url = fetch_auto_image(search_kw)
        
        if photo_url:
            photo_html = f'''<div style="margin:20px 0 28px 0;text-align:center;">
  <figure style="margin:0;">
    <img src="{esc_attr(photo_url)}" alt="{esc_attr(title)}" loading="lazy"
         style="width:100%;max-width:800px;height:auto;max-height:340px;border-radius:12px;box-shadow:0 4px 16px rgba(0,0,0,0.08);background:#f8fafc;object-fit:cover;aspect-ratio:16/9;">
    <figcaption style="margin-top:8px;font-size:0.82rem;color:#64748b;text-align:center;">
      画像出典: <a href="https://commons.wikimedia.org/" target="_blank" rel="noopener noreferrer" style="color:#2563eb;text-decoration:underline;">Wikimedia Commons</a>（{esc_attr(search_kw)}）
    </figcaption>
  </figure>
</div>'''
        else:
            photo_html = f'''<div style="margin:20px 0 28px 0;text-align:center;">
  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 450" width="100%" height="auto" style="border-radius:12px;box-shadow:0 4px 16px rgba(0,0,0,0.08);background:#f8fafc;">
    <rect width="800" height="450" fill="#e2e8f0"/>
    <text x="400" y="210" fill="#94a3b8" font-family="system-ui, sans-serif" font-size="18" font-weight="500" text-anchor="middle">AI Agent Lab JP</text>
    <text x="400" y="240" fill="#cbd5e1" font-family="system-ui, sans-serif" font-size="14" text-anchor="middle">ビジネスワークスペース イメージ</text>
  </svg>
  <figcaption style="margin-top:8px;font-size:0.82rem;color:#64748b;text-align:center;">
    画像出典: <a href="https://commons.wikimedia.org/" target="_blank" rel="noopener noreferrer" style="color:#2563eb;text-decoration:underline;">Wikimedia Commons</a>（プレースホルダー）
  </figcaption>
</div>'''

        h2_pos = body.find("<h2>")
        if h2_pos != -1:
            insert_pos = body.find(">", h2_pos) + 1
            body = body[:insert_pos] + photo_html + body[insert_pos:]

        fname = f"articles/{today}-{len(articles_db)+1}.html"
        ad_block = get_agent_ranking_html(is_article_page=True)
        notice_html = f'<div style="background:#ffffff;border-left:4px solid #d97706;border:1px solid #e2e8f0;padding:12px 16px;margin:20px 0;font-size:0.84rem;color:#475569;line-height:1.6;box-shadow:0 1px 2px rgba(0,0,0,0.03);"><strong>※ 免責・注意事項：</strong>本記事は{AREA_NAME}の公開技術情報・公式ドキュメント・実務検証結果をもとに構成した情報です。各ツール・サービスの仕様やAPIはバージョンにより変動するため、最新情報は必ず各公式ドキュメントをご確認ください。</div>'
        
        sl = "/"
        h_head = f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>{esc_attr(title)} | {esc_attr(SITE_NAME)}</title>{SVG_FAVICON}<link rel="stylesheet" href="..{sl}style.css"></head>'
        og_art = build_ogp_tags(title, repo["desc"], fname, True)
        ld_art = build_json_ld(title, today, f"{SITE_URL}{sl}{fname}")
        h_head = h_head[:-7] + og_art + ld_art + h_head[-7:]
        
        idx_lnk = ".." + sl + "index.html"
        repo["stars"] = calc_practical_score(title, body)
        
        h_body = f'''<body><header><div class="container"><a href="{idx_lnk}" class="logo">{esc_attr(SITE_LOGO)}</a></div></header>
<div class="container" style="display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;margin-top:24px;">
<main class="article-content" style="flex:1;min-width:300px;line-height:1.85;letter-spacing:0.04em;">
{build_article_meta_bar(title, today, body)}
<h1 style="color:#1e3a8a;font-size:1.8rem;margin-bottom:14px;line-height:1.3;">{esc_attr(title)}</h1>
{SUPERVISOR_HTML}'''
        
        body = body.replace('<p>', '<p style="margin-bottom:20px;line-height:1.85;letter-spacing:0.04em;">')
        body = body.replace('<h2>', '<h2 style="margin-top:44px;margin-bottom:16px;line-height:1.4;letter-spacing:0.02em;">')
        body = body.replace('<h3>', '<h3 style="margin-top:32px;margin-bottom:12px;line-height:1.4;letter-spacing:0.02em;">')
        body = body.replace('<ul>', '<ul style="margin-bottom:20px;line-height:1.85;letter-spacing:0.04em;">')
        body = body.replace('<ol>', '<ol style="margin-bottom:20px;line-height:1.85;letter-spacing:0.04em;">')
        body = body.replace('<blockquote>', '<blockquote style="margin:24px 0;padding:16px 20px;background:#f8fafc;border-left:4px solid #2563eb;border-radius:0 8px 8px 0;line-height:1.85;letter-spacing:0.04em;">')
        body = body.replace('<pre>', '<pre style="margin:20px 0;padding:16px;background:#0f172a;border-radius:8px;overflow-x:auto;line-height:1.6;">')
        body = body.replace('<code>', '<code style="background:#f1f5f9;padding:2px 6px;border-radius:4px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:0.9em;">')
        
        h_body += f'{body}{ad_block}{notice_html}'
        
        rel_art = get_related_html(title, fname, articles_db, ".." + sl)
        h_body = h_body.replace(notice_html, rel_art + notice_html, 1)
        
        h_body += f'<div class="back-link" style="margin:24px 0;"><a href="{idx_lnk}" style="color:#2563eb;text-decoration:none;font-weight:bold;">← 技術ノウハウ・記事一覧へ戻る</a></div>'
        
        repo_slug = SITE_URL.split("github.io/")[-1].strip("/") if "github.io" in SITE_URL else "ai-agent-recipe"
        owner_slug = SITE_URL.split(".github.io")[0].split("://")[-1] if "github.io" in SITE_URL else "yuskenov-cmd"
        giscus_html = f'<div style="margin-top:32px;padding-top:20px;border-top:1px solid #e2e8f0;"><h3 style="font-size:1.1rem;margin-bottom:14px;color:#1e3a8a;">💬 技術相談・質問コメント</h3><script src="https://utteranc.es{sl}client.js" repo="{owner_slug}{sl}{repo_slug}" issue-term="pathname" theme="github-light" crossorigin="anonymous" async></script></div>'
        h_body += giscus_html
        
        h_body += '</main>'
        
        top5 = sorted(articles_db, key=rank_key, reverse=True)[:5]
        art_rank_html = "".join([
            f'<li style="margin-bottom:10px;padding-bottom:8px;border-bottom:1px solid #e2e8f0;">'
            f'{get_rank_badge(idx)}'
            f'<a href="..{sl}{a["path"]}" style="color:#1e293b;text-decoration:none;font-size:0.88rem;font-weight:bold;display:block;margin-top:4px;">{esc_attr(a["title"])}</a>'
            f'</li>'
            for idx, a in enumerate(top5, 1)
        ])
        
        art_sidebar_html = f'''<aside class="sidebar" style="width:310px;flex-shrink:0;">
  <div class="widget" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;margin-bottom:20px;text-align:center;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
    <img src="..{sl}logo.png" alt="{esc_attr(SITE_NAME)}" style="width:84px;height:84px;border-radius:50%;border:2px solid #2563eb;object-fit:cover;margin-bottom:10px;">
    <h3 style="margin:0 0 4px;font-size:1.1rem;color:#1e3a8a;">{esc_attr(SITE_NAME)}</h3>
    <p style="margin:0 0 10px;font-size:0.8rem;color:#2563eb;font-weight:bold;">運営：{esc_attr(ADMIN_NAME)}</p>
    <p style="font-size:0.84rem;color:#475569;line-height:1.6;margin:0 0 14px;text-align:left;">{esc_attr(ADMIN_BIO)}</p>
    <a href="..{sl}{DICT_1['html_file']}" style="display:block;background:#2563eb;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;margin-bottom:8px;">{esc_attr(DICT_1['title'])}</a>
    <a href="..{sl}{DICT_2['html_file']}" style="display:block;background:#16a34a;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;">{esc_attr(DICT_2['title'])}</a>
  </div>
  <div class="widget" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
    <h3 style="margin:0 0 14px;font-size:1.05rem;color:#1e3a8a;border-bottom:2px solid #e2e8f0;padding-bottom:8px;">🏆 人気記事ランキング TOP5</h3>
    <ul style="list-style:none;padding:0;margin:0;">{art_rank_html}</ul>
  </div>
</aside>'''
        h_body += art_sidebar_html
        h_body += '</div>'
        
        html = h_head + h_body + f'<footer><div class="container">© 2026 {esc_attr(SITE_NAME)}</div></footer></body></html>'
        
        open(f"docs/{fname}", "w", encoding="utf-8").write(html)
        articles_db.insert(0, {"title": title, "date": today, "stars": repo["stars"], "repo_name": AREA_NAME, "repo_url": repo["url"], "path": fname})

    json.dump(articles_db, open(DB_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # --------------------------------------------------
    # 2. 2大用語辞典の生成・更新
    # --------------------------------------------------
    g_db = build_dict(
        DICT_1["db_file"], DICT_1["html_file"], DICT_1["title"], DICT_1["desc"],
        DICT_1.get("init", DICT_1.get("init_data", [])), DICT_2["html_file"], DICT_2["title"]
    )
    a_db = build_dict(
        DICT_2["db_file"], DICT_2["html_file"], DICT_2["title"], DICT_2["desc"],
        DICT_2.get("init", DICT_2.get("init_data", [])), DICT_1["html_file"], DICT_1["title"]
    )

    all_terms = [{"t": x["term"], "d": x["desc"], "u": f"{DICT_1['html_file']}?q=" + quote(x["term"])} for x in g_db] + \
                [{"t": x["term"], "d": x["desc"], "u": f"{DICT_2['html_file']}?q=" + quote(x["term"])} for x in a_db]

    # --------------------------------------------------
    # 3. トップページ (index.html) 生成
    # --------------------------------------------------
    top5_idx = sorted(articles_db, key=rank_key, reverse=True)[:5]
    rank_html = "".join([
        f'<li style="margin-bottom:10px;padding-bottom:8px;border-bottom:1px solid #e2e8f0;">'
        f'{get_rank_badge(idx)}'
        f'<a href="{esc_attr(a["path"])}" style="color:#1e293b;text-decoration:none;font-size:0.88rem;font-weight:bold;display:block;margin-top:4px;">{esc_attr(a["title"])}</a></li>'
        for idx, a in enumerate(top5_idx, 1)
    ])

    sidebar_html = f'''<aside class="sidebar" style="width:310px;flex-shrink:0;">
  <div class="widget" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;margin-bottom:20px;text-align:center;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
    <img src="logo.png" alt="{esc_attr(SITE_NAME)}" style="width:84px;height:84px;border-radius:50%;border:2px solid #2563eb;object-fit:cover;margin-bottom:10px;">
    <h3 style="margin:0 0 4px;font-size:1.1rem;color:#1e3a8a;">{esc_attr(SITE_NAME)}</h3>
    <p style="margin:0 0 10px;font-size:0.8rem;color:#2563eb;font-weight:bold;">運営：{esc_attr(ADMIN_NAME)}</p>
    <p style="font-size:0.84rem;color:#475569;line-height:1.6;margin:0 0 14px;text-align:left;">{esc_attr(ADMIN_BIO)}</p>
    <a href="{DICT_1['html_file']}" style="display:block;background:#2563eb;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;margin-bottom:8px;">{esc_attr(DICT_1['title'])}</a>
    <a href="{DICT_2['html_file']}" style="display:block;background:#16a34a;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;">{esc_attr(DICT_2['title'])}</a>
  </div>
  <div class="widget" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
    <h3 style="margin:0 0 14px;font-size:1.05rem;color:#1e3a8a;border-bottom:2px solid #e2e8f0;padding-bottom:8px;">🏆 人気記事ランキング TOP5</h3>
    <ul style="list-style:none;padding:0;margin:0;">{rank_html}</ul>
  </div>
</aside>'''

    def make_card(i, a):
        b = "".join([f'<span style="background:#f1f5f9;color:#2563eb;border:1px solid #cbd5e1;font-size:0.72rem;padding:1px 7px;border-radius:4px;">{t}</span>' for t in TAGS_LIST if t.lower() in (a["title"] + a.get("repo_name", "")).lower()])
        return f'''<article class="card" data-s="{a["stars"]}" data-i="{i}" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:16px;margin-bottom:14px;box-shadow:0 1px 3px rgba(0,0,0,0.05);line-height:1.85;letter-spacing:0.04em;">
  <div style="display:flex;gap:16px;align-items:flex-start;flex-wrap:wrap;">
    <div style="flex:1;min-width:220px;">
      <div class="meta" style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px;color:#64748b;font-size:0.82rem;"><span>📅 {a["date"]}</span>{b}</div>
      <h2 style="margin:0;font-size:1.12rem;line-height:1.45;"><a href="{a["path"]}" style="color:#1e3a8a;text-decoration:none;font-weight:bold;">{esc_attr(a["title"])}</a></h2>
    </div>
  </div>
</article>'''

    cards = "\n".join([make_card(i, a) for i, a in enumerate(articles_db)])
    fallback_cards = "\n".join([make_card(i, a) for i, a in enumerate(top5_idx[:3])])

    tag_btns_html = "".join([
        f'<button type="button" class="tb" data-t="{esc_attr(t)}" style="background:#f8fafc;color:#334155;border:1px solid #cbd5e1;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;">{esc_attr(t)}</button>'
        for t in TAGS_LIST
    ])

    ui = (
        '<div style="background:#ffffff;padding:16px;border-radius:10px;border:1px solid #e2e8f0;margin-bottom:20px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">'
        f'<input id="q" autocomplete="off" placeholder="🔍 記事＆2大用語辞典を横断検索 ({", ".join(TAGS_LIST[:3])}...)" style="width:100%;box-sizing:border-box;padding:10px;background:#ffffff;color:#1e293b;border:1px solid #cbd5e1;border-radius:6px;margin-bottom:10px;">'
        '<div id="dhit" style="display:none;margin-bottom:10px;"></div>'
        '<div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:space-between;align-items:center;">'
        '<div style="display:flex;flex-wrap:wrap;gap:6px;">'
        '<button type="button" class="tb" data-t="" style="background:#1e3a8a;color:#fff;border:1px solid #1e3a8a;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;font-weight:bold;">すべて</button>'
        f'{tag_btns_html}'
        '</div>'
        '<div style="display:flex;align-items:center;gap:6px;">'
        '<span id="cnt" style="font-size:0.85rem;color:#64748b;margin-right:4px;"></span>'
        '<button type="button" id="sN" style="background:#1e3a8a;color:#fff;border:1px solid #1e3a8a;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;font-weight:bold;">新着順</button>'
        '<button type="button" id="sH" style="background:#f8fafc;color:#334155;border:1px solid #cbd5e1;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;">人気順</button>'
        '</div>'
        '</div></div>'
    )

    no_res_html = (
        f'<div id="nores" style="display:none;background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;margin-bottom:20px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">'
        f'<p style="margin:0 0 10px;color:#1e293b;font-weight:bold;">🔍 「<span id="qword" style="color:#2563eb;"></span>」に完全一致するノウハウは見つかりませんでした。</p>'
        f'<button type="button" id="clrBtn" style="background:#f8fafc;color:#2563eb;border:1px solid #cbd5e1;padding:6px 12px;border-radius:6px;cursor:pointer;font-size:0.85rem;margin-bottom:16px;font-weight:bold;">✕ 検索をクリアして全記事を表示</button>'
        f'<div id="nearBox" style="display:none;border-top:1px solid #e2e8f0;padding-top:16px;margin-bottom:16px;">'
        f'<h3 style="margin:0 0 12px;font-size:1rem;color:#1e3a8a;">💡 もしかしてこちらの記事？（関連・近い記事）</h3>'
        f'<div id="nearList"></div>'
        f'</div>'
        f'<div id="popBox" style="border-top:1px solid #e2e8f0;padding-top:16px;">'
        f'<h3 style="margin:0 0 12px;font-size:1rem;color:#1e3a8a;">🏆 代わりに人気の高い注目ノウハウ TOP3</h3>'
        f'<div>{fallback_cards}</div>'
        f'</div>'
        f'</div>'
    )

    t_json = json.dumps(all_terms, ensure_ascii=False)
    s_end = "</script>"
    js = (
        f'<script>'
        f'const TD={t_json},dh=document.getElementById("dhit"),q=document.getElementById("q"),l=document.getElementById("list"),'
        f'cs=[...l.querySelectorAll(".card")],cnt=document.getElementById("cnt"),nr=document.getElementById("nores"),qw=document.getElementById("qword"),'
        f'nb=document.getElementById("nearBox"),nl=document.getElementById("nearList"),pb=document.getElementById("popBox"),'
        f'sN=document.getElementById("sN"),sH=document.getElementById("sH"),tbs=[...document.querySelectorAll(".tb")];'
        f'function setBtn(el,on){{el.style.background=on?"#1e3a8a":"#f8fafc";el.style.color=on?"#fff":"#334155";el.style.borderColor=on?"#1e3a8a":"#cbd5e1";el.style.fontWeight=on?"bold":"normal"}}'
        f'function syncTb(){{const v=q.value.trim().toLowerCase();tbs.forEach(b=>setBtn(b,b.dataset.t.toLowerCase()===v))}}'
        f'function f(){{const rawV=q.value.trim(),v=rawV.toLowerCase();let n=0;'
        f'cs.forEach(c=>{{const m=c.innerText.toLowerCase().includes(v);c.style.display=m?"":"none";if(m)n++}});'
        f'cnt.textContent=n+"件";syncTb();'
        f'if(nr){{if(v&&n===0){{nr.style.display="block";if(qw)qw.textContent=rawV;'
        f'const ws=v.split(/[\\s\\u3000・、,/]+/).filter(w=>/[^\\x00-\\x7F]/.test(w)?w.length>=1:w.length>=2);'
        f'const scored=ws.length?cs.map(c=>{{const t=c.innerText.toLowerCase();const sc=ws.reduce((a,w)=>a+(t.includes(w)?1:0),0);return{{c,sc}}}}).filter(x=>x.sc>0).sort((a,b)=>b.sc-a.sc).slice(0,3):[];'
        f'if(scored.length>0){{nb.style.display="block";pb.style.display="none";nl.innerHTML=scored.map(x=>x.c.outerHTML.replace(\'style="display: none;"\',\'\').replace(\'style="display:none"\',\'\')).join("")}}'
        f'else{{nb.style.display="none";pb.style.display="block"}}}}else{{nr.style.display="none"}}}}'
        f'const hs=v?TD.filter(x=>(x.t+x.d).toLowerCase().includes(v)).slice(0,3):[];'
        f'dh.style.display=hs.length?"block":"none";'
        f'dh.innerHTML=hs.map(x=>`<a href="${{x.u}}" style="display:block;background:#ffffff;border:1px solid #e2e8f0;border-left:4px solid #2563eb;padding:10px 12px;margin-bottom:6px;border-radius:6px;text-decoration:none;box-shadow:0 1px 2px rgba(0,0,0,0.03);"><strong style="color:#1e3a8a;font-size:0.88rem;">📖 用語解説: ${{x.t}}</strong><div style="color:#475569;font-size:0.82rem;margin-top:2px;">${{x.d}}</div></a>`).join("")}}'
        f'q.oninput=f;'
        f'document.getElementById("clrBtn").onclick=()=>{{q.value="";f();q.focus()}};'
        f'tbs.forEach(b=>b.onclick=()=>{{q.value=b.dataset.t;f()}});'
        f'sN.onclick=()=>{{cs.sort((a,b)=>a.dataset.i-b.dataset.i).forEach(c=>l.appendChild(c));setBtn(sN,true);setBtn(sH,false)}};'
        f'sH.onclick=()=>{{cs.sort((a,b)=>b.dataset.s-a.dataset.s).forEach(c=>l.appendChild(c));setBtn(sN,false);setBtn(sH,true)}};'
        f'const p=new URLSearchParams(location.search).get("q");if(p){{q.value=p;f()}}else{{f()}}'
        f'{s_end}'
    )

    sl = "/"
    top_ranking_html = get_agent_ranking_html(is_article_page=False)

    idx_body = (
        f'<body><header><div class="container"><a href="index.html" class="logo">{esc_attr(SITE_LOGO)}</a>'
        f'<p style="margin:6px 0 0;font-size:0.9rem;color:#cbd5e1;">{esc_attr(SITE_DESC)}</p></div></header>'
        f'<div class="container" style="display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;margin-top:24px;">'
        f'<main style="flex:1;min-width:300px;line-height:1.85;letter-spacing:0.04em;">{ui}{top_ranking_html}{no_res_html}<div id="list">{cards}</div></main>{sidebar_html}</div>'
        f'<footer><div class="container">© 2026 {esc_attr(SITE_NAME)} | <a href="privacy.html" style="color:#94a3b8;">プライバシーポリシー・運営者情報<{sl}a><{sl}div><{sl}footer>{js}<{sl}body><{sl}html>'
    )

    idx_og = build_ogp_tags(SITE_NAME, SITE_DESC, "", False)
    idx_h = (
        f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8">'
        f'<meta name="viewport" content="width=device-width, initial-scale=1.0">'
        f'<title>{esc_attr(SITE_NAME)} | {esc_attr(AREA_NAME)}の技術ノウハウ＆自動化ワークフロー解説</title>{idx_og}'
        f'{SVG_FAVICON}<link rel="stylesheet" href="style.css">{sl}head>'
    )

    open("docs/index.html", "w", encoding="utf-8").write(idx_h + idx_body)

    # --------------------------------------------------
    # 4. プライバシーポリシー (privacy.html) 生成
    # --------------------------------------------------
    privacy_title = "プライバシーポリシー・運営者情報"
    privacy_og = build_ogp_tags(privacy_title, SITE_DESC, "privacy.html", False)
    github_profile_url = f"https://github.com/{owner_slug}"
    privacy_html = f'''<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>{esc_attr(privacy_title)} | {esc_attr(SITE_NAME)}</title>{privacy_og}{SVG_FAVICON}<link rel="stylesheet" href="style.css"></head><body><header><div class="container"><a href="index.html" class="logo">{esc_attr(SITE_LOGO)}</a><p style="margin:6px 0 0;font-size:0.9rem;color:#cbd5e1;">{esc_attr(SITE_DESC)}</p></div></header><main class="container" style="margin-top:24px;line-height:1.85;letter-spacing:0.04em;"><div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:24px;box-shadow:0 1px 3px rgba(0,0,0,0.05);"><h1 style="color:#1e3a8a;margin:0 0 16px;font-size:1.6rem;">{esc_attr(privacy_title)}</h1><p style="color:#475569;margin:0 0 24px;line-height:1.7;">本サイト「{esc_attr(SITE_NAME)}」における運営者情報、個人情報の取り扱い、広告配信、免責事項および著作権について定めます。</p><section style="margin-bottom:24px;"><h2 style="color:#1e3a8a;font-size:1.2rem;border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin:0 0 12px;">1. 運営者情報</h2><table style="width:100%;border-collapse:collapse;font-size:0.92rem;"><tr><th style="width:180px;text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">サイト名</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;">{esc_attr(SITE_NAME)}</td></tr><tr><th style="text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">サイトURL</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;"><a href="{esc_attr(SITE_URL)}/" style="color:#2563eb;text-decoration:none;">{esc_attr(SITE_URL)}/</a></td></tr><tr><th style="text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">運営者</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;">{esc_attr(ADMIN_NAME)}</td></tr><tr><th style="text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">サイト内容</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;">{esc_attr(SITE_DESC)}</td></tr><tr><th style="text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">お問い合わせ</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;">ご連絡は <a href="{esc_attr(github_profile_url)}" target="_blank" rel="noopener noreferrer" style="color:#2563eb;text-decoration:none;">GitHubプロフィール（@{esc_attr(owner_slug)}）</a> または各記事下部のコメントフォームよりお願いいたします。</td></tr></table></section><section style="margin-bottom:24px;"><h2 style="color:#1e3a8a;font-size:1.2rem;border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin:0 0 12px;">2. 広告の配信・アフィリエイトプログラムについて</h2><p style="color:#334155;line-height:1.75;margin:0 0 10px;">当サイトは、もしもアフィリエイト等の第三者配信アフィリエイトプログラムを利用しています。これらの広告配信事業者は、ユーザーの興味に応じた商品やサービスを表示するため、Cookie（クッキー）を使用することがあります。</p><p style="color:#334155;line-height:1.75;margin:0;">Cookieを無効にする設定や、アフィリエイトプログラムに関する詳細は各ASPおよびブラウザの設定をご確認ください。なお、Cookieによって個人を特定する情報は収集されません。</p></section><section style="margin-bottom:24px;"><h2 style="color:#1e3a8a;font-size:1.2rem;border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin:0 0 12px;">3. 免責事項</h2><p style="color:#334155;line-height:1.75;margin:0 0 10px;">当サイトに掲載する記事・比較情報・用語解説は、公開時点の情報をもとに作成していますが、正確性や完全性を保証するものではありません。特に各ツール・サービスの仕様やAPI、料金プラン等は随時変動するため、お申し込みやご利用の際は必ず各公式サイトにて最新情報をご確認ください。</p><p style="color:#334155;line-height:1.75;margin:0;">当サイトの利用や外部リンク先での取引・契約等によって生じたいかなる損害についても、運営者は一切の責任を負いかねます。</p></section><section style="margin-bottom:8px;"><h2 style="color:#1e3a8a;font-size:1.2rem;border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin:0 0 12px;">4. 著作権・リンクについて</h2><p style="color:#334155;line-height:1.75;margin:0 0 10px;">当サイトに掲載されている文章、SVGバナー、構成その他のコンテンツの著作権は、{esc_attr(SITE_NAME)}（運営：{esc_attr(ADMIN_NAME)}）または正当な権利を有する第三者に帰属します。法的に認められる引用の範囲を超えて無断転載・複製・再配布することを禁じます。</p><p style="color:#334155;line-height:1.75;margin:0;">当サイトへのリンクは原則として自由ですが、公序良俗に反するサイトやインラインフレーム等による表示はお控えください。</p></section><div style="margin-top:24px;"><a href="index.html" style="color:#2563eb;text-decoration:none;font-weight:bold;">← トップページへ戻る</a></div></div></main><footer><div class="container">© 2026 {esc_attr(SITE_NAME)} | <a href="privacy.html" style="color:#94a3b8;">プライバシーポリシー・運営者情報</a></div></footer></body></html>'''
    open("docs/privacy.html", "w", encoding="utf-8").write(privacy_html)

    # --------------------------------------------------
    # 5. sitemap.xml 生成
    # --------------------------------------------------
    urls = [
        f"<url><loc>{SITE_URL}/</loc></url>",
        f"<url><loc>{SITE_URL}/privacy.html</loc></url>",
        f"<url><loc>{SITE_URL}/{DICT_1['html_file']}</loc></url>",
        f"<url><loc>{SITE_URL}/{DICT_2['html_file']}</loc></url>",
    ] + [f"<url><loc>{SITE_URL}/{a['path']}</loc></url>" for a in articles_db]
    sm_u = "http://www.sitemaps.org/schemas/sitemap/0.9"
    open("docs/sitemap.xml", "w", encoding="utf-8").write(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="{sm_u}">' + "".join(urls) + "</urlset>")

    # --------------------------------------------------
    # 6. 既存記事の一括リビルド（改修5）
    # --------------------------------------------------
    rebuild_existing_articles()

    print("[Main] All tasks completed successfully.")


# ===================== エントリーポイント =====================
if __name__ == "__main__":
    main()