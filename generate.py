import os, time, re, json, difflib, random, datetime, urllib.request, hashlib
from urllib.parse import quote
from google import genai
from google.genai import types

# --- 1. config.json の読み込みと設定初期化 ---
CONFIG_FILE = "config.json"
if not os.path.exists(CONFIG_FILE):
    raise FileNotFoundError("config.json が見つかりません。同一ディレクトリに配置してください。")

with open(CONFIG_FILE, "r", encoding="utf-8") as f:
    config = json.load(f)

SITE_URL = config.get("site_url", "https://yuskenov-cmd.github.io/fukuoka-tenshoku").rstrip("/")
SITE_NAME = config.get("site_name", "福岡転職エージェント比較ナビ")
SITE_LOGO = config.get("site_logo", "🏢 福岡転職ナビ")
SITE_DESC = config.get("site_desc", "福岡エリアに特化した転職エージェント比較＆転職ノウハウ解説メディア")
AREA_NAME = config.get("area_name", "福岡県（博多・天神エリア）")
ADMIN_NAME = config.get("admin_name", "福岡キャリア研究会")
ADMIN_BIO = config.get("admin_bio", "福岡・九州エリアの転職市場・求人動向・U/Iターン事情を専門にリサーチするキャリアメディア編集部。")
TAGS_LIST = config.get("tags", ["IT・Web", "第二新卒", "年収アップ", "未経験", "U・Iターン"])
DICT_1 = config.get("dict_1", {
    "db_file": "glossary_db.json",
    "html_file": "glossary.html",
    "title": "📋 転職活動・キャリア用語辞典",
    "desc": "職務経歴書、面接対策、選考フロー、内定承諾・条件交渉などの転職基本用語",
    "init_data": [{"term": "職務経歴書", "cat": "書類選考", "kw": "職務経歴書", "desc": "これまでの業務経験やスキル、実績を具体的にまとめた重要書類。"}]
})
DICT_2 = config.get("dict_2", {
    "db_file": "ai_dict_db.json",
    "html_file": "ai-dict.html",
    "title": "📊 雇用・労働市場用語辞典",
    "desc": "有効求人倍率、みなし残業、裁量労働制などの労働法規・市場動向用語",
    "init_data": [{"term": "有効求人倍率", "cat": "市場動向", "kw": "求人倍率", "desc": "求職者1人に対して何件の求人があるかを示す指標。景気や求人動向を把握するのに役立つ。"}]
})
AGENTS = config.get("agents", [])

# Gemini クライアント初期化
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(timeout=120000))
os.makedirs("docs/articles", exist_ok=True)
DB_FILE = "articles_db.json"

raw_db = json.load(open(DB_FILE, encoding="utf-8")) if os.path.exists(DB_FILE) else []
articles_db, seen_t, seen_u = [], [], set()

def is_dup(t):
    return any(difflib.SequenceMatcher(None, t.lower(), x.lower()).ratio() > 0.52 for x in seen_t)

# 転職メディア向けNGワード（金融・医療・アパレル等は職種・業界として自然なため除外）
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

def build_ogp_tags(title, desc, rel_path="", is_article=False):
    sl = chr(47)
    u = f"{SITE_URL}{sl}{rel_path.lstrip(sl)}" if rel_path else f"{SITE_URL}{sl}"
    og_type = "article" if is_article else "website"
    t, d = esc_attr(title), esc_attr(desc[:120])
    tags = [
        f'<meta property="og:title" content="{t}">',
        f'<meta property="og:description" content="{d}">',
        f'<meta property="og:type" content="{og_type}">',
        f'<meta property="og:url" content="{esc_attr(u)}">',
    ]
    return "".join(tags)

def build_json_ld(title, date_str, url_str):
    sl = chr(47)
    data = {"@context": f"https:{sl*2}schema.org", "@type": "Article"}
    data.update({"headline": title, "datePublished": date_str, "url": url_str})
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
        f'<li style="margin-bottom:8px;"><a href="{prefix}{x["path"]}" style="color:#58a6ff;text-decoration:none;">{esc_attr(x["title"])}</a></li>'
        for x in picks
    ])
    return f'<div style="background:#161b22;border:1px solid #30363d;border-radius:8px;padding:16px;margin:20px 0;"><h3 style="margin:0 0 10px;font-size:1rem;color:#f0f6fc;">🔗 関連記事</h3><ul style="margin:0;padding-left:18px;">{lis}</ul></div>'

# --- 2. 転職エージェント比較ランキングHTML生成関数 ---
def get_agent_ranking_html(is_article_page=False):
    if not AGENTS:
        return ""
    
    badge_colors = {1: "#d29922", 2: "#8b949e", 3: "#b08800"}
    cards = []
    for ag in AGENTS:
        rank = ag.get("rank", 1)
        r_color = badge_colors.get(rank, "#238636")
        r_text = f"第{rank}位"
        name = esc_attr(ag.get("name", ""))
        catch = esc_attr(ag.get("catch", ""))
        area_spec = esc_attr(ag.get("area_spec", ""))
        job_count = esc_attr(ag.get("job_count", ""))
        strong = esc_attr(ag.get("strong", ""))
        url = esc_attr(ag.get("url", "#"))
        btn = esc_attr(ag.get("btn", "公式サイトで無料登録 →"))
        
        c = f'''<div style="background:#161b22;border:1px solid #30363d;border-radius:8px;padding:18px;margin-bottom:16px;">
  <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:8px;">
    <span style="background:{r_color};color:#fff;font-weight:bold;font-size:0.8rem;padding:3px 8px;border-radius:4px;">{r_text}</span>
    <h4 style="margin:0;font-size:1.15rem;color:#f0f6fc;"><a href="{url}" target="_blank" rel="nofollow sponsored noopener" style="color:#58a6ff;text-decoration:none;">{name}</a></h4>
  </div>
  <p style="margin:0 0 10px;font-size:0.9rem;color:#e6edf3;font-weight:bold;">{catch}</p>
  <div style="background:#0d1117;border:1px solid #21262d;border-radius:6px;padding:10px 12px;font-size:0.85rem;line-height:1.6;margin-bottom:12px;">
    <div style="color:#8b949e;"><strong style="color:#c9d1d9;">📍 エリア特徴：</strong> {area_spec}</div>
    <div style="color:#8b949e;"><strong style="color:#c9d1d9;">💼 求人数：</strong> {job_count}</div>
    <div style="color:#8b949e;"><strong style="color:#c9d1d9;">✨ おすすめ強み：</strong> {strong}</div>
  </div>
  <p style="margin:0;text-align:center;">
    <a href="{url}" target="_blank" rel="nofollow sponsored noopener" style="display:inline-block;width:100%;box-sizing:border-box;background:#238636;color:#fff;text-decoration:none;font-weight:bold;font-size:0.92rem;padding:10px 16px;border-radius:6px;text-align:center;box-shadow:0 2px 4px rgba(0,0,0,0.3);">{btn}</a>
  </p>
</div>'''
        cards.append(c)
    
    cards_html = "\n".join(cards)
    title_text = f"🏆 {AREA_NAME}でおすすめの転職エージェント比較ランキング"
    return f'''<div class="ad-box agent-ranking-box" style="background:#0d1117;border:2px solid #30363d;border-radius:10px;padding:20px;margin:24px 0;">
  <p style="margin:0 0 8px;font-size:0.75rem;color:#8b949e;text-align:right;">※本ページはプロモーションが含まれています（PR）</p>
  <h3 style="margin:0 0 14px;font-size:1.15rem;color:#f0f6fc;border-bottom:1px solid #30363d;padding-bottom:10px;">{title_text}</h3>
  {cards_html}
</div>'''

# 既存DBクリーンアップ
for a in raw_db:
    if a.get("repo_url") in seen_u or is_dup(a["title"]) or not is_valid_content(a["title"]):
        if os.path.exists(f"docs/{a['path']}"):
            os.remove(f"docs/{a['path']}")
        continue
    seen_u.add(a.get("repo_url", a["title"]))
    seen_t.append(a["title"])
    articles_db.append(a)

# 既存個別記事の比較ランキングHTML枠を最新化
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
                print(f"[{m}] 空レスポンス")
            except Exception as e:
                err_str = str(e)
                print(f"[{m}] 失敗:", err_str[:100])
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    hit_429 = True
        if attempt < max_retries - 1:
            time.sleep(15 * (attempt + 1) if hit_429 else 3)
    raise RuntimeError("AI生成エラー")

# --- 4. get_topics() エリア特化転職記事テーマ考案 ---
def get_topics():
    items = []
    past = "\n".join(seen_t[:40]) if seen_t else "なし"
    prompt = (
        f"{AREA_NAME}の転職事情・市場動向・キャリア戦略に精通した転職コンサルタントとして、"
        f"求職者が実際に検索して役立つ転職ノウハウ・業界動向・年収相場・U/Iターン対策の記事テーマを4個考案してください。\n"
        f"【条件】架空の個別求人票（特定企業の募集要項）は作らず、実務的な転職ノウハウや市場解説にすること。\n"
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
    f'<li style="margin-bottom:10px;padding-bottom:8px;border-bottom:1px solid #30363d;">'
    f'<span style="background:#238636;color:#fff;font-size:0.75rem;padding:2px 6px;border-radius:4px;margin-right:6px;">{idx}位</span>'
    f'<span style="font-size:0.8rem;color:#ff7b72;">🔥 役立ち度 {a["stars"]}pt</span><br>'
    f'<a href="..{chr(47)}{a["path"]}" style="color:#c9d1d9;text-decoration:none;font-size:0.88rem;font-weight:bold;">{esc_attr(a["title"])}</a>'
    f'</li>'
    for idx, a in enumerate(top5, 1)
])

# サイドバー（記事ページ用 prefix: ../）
art_sidebar_html = f'''<aside class="sidebar" style="width:310px;flex-shrink:0;">
  <div class="widget" style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:20px;margin-bottom:20px;text-align:center;">
    <img src="..{chr(47)}avatar.png" alt="{esc_attr(SITE_NAME)}" style="width:84px;height:84px;border-radius:50%;border:2px solid #58a6ff;object-fit:cover;margin-bottom:10px;">
    <h3 style="margin:0 0 4px;font-size:1.1rem;color:#f0f6fc;">{esc_attr(SITE_NAME)}</h3>
    <p style="margin:0 0 10px;font-size:0.8rem;color:#58a6ff;font-weight:bold;">運営：{esc_attr(ADMIN_NAME)}</p>
    <p style="font-size:0.84rem;color:#8b949e;line-height:1.6;margin:0 0 14px;text-align:left;">{esc_attr(ADMIN_BIO)}</p>
    <a href="..{chr(47)}{DICT_1['html_file']}" style="display:block;background:#1f6feb;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;margin-bottom:8px;">{esc_attr(DICT_1['title'])}</a>
    <a href="..{chr(47)}{DICT_2['html_file']}" style="display:block;background:#238636;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;">{esc_attr(DICT_2['title'])}</a>
  </div>
  <div class="widget" style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:20px;">
    <h3 style="margin:0 0 14px;font-size:1.05rem;color:#f0f6fc;border-bottom:1px solid #30363d;padding-bottom:8px;">🔥 人気記事ランキング TOP5</h3>
    <ul style="list-style:none;padding:0;margin:0;">{art_rank_html}</ul>
  </div>
</aside>'''

repo_slug = SITE_URL.split("github.io/")[-1].strip("/") if "github.io" in SITE_URL else "tenshoku-repo"
owner_slug = SITE_URL.split(".github.io")[0].split("://")[-1] if "github.io" in SITE_URL else "admin"
giscus_html = f'<div style="margin-top:32px;padding-top:20px;border-top:1px solid #30363d;"><h3 style="font-size:1.1rem;margin-bottom:14px;color:#f0f6fc;">💬 質問・キャリア相談コメント</h3><script src="https://utteranc.es{chr(47)}client.js" repo="{owner_slug}{chr(47)}{repo_slug}" issue-term="pathname" theme="github-dark" crossorigin="anonymous" async></script></div>'

# --- 記事本文生成ループ ---
for repo in get_topics():
    p_txt = f"あなたは{AREA_NAME}の転職・キャリア支援に精通したベテランキャリアアドバイザー兼テクニカルライターです。\n"
    p_txt += f"テーマ: {repo['name']}\n対象エリア: {AREA_NAME}\n"
    p_txt += "1行目に検索キーワード入り日本語タイトルのみ(<h2>不要)。2行目以降にHTMLタグ(<h2><h3><p><ul><li><blockquote><div>)のみで本文出力(<html><body>```不要)。\n"
    p_txt += "【厳守ルール】\n"
    p_txt += f"1. {AREA_NAME}の地域特性（主要ビジネス街・地元企業の傾向・通勤事情・年収相場など）を織り込んだ具体的で実践的な解説にすること。\n"
    p_txt += "2. 架空の特定企業求人票は絶対に作成しないこと（業界全体の傾向や職種別の対策を解説）。\n"
    p_txt += "3. Mermaid図解は不要。テキストとリスト・引用で分かりやすく構造化すること。\n"
    p_txt += "構成:\n"
    p_txt += f"<h2>① {AREA_NAME}における転職市場の現状と課題</h2>\n"
    p_txt += "<h2>② 転職成功のための重要ポイント・選考対策</h2>\n"
    p_txt += "<h2>③ 転職エージェントを最大限に活用するコツ</h2>\n"
    p_txt += "<h2>④ まとめと次のアクション</h2>\n"
    p_txt += f"最後に <h2>📚 参考情報・転職支援アドバイス</h2> を作り、求職者への実践的なアドバイスを<blockquote>でまとめてください。"

    raw = ask_gemini(p_txt)
    t_line, _, body = raw.partition("\n")
    title = t_line.replace("#", "").strip()
    body = body.replace("```html", "").replace("```", "").strip()
    
    # 品質ゲート（Mermaid必須条件は外し、<h2>有無とNGワードをチェック）
    if not is_valid_content(title + body) or "<h2>" not in body:
        continue

    fname = f"articles/{today}-{len(articles_db)+1}.html"
    ad_block = get_agent_ranking_html(is_article_page=True)
    notice_html = f'<div style="background:#161b22;border-left:4px solid #d29922;padding:12px 16px;margin:20px 0;font-size:0.84rem;color:#8b949e;line-height:1.6;"><strong>※ 免責・注意事項：</strong>本記事は{AREA_NAME}の公開求人動向・労働市場統計・キャリアノウハウをもとに構成した情報です。各転職エージェントの取扱求人やサービス内容は時期により変動するため、最新情報は必ず各エージェントの公式サイトをご確認ください。</div>'
    
    h_head = f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>{esc_attr(title)} | {esc_attr(SITE_NAME)}</title><link rel="stylesheet" href="..' + chr(47) + 'style.css"></head>'
    og_art = build_ogp_tags(title, repo["desc"], fname, True)
    ld_art = build_json_ld(title, today, f"{SITE_URL}{chr(47)}{fname}")
    h_head = h_head[:-7] + og_art + ld_art + h_head[-7:]
    
    idx_lnk = ".." + chr(47) + "index.html"
    repo["stars"] = calc_practical_score(title, body)
    
    h_body = f'<body><header><div class="container"><a href="{idx_lnk}" class="logo">{esc_attr(SITE_LOGO)}</a></div></header><div class="container" style="display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;margin-top:24px;"><main class="article-content" style="flex:1;min-width:300px;"><div class="meta">公開日: {today} | 🔥 役立ち度: {repo["stars"]}pt</div><h1>{esc_attr(title)}</h1>'
    h_body += f'{body}{ad_block}{notice_html}<div class="back-link"><a href="{idx_lnk}">← 転職ノウハウ・記事一覧へ戻る</a></div>{giscus_html}</main>{art_sidebar_html}</div>'
    
    rel_art = get_related_html(title, fname, articles_db, ".." + chr(47))
    h_body = h_body.replace(notice_html, rel_art + notice_html, 1)
    html = h_head + h_body + f'<footer><div class="container">© 2026 {esc_attr(SITE_NAME)}</div></footer></body></html>'
    
    open(f"docs/{fname}", "w", encoding="utf-8").write(html)
    articles_db.insert(0, {"title": title, "date": today, "stars": repo["stars"], "repo_name": AREA_NAME, "repo_url": repo["url"], "path": fname})

json.dump(articles_db, open(DB_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

# --- 5. 用語辞典ビルド関数（dict_1 / dict_2） ---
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
        f'<div class="g-card" style="background:#161b22;border:1px solid #30363d;border-radius:8px;padding:16px;margin-bottom:14px;">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px;">'
        f'<a href="index.html?q={quote(x["kw"])}" style="color:#58a6ff;font-weight:bold;text-decoration:none;font-size:1.02rem;" title="「{esc_attr(x["kw"])}」の記事を検索">{esc_attr(x["term"])}</a>'
        f'<span style="background:#21262d;color:#8b949e;font-size:0.75rem;padding:2px 8px;border-radius:10px;">{esc_attr(x["cat"])}</span>'
        f'</div>'
        f'<p style="margin:0 0 8px;color:#c9d1d9;font-size:0.9rem;">{esc_attr(x["desc"])}</p>'
        f'<a href="index.html?q={quote(x["kw"])}" style="font-size:0.82rem;color:#58a6ff;text-decoration:none;">🔍 「{esc_attr(x["kw"])}」の関連ノウハウを見る →</a>'
        f'</div>'
        for x in reversed(db)
    ])

    search_box_html = (
        '<div style="margin-bottom:16px;">'
        '<input id="gq" type="text" placeholder="用語・解説・カテゴリで絞り込み..." '
        'style="width:100%;box-sizing:border-box;padding:10px 12px;border-radius:6px;border:1px solid #30363d;background:#0d1117;color:#f0f6fc;font-size:0.95rem;">'
        f'<a id="olink" href="{esc_attr(other_file)}" style="display:none;margin-top:8px;font-size:0.85rem;color:#58a6ff;text-decoration:none;"></a>'
        '</div>'
    )

    tabs = (
        f'<div style="display:flex;gap:8px;margin-bottom:14px;flex-wrap:wrap;">'
        f'<span style="background:#1f6feb;color:#fff;padding:6px 12px;border-radius:6px;font-size:0.85rem;font-weight:bold;">表示中: {esc_attr(page_title)}</span>'
        f'<a href="{esc_attr(other_file)}" style="background:#21262d;color:#58a6ff;border:1px solid #30363d;padding:6px 12px;border-radius:6px;font-size:0.85rem;text-decoration:none;">⇄ {esc_attr(other_title)}へ切替</a>'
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
        f'ol.textContent="🔍 {esc_attr(other_title)} で「"+(gq?gq.value:"")+"」を検索する →"}}}}'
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
        f'<main class="container" style="margin-top:24px;"><h1>{esc_attr(page_title)}<{sl}h1><p style="color:#8b949e;">{esc_attr(role_desc)}<{sl}p>{tabs}{search_box_html}{c_html}<{sl}main>'
        f'<footer><div class="container">© 2026 {esc_attr(SITE_NAME)} | <a href="privacy.html" style="color:#8b949e;">プライバシーポリシー・運営者情報<{sl}a><{sl}div><{sl}footer>{d_js}<{sl}body><{sl}html>'
    )
    open(f"docs/{html_file}", "w", encoding="utf-8").write(h)
    return db

# 2大辞典の自動生成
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

# --- トップページ（index.html）構築 ---
top5_idx = sorted(articles_db, key=rank_key, reverse=True)[:5]
rank_html = "".join([
    f'<li style="margin-bottom:10px;padding-bottom:8px;border-bottom:1px solid #30363d;">'
    f'<span style="background:#238636;color:#fff;font-size:0.75rem;padding:2px 6px;border-radius:4px;margin-right:6px;">{idx}位</span>'
    f'<span style="font-size:0.8rem;color:#ff7b72;">🔥 役立ち度 {a["stars"]}pt</span><br>'
    f'<a href="{esc_attr(a["path"])}" style="color:#c9d1d9;text-decoration:none;font-size:0.88rem;font-weight:bold;">{esc_attr(a["title"])}</a></li>'
    for idx, a in enumerate(top5_idx, 1)
])

sidebar_html = f'''<aside class="sidebar" style="width:310px;flex-shrink:0;">
  <div class="widget" style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:20px;margin-bottom:20px;text-align:center;">
    <img src="avatar.png" alt="{esc_attr(SITE_NAME)}" style="width:84px;height:84px;border-radius:50%;border:2px solid #58a6ff;object-fit:cover;margin-bottom:10px;">
    <h3 style="margin:0 0 4px;font-size:1.1rem;color:#f0f6fc;">{esc_attr(SITE_NAME)}</h3>
    <p style="margin:0 0 10px;font-size:0.8rem;color:#58a6ff;font-weight:bold;">運営：{esc_attr(ADMIN_NAME)}</p>
    <p style="font-size:0.84rem;color:#8b949e;line-height:1.6;margin:0 0 14px;text-align:left;">{esc_attr(ADMIN_BIO)}</p>
    <a href="{DICT_1['html_file']}" style="display:block;background:#1f6feb;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;margin-bottom:8px;">{esc_attr(DICT_1['title'])}</a>
    <a href="{DICT_2['html_file']}" style="display:block;background:#238636;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;">{esc_attr(DICT_2['title'])}</a>
  </div>
  <div class="widget" style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:20px;">
    <h3 style="margin:0 0 14px;font-size:1.05rem;color:#f0f6fc;border-bottom:1px solid #30363d;padding-bottom:8px;">🔥 人気記事ランキング TOP5</h3>
    <ul style="list-style:none;padding:0;margin:0;">{rank_html}</ul>
  </div>
</aside>'''

def make_card(i, a):
    b = "".join([f'<span style="background:#21262d;color:#58a6ff;border:1px solid #30363d;font-size:0.72rem;padding:1px 7px;border-radius:4px;">{t}</span>' for t in TAGS_LIST if t.lower() in (a["title"] + a.get("repo_name", "")).lower()])
    return f'<article class="card" data-s="{a["stars"]}" data-i="{i}"><div class="meta" style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px;"><span>📅 {a["date"]}</span><span style="color:#ff7b72;font-weight:bold;">🔥 役立ち度 {a["stars"]}pt</span>{b}</div><h2 style="margin:0;font-size:1.12rem;line-height:1.45;"><a href="{a["path"]}">{esc_attr(a["title"])}</a></h2></article>'

cards = "\n".join([make_card(i, a) for i, a in enumerate(articles_db)])
fallback_cards = "\n".join([make_card(i, a) for i, a in enumerate(top5[:3])])

# タグボタンスクリプト
tag_btns_html = "".join([
    f'<button type="button" class="tb" data-t="{esc_attr(t)}" style="background:#21262d;color:#c9d1d9;border:1px solid #30363d;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;">{esc_attr(t)}</button>'
    for t in TAGS_LIST
])

ui = (
    '<div style="background:#161b22;padding:16px;border-radius:10px;border:1px solid #30363d;margin-bottom:20px;">'
    f'<input id="q" autocomplete="off" placeholder="🔍 記事＆2大用語辞典を横断検索 ({", ".join(TAGS_LIST[:3])}...)" style="width:100%;box-sizing:border-box;padding:10px;background:#0d1117;color:#f0f6fc;border:1px solid #30363d;border-radius:6px;margin-bottom:10px;">'
    '<div id="dhit" style="display:none;margin-bottom:10px;"></div>'
    '<div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:space-between;align-items:center;">'
    '<div style="display:flex;flex-wrap:wrap;gap:6px;">'
    '<button type="button" class="tb" data-t="" style="background:#1f6feb;color:#fff;border:1px solid #1f6feb;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;font-weight:bold;">すべて</button>'
    f'{tag_btns_html}'
    '</div>'
    '<div style="display:flex;align-items:center;gap:6px;">'
    '<span id="cnt" style="font-size:0.85rem;color:#8b949e;margin-right:4px;"></span>'
    '<button type="button" id="sN" style="background:#1f6feb;color:#fff;border:1px solid #1f6feb;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;font-weight:bold;">新着順</button>'
    '<button type="button" id="sH" style="background:#21262d;color:#c9d1d9;border:1px solid #30363d;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;">🔥役立ち度順</button>'
    '</div>'
    '</div></div>'
)

no_res_html = (
    f'<div id="nores" style="display:none;background:#161b22;border:1px solid #30363d;border-radius:10px;padding:20px;margin-bottom:20px;">'
    f'<p style="margin:0 0 10px;color:#f0f6fc;font-weight:bold;">🔍 「<span id="qword" style="color:#58a6ff;"></span>」に完全一致するノウハウは見つかりませんでした。</p>'
    f'<button type="button" id="clrBtn" style="background:#21262d;color:#58a6ff;border:1px solid #30363d;padding:6px 12px;border-radius:6px;cursor:pointer;font-size:0.85rem;margin-bottom:16px;">✕ 検索をクリアして全記事を表示</button>'
    f'<div id="nearBox" style="display:none;border-top:1px solid #30363d;padding-top:16px;margin-bottom:16px;">'
    f'<h3 style="margin:0 0 12px;font-size:1rem;color:#58a6ff;">💡 もしかしてこちらの記事？（関連・近い記事）</h3>'
    f'<div id="nearList"></div>'
    f'</div>'
    f'<div id="popBox" style="border-top:1px solid #30363d;padding-top:16px;">'
    f'<h3 style="margin:0 0 12px;font-size:1rem;color:#f0f6fc;">🔥 代わりに人気の高い注目ノウハウ TOP3</h3>'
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
    f'function setBtn(el,on){{el.style.background=on?"#1f6feb":"#21262d";el.style.color=on?"#fff":"#c9d1d9";el.style.borderColor=on?"#1f6feb":"#30363d";el.style.fontWeight=on?"bold":"normal"}}'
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
    f'dh.innerHTML=hs.map(x=>`<a href="${{x.u}}" style="display:block;background:#0d1117;border-left:3px solid #58a6ff;padding:8px 10px;margin-bottom:6px;border-radius:4px;text-decoration:none;"><strong style="color:#58a6ff;font-size:0.85rem;">📖 用語解説: ${{x.t}}</strong><div style="color:#8b949e;font-size:0.8rem;">${{x.d}}</div></a>`).join("")}}'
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
    f'<p style="margin:6px 0 0;font-size:0.9rem;color:#8b949e;">{esc_attr(SITE_DESC)}</p></div></header>'
    f'<div class="container" style="display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;margin-top:24px;">'
    f'<main style="flex:1;min-width:300px;">{ui}{top_ranking_html}{no_res_html}<div id="list">{cards}</div></main>{sidebar_html}</div>'
    f'<footer><div class="container">© 2026 {esc_attr(SITE_NAME)} | <a href="privacy.html" style="color:#8b949e;">プライバシーポリシー・運営者情報<{sl}a><{sl}div><{sl}footer>{js}<{sl}body><{sl}html>'
)

idx_og = build_ogp_tags(SITE_NAME, SITE_DESC, "", False)
idx_h = (
    f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8">'
    f'<meta name="viewport" content="width=device-width, initial-scale=1.0">'
    f'<title>{esc_attr(SITE_NAME)} | {esc_attr(AREA_NAME)}の転職ノウハウ＆エージェント比較</title>{idx_og}'
    f'<link rel="stylesheet" href="style.css"><{sl}head>'
)

open("docs/index.html", "w", encoding="utf-8").write(idx_h + idx_body)

# --- sitemap.xml 出力 ---
urls = [
    f"<url><loc>{SITE_URL}/</loc></url>",
    f"<url><loc>{SITE_URL}/privacy.html</loc></url>",
    f"<url><loc>{SITE_URL}/{DICT_1['html_file']}</loc></url>",
    f"<url><loc>{SITE_URL}/{DICT_2['html_file']}</loc></url>",
] + [f"<url><loc>{SITE_URL}/{a['path']}</loc></url>" for a in articles_db]
sm_u = "http:" + sl*2 + "www." + "sitemaps.org" + sl + "schemas" + sl + "sitemap" + sl + "0.9"
open("docs/sitemap.xml", "w", encoding="utf-8").write(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="{sm_u}">' + "".join(urls) + "</urlset>")
