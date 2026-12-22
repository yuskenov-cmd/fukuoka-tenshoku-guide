import os, time, re, json, difflib, random, datetime, urllib.request, hashlib, ssl
from urllib.parse import quote
from google import genai
from google.genai import types

CONFIG_FILE = "config.json"
if not os.path.exists(CONFIG_FILE):
    raise FileNotFoundError("config.json が見つかりません。同一ディレクトリに配置してください。")

with open(CONFIG_FILE, "r", encoding="utf-8") as f:
    config = json.load(f)

SITE_URL = config.get("site_url", "https://yuskenov-cmd.github.io/fukuoka-tenshoku").rstrip("/")
SITE_NAME = config.get("site_name", "福岡キャリアナビ")
SITE_LOGO = config.get("site_logo", "🏢 福岡キャリアナビ")
SITE_DESC = config.get("site_desc", "福岡県（天神・博多）の優良求人・IT転職・20代〜30代向けおすすめ転職エージェントを徹底比較")
AREA_NAME = config.get("area_name", "福岡県（天神・博多・北九州）")
ADMIN_NAME = config.get("admin_name", "福岡キャリア編集部")
ADMIN_BIO = config.get("admin_bio", "福岡市（天神・博多エリア）を中心に、地元優良企業・ITベンチャーへの転職事情やエージェントの活用法を徹底調査。")
TAGS_LIST = config.get("tags", ["IT・Web", "20代・第二新卒", "未経験", "年収アップ", "天神・博多"])
DICT_1 = config.get("dict_1", {
    "db_file": "glossary_db.json",
    "html_file": "glossary.html",
    "title": "⚙️ 転職活動・面接ノウハウ辞典",
    "desc": "職務経歴書、非公開求人、スカウト、逆質問、内定承諾などの転職活動専門用語",
    "init": [{"term": "非公開求人", "cat": "求人・応募", "kw": "非公開求人", "desc": "一般公開されず登録者だけに紹介される好条件求人。"}]
})
DICT_2 = config.get("dict_2", {
    "db_file": "ai_dict_db.json",
    "html_file": "ai-dict.html",
    "title": "🧠 業界・キャリア・労働法用語辞典",
    "desc": "みなし残業、フレックス、SaaS、SES、リスキリング等の業界・働き方基礎用語",
    "init": [{"term": "固定残業代（みなし残業）", "cat": "給与・制度", "kw": "年収", "desc": "一定時間の残業代が基本給に含まれて支払われる制度。"}]
})
AGENTS = config.get("agents", [])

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
    "治療", "診断", "医薬品"
]

def is_valid_content(text):
    if not text:
        return True
    t = str(text).lower()
    return not any(word.lower() in t for word in NG_WORDS)

def esc_attr(s):
    return str(s).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")
# -------------------------------------------------------------
# 機能1: Wikimedia Commons API から著作権フリー高画質写真を自動取得（標準ライブラリのみ）
# -------------------------------------------------------------
def fetch_auto_image(keyword: str) -> str | None:
    """
    Wikimedia Commons の公開 API から横長 (800px) の高画質実写写真を検索し、
    最初の1件の画像 URL を返す。失敗時は None。
    """
    import urllib.request, urllib.parse, json, ssl

    # User-Agent 必須（Wikimedia ポリシー準拠）
    ua = "FukuokaCareerNavi/1.0 (https://github.com/yuskenov-cmd/fukuoka-tenshoku-guide; contact: yuskenov-cmd@github)"
    api_url = (
        "https://commons.wikimedia.org/w/api.php?"
        f"action=query&list=search&srsearch={urllib.parse.quote(keyword)}"
        "&srnamespace=6&srlimit=5&format=json"
    )
    req = urllib.request.Request(api_url, headers={"User-Agent": ua})
    try:
        # SSL 証明書検証を緩和（GitHub Actions 環境対策）
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with urllib.request.urlopen(req, timeout=10, context=ctx) as res:
            data = json.load(res)
    except Exception:
        return None

    pages = data.get("query", {}).get("search", [])
    if not pages:
        return None

    # 最初の画像のファイル名から画像情報 API で実 URL を取得
    first_title = pages[0]["title"]  # 例: "File:Office_workers.jpg"
    img_api = (
        "https://commons.wikimedia.org/w/api.php?"
        f"action=query&titles={urllib.parse.quote(first_title)}"
        "&prop=imageinfo&iiprop=url&iiurlwidth=800&format=json"
    )
    req2 = urllib.request.Request(img_api, headers={"User-Agent": ua})
    try:
        with urllib.request.urlopen(req2, timeout=10, context=ctx) as res2:
            img_data = json.load(res2)
    except Exception:
        return None

    pages_info = img_data.get("query", {}).get("pages", {})
    for page in pages_info.values():
        for ii in page.get("imageinfo", []):
            if "thumburl" in ii:
                return ii["thumburl"]
            if "url" in ii:
                return ii["url"]
    return None


def get_search_keyword(title: str) -> str:
    """
    記事タイトルから Wikimedia 検索用の英語キーワードを自動判定。
    カテゴリごとに適切なビジネス・オフィス系実写写真がヒットするワードを返す。
    """
    t = title.lower()
    if any(w in t for w in ["it", "web", "エンジニア", "プログラミング", "saas", "デジタル", "アプリ", "システム", "開発"]):
        return "software engineer coding office"
    elif any(w in t for w in ["面接", "インタビュー", "相談", "カウンセリング", "面談"]):
        return "job interview meeting office"
    elif any(w in t for w in ["20代", "第二新卒", "若手", "新卒", "はじめて", "未経験", "若者"]):
        return "young business team office"
    elif any(w in t for w in ["年収", "給与", "昇給", "キャリアアップ", "高年収", "マネジメント", "管理職"]):
        return "modern office japan city salary"
    elif any(w in t for w in ["転職", "エージェント", "求人", "キャリア", "退職", "履歴書", "職務経歴書"]):
        return "career change consultation office"
    else:
        return "modern office japan city"


def generate_fallback_business_svg() -> str:
    """
    Wikimedia API 失敗時に代替表示するプロ品質のインラインSVGビジネスイラスト。
    フラットデザインの人物＋オフィス図解（横長 800x400）。
    """
    return '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 400" width="100%" height="auto" style="border-radius:12px;box-shadow:0 4px 16px rgba(0,0,0,0.08);background:#f8fafc;">
  <defs>
    <linearGradient id="skyGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#e0e7ff"/><stop offset="100%" stop-color="#ffffff"/>
    </linearGradient>
    <filter id="softShadow" x="-20%" y="-20%" width="140%" height="140%">
      <feDropShadow dx="0" dy="4" stdDeviation="6" flood-color="#000" flood-opacity="0.08"/>
    </filter>
  </defs>
  <rect width="800" height="400" fill="url(#skyGrad)"/>
  <!-- オフィスビル窓 -->
  <g fill="#cbd5e1" opacity="0.6">
    <rect x="60" y="40" width="80" height="100" rx="4"/>
    <rect x="160" y="40" width="80" height="100" rx="4"/>
    <rect x="260" y="40" width="80" height="100" rx="4"/>
    <rect x="60" y="160" width="80" height="100" rx="4"/>
    <rect x="160" y="160" width="80" height="100" rx="4"/>
    <rect x="260" y="160" width="80" height="100" rx="4"/>
  </g>
  <!-- デスク -->
  <rect x="420" y="220" width="340" height="40" rx="4" fill="#78716c" filter="url(#softShadow)"/>
  <rect x="420" y="260" width="340" height="10" fill="#57534e"/>
  <!-- モニター -->
  <rect x="460" y="120" width="260" height="110" rx="4" fill="#1e293b" filter="url(#softShadow)"/>
  <rect x="470" y="130" width="240" height="90" rx="2" fill="#0f172a"/>
  <rect x="480" y="140" width="220" height="70" rx="2" fill="#334155"/>
  <text x="590" y="185" fill="#22d3ee" font-family="sans-serif" font-size="18" font-weight="bold" text-anchor="middle">Data &amp; Career</text>
  <!-- 人物A（求職者・左） -->
  <circle cx="200" cy="320" r="55" fill="#fde68a" filter="url(#softShadow)"/>
  <ellipse cx="200" cy="360" rx="50" ry="35" fill="#fcd34d"/>
  <circle cx="185" cy="310" r="6" fill="#374151"/>
  <circle cx="215" cy="310" r="6" fill="#374151"/>
  <path d="M180 335 Q200 345 220 335" stroke="#374151" stroke-width="2.5" fill="none" stroke-linecap="round"/>
  <!-- 人物B（アドバイザー・右） -->
  <circle cx="580" cy="310" r="50" fill="#86efac" filter="url(#softShadow)"/>
  <ellipse cx="580" cy="350" rx="45" ry="30" fill="#4ade80"/>
  <circle cx="565" cy="300" r="5" fill="#166534"/>
  <circle cx="595" cy="300" r="5" fill="#166534"/>
  <path d="M555 325 Q580 335 605 325" stroke="#166534" stroke-width="2.5" fill="none" stroke-linecap="round"/>
  <!-- 吹き出し風アクセント -->
  <path d="M160 280 Q140 260 150 230 Q170 220 190 240 Q200 255 185 275 Z" fill="#fff" opacity="0.9" filter="url(#softShadow)"/>
  <text x="175" y="255" fill="#1e3a8a" font-family="sans-serif" font-size="11" font-weight="bold" text-anchor="middle">転職相談</text>
  <path d="M540 270 Q520 250 530 220 Q550 210 570 230 Q580 245 565 265 Z" fill="#fff" opacity="0.9" filter="url(#softShadow)"/>
  <text x="555" y="225" fill="#166534" font-family="sans-serif" font-size="11" font-weight="bold" text-anchor="middle">プロの助言</text>
</svg>'''


# -------------------------------------------------------------
# 機能2: 人物イラスト付き会話吹き出しUIの自動生成（インラインSVGアイコン込み）
# -------------------------------------------------------------
def generate_speech_bubble_dialogue() -> str:
    """
    求職者（左・薄グレー吹き出し）と 福岡キャリア編集部アドバイザー（右・薄青枠吹き出し）の
    対話ブロックをHTML文字列で返す。記事本文中に1〜2箇所挿入される想定。
    アイコンはCSS＋インラインSVGで描画（外部画像不要）。
    """
    # 求職者アイコン（20代・悩む表情・SVG）
    seeker_icon = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="48" height="48" style="flex-shrink:0;border-radius:50%;background:#f1f5f9;border:2px solid #cbd5e1;">
  <circle cx="32" cy="28" r="18" fill="#fde68a"/>
  <circle cx="25" cy="24" r="3" fill="#374151"/><circle cx="39" cy="24" r="3" fill="#374151"/>
  <path d="M22 38 Q32 46 42 38" stroke="#374151" stroke-width="2.5" fill="none" stroke-linecap="round"/>
  <path d="M26 32 Q32 30 38 32" stroke="#374151" stroke-width="1.5" fill="none" stroke-linecap="round" opacity="0.5"/>  <!-- 眉：悩み -->
</svg>'''

    # アドバイザーアイコン（スーツ・自信・SVG）
    advisor_icon = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="48" height="48" style="flex-shrink:0;border-radius:50%;background:#dcfce7;border:2px solid #16a34a;">
  <circle cx="32" cy="26" r="16" fill="#86efac"/>
  <path d="M16 52 Q32 38 48 52 Z" fill="#1e3a8a"/>  <!-- スーツ襟 -->
  <circle cx="26" cy="22" r="2.5" fill="#166534"/><circle cx="38" cy="22" r="2.5" fill="#166534"/>
  <path d="M24 34 Q32 38 40 34" stroke="#166534" stroke-width="2.5" fill="none" stroke-linecap="round"/>
</svg>'''

    # 会話内容は Gemini が動的に差し替えるため、プレースホルダ付きテンプレートを返す
    # 実際の記事生成では Gemini プロンプト側で中身を書き換えて出力させる
    return f'''<div class="dialogue-block" style="margin:28px 0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;">
  <!-- 求職者の悩み（左アイコン＋薄グレー吹き出し） -->
  <div style="display:flex;gap:12px;align-items:flex-start;margin-bottom:18px;">
    <div style="width:48px;height:48px;display:flex;align-items:center;justify-content:center;">{seeker_icon}</div>
    <div style="flex:1;background:#f8fafc;border:1px solid #e2e8f0;border-radius:16px;padding:14px 16px;position:relative;box-shadow:0 2px 8px rgba(0,0,0,0.04);">
      <div style="position:absolute;left:-10px;top:18px;width:0;height:0;border:10px solid transparent;border-right-color:#f8fafc;border-left:0;"></div>
      <strong style="color:#475569;font-size:0.85rem;display:block;margin-bottom:4px;">🧑 求職者（20代・転職活動中）</strong>
      <p style="margin:0;color:#1e293b;font-size:0.9rem;line-height:1.7;">【ここに悩み・疑問文をGeminiが記述】</p>
    </div>
  </div>
  <!-- アドバイザーの回答（右アイコン＋薄青枠吹き出し） -->
  <div style="display:flex;gap:12px;align-items:flex-start;flex-direction:row-reverse;">
    <div style="width:48px;height:48px;display:flex;align-items:center;justify-content:center;">{advisor_icon}</div>
    <div style="flex:1;background:#f0f9ff;border:1px solid #bae6fd;border-left:4px solid #1e3a8a;border-radius:16px;padding:14px 16px;position:relative;box-shadow:0 2px 8px rgba(30,58,138,0.06);">
      <div style="position:absolute;right:-10px;top:18px;width:0;height:0;border:10px solid transparent;border-left-color:#f0f9ff;border-right:0;"></div>
      <strong style="color:#1e3a8a;font-size:0.85rem;display:block;margin-bottom:4px;">👨‍💼 福岡キャリア編集部アドバイザー</strong>
      <p style="margin:0;color:#1e293b;font-size:0.9rem;line-height:1.7;">【ここにプロ視点の具体的アドバイスをGeminiが記述】</p>
    </div>
  </div>
</div>'''


def generate_comparison_bar_chart(title: str, items: list[tuple[str, int, str]]) -> str:
    """
    横棒グラフ風ビジュアルバー（CSS幅バー＋数値）を生成。
    items = [(ラベル, パーセント値0-100, 補足テキスト), ...]
    例: [("年収アップ率", 78, "平均+120万円"), ("サポート充実度", 92, "専任担当付き"), ("内定スピード", 65, "最短2週間")]
    """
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
# -------------------------------------------------------------
# 機能1: パターン別アイキャッチ画像の自動生成（インラインSVG＋グラデーションバナー）
# -------------------------------------------------------------
def get_category_pattern(title):
    t_low = title.lower()
    if any(w in t_low for w in ["it", "web", "エンジニア", "プログラミング", "saas", "デジタル", "アプリ"]):
        return "IT・Web", "linear-gradient(135deg, #1e3a8a 0%, #2563eb 100%)", "💻"
    elif any(w in t_low for w in ["20代", "第二新卒", "若手", "新卒", "はじめて", "未経験"]):
        return "20代・第二新卒", "linear-gradient(135deg, #0d9488 0%, #10b981 100%)", "🌱"
    elif any(w in t_low for w in ["未経験", "異業種", "文系", "スキル", "ゼロ"]):
        return "未経験", "linear-gradient(135deg, #d97706 0%, #f59e0b 100%)", "🎯"
    elif any(w in t_low for w in ["年収", "給与", "昇給", "キャリアアップ", "高年収", "マネジメント"]):
        return "年収アップ", "linear-gradient(135deg, #7c3aed 0%, #4f46e5 100%)", "💰"
    else:
        return "福岡エリア総合", "linear-gradient(135deg, #1e3a8a 0%, #16a34a 100%)", "🏢"

def generate_eyecatch_svg(title, is_thumbnail=False):
    cat_name, bg_grad, icon = get_category_pattern(title)
    w = 800 if not is_thumbnail else 300
    h = 420 if not is_thumbnail else 180
    font_size = 28 if not is_thumbnail else 15
    sub_size = 14 if not is_thumbnail else 10
    
    # SVGインライン生成（外部画像ファイル不要・高速表示）
    svg_code = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%" style="border-radius:8px;overflow:hidden;box-shadow:0 2px 4px rgba(0,0,0,0.1);">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1e3a8a" />
      <stop offset="100%" stop-color="#16a34a" />
    </linearGradient>
  </defs>
  <rect width="{w}" height="{h}" fill="#1e3a8a"/>
  <circle cx="{w-50}" cy="-20" r="150" fill="#2563eb" opacity="0.4"/>
  <circle cx="50" cy="{h+30}" r="120" fill="#16a34a" opacity="0.3"/>
  <rect x="16" y="16" width="{w-32}" height="{h-32}" rx="6" fill="rgba(15, 23, 42, 0.75)" stroke="rgba(255,255,255,0.2)" stroke-width="1.5"/>
  <g transform="translate(28, {32 if not is_thumbnail else 20})">
    <rect x="0" y="0" width="{120 if not is_thumbnail else 85}" height="{28 if not is_thumbnail else 22}" rx="4" fill="#16a34a"/>
    <text x="{60 if not is_thumbnail else 42}" y="{18 if not is_thumbnail else 15}" fill="#ffffff" font-family="sans-serif" font-weight="bold" font-size="{sub_size}" text-anchor="middle">{icon} {cat_name}</text>
  </g>
  <foreignObject x="28" y="{65 if not is_thumbnail else 48}" width="{w-56}" height="{h-85}">
    <div xmlns="http://www.w3.org/1999/xhtml" style="color:#ffffff;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;font-weight:bold;font-size:{font_size}px;line-height:1.35;display:display;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;text-shadow:0 2px 4px rgba(0,0,0,0.6);">
      {esc_attr(title)}
    </div>
  </foreignObject>
  <text x="{w-28}" y="{h-18}" fill="#94a3b8" font-family="sans-serif" font-size="{sub_size}" text-anchor="end">福岡キャリアナビ</text>
</svg>'''
    return svg_code

def build_ogp_tags(title, desc, rel_path="", is_article=False):
    sl = chr(47)
    u = f"{SITE_URL}{sl}{rel_path.lstrip(sl)}" if rel_path else f"{SITE_URL}{sl}"
    og_type = "article" if is_article else "website"
    t, d = esc_attr(title), esc_attr(desc[:120])
    return f'<meta property="og:title" content="{t}"><meta property="og:description" content="{d}"><meta property="og:type" content="{og_type}"><meta property="og:url" content="{esc_attr(u)}">'

def build_json_ld(title, date_str, url_str):
    sl = chr(47)
    data = {"@context": f"https:{sl*2}schema.org", "@type": "Article", "headline": title, "datePublished": date_str, "url": url_str}
    js = json.dumps(data, ensure_ascii=False)
    return f'<script type="application{sl}ld+json">{js}<{sl}script>'

def get_related_html(curr_title, curr_path, db, prefix="../"):
    words = [t.lower() for t in TAGS_LIST] + [AREA_NAME.lower(), "面接", "履歴書", "年収", "未経験", "エージェント"]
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

def get_agent_ranking_html(is_article_page=False):
    if not AGENTS:
        return ""
    badge_colors = {1: "#d97706", 2: "#475569", 3: "#b45309"}
    cards = []
    for ag in AGENTS:
        rank = ag.get("rank", 1)
        r_color = badge_colors.get(rank, "#16a34a")
        r_text = f"第{rank}位"
        name = esc_attr(ag.get("name", ""))
        catch = esc_attr(ag.get("catch", ""))
        area_spec = esc_attr(ag.get("area_spec", ""))
        job_count = esc_attr(ag.get("job_count", ""))
        strong = esc_attr(ag.get("strong", ""))
        url = esc_attr(ag.get("url", "#"))
        btn = esc_attr(ag.get("btn", "公式サイトで無料登録 →"))
        
        c = f'''<div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:18px;margin-bottom:16px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
  <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:8px;">
    <span style="background:{r_color};color:#fff;font-weight:bold;font-size:0.8rem;padding:3px 8px;border-radius:4px;">{r_text}</span>
    <h4 style="margin:0;font-size:1.15rem;"><a href="{url}" target="_blank" rel="nofollow sponsored noopener" style="color:#1e3a8a;text-decoration:none;">{name}</a></h4>
  </div>
  <p style="margin:0 0 10px;font-size:0.9rem;color:#0f172a;font-weight:bold;">{catch}</p>
  <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:6px;padding:10px 12px;font-size:0.85rem;line-height:1.6;margin-bottom:12px;">
    <div style="color:#475569;"><strong style="color:#1e293b;">📍 エリア特徴：</strong> {area_spec}</div>
    <div style="color:#475569;"><strong style="color:#1e293b;">💼 求人数：</strong> {job_count}</div>
    <div style="color:#475569;"><strong style="color:#1e293b;">✨ おすすめ強み：</strong> {strong}</div>
  </div>
  <p style="margin:0;text-align:center;">
    <a href="{url}" target="_blank" rel="nofollow sponsored noopener" style="display:inline-block;width:100%;box-sizing:border-box;background:#16a34a;color:#fff;text-decoration:none;font-weight:bold;font-size:0.92rem;padding:10px 16px;border-radius:6px;text-align:center;box-shadow:0 2px 4px rgba(22,163,74,0.2);">{btn}</a>
  </p>
</div>'''
        cards.append(c)
    
    cards_html = "\n".join(cards)
    title_text = f"🏆 {AREA_NAME}でおすすめの転職エージェント比較ランキング"
    return f'''<div class="ad-box agent-ranking-box" style="background:#ffffff;border:2px solid #cbd5e1;border-radius:10px;padding:20px;margin:24px 0;box-shadow:0 4px 6px -1px rgba(0,0,0,0.05);">
  <p style="margin:0 0 8px;font-size:0.75rem;color:#64748b;text-align:right;">※本ページはプロモーションが含まれています（PR）</p>
  <h3 style="margin:0 0 14px;font-size:1.15rem;color:#1e3a8a;border-bottom:2px solid #e2e8f0;padding-bottom:10px;">{title_text}</h3>
  {cards_html}
</div>'''

for a in raw_db:
    if a.get("repo_url") in seen_u or is_dup(a["title"]) or not is_valid_content(a["title"]):
        if os.path.exists(f"docs/{a['path']}"):
            os.remove(f"docs/{a['path']}")
        continue
    seen_u.add(a.get("repo_url", a["title"]))
    seen_t.append(a["title"])
    articles_db.append(a)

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

def get_topics():
    items = []
    past = "\n".join(seen_t[:40]) if seen_t else "なし"
    prompt = (
        f"{AREA_NAME}の転職事情・市場動向・キャリア戦略に精通した転職コンサルタントとして、"
        f"求職者が実際に検索して役立つ転職ノウハウ・業界動向・年収相場・U/Iターン対策の記事テーマを4個考案してください。\n"
        f"【条件】架空の特定企業求人票は作らず、実務的な転職ノウハウや市場解説にすること。\n"
        f"1行1テーマのみ出力（番号不要・解説不要）。\n既存テーマ:\n{past}"
    )
    ideas = ask_gemini(prompt)
    for line in ideas.split("\n"):
        t = line.strip().lstrip("-・0123456789. ")
        if t and not is_dup(t) and is_valid_content(t):
            kw = " ".join([w for w in TAGS_LIST if w.lower() in t.lower()]) or AREA_NAME
            items.append({
                "name": t,
                "desc": f"{AREA_NAME}における転職ノウハウ・キャリア戦略解説：{t}",
                "url": f"index.html?q={quote(kw)}",
                "stars": 80
            })
            seen_t.append(t)
        if len(items) >= 2:
            break
    return items[:2]

def calc_practical_score(title, body):
    text = (title + body).lower()
    h3_cnt = body.count("<h3>")
    ul_cnt = body.count("<ul>")
    tag_cnt = sum(1 for w in TAGS_LIST if w.lower() in text)
    area_cnt = text.count(AREA_NAME.lower()[:2])
    len_score = min(15, len(body) // 300)
    raw = 60 + min(10, h3_cnt * 2) + min(10, ul_cnt * 3) + min(8, tag_cnt * 2) + min(6, area_cnt) + len_score
    return max(70, min(98, raw))

JST = datetime.timezone(datetime.timedelta(hours=9))
now_jst = datetime.datetime.now(JST)
today = now_jst.strftime("%Y-%m-%d")
today_str = today

recent_blob = " ".join([(a.get("title") or "") for a in articles_db[:4]]).lower()
trend_keywords = [w.lower() for w in TAGS_LIST] + ["面接", "履歴書", "職務経歴書", "年収", "内定", "エージェント", "第二新卒", "未経験"]

def rank_key(art):
    try:
        dt = datetime.datetime.strptime(art.get("date", "2026-01-01"), "%Y-%m-%d").replace(tzinfo=JST)
        days = max(0, (now_jst - dt).days)
    except Exception:
        days = 30
    freshness_penalty = min(15, days * 0.4)
    t_low = (art.get("title") or "").lower()
    trend_boost = min(6, sum(2 for w in trend_keywords if w in t_low))
    utility_boost = min(4, sum(2 for w in ["完全ガイド", "徹底比較", "コツ", "対策", "年収", "失敗", "成功"] if w in t_low))
    seed_src = f"{art.get('title', '')}:{today_str}".encode("utf-8")
    daily_jitter = (int(hashlib.md5(seed_src).hexdigest()[:8], 16) % 100) / 100.0
    base_stars = art.get("stars")
    stars_val = base_stars if isinstance(base_stars, (int, float)) and not isinstance(base_stars, bool) else 70
    return stars_val - freshness_penalty + trend_boost + utility_boost + daily_jitter

top5 = sorted(articles_db, key=rank_key, reverse=True)[:5]
art_rank_html = "".join([
    f'<li style="margin-bottom:10px;padding-bottom:8px;border-bottom:1px solid #e2e8f0;">'
    f'<span style="background:#16a34a;color:#fff;font-size:0.75rem;padding:2px 6px;border-radius:4px;margin-right:6px;">{idx}位</span>'
    f'<span style="font-size:0.8rem;color:#b45309;font-weight:bold;">🔥 役立ち度 {a["stars"]}pt</span><br>'
    f'<a href="..{chr(47)}{a["path"]}" style="color:#1e293b;text-decoration:none;font-size:0.88rem;font-weight:bold;">{esc_attr(a["title"])}</a>'
    f'</li>'
    for idx, a in enumerate(top5, 1)
])

art_sidebar_html = f'''<aside class="sidebar" style="width:310px;flex-shrink:0;">
  <div class="widget" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;margin-bottom:20px;text-align:center;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
    <img src="..{chr(47)}logo.png" alt="{esc_attr(SITE_NAME)}" style="width:84px;height:84px;border-radius:50%;border:2px solid #2563eb;object-fit:cover;margin-bottom:10px;">
    <h3 style="margin:0 0 4px;font-size:1.1rem;color:#1e3a8a;">{esc_attr(SITE_NAME)}</h3>
    <p style="margin:0 0 10px;font-size:0.8rem;color:#2563eb;font-weight:bold;">運営：{esc_attr(ADMIN_NAME)}</p>
    <p style="font-size:0.84rem;color:#475569;line-height:1.6;margin:0 0 14px;text-align:left;">{esc_attr(ADMIN_BIO)}</p>
    <a href="..{chr(47)}{DICT_1['html_file']}" style="display:block;background:#2563eb;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;margin-bottom:8px;">{esc_attr(DICT_1['title'])}</a>
    <a href="..{chr(47)}{DICT_2['html_file']}" style="display:block;background:#16a34a;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;">{esc_attr(DICT_2['title'])}</a>
  </div>
  <div class="widget" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
    <h3 style="margin:0 0 14px;font-size:1.05rem;color:#1e3a8a;border-bottom:2px solid #e2e8f0;padding-bottom:8px;">🔥 人気記事ランキング TOP5</h3>
    <ul style="list-style:none;padding:0;margin:0;">{art_rank_html}</ul>
  </div>
</aside>'''

repo_slug = SITE_URL.split("github.io/")[-1].strip("/") if "github.io" in SITE_URL else "tenshoku-repo"
owner_slug = SITE_URL.split(".github.io")[0].split("://")[-1] if "github.io" in SITE_URL else "admin"
giscus_html = f'<div style="margin-top:32px;padding-top:20px;border-top:1px solid #e2e8f0;"><h3 style="font-size:1.1rem;margin-bottom:14px;color:#1e3a8a;">💬 質問・キャリア相談コメント</h3><script src="https://utteranc.es{chr(47)}client.js" repo="{owner_slug}{chr(47)}{repo_slug}" issue-term="pathname" theme="github-light" crossorigin="anonymous" async></script></div>'

for repo in get_topics():
    # -------------------------------------------------------------
    # 機能2: プロンプト強化（CSS図解ステップ・編集部吹き出し・比較表の埋め込み指示）
    # -------------------------------------------------------------
    # -------------------------------------------------------------
    # 機能2・3統合: プロンプト強化（会話吹き出し(D)・SVGバー比較チャート(E) の埋め込み指示を追加）
    # -------------------------------------------------------------
    p_txt = f"あなたは{AREA_NAME}の転職・キャリア支援に精通したベテランキャリアアドバイザー兼テクニカルライターです。\n"
    p_txt += f"テーマ: {repo['name']}\n対象エリア: {AREA_NAME}\n"
    p_txt += "1行目に検索キーワード入り日本語タイトルのみ(<h2>不要)。2行目以降にHTMLタグ(<h2><h3><p><ul><li><blockquote><div>)のみで本文出力(<html><body>```不要)。\n"
    p_txt += "【厳守ルール】\n"
    p_txt += f"1. {AREA_NAME}の地域特性（主要ビジネス街・地元企業の傾向・通勤事情・年収相場など）を織り込んだ具体的で実践的な解説にすること。\n"
    p_txt += "2. 架空の特定企業求人票は絶対に作成しないこと（業界全体の傾向や職種別の対策を解説）。\n"
    p_txt += "3. 非エンジニア・一般求職者が視覚的に理解できるよう、本文中の適切な箇所に以下のカスタムUIパーツを必ずHTML形式（インラインCSS）で自然に挿入してください：\n"
    p_txt += "   (A) CSS図解ステップボックス（転職成功までの3ステップを番号付きカード＋矢印デザインで表現）\n"
    p_txt += "   (B) 福岡キャリア編集部のアドバイス吹き出しUI（ロゴ画像付き）\n"
    p_txt += "   (C) メリット・デメリット比較表（白背景・薄グレー枠線）\n"
    p_txt += "   (D) 人物イラスト付き会話吹き出しUI（必ず1〜2回挿入）：\n"
    p_txt += "       - 左側：悩む求職者（20代・薄グレー吹き出し・SVGアイコン＝丸顔・困り眉）\n"
    p_txt += "       - 右側：福岡キャリア編集部アドバイザー（スーツ・薄青枠吹き出し・SVGアイコン＝ネクタイ・自信の笑顔）\n"
    p_txt += "       会話例：「求職者：未経験からIT転職できるか不安です」「アドバイザー：福岡のWeb系受託開発なら未経験歓迎求人が多く、研修制度も充実しています」\n"
    p_txt += "   (E) 横棒グラフ風ビジュアルバー比較チャート（必ず1箇所挿入・年収アップ率・サポート充実度・内定スピード等をCSS幅バー＋数値で視覚化）\n"
    p_txt += "構成:\n"
    p_txt += f"<h2>① {AREA_NAME}における転職市場の現状と課題</h2>\n"
    p_txt += "<h2>② 転職成功のための重要ポイント・選考対策</h2>\n"
    p_txt += "<h2>③ 転職エージェントを最大限に活用するコツ</h2>\n"
    p_txt += "<h2>④ まとめと次のアクション</h2>\n"
    p_txt += f"最後に <h2>📚 参考情報・転職支援アドバイス</h2> を作り、求職者への実践的なアドバイスを<blockquote>でまとめてください。"

    raw = ask_gemini(p_txt)
    
    # -------------------------------------------------------------
    # 機能1実行: タイトルに基づき Wikimedia から実写写真を取得し、最初の <h2> 直下に挿入
    # -------------------------------------------------------------
    t_line, _, body = raw.partition("\n")
    title = t_line.replace("#", "").strip()
    body = body.replace("```html", "").replace("```", "").strip()
    
    if not is_valid_content(title + body) or "<h2>" not in body:
        continue

    # 検索キーワード決定 → 写真取得
    search_kw = get_search_keyword(title)
    photo_url = fetch_auto_image(search_kw)
    
    if photo_url:
        # 実写写真カード（角丸・キャプション付き）
        photo_html = f'''<div style="margin:20px 0 28px 0;text-align:center;">
  <figure style="margin:0;">
    <img src="{esc_attr(photo_url)}" alt="{esc_attr(title)}" loading="lazy"
         style="width:100%;max-width:800px;height:auto;border-radius:12px;box-shadow:0 4px 16px rgba(0,0,0,0.08);background:#f8fafc;object-fit:cover;aspect-ratio:2/1;">
    <figcaption style="margin-top:8px;font-size:0.82rem;color:#64748b;text-align:center;">
      画像出典: <a href="https://commons.wikimedia.org/" target="_blank" rel="noopener noreferrer" style="color:#2563eb;text-decoration:underline;">Wikimedia Commons</a>（{esc_attr(search_kw)}）
    </figcaption>
  </figure>
</div>'''
    else:
        # フォールバック：プロ品質SVGビジネスイラスト
        photo_html = f'''<div style="margin:20px 0 28px 0;">{generate_fallback_business_svg()}</div>'''

    # 最初の <h2> 直後に写真HTMLを挿入
    h2_pos = body.find("<h2>")
    if h2_pos != -1:
        insert_pos = body.find(">", h2_pos) + 1
        body = body[:insert_pos] + photo_html + body[insert_pos:]

    fname = f"articles/{today}-{len(articles_db)+1}.html"
    ad_block = get_agent_ranking_html(is_article_page=True)
    notice_html = f'<div style="background:#ffffff;border-left:4px solid #d97706;border:1px solid #e2e8f0;padding:12px 16px;margin:20px 0;font-size:0.84rem;color:#475569;line-height:1.6;box-shadow:0 1px 2px rgba(0,0,0,0.03);"><strong>※ 免責・注意事項：</strong>本記事は{AREA_NAME}の公開求人動向・労働市場統計・キャリアノウハウをもとに構成した情報です。各転職エージェントの取扱求人やサービス内容は時期により変動するため、最新情報は必ず各エージェントの公式サイトをご確認ください。</div>'
    
    h_head = f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>{esc_attr(title)} | {esc_attr(SITE_NAME)}</title><link rel="stylesheet" href="..' + chr(47) + 'style.css"></head>'
    og_art = build_ogp_tags(title, repo["desc"], fname, True)
    ld_art = build_json_ld(title, today, f"{SITE_URL}{chr(47)}{fname}")
    h_head = h_head[:-7] + og_art + ld_art + h_head[-7:]
    
    idx_lnk = ".." + chr(47) + "index.html"
    repo["stars"] = calc_practical_score(title, body)
    
    # 記事詳細ページ用アイキャッチ画像バナー（h1タイトルの直下に挿入）
    eyecatch_html = f'<div style="margin:16px 0 24px 0;">{generate_eyecatch_svg(title, False)}</div>'
    
    h_body = f'<body><header><div class="container"><a href="{idx_lnk}" class="logo">{esc_attr(SITE_LOGO)}</a></div></header><div class="container" style="display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;margin-top:24px;"><main class="article-content" style="flex:1;min-width:300px;"><div class="meta" style="color:#64748b;font-size:0.85rem;margin-bottom:12px;">公開日: {today} | 🔥 役立ち度: {repo["stars"]}pt</div><h1 style="color:#1e3a8a;font-size:1.8rem;margin-bottom:14px;line-height:1.3;">{esc_attr(title)}</h1>{eyecatch_html}'
    h_body += f'{body}{ad_block}{notice_html}<div class="back-link" style="margin:24px 0;"><a href="{idx_lnk}" style="color:#2563eb;text-decoration:none;font-weight:bold;">← 転職ノウハウ・記事一覧へ戻る</a></div>{giscus_html}</main>{art_sidebar_html}</div>'
    
    rel_art = get_related_html(title, fname, articles_db, ".." + chr(47))
    h_body = h_body.replace(notice_html, rel_art + notice_html, 1)
    html = h_head + h_body + f'<footer><div class="container">© 2026 {esc_attr(SITE_NAME)}</div></footer></body></html>'
    
    open(f"docs/{fname}", "w", encoding="utf-8").write(html)
    articles_db.insert(0, {"title": title, "date": today, "stars": repo["stars"], "repo_name": AREA_NAME, "repo_url": repo["url"], "path": fname})

json.dump(articles_db, open(DB_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def build_dict(db_file, html_file, page_title, role_desc, init_data, other_file, other_title):
    raw_db = json.load(open(db_file, encoding="utf-8")) if os.path.exists(db_file) else init_data
    db = []
    known = set()

    for x in raw_db:
        term = str(x.get("term", "")).strip()
        cat = str(x.get("cat", "転職実務")).strip()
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
                f"{role_desc}の中から転職希望者に役立つ専門用語を1つ選びJSONのみ出力(```不要)。既存({','.join(list(known)[:25])})除外。"
                f'形式:{{"term":"用語","cat":"分類","kw":"検索語","desc":"80文字程度のわかりやすい解説"}}\n記事タイトル:{art["title"]}'
            )
            cleaned = raw.replace("```json", "").replace("```", "").strip()
            item = json.loads(cleaned)
            term = str(item.get("term", "")).strip()
            cat = str(item.get("cat", "キャリア用語")).strip()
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

    s_end = "<" + chr(47) + "script>"
    d_js = (
        f'<script>'
        f'const gq=document.getElementById("gq"),ol=document.getElementById("olink");'
        f'function df(){{const v=(gq?gq.value:"").toLowerCase().trim();'
        f'document.querySelectorAll(".g-card").forEach(c=>c.style.display=!v||c.innerText.toLowerCase().includes(v)?"":"none");'
        f'if(ol){{ol.style.display=v?"block":"none";'
        f'ol.href="{esc_attr(other_file)}?q="+encodeURIComponent(gq?gq.value:"");'
        f'ol.textContent="🔍 {esc_attr(other_title)} でプラグイン「"+(gq?gq.value:"")+"」を検索する →"}}}}'
        f'if(gq){{gq.oninput=df;}}'
        f'const p=new URLSearchParams(location.search).get("q");'
        f'if(p&&gq){{gq.value=p;df()}}'
        f'{s_end}'
    )

    sl = chr(47)
    og_d = build_ogp_tags(page_title, role_desc, html_file, False)
    h = (
        f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8">'
        f'<meta name="viewport" content="width=device-width, initial-scale=1.0">'
        f'<title>{esc_attr(page_title)} | {esc_attr(SITE_NAME)}</title>{og_d}<link rel="stylesheet" href="style.css"><{sl}head>'
        f'<body><header><div class="container"><a href="index.html" class="logo">{esc_attr(SITE_LOGO)}<{sl}a><{sl}div><{sl}header>'
        f'<main class="container" style="margin-top:24px;"><h1 style="color:#1e3a8a;margin-bottom:10px;">{esc_attr(page_title)}<{sl}h1><p style="color:#475569;margin-bottom:20px;">{esc_attr(role_desc)}<{sl}p>{tabs}{search_box_html}{c_html}<{sl}main>'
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

all_terms = [{"t": x["term"], "d": x["desc"], "u": f"{DICT_1['html_file']}?q=" + quote(x["term"])} for x in g_db] + \
            [{"t": x["term"], "d": x["desc"], "u": f"{DICT_2['html_file']}?q=" + quote(x["term"])} for x in a_db]

top5_idx = sorted(articles_db, key=rank_key, reverse=True)[:5]
rank_html = "".join([
    f'<li style="margin-bottom:10px;padding-bottom:8px;border-bottom:1px solid #e2e8f0;">'
    f'<span style="background:#16a34a;color:#fff;font-size:0.75rem;padding:2px 6px;border-radius:4px;margin-right:6px;">{idx}位</span>'
    f'<span style="font-size:0.8rem;color:#b45309;font-weight:bold;">🔥 役立ち度 {a["stars"]}pt</span><br>'
    f'<a href="{esc_attr(a["path"])}" style="color:#1e293b;text-decoration:none;font-size:0.88rem;font-weight:bold;">{esc_attr(a["title"])}</a></li>'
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
    <h3 style="margin:0 0 14px;font-size:1.05rem;color:#1e3a8a;border-bottom:2px solid #e2e8f0;padding-bottom:8px;">🔥 人気記事ランキング TOP5</h3>
    <ul style="list-style:none;padding:0;margin:0;">{rank_html}</ul>
  </div>
</aside>'''

# -------------------------------------------------------------
# 機能1（続き）: トップページの記事一覧カード（make_card）にコンパクトなサムネイルバッジを追加
# -------------------------------------------------------------
def make_card(i, a):
    b = "".join([f'<span style="background:#f1f5f9;color:#2563eb;border:1px solid #cbd5e1;font-size:0.72rem;padding:1px 7px;border-radius:4px;">{t}</span>' for t in TAGS_LIST if t.lower() in (a["title"] + a.get("repo_name", "")).lower()])
    thumb_svg = generate_eyecatch_svg(a["title"], True)
    return f'''<article class="card" data-s="{a["stars"]}" data-i="{i}" style="background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:16px;margin-bottom:14px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
  <div style="display:flex;gap:16px;align-items:flex-start;flex-wrap:wrap;">
    <div style="width:160px;flex-shrink:0;display:none;@media(min-width:600px){{display:block;}}">
      <a href="{a["path"]}" style="text-decoration:none;">{thumb_svg}</a>
    </div>
    <div style="flex:1;min-width:220px;">
      <div class="meta" style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px;color:#64748b;font-size:0.82rem;"><span>📅 {a["date"]}</span><span style="color:#b45309;font-weight:bold;">🔥 役立ち度 {a["stars"]}pt</span>{b}</div>
      <h2 style="margin:0;font-size:1.12rem;line-height:1.45;"><a href="{a["path"]}" style="color:#1e3a8a;text-decoration:none;font-weight:bold;">{esc_attr(a["title"])}</a></h2>
    </div>
  </div>
</article>'''

cards = "\n".join([make_card(i, a) for i, a in enumerate(articles_db)])
fallback_cards = "\n".join([make_card(i, a) for i, a in enumerate(top5[:3])])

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
    '<button type="button" id="sH" style="background:#f8fafc;color:#334155;border:1px solid #cbd5e1;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;">🔥役立ち度順</button>'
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
    f'<h3 style="margin:0 0 12px;font-size:1rem;color:#1e3a8a;">🔥 代わりに人気の高い注目ノウハウ TOP3</h3>'
    f'<div>{fallback_cards}</div>'
    f'</div>'
    f'</div>'
)

t_json = json.dumps(all_terms, ensure_ascii=False)
s_end = "<" + chr(47) + "script>"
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

sl = chr(47)
top_ranking_html = get_agent_ranking_html(is_article_page=False)

idx_body = (
    f'<body><header><div class="container"><a href="index.html" class="logo">{esc_attr(SITE_LOGO)}</a>'
    f'<p style="margin:6px 0 0;font-size:0.9rem;color:#cbd5e1;">{esc_attr(SITE_DESC)}</p></div></header>'
    f'<div class="container" style="display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;margin-top:24px;">'
    f'<main style="flex:1;min-width:300px;">{ui}{top_ranking_html}{no_res_html}<div id="list">{cards}</div></main>{sidebar_html}</div>'
    f'<footer><div class="container">© 2026 {esc_attr(SITE_NAME)} | <a href="privacy.html" style="color:#94a3b8;">プライバシーポリシー・運営者情報<{sl}a><{sl}div><{sl}footer>{js}<{sl}body><{sl}html>'
)

idx_og = build_ogp_tags(SITE_NAME, SITE_DESC, "", False)
idx_h = (
    f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8">'
    f'<meta name="viewport" content="width=device-width, initial-scale=1.0">'
    f'<title>{esc_attr(SITE_NAME)} | {esc_attr(AREA_NAME)}の転職ノウハウ＆エージェント比較</title>{idx_og}'
    f'<link rel="stylesheet" href="style.css"><{sl}head>'
)

open("docs/index.html", "w", encoding="utf-8").write(idx_h + idx_body)

privacy_title = "プライバシーポリシー・運営者情報"
privacy_og = build_ogp_tags(privacy_title, SITE_DESC, "privacy.html", False)
github_profile_url = f"https://github.com/{owner_slug}"
privacy_html = f'''<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>{esc_attr(privacy_title)} | {esc_attr(SITE_NAME)}</title>{privacy_og}<link rel="stylesheet" href="style.css"></head><body><header><div class="container"><a href="index.html" class="logo">{esc_attr(SITE_LOGO)}</a><p style="margin:6px 0 0;font-size:0.9rem;color:#cbd5e1;">{esc_attr(SITE_DESC)}</p></div></header><main class="container" style="margin-top:24px;"><div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:24px;box-shadow:0 1px 3px rgba(0,0,0,0.05);"><h1 style="color:#1e3a8a;margin:0 0 16px;font-size:1.6rem;">{esc_attr(privacy_title)}</h1><p style="color:#475569;margin:0 0 24px;line-height:1.7;">本サイト「{esc_attr(SITE_NAME)}」における運営者情報、個人情報の取り扱い、広告配信、免責事項および著作権について定めます。</p><section style="margin-bottom:24px;"><h2 style="color:#1e3a8a;font-size:1.2rem;border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin:0 0 12px;">1. 運営者情報</h2><table style="width:100%;border-collapse:collapse;font-size:0.92rem;"><tr><th style="width:180px;text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">サイト名</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;">{esc_attr(SITE_NAME)}</td></tr><tr><th style="text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">サイトURL</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;"><a href="{esc_attr(SITE_URL)}/" style="color:#2563eb;text-decoration:none;">{esc_attr(SITE_URL)}/</a></td></tr><tr><th style="text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">運営者</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;">{esc_attr(ADMIN_NAME)}</td></tr><tr><th style="text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">サイト内容</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;">{esc_attr(SITE_DESC)}</td></tr><tr><th style="text-align:left;background:#f8fafc;border:1px solid #cbd5e1;padding:10px;color:#1e293b;">お問い合わせ</th><td style="border:1px solid #cbd5e1;padding:10px;color:#334155;">ご連絡は <a href="{esc_attr(github_profile_url)}" target="_blank" rel="noopener noreferrer" style="color:#2563eb;text-decoration:none;">GitHubプロフィール（@{esc_attr(owner_slug)}）</a> または各記事下部のコメントフォームよりお願いいたします。</td></tr></table></section><section style="margin-bottom:24px;"><h2 style="color:#1e3a8a;font-size:1.2rem;border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin:0 0 12px;">2. 広告の配信・アフィリエイトプログラムについて</h2><p style="color:#334155;line-height:1.75;margin:0 0 10px;">当サイトは、A8.net、もしもアフィリエイト等の第三者配信アフィリエイトプログラムを利用しています。これらの広告配信事業者は、ユーザーの興味に応じた商品やサービスを表示するため、Cookie（クッキー）を使用することがあります。</p><p style="color:#334155;line-height:1.75;margin:0;">Cookieを無効にする設定や、アフィリエイトプログラムに関する詳細は各ASPおよびブラウザの設定をご確認ください。なお、Cookieによって個人を特定する情報は収集されません。</p></section><section style="margin-bottom:24px;"><h2 style="color:#1e3a8a;font-size:1.2rem;border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin:0 0 12px;">3. 免責事項</h2><p style="color:#334155;line-height:1.75;margin:0 0 10px;">当サイトに掲載する記事・比較情報・用語解説は、公開時点の情報をもとに作成していますが、正確性や完全性を保証するものではありません。特に転職エージェントの取扱求人、対応エリア、サポート体制、キャンペーン等のサービス内容は随時変動するため、お申し込みやご利用の際は必ず各公式サイトにて最新情報をご確認ください。</p><p style="color:#334155;line-height:1.75;margin:0;">当サイトの利用や外部リンク先での取引・契約等によって生じたいかなる損害についても、運営者は一切の責任を負いかねます。</p></section><section style="margin-bottom:8px;"><h2 style="color:#1e3a8a;font-size:1.2rem;border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin:0 0 12px;">4. 著作権・リンクについて</h2><p style="color:#334155;line-height:1.75;margin:0 0 10px;">当サイトに掲載されている文章、SVGバナー、構成その他のコンテンツの著作権は、{esc_attr(SITE_NAME)}（運営：{esc_attr(ADMIN_NAME)}）または正当な権利を有する第三者に帰属します。法的に認められる引用の範囲を超えて無断転載・複製・再配布することを禁じます。</p><p style="color:#334155;line-height:1.75;margin:0;">当サイトへのリンクは原則として自由ですが、公序良俗に反するサイトやインラインフレーム等による表示はお控えください。</p></section><div style="margin-top:24px;"><a href="index.html" style="color:#2563eb;text-decoration:none;font-weight:bold;">← トップページへ戻る</a></div></div></main><footer><div class="container">© 2026 {esc_attr(SITE_NAME)} | <a href="privacy.html" style="color:#94a3b8;">プライバシーポリシー・運営者情報</a></div></footer></body></html>'''
open("docs/privacy.html", "w", encoding="utf-8").write(privacy_html)

urls = [
    f"<url><loc>{SITE_URL}/</loc></url>",
    f"<url><loc>{SITE_URL}/privacy.html</loc></url>",
    f"<url><loc>{SITE_URL}/{DICT_1['html_file']}</loc></url>",
    f"<url><loc>{SITE_URL}/{DICT_2['html_file']}</loc></url>",
] + [f"<url><loc>{SITE_URL}/{a['path']}</loc></url>" for a in articles_db]
sm_u = "http:" + sl*2 + "www." + "sitemaps.org" + sl + "schemas" + sl + "sitemap" + sl + "0.9"
open("docs/sitemap.xml", "w", encoding="utf-8").write(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="{sm_u}">' + "".join(urls) + "</urlset>")
