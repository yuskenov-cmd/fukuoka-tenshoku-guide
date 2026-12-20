import os, time, re, json, difflib, random, datetime, urllib.request, xml.etree.ElementTree as ET
from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(timeout=120000))
SITE_URL = "https://yuskenov-cmd.github.io/ai-agent-recipe"
os.makedirs("docs/articles", exist_ok=True)
DB_FILE = "articles_db.json"

raw_db = json.load(open(DB_FILE, encoding="utf-8")) if os.path.exists(DB_FILE) else []
articles_db, seen_t, seen_u = [], [], set()
def is_dup(t):
    return any(difflib.SequenceMatcher(None, t.lower(), x.lower()).ratio() > 0.52 for x in seen_t)

NG_WORDS = [
    "宇宙", "デブリ", "衛星", "発電所", "原子力", "クリーンルーム", "半導体製造",
    "手術", "臨床試験", "スマートシティ", "交通信号", "都市ガス", "港湾", "クレーン",
    "軌道制御", "農業", "土壌", "スマートグリッド", "蓄電池", "物流配送", "トラック配車",
    "金融取引", "反社", "アパレル", "テキスタイル", "医療", "電子カルテ", "薬事", "プラント",
    "健康", "治療", "診断", "医薬品"
]

def is_valid_content(text):
    if not text:
        return True
    t = str(text).lower()
    return not any(word.lower() in t for word in NG_WORDS)

def esc_attr(s):
    return str(s).replace("&", "&amp;").replace('"', "&quot;")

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
    data = {"@context": f"https:{sl*2}schema.org", "@type": "TechArticle"}
    data.update({"headline": title, "datePublished": date_str, "url": url_str})
    js = json.dumps(data, ensure_ascii=False)
    return f'<script type="application{sl}ld+json">{js}<{sl}script>'
def get_related_html(curr_title, curr_path, db, prefix="../"):
    words = ["n8n", "mcp", "dify", "gemini", "claude", "webhook", "rag"]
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
    return f'<div style="background:#161b22;border:1px solid #30363d;border-radius:8px;padding:16px;margin:20px 0;"><h3 style="margin:0 0 10px;font-size:1rem;">🔗 関連記事</h3><ul style="margin:0;padding-left:18px;">{lis}</ul></div>'

for a in raw_db:
    if a["repo_url"] in seen_u or is_dup(a["title"]) or not is_valid_content(a["title"]):
        if os.path.exists(f"docs/{a['path']}"): os.remove(f"docs/{a['path']}")
        continue
    seen_u.add(a["repo_url"])
    if "github.com" + chr(47) + "search?q=" in a["repo_url"]:
        a["repo_url"] = "https:" + chr(47)*2 + "github.com" + chr(47) + "search?q=" + urllib.request.quote(" ".join([w for w in ["n8n", "MCP", "Dify", "Gemini", "Claude"] if w.lower() in a["title"].lower()]) or "AI agent")    
        if os.path.exists(f"docs/{a['path']}"):
            ht = open(f"docs/{a['path']}", encoding="utf-8").read()
            open(f"docs/{a['path']}", "w", encoding="utf-8").write(re.sub(r'github\.com/search\?q=[^"]+', a["repo_url"].split("://")[1], ht))
    seen_t.append(a["title"])
    articles_db.append(a)
existing_urls = seen_u
existing_titles = seen_t
def get_ad_html(choice, topic=""):
    return ""

    t = topic.lower()
    if "n8n" in t or "webhook" in t:
        hook = "このn8nワークフローやWebhook連携をPCを閉じたまま24時間自動稼働させるには、常時起動の専用サーバーが必須です。"
    elif "mcp" in t or "claude" in t:
        hook = "MCPサーバーや自律型AIエージェントをローカルPCの負荷なく安定稼働させるなら、高速VPS環境の導入が最適です。"
    elif "dify" in t:
        hook = "Difyの社内ナレッジボットやAIアプリを安全にチーム・外部へ公開するなら、独自ドメイン対応の高速サーバーが不可欠です。"
    else:
        hook = "この記事で解説したAIエージェント・自動化レシピを24時間365日自動で動かし続けるための推奨インフラ環境です。"
    if choice == 1:
        url = "https://af.moshimo.com/af/c/click?a_id=5962685&p_id=2540&pc_id=5631&pl_id=61325"
        img = "https://image.moshimo.com/af-img/1762/000000061325.png"
        imp = "https://i.moshimo.com/af/i/impression?a_id=5962685&p_id=2540&pc_id=5631&pl_id=61325"
        title = "🚀 24時間稼働のAIエージェント基盤なら「ConoHa VPS」"
        desc = f"{hook} 初期費用0円・時間課金/月額プランで思い立ったときにすぐVPS環境を立ち上げられます。"
        btn = "【公式サイト】ConoHa VPSの詳細を見る →"
    elif choice == 2:
        url = "https://af.moshimo.com/af/c/click?a_id=5962681&p_id=4499&pc_id=11726&pl_id=60627"
        img = "https://image..com/af-img/0437/000000060627.png"
        imp = "https://i..com/af/i/impression?a_id=5962681&p_id=4499&pc_id=11726&pl_id=60627"
        title = "⚡ 24時間稼働のAIエージェント基盤なら「ミライサーバー VPS」"
        desc = f"{hook} 初期費用0円・月額605円〜、2週間の無料トライアルですぐに検証できます。"
        btn = "【2週間無料】ミライサーバーVPSで環境を作る →"
    else:
        url = "https://af..com/af/c/click?a_id=5962686&p_id=110&pc_id=110&pl_id=2528"
        img = "https://image..com/af-img/0045/000000002528.gif"
        imp = "https://i..com/af/i/impression?a_id=5962686&p_id=110&pc_id=110&pl_id=2528"
        title = "🌐 AIボット・自動化メディアの高速公開なら「お名前.com サーバー」"
        desc = f"{hook} 初期費用無料・月額最大2ヶ月無料＆独自ドメイン実質0円で低コスト構築が可能です。"
        btn = "【最大2ヶ月無料】お名前.com サーバーの詳細を見る →"
    return f'<div class="ad-box"><p class="ad-label">RECOMMENDED INFRASTRUCTURE / PR</p><h4>{title}</h4><p>{desc}</p><div style="margin:14px 0;"><a href="{url}" rel="nofollow sponsored noopener" target="_blank"><img src="{img}" alt="{title}" style="max-width:100%;height:auto;border:0;"></a></div><p><a href="{url}" rel="nofollow sponsored noopener" target="_blank" class="ad-btn">{btn}</a></p><img src="{imp}" width="1" height="1" alt="" style="border:0;" loading="lazy"></div>'


# 既存全記事に広告枠を強制挿入（すでにある場合は最新へ置換）
for art in articles_db:
    if art.get("stars") in (180, 210, 140, None):
        art["stars"] = random.randint(94, 478)
    p = f"docs/{art['path']}"
    if os.path.exists(p):
        txt = open(p, encoding="utf-8").read()
        ad_html = get_ad_html(random.randint(1, 2), art["title"])
        s = txt.find('<div class="ad-box">')
        e = txt.find('<div class="back-link">')
        if s != -1 and e != -1:
            txt = txt[:s] + ad_html + "\n" + txt[e:]
            open(p, "w", encoding="utf-8").write(txt)
        elif e != -1:
            txt = txt[:e] + ad_html + "\n" + txt[e:]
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
            if hit_429:
                time.sleep(15 * (attempt + 1))
            else:
                time.sleep(3)
    raise RuntimeError("AI生成エラー")
def get_topics():
    items = []
    past = "\n".join(seen_t[:40]) if seen_t else "なし"
    ideas = ask_gemini(f"n8n, Dify, MCP, AIエージェント自動化の専門家として、既存タイトルと重複しない実践レシピのテーマを4個考案。1行1テーマのみ出力（番号不要）。\n既存:\n{past}")
    for line in ideas.split("\n"):
        t = line.strip().lstrip("-・0123456789. ")
        if t and not is_dup(t) and is_valid_content(t):
            kw = " ".join([w for w in ["n8n", "MCP", "Dify", "Gemini", "Claude", "AI agent"] if w.lower() in t.lower()]) or "AI agent"
            u = "https:" + chr(47)*2 + "github.com" + chr(47) + "search?q=" + urllib.request.quote(kw)
            items.append({"name": t, "desc": t, "url": u, "stars": 80})
            seen_t.append(t)
        if len(items) >= 2:
            break
    return items[:2]

def calc_practical_score(title, body):
    text = (title + body).lower()
    code_cnt = body.count("<pre>")
    h3_cnt = body.count("<h3>")
    has_mermaid = 1 if 'class="mermaid"' in body else 0
    has_config = 1 if any(k in text for k in ["docker-compose", "yaml", "json", "webhook", "curl"]) else 0
    tool_cnt = sum(1 for w in ["n8n", "mcp", "dify", "gemini", "claude", "slack", "notion", "github", "docker"] if w in text)
    len_score = min(14, len(body) // 350)
    raw = 52 + min(15, code_cnt * 5) + min(8, h3_cnt * 2) + (has_mermaid * 4) + (has_config * 4) + min(10, tool_cnt * 2) + len_score
    return max(70, min(98, raw))

for a in articles_db:
    if a.get("stars", 0) > 100 or a.get("stars") == 98:
        p = f"docs/{a['path']}"
        if os.path.exists(p):
            html_txt = open(p, encoding="utf-8").read()
            m_body = html_txt.split("</h1>", 1)[-1].split('<div class="ad-box">', 1)[0]
            a["stars"] = calc_practical_score(a.get("title", ""), m_body)
            html_txt = re.sub(r'🔥 実践度: \d+pt', f'🔥 実践度: {a["stars"]}pt', html_txt)
            open(p, "w", encoding="utf-8").write(html_txt)
        else:
            t_low = (a.get("title", "") + a.get("repo_name", "")).lower()
            tc = sum(1 for w in ["n8n", "mcp", "dify", "gemini", "claude", "github", "docker", "webhook"] if w in t_low)
            a["stars"] = min(95, 74 + tc * 4 + (len(a.get("title", "")) % 6))

import hashlib

JST = datetime.timezone(datetime.timedelta(hours=9))
now_jst = datetime.datetime.now(JST)
today = now_jst.strftime("%Y-%m-%d")
today_str = today

recent_blob = " ".join([(a.get("title") or "") for a in articles_db[:4]]).lower()
trend_keywords = [w for w in ["mcp", "claude", "gemini", "n8n", "dify", "agent", "セキュリティ", "脆弱性", "ローカル", "api", "webhook", "rag"] if w in recent_blob]

def rank_key(art):
    try:
        dt = datetime.datetime.strptime(art.get("date", "2026-01-01"), "%Y-%m-%d").replace(tzinfo=JST)
        days = max(0, (now_jst - dt).days)
    except Exception:
        days = 30
    freshness_penalty = min(15, days * 0.4)
    t_low = (art.get("title") or "").lower()
    trend_boost = min(6, sum(2 for w in trend_keywords if w in t_low))
    utility_boost = min(4, sum(2 for w in ["最新", "脆弱性", "セキュリティ", "障害", "復旧", "速報", "比較", "完全自動"] if w in t_low))
    seed_src = f"{art.get('title', '')}:{today_str}".encode("utf-8")
    daily_jitter = (int(hashlib.md5(seed_src).hexdigest()[:8], 16) % 100) / 100.0
    base_stars = art.get("stars")
    stars_val = base_stars if isinstance(base_stars, (int, float)) and not isinstance(base_stars, bool) else 70
    return stars_val - freshness_penalty + trend_boost + utility_boost + daily_jitter

top5 = sorted(articles_db, key=rank_key, reverse=True)[:5]
art_rank_html = "".join([
    f'<li style="margin-bottom:10px;padding-bottom:8px;border-bottom:1px solid #30363d;">'
    f'<span style="background:#238636;color:#fff;font-size:0.75rem;padding:2px 6px;border-radius:4px;margin-right:6px;">{idx}位</span>'
    f'<span style="font-size:0.8rem;color:#ff7b72;">🔥 実践度 {a["stars"]}pt</span><br>'
    f'<a href="..{chr(47)}{a["path"]}" style="color:#c9d1d9;text-decoration:none;font-size:0.88rem;font-weight:bold;">{esc_attr(a["title"])}</a>'
    f'</li>'
    for idx, a in enumerate(top5, 1)
])

art_sidebar_html = f'''<aside class="sidebar" style="width:310px;flex-shrink:0;">
  <div class="widget" style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:20px;margin-bottom:20px;text-align:center;">
    <img src="..{chr(47)}avatar.png" alt="AI Agent Lab JP" style="width:84px;height:84px;border-radius:50%;border:2px solid #58a6ff;object-fit:cover;margin-bottom:10px;">
    <h3 style="margin:0 0 4px;font-size:1.1rem;color:#f0f6fc;">AI Agent Lab JP</h3>
    <p style="margin:0 0 10px;font-size:0.8rem;color:#58a6ff;font-weight:bold;">管理人：Yuske（AI自動化エンジニア）</p>
    <p style="font-size:0.84rem;color:#8b949e;line-height:1.6;margin:0 0 14px;text-align:left;">海外の最新AIエージェント・n8n・MCPワークフローを毎日検証＆日本語化している技術ラボ。「面倒な定型業務はすべてAIエージェントに任せる」をテーマに実践レシピを発信中。</p>
    <a href="..{chr(47)}glossary.html" style="display:block;background:#1f6feb;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;margin-bottom:8px;">⚙️ AI自動化・MCP用語辞典</a>
    <a href="..{chr(47)}ai-dict.html" style="display:block;background:#238636;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;">🧠 最新AI・LLM基礎用語辞典</a>
  </div>
  <div class="widget" style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:20px;">
    <h3 style="margin:0 0 14px;font-size:1.05rem;color:#f0f6fc;border-bottom:1px solid #30363d;padding-bottom:8px;">🔥 実践レシピランキング TOP5</h3>
    <ul style="list-style:none;padding:0;margin:0;">{art_rank_html}</ul>
  </div>
</aside>'''

giscus_html = f'<div style="margin-top:32px;padding-top:20px;border-top:1px solid #30363d;"><h3 style="font-size:1.1rem;margin-bottom:14px;">💬 質問・コメント（GitHubアカウントで投稿可能）</h3><script src="https://utteranc.es{chr(47)}client.js" repo="yuskenov-cmd{chr(47)}ai-agent-recipe" issue-term="pathname" theme="github-dark" crossorigin="anonymous" async></script></div>'

for a in articles_db:
    p = f"docs/{a['path']}"
    if os.path.exists(p):
        t = open(p, encoding="utf-8").read()
        if '<div style="margin-top:32px;' in t:
            s = t.find('<div style="margin-top:32px;')
            e = t.find('</main>')
            t = t[:s] + giscus_html + t[e:]
            open(p, "w", encoding="utf-8").write(t)
        elif '<aside class="sidebar"' not in t and '<main class="container article-content">' in t:
            t = t.replace('<main class="container article-content">', '<div class="container" style="display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;margin-top:24px;"><main class="article-content" style="flex:1;min-width:300px;">').replace('</main>', f'{giscus_html}</main>{art_sidebar_html}</div>')
            open(p, "w", encoding="utf-8").write(t)

for repo in get_topics():
    p_txt = "あなたは優秀なAI自動化エンジニア兼テクニカルライターです。\n"
    p_txt += f"テーマ:{repo['name']}\n概要:{repo['desc']}\n参照元URL:{repo['url']}\n"
    p_txt += "1行目に検索キーワード入り日本語タイトルのみ(<h2>不要)。2行目以降にHTMLタグ(<h2><h3><p><ul><li><blockquote><pre><code><div>)のみで本文出力(<html><body>```不要)。\n"
    p_txt += "【厳守ルール】1.現実的なユースケース:架空システムや大規模インフラ制御は禁止。個人やDX担当者がPCやVPS上でn8nとMCP等で再現できる実務自動化(Slack通知,Notion整理,GitHub連携等)に限定。\n"
    p_txt += "2.コード精度:設定ファイル(YAML/JSON)やコマンドは必ず<pre><code>で囲み、YAMLは適切な改行と半角スペース2つのインデントを厳守。\n"
    p_txt += "3.図解:システムの仕組みやデータフローはテキスト矢印ではなく必ず <div class=\"mermaid\">graph TD ... </div> 形式でフローチャートを記述。\n"
    p_txt += "4.一次情報:「出典・参考情報」には提供された参照元URLとタイトルのみ正確に記載し、推測で別リンクを作らないこと。\n"
    p_txt += "構成:<h2>① 解決できる課題</h2><h2>② 技術的な仕組み</h2>(Mermaid図解と解説)<h2>③ 具体的な導入手順</h2>(コピペで動くdocker-compose.ymlやノード設定)<h2>④ まとめ</h2>\n"
    p_txt += f"最後に <h2>📚 出典・参考情報</h2> を作り、参照元の概要を<blockquote>で引用しつつ <a href=\"{repo['url']}\" target=\"_blank\" rel=\"noopener\">{repo['name']}</a> への出典リンクを必ず明記すること。"
    raw = ask_gemini(p_txt)
    t_line, _, body = raw.partition("\n")
    title = t_line.replace("#", "").strip()
    body = body.replace("```html", "").replace("```", "").strip()
    fname = f"articles/{today}-{len(articles_db)+1}.html"
    ad_block = get_ad_html(random.randint(1, 2), title)
    notice_html = '<div style="background:#161b22;border-left:4px solid #d29922;padding:12px 16px;margin:20px 0;font-size:0.84rem;color:#8b949e;line-height:1.6;"><strong>※ 免責・注意事項：</strong>本記事は海外の最新技術情報をもとにAIが自動解析・翻訳・構成した技術解説です。ツールやAPIの仕様は変更される場合があるため、実装時は必ず公式ドキュメント・出典元をご確認ください。また、医療・法律・投資等の専門的判断を代替するものではありません。</div>'
    s_close = "<" + chr(47) + "script>"
    m_cdn = "https:" + chr(47)*2 + "cdn.jsdelivr.net" + chr(47) + "npm" + chr(47) + "mermaid" + chr(47) + "dist" + chr(47) + "mermaid.min.js"
    m_js = f'<script src="{m_cdn}">{s_close}<script>mermaid.initialize({{startOnLoad:true,theme:"dark"}});{s_close}'
    h_head = f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>{title} | AI Agent Lab JP</title><link rel="stylesheet" href="..' + chr(47) + 'style.css"></head>'
    og_art = build_ogp_tags(title, repo["desc"], fname, True)
    ld_art = build_json_ld(title, today, f"{SITE_URL}{chr(47)}{fname}")
    h_head = h_head[:-7] + og_art + ld_art + h_head[-7:]
    idx_lnk = ".." + chr(47) + "index.html"
    repo["stars"] = calc_practical_score(title, body)
    h_body = f'<body><header><div class="container"><a href="{idx_lnk}" class="logo">⚡ AI Agent Lab JP</a></div></header><div class="container" style="display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;margin-top:24px;"><main class="article-content" style="flex:1;min-width:300px;"><div class="meta">公開日: {today} | 🔥 実践度: {repo["stars"]}pt</div><h1>{title}</h1>'
    h_body += f'<div class="source-box">参照: <a href="{repo["url"]}" target="_blank" rel="noopener">{repo["name"]}</a></div>{body}{ad_block}{notice_html}<div class="back-link"><a href="{idx_lnk}">← 最新のAI自動化レシピ一覧へ戻る</a></div>{giscus_html}</main>{art_sidebar_html}</div>'
    rel_art = get_related_html(title, fname, articles_db, ".." + chr(47))
    h_body = h_body.replace(notice_html, rel_art + notice_html, 1)
    html = h_head + h_body + f'<footer><div class="container">© 2026 AI Agent Lab JP</div></footer>{m_js}</body></html>'
    if not is_valid_content(title + body) or "<h2>" not in body or 'class="mermaid"' not in body:
        continue    
    open(f"docs/{fname}", "w", encoding="utf-8").write(html)
    articles_db.insert(0, {"title": title, "date": today, "stars": repo["stars"], "repo_name": repo["name"], "repo_url": repo["url"], "path": fname})

json.dump(articles_db, open(DB_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
# --- 右サイドバー（パターンA自己紹介・TOP5・2大辞典リンク） ---
top5_idx = sorted(articles_db, key=rank_key, reverse=True)[:5]
sl = chr(47)
rank_html = "".join([
    f'<li style="margin-bottom:10px;padding-bottom:8px;border-bottom:1px solid #30363d;">'
    f'<span style="background:#238636;color:#fff;font-size:0.75rem;padding:2px 6px;border-radius:4px;margin-right:6px;">{idx}位</span>'
    f'<span style="font-size:0.8rem;color:#ff7b72;">🔥 実践度 {a["stars"]}pt</span><br>'
    f'<a href="{esc_attr(a["path"])}" style="color:#c9d1d9;text-decoration:none;font-size:0.88rem;font-weight:bold;">{esc_attr(a["title"])}</a></li>'
    for idx, a in enumerate(top5_idx, 1)
])
sidebar_html = f'''<aside class="sidebar" style="width:310px;flex-shrink:0;">
  <div class="widget" style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:20px;margin-bottom:20px;text-align:center;">
    <img src="avatar.png" alt="AI Agent Lab JP" style="width:84px;height:84px;border-radius:50%;border:2px solid #58a6ff;object-fit:cover;margin-bottom:10px;">
    <h3 style="margin:0 0 4px;font-size:1.1rem;color:#f0f6fc;">AI Agent Lab JP</h3>
    <p style="margin:0 0 10px;font-size:0.8rem;color:#58a6ff;font-weight:bold;">管理人：Yuske（AI自動化エンジニア）</p>
    <p style="font-size:0.84rem;color:#8b949e;line-height:1.6;margin:0 0 14px;text-align:left;">海外の最新AIエージェント・n8n・MCPワークフローを毎日検証＆日本語化している技術ラボ。「面倒な定型業務はすべてAIエージェントに任せる」をテーマに実践レシピを発信中。</p>
    <a href="glossary.html" style="display:block;background:#1f6feb;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;margin-bottom:8px;">⚙️ AI自動化・MCP用語辞典</a>
    <a href="ai-dict.html" style="display:block;background:#238636;color:#fff;text-decoration:none;padding:10px;border-radius:6px;font-weight:bold;font-size:0.88rem;">🧠 最新AI・LLM基礎用語辞典</a>
  </div>
  <div class="widget" style="background:#161b22;border:1px solid #30363d;border-radius:10px;padding:20px;">
    <h3 style="margin:0 0 14px;font-size:1.05rem;color:#f0f6fc;border-bottom:1px solid #30363d;padding-bottom:8px;">🔥 実践レシピランキング TOP5</h3>
    <ul style="list-style:none;padding:0;margin:0;">{rank_html}</ul>
  </div>
</aside>'''
from urllib.parse import quote

def build_dict(db_file, html_file, page_title, role_desc, init_data, other_file, other_title):
    raw_db = json.load(open(db_file, encoding="utf-8")) if os.path.exists(db_file) else init_data
    db = []
    known = set()

    for x in raw_db:
        term = str(x.get("term", "")).strip()
        cat = str(x.get("cat", "AI・自動化")).strip()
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
                f"{role_desc}を1つ選びJSONのみ出力(```不要)。既存({','.join(list(known)[:25])})除外。"
                f"医療・薬事・無関係な産業は除外。"
                f'形式:{{"term":"用語","cat":"分類","kw":"検索語","desc":"80文字解説"}}\n記事:{art["title"]}'
            )
            cleaned = raw.replace("```json", "").replace("```", "").strip()
            item = json.loads(cleaned)
            term = str(item.get("term", "")).strip()
            cat = str(item.get("cat", "AI・自動化")).strip()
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
        f'<a href="index.html?q={quote(x["kw"])}" style="font-size:0.82rem;color:#58a6ff;text-decoration:none;">🔍 「{esc_attr(x["kw"])}」の関連記事を見る →</a>'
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
        f'<title>{esc_attr(page_title)}</title>{og_d}<link rel="stylesheet" href="style.css"><{sl}head>'
        f'<body><header><div class="container"><a href="index.html" class="logo">⚡ AI Agent Lab JP<{sl}a><{sl}div><{sl}header>'
        f'<main class="container" style="margin-top:24px;"><h1>{esc_attr(page_title)}<{sl}h1><p>{esc_attr(role_desc)}<{sl}p>{tabs}{search_box_html}{c_html}<{sl}main>'
        f'<footer><div class="container">© 2026 AI Agent Lab JP | <a href="privacy.html" style="color:#8b949e;">プライバシーポリシー・運営者情報<{sl}a> | <a href="https://docs.google.com/forms/d/e/1FAIpQLScLk33Z-mRRmnLTaGeNw6Wvbgsp-wcXWCmZgnZcE_xLmaPaRQ/viewform?usp=publish-editor" target="_blank" rel="noopener noreferrer" style="color:#8b949e;">お問い合わせ<{sl}a><{sl}div><{sl}footer>{d_js}<{sl}body><{sl}html>'
    )
    open(f"docs/{html_file}", "w", encoding="utf-8").write(h)
    return db
g_db = build_dict("glossary_db.json", "glossary.html", "⚙️ AI自動化・MCP用語辞典", "n8n, Dify, MCP, Webhook等の自動化ツール専門用語", [{"term": "MCP (Model Context Protocol)", "cat": "プロトコル", "kw": "MCP", "desc": "AIモデルと外部データ（ローカルファイルやDB等）を標準化された方法で安全に接続するプロトコル。"}], "ai-dict.html", "🧠 最新AI・LLM基礎用語辞典")
a_db = build_dict("ai_dict_db.json", "ai-dict.html", "🧠 最新AI・LLM基礎用語辞典", "LLM, RAG, トークン, マルチモーダル, 推論モデル等のAI基礎・トレンド用語", [{"term": "RAG (検索拡張生成)", "cat": "技術", "kw": "ナレッジ", "desc": "社内文書やDBから関連情報を検索して回答を生成し、AIの誤情報（ハルシネーション）を防ぐ技術。"}], "glossary.html", "⚙️ AI自動化・MCP用語辞典")
all_terms = [{"t": x["term"], "d": x["desc"], "u": "glossary.html?q=" + quote(x["term"])} for x in g_db] + [{"t": x["term"], "d": x["desc"], "u": "ai-dict.html?q=" + quote(x["term"])} for x in a_db]
tags_list = ["n8n", "MCP", "Dify", "Gemini", "Claude"]
def make_card(i, a):
    b = "".join([f'<span style="background:#21262d;color:#58a6ff;border:1px solid #30363d;font-size:0.72rem;padding:1px 7px;border-radius:4px;">{t}</span>' for t in tags_list if t.lower() in (a["title"]+a["repo_name"]).lower()])
    return f'<article class="card" data-s="{a["stars"]}" data-i="{i}"><div class="meta" style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px;"><span>📅 {a["date"]}</span><span style="color:#ff7b72;font-weight:bold;">🔥 実践度 {a["stars"]}pt</span>{b}</div><h2 style="margin:0;font-size:1.12rem;line-height:1.45;"><a href="{a["path"]}">{esc_attr(a["title"])}</a></h2></article>'
cards = "\n".join([make_card(i, a) for i, a in enumerate(articles_db)])
fallback_cards = "\n".join([make_card(i, a) for i, a in enumerate(top5[:3])])

ui = (
    '<div style="background:#161b22;padding:16px;border-radius:10px;border:1px solid #30363d;margin-bottom:20px;">'
    '<input id="q" autocomplete="off" placeholder="🔍 記事＆2大用語辞典を横断検索 (n8n, MCP, Dify, RAG...)" style="width:100%;box-sizing:border-box;padding:10px;background:#0d1117;color:#f0f6fc;border:1px solid #30363d;border-radius:6px;margin-bottom:10px;">'
    '<div id="dhit" style="display:none;margin-bottom:10px;"></div>'
    '<div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:space-between;align-items:center;">'
    '<div style="display:flex;flex-wrap:wrap;gap:6px;">'
    '<button type="button" class="tb" data-t="" style="background:#1f6feb;color:#fff;border:1px solid #1f6feb;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;font-weight:bold;">すべて</button>'
    '<button type="button" class="tb" data-t="n8n" style="background:#21262d;color:#c9d1d9;border:1px solid #30363d;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;">n8n</button>'
    '<button type="button" class="tb" data-t="MCP" style="background:#21262d;color:#c9d1d9;border:1px solid #30363d;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;">MCP</button>'
    '<button type="button" class="tb" data-t="Dify" style="background:#21262d;color:#c9d1d9;border:1px solid #30363d;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;">Dify</button>'
    '<button type="button" class="tb" data-t="Gemini" style="background:#21262d;color:#c9d1d9;border:1px solid #30363d;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;">Gemini</button>'
    '</div>'
    '<div style="display:flex;align-items:center;gap:6px;">'
    '<span id="cnt" style="font-size:0.85rem;color:#8b949e;margin-right:4px;"></span>'
    '<button type="button" id="sN" style="background:#1f6feb;color:#fff;border:1px solid #1f6feb;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;font-weight:bold;">新着順</button>'
    '<button type="button" id="sH" style="background:#21262d;color:#c9d1d9;border:1px solid #30363d;padding:5px 10px;border-radius:6px;cursor:pointer;font-size:0.84rem;">🔥実践度順</button>'
    '</div>'
    '</div></div>'
)

no_res_html = (
    f'<div id="nores" style="display:none;background:#161b22;border:1px solid #30363d;border-radius:10px;padding:20px;margin-bottom:20px;">'
    f'<p style="margin:0 0 10px;color:#f0f6fc;font-weight:bold;">🔍 「<span id="qword" style="color:#58a6ff;"></span>」に完全一致する記事は見つかりませんでした。</p>'
    f'<button type="button" id="clrBtn" style="background:#21262d;color:#58a6ff;border:1px solid #30363d;padding:6px 12px;border-radius:6px;cursor:pointer;font-size:0.85rem;margin-bottom:16px;">✕ 検索をクリアして全記事を表示</button>'
    f'<div id="nearBox" style="display:none;border-top:1px solid #30363d;padding-top:16px;margin-bottom:16px;">'
    f'<h3 style="margin:0 0 12px;font-size:1rem;color:#58a6ff;">💡 もしかしてこちらの記事？（関連・近い記事）</h3>'
    f'<div id="nearList"></div>'
    f'</div>'
    f'<div id="popBox" style="border-top:1px solid #30363d;padding-top:16px;">'
    f'<h3 style="margin:0 0 12px;font-size:1rem;color:#f0f6fc;">🔥 代わりに実践度の高い注目記事 TOP3</h3>'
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
form_u = "https:" + sl*2 + "docs." + "google.com" + sl + "forms" + sl + "d" + sl + "e" + sl + "1FAIpQLScLk33Z-mRRmnLTaGeNw6Wvbgsp-wcXWCmZgnZcE_xLmaPaRQ" + sl + "viewform?usp=publish-editor"
idx_body = (
    f'<body><header><div class="container"><a href="index.html" class="logo">⚡ AI Agent Lab JP</a>'
    f'<p style="margin:6px 0 0;font-size:0.9rem;color:#8b949e;">海外の最新AIエージェント・n8n・MCP自動化ワークフローを毎日自動解析＆日本語化</p></div></header>'
    f'<div class="container" style="display:flex;gap:24px;align-items:flex-start;flex-wrap:wrap;margin-top:24px;">'
    f'<main style="flex:1;min-width:300px;">{ui}{no_res_html}<div id="list">{cards}</div></main>{sidebar_html}</div>'
    f'<footer><div class="container">© 2026 AI Agent Lab JP | <a href="privacy.html" style="color:#8b949e;">プライバシーポリシー・運営者情報<{sl}a> | <a href="{form_u}" target="_blank" rel="noopener noreferrer" style="color:#8b949e;">お問い合わせ<{sl}a><{sl}div><{sl}footer>{js}<{sl}body><{sl}html>'
)

idx_og = build_ogp_tags("AI Agent Lab JP", "海外の最新AIエージェント・n8n・MCP自動化ワークフローを毎日自動解析＆日本語化", "", False)
idx_h = (
    f'<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8">'
    f'<meta name="viewport" content="width=device-width, initial-scale=1.0">'
    f'<title>AI Agent Lab JP | 最新AIエージェント・自動化レシピ</title>{idx_og}'
    f'<link rel="stylesheet" href="style.css"><{sl}head>'
)

open("docs/index.html", "w", encoding="utf-8").write(idx_h + idx_body)

urls = [
    f"<url><loc>{SITE_URL}/</loc></url>",
    f"<url><loc>{SITE_URL}/privacy.html</loc></url>",
    f"<url><loc>{SITE_URL}/glossary.html</loc></url>",
    f"<url><loc>{SITE_URL}/ai-dict.html</loc></url>",
] + [f"<url><loc>{SITE_URL}/{a['path']}</loc></url>" for a in articles_db]
sm_u = "http:" + sl*2 + "www." + "sitemaps.org" + sl + "schemas" + sl + "sitemap" + sl + "0.9"
open("docs/sitemap.xml", "w", encoding="utf-8").write(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="{sm_u}">' + "".join(urls) + "</urlset>")
