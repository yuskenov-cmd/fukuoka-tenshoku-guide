"""
html_builder.py - HTML/CSS/構造化データ(JSON-LD)生成・UI装飾・重複排除モジュール

Cloudflare Pages（出力先: docs/）前提で、Python標準ライブラリのみで
記事ページ、トップページ、2大用語辞典、プライバシーポリシーページのHTMLを生成する。
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

import config as _config_module
from config import (
    AGENTS,
    AREA_NAME,
    AUTHOR_PROFILE,
    DICT_1,
    DICT_2,
    SITE_DESC,
    SITE_LOGO,
    SITE_NAME,
    SITE_URL,
    TAGS_LIST,
)

# =====================================================================
# 共通定数・SVGファビコン・ペルソナ統一表記
# =====================================================================
SVG_FAVICON: str = (
    '<link rel="icon" type="image/svg+xml" '
    'href="data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' viewBox=\'0 0 64 64\'%3E'
    '%3Crect width=\'64\' height=\'64\' rx=\'16\' fill=\'%231e3a8a\'/%3E'
    '%3Crect x=\'14\' y=\'36\' width=\'9\' height=\'14\' rx=\'2\' fill=\'%23ffffff\' opacity=\'0.85\'/%3E'
    '%3Crect x=\'27\' y=\'28\' width=\'9\' height=\'22\' rx=\'2\' fill=\'%23ffffff\'/%3E'
    '%3Crect x=\'40\' y=\'18\' width=\'9\' height=\'32\' rx=\'2\' fill=\'%23ffffff\'/%3E'
    '%3Ccircle cx=\'44.5\' cy=\'12\' r=\'4.5\' fill=\'%2316a34a\'/%3E'
    '%3C/svg%3E">'
)

# 表記揺れ防止用の統一ラベル
SEEKER_LABEL_SHORT: str = "求職者"
SEEKER_PERSONA_TITLE: str = "求職者（20代・転職活動中）"
EDITOR_LABEL_SHORT: str = "編集部"
EDITOR_PERSONA_TITLE: str = str(AUTHOR_PROFILE.get("name") or "福岡エージェントリスト編集部")

# 共通CSS（濃紺ヘッダー・緑CTA・レスポンシブ2カラム・3問診断ウィジェット・5段階評価表）
COMMON_CSS: str = """
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Hiragino Kaku Gothic ProN", "Yu Gothic", sans-serif;
  background: #f1f5f9;
  color: #1e293b;
  line-height: 1.75;
}
a { color: #2563eb; }
.site-header {
  background: linear-gradient(135deg, #1e3a8a 0%, #0f172a 100%);
  color: #ffffff;
  padding: 16px 20px;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.18);
}
.header-inner {
  max-width: 1120px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.site-logo a {
  color: #ffffff;
  text-decoration: none;
  font-size: 1.25rem;
  font-weight: 800;
  letter-spacing: 0.02em;
}
.site-logo img {
  height: 58px;
  width: auto;
  max-width: 320px;
  border-radius: 8px;
  background: #ffffff;
  padding: 4px 10px;
  display: block;
  object-fit: contain;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.15);
}
@media (max-width: 600px) {
  .site-logo img {
    height: 46px;
    max-width: 240px;
  }
}
.header-nav {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  font-size: 0.88rem;
}
.header-nav a {
  color: #e2e8f0;
  text-decoration: none;
  font-weight: 600;
}
.header-nav a:hover { color: #ffffff; text-decoration: underline; }
.container {
  max-width: 1120px;
  margin: 24px auto;
  padding: 0 16px;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 310px;
  gap: 24px;
  align-items: start;
}
@media (max-width: 900px) {
  .container { grid-template-columns: 1fr; }
}
.main-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 28px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}
@media (max-width: 600px) {
  .main-card { padding: 18px; }
}
.main-card h1 {
  margin: 0 0 14px;
  font-size: 1.55rem;
  line-height: 1.4;
  color: #0f172a;
}
.main-card h2 {
  margin: 34px 0 14px;
  padding: 10px 14px;
  font-size: 1.2rem;
  color: #1e3a8a;
  background: #f8fafc;
  border-left: 5px solid #1e3a8a;
  border-radius: 0 6px 6px 0;
}
.main-card h3 {
  margin: 24px 0 10px;
  font-size: 1.05rem;
  color: #0f172a;
  border-bottom: 2px solid #e2e8f0;
  padding-bottom: 6px;
}
.sidebar {
  display: flex;
  flex-direction: column;
  gap: 20px;
}
.side-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 18px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}
.side-card h3 {
  margin: 0 0 12px;
  font-size: 1rem;
  color: #1e3a8a;
  border-bottom: 2px solid #e2e8f0;
  padding-bottom: 8px;
}
.cta-btn {
  display: inline-block;
  width: 100%;
  background: #16a34a;
  color: #ffffff !important;
  text-decoration: none;
  font-weight: 700;
  font-size: 0.92rem;
  padding: 10px 14px;
  border-radius: 6px;
  text-align: center;
  box-shadow: 0 2px 4px rgba(22, 163, 74, 0.25);
}
.cta-btn:hover { background: #15803d; }
.cta-btn-sm {
  display: inline-block;
  background: #16a34a;
  color: #ffffff !important;
  text-decoration: none;
  font-weight: 700;
  font-size: 0.78rem;
  padding: 6px 10px;
  border-radius: 6px;
  white-space: nowrap;
}
.cta-btn-sm:hover { background: #15803d; }
.quick-table-wrap {
  overflow-x: auto;
  margin: 22px 0;
  border: 1px solid #cbd5e1;
  border-radius: 10px;
  background: #ffffff;
}
.quick-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.86rem;
  min-width: 560px;
}
.quick-table th {
  background: #1e3a8a;
  color: #ffffff;
  padding: 10px 12px;
  text-align: left;
  font-weight: 700;
}
.quick-table td {
  padding: 10px 12px;
  border-top: 1px solid #e2e8f0;
  vertical-align: middle;
}
.quick-table tr:nth-child(even) td { background: #f8fafc; }
.faq-section {
  margin: 28px 0;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 18px;
}
.faq-item {
  background: #ffffff;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  margin-bottom: 10px;
  overflow: hidden;
}
.faq-item:last-child { margin-bottom: 0; }
.faq-item summary {
  cursor: pointer;
  padding: 12px 14px;
  font-weight: 700;
  color: #1e3a8a;
  list-style: none;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.faq-item summary::-webkit-details-marker { display: none; }
.faq-item summary::after { content: "＋"; color: #64748b; font-size: 1rem; }
.faq-item[open] summary::after { content: "－"; }
.faq-item .faq-answer {
  padding: 0 14px 14px;
  color: #334155;
  font-size: 0.9rem;
  border-top: 1px dashed #e2e8f0;
  padding-top: 10px;
}
.article-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 16px;
}
.article-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.article-card h3 {
  margin: 0;
  border: none;
  padding: 0;
  font-size: 1rem;
  line-height: 1.45;
}
.article-card h3 a { color: #0f172a; text-decoration: none; }
.article-card h3 a:hover { color: #1e3a8a; text-decoration: underline; }
.card-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: auto;
}
.card-tag-badge {
  background: #f1f5f9;
  color: #334155;
  border: 1px solid #cbd5e1;
  border-radius: 999px;
  padding: 2px 8px;
  font-size: 0.72rem;
  font-weight: 600;
}
.search-box {
  width: 100%;
  padding: 10px 14px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  font-size: 0.95rem;
  margin-bottom: 14px;
}
.tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}
.tag-btn {
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  color: #334155;
  padding: 5px 12px;
  border-radius: 999px;
  font-size: 0.8rem;
  cursor: pointer;
}
.tag-btn.active, .tag-btn:hover {
  background: #1e3a8a;
  color: #ffffff;
  border-color: #1e3a8a;
}
.contact-box {
  margin: 26px 0;
  padding: 20px;
  background: #f8fafc;
  border: 1.5px solid #bfdbfe;
  border-radius: 12px;
}
.contact-box h2 {
  margin-top: 0 !important;
}
.contact-btn {
  display: inline-block;
  background: #16a34a;
  color: #ffffff !important;
  text-decoration: none;
  font-weight: 700;
  font-size: 0.95rem;
  padding: 12px 20px;
  border-radius: 8px;
  box-shadow: 0 2px 6px rgba(22, 163, 74, 0.25);
}
.contact-btn:hover { background: #15803d; }
.back-link { margin-top: 24px; text-align: center; }
.back-link a {
  display: inline-block;
  padding: 10px 22px;
  background: #1e3a8a;
  color: #ffffff;
  border-radius: 6px;
  text-decoration: none;
  font-weight: 700;
  font-size: 0.9rem;
}
.site-footer {
  margin-top: 40px;
  background: #0f172a;
  color: #cbd5e1;
  padding: 28px 16px;
  font-size: 0.84rem;
}
.footer-inner {
  max-width: 1120px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
  text-align: center;
}
.footer-inner a { color: #93c5fd; text-decoration: none; }
.footer-inner a:hover { text-decoration: underline; }
.dict-card {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-left: 4px solid #1e3a8a;
  border-radius: 8px;
  padding: 14px 16px;
  margin-bottom: 12px;
}
.specialized-box {
  background: #f0fdfa;
  border: 2px solid #0f766e;
  border-radius: 10px;
  padding: 18px;
  margin-top: 20px;
}
.specialized-badge {
  background: #0f766e;
  color: #ffffff;
  font-weight: 700;
  font-size: 0.74rem;
  padding: 3px 10px;
  border-radius: 999px;
  display: inline-block;
  line-height: 1.35;
}
.target-audience-box {
  background: #ffffff;
  border-left: 4px solid #0f766e;
  border-top: 1px solid #ccfbf1;
  border-right: 1px solid #ccfbf1;
  border-bottom: 1px solid #ccfbf1;
  border-radius: 6px;
  padding: 9px 12px;
  margin: 0 0 12px;
  font-size: 0.82rem;
  color: #134e4a;
  line-height: 1.55;
}
.rank-reason-box {
  background: #eff6ff;
  border-left: 4px solid #1e3a8a;
  border-radius: 6px;
  padding: 9px 12px;
  margin: 0 0 12px;
  font-size: 0.82rem;
  color: #1e293b;
  line-height: 1.55;
}
.rating-table {
  width: 100%;
  border-collapse: collapse;
  margin: 0 0 12px;
  font-size: 0.78rem;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  overflow: hidden;
}
.rating-table th,
.rating-table td {
  padding: 5px 8px;
  border-bottom: 1px solid #e2e8f0;
  text-align: left;
  vertical-align: middle;
}
.rating-table tr:last-child th,
.rating-table tr:last-child td { border-bottom: none; }
.rating-table th {
  color: #334155;
  font-weight: 700;
  background: #f1f5f9;
  width: 44%;
}
.rating-stars {
  color: #d97706;
  font-weight: 700;
  letter-spacing: 0.04em;
  white-space: nowrap;
}
.rating-score {
  color: #0f172a;
  font-weight: 700;
  margin-left: 4px;
  font-size: 0.74rem;
}
.sidebar-rating-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px 8px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 7px 8px;
  margin: 6px 0 8px;
  font-size: 0.72rem;
}
.sidebar-rating-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 4px;
  min-width: 0;
}
.sidebar-rating-item span:first-child { color: #475569; white-space: nowrap; }
.sidebar-rating-item span:last-child { color: #d97706; font-weight: 700; white-space: nowrap; }
.diag-ranking-link {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  width: 100%;
  margin-top: 8px;
  padding: 8px 12px;
  background: #eff6ff;
  color: #1e3a8a !important;
  border: 1.5px solid #93c5fd;
  border-radius: 6px;
  font-size: 0.84rem;
  font-weight: 700;
  text-decoration: none;
}
.diag-ranking-link:hover {
  background: #dbeafe;
  border-color: #1e3a8a;
}
.methodology-table {
  width: 100%;
  border-collapse: collapse;
  margin: 14px 0 20px;
  font-size: 0.86rem;
  background: #ffffff;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  overflow: hidden;
}
.methodology-table th {
  background: #1e3a8a;
  color: #ffffff;
  padding: 9px 12px;
  text-align: left;
  font-weight: 700;
}
.methodology-table td {
  padding: 9px 12px;
  border-top: 1px solid #e2e8f0;
  vertical-align: top;
}
.diag-widget {
  background: linear-gradient(180deg, #f8fafc 0%, #eff6ff 100%);
  border: 2px solid #bfdbfe;
  border-radius: 12px;
  padding: 18px 20px;
  margin: 18px 0 22px;
  box-shadow: 0 3px 10px rgba(30, 58, 138, 0.06);
}
.diag-header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}
.diag-title {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 800;
  color: #1e3a8a;
}
.diag-progress {
  font-size: 0.78rem;
  font-weight: 700;
  color: #1e3a8a;
  background: #dbeafe;
  padding: 3px 10px;
  border-radius: 999px;
}
.diag-step {
  margin-bottom: 14px;
}
.diag-question {
  font-size: 0.9rem;
  font-weight: 700;
  color: #0f172a;
  margin-bottom: 8px;
}
.diag-options {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
  gap: 8px;
}
.diag-opt-btn {
  background: #ffffff;
  border: 1.5px solid #cbd5e1;
  color: #1e293b;
  border-radius: 8px;
  padding: 9px 12px;
  font-size: 0.84rem;
  font-weight: 600;
  cursor: pointer;
  text-align: left;
  transition: all 0.18s ease;
}
.diag-opt-btn:hover {
  border-color: #1e3a8a;
  background: #f1f5f9;
}
.diag-opt-btn.selected {
  background: #1e3a8a;
  color: #ffffff;
  border-color: #1e3a8a;
  box-shadow: 0 2px 6px rgba(30, 58, 138, 0.25);
}
@keyframes diagFadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}
.diag-result {
  display: none;
  background: #ffffff;
  border: 2px solid #16a34a;
  border-radius: 10px;
  padding: 16px;
  margin-top: 12px;
  animation: diagFadeIn 0.35s ease;
}
.diag-result.is-visible { display: block; }
.diag-reset-btn {
  background: #f1f5f9;
  color: #334155;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  padding: 7px 14px;
  font-size: 0.82rem;
  font-weight: 700;
  cursor: pointer;
}
.diag-reset-btn:hover { background: #e2e8f0; }
"""

RATING_LABELS: list[tuple[str, str]] = [
    ("求人数", "求人数"),
    ("福岡拠点・通いやすさ", "福岡拠点・通いやすさ"),
    ("サポートの手厚さ", "サポートの手厚さ"),
    ("未経験・20代対応", "未経験・20代対応"),
    ("総合バランス", "総合バランス"),
]


def esc_attr(value: Any) -> str:
    """HTML属性・テキスト用に安全にエスケープする。"""
    return html.escape(str(value or ""), quote=True)


def get_contact_url() -> str:
    """
    config.py 経由または config.json 直接読み込みで contact_url を安全に取得する。
    """
    cfg_url = str(getattr(_config_module, "CONTACT_URL", "") or "").strip()
    if cfg_url:
        return cfg_url

    candidates = [
        Path.cwd() / "config.json",
        Path(__file__).resolve().parent / "config.json",
        Path(__file__).resolve().parent.parent / "config.json",
    ]
    for path in candidates:
        try:
            if path.is_file():
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    val = str(data.get("contact_url") or "").strip()
                    if val:
                        return val
        except (OSError, ValueError, TypeError):
            continue
    return ""


def _split_agents_general_and_specialized(
    agents: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    総合ランキング上位3社と、特化型サポート枠（4番目以降・category=='specialized'）を分離する。
    """
    source = list(AGENTS if agents is None else agents)
    specialized: list[dict[str, Any]] = []
    general: list[dict[str, Any]] = []
    for idx, ag in enumerate(source):
        if not isinstance(ag, dict):
            continue
        cat = str(ag.get("category") or "").strip().lower()
        rank = int(ag.get("rank", idx + 1) or (idx + 1))
        if cat in ("specialized", "special", "特化", "特化型") or (rank >= 4 and len(general) >= 3):
            specialized.append(ag)
        else:
            general.append(ag)
    return general[:3], specialized


def _build_rating_table_html(ag: dict[str, Any]) -> str:
    """ratings / rating_stars から5段階評価スコア表HTMLを生成する。"""
    ratings = ag.get("ratings") if isinstance(ag.get("ratings"), dict) else {}
    stars_map = ag.get("rating_stars") if isinstance(ag.get("rating_stars"), dict) else {}
    if not ratings and not stars_map:
        return ""

    rows: list[str] = []
    for key, label in RATING_LABELS:
        val = ratings.get(key)
        star_str = str(stars_map.get(key) or "").strip()
        if not star_str and val is not None:
            try:
                filled = max(0, min(5, int(round(float(val)))))
                star_str = "★" * filled + "☆" * (5 - filled)
            except (TypeError, ValueError):
                star_str = "★★★☆☆"
        if not star_str and val is None:
            continue
        score_html = (
            f'<span class="rating-score">({esc_attr(val)}/5.0)</span>'
            if val is not None and str(val).strip() != ""
            else ""
        )
        rows.append(
            f"<tr><th>{esc_attr(label)}</th>"
            f'<td><span class="rating-stars">{esc_attr(star_str)}</span>{score_html}</td></tr>'
        )
    if not rows:
        return ""
    return f'<table class="rating-table" aria-label="5段階評価スコア表"><tbody>{"".join(rows)}</tbody></table>'


def _build_sidebar_rating_html(ag: dict[str, Any]) -> str:
    """サイドバー用のコンパクト5段階評価グリッドを生成する。"""
    ratings = ag.get("ratings") if isinstance(ag.get("ratings"), dict) else {}
    stars_map = ag.get("rating_stars") if isinstance(ag.get("rating_stars"), dict) else {}
    if not ratings and not stars_map:
        return ""

    short_label_map: dict[str, str] = {
        "福岡拠点・通いやすさ": "通いやすさ",
        "サポートの手厚さ": "サポート",
        "未経験・20代対応": "20代・未経験",
        "総合バランス": "総合評価",
        "求人数": "求人数",
    }

    cells: list[str] = []
    for key, label in RATING_LABELS:
        star_str = str(stars_map.get(key) or "").strip()
        val = ratings.get(key)
        if not star_str and val is not None:
            try:
                filled = max(0, min(5, int(round(float(val)))))
                star_str = "★" * filled + "☆" * (5 - filled)
            except (TypeError, ValueError):
                star_str = "★★★☆☆"
        if not star_str:
            continue
        short_label = short_label_map.get(label, label)
        cells.append(
            f'<div class="sidebar-rating-item"><span>{esc_attr(short_label)}</span>'
            f'<span>{esc_attr(star_str)}</span></div>'
        )
    if not cells:
        return ""
    return f'<div class="sidebar-rating-grid">{"".join(cells)}</div>'


# =====================================================================
# OGP・構造化データ（JSON-LD）
# =====================================================================
def build_ogp_tags(title: str, desc: str, rel_path: str = "", is_article: bool = False) -> str:
    base = SITE_URL.rstrip("/")
    clean_rel = rel_path.lstrip("/")
    url = f"{base}/{clean_rel}" if clean_rel else f"{base}/"
    og_type = "article" if is_article else "website"
    t, d = esc_attr(title), esc_attr(desc[:120])
    u = esc_attr(url)
    return (
        f'<meta property="og:title" content="{t}">'
        f'<meta property="og:description" content="{d}">'
        f'<meta property="og:type" content="{og_type}">'
        f'<meta property="og:url" content="{u}">'
        f'<link rel="canonical" href="{u}">'
    )


def build_json_ld(title: str, date_str: str, url_str: str) -> str:
    """Article構造化データ（JSON-LD）を生成する。AUTHOR_PROFILEを統一適用。"""
    data = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": title,
        "datePublished": date_str,
        "url": url_str,
        "author": {
            "@type": AUTHOR_PROFILE.get("type", "Organization"),
            "name": AUTHOR_PROFILE.get("name", EDITOR_PERSONA_TITLE),
            "url": AUTHOR_PROFILE.get("url", SITE_URL),
        },
        "publisher": {
            "@type": "Organization",
            "name": SITE_NAME,
            "url": SITE_URL,
        },
    }
    js = json.dumps(data, ensure_ascii=False)
    return f'<script type="application/ld+json">{js}</script>'


def get_default_faq_items(title: str = "") -> list[dict[str, str]]:
    """記事テーマに応じたFAQ3選（デフォルトテンプレート）を返す。"""
    area = AREA_NAME
    return [
        {
            "q": f"{area}の転職エージェントは何社くらい併用すべきですか？",
            "a": (
                "まずは2〜3社を併用するのが一般的です。"
                "求人数が多い総合型エージェントと、希望職種・地域に強い特化型を組み合わせると、"
                "非公開求人の取りこぼしを防ぎやすくなります。"
            ),
        },
        {
            "q": "転職エージェントの登録や面談に費用はかかりますか？",
            "a": (
                "求職者側の利用は完全無料です。"
                "紹介先企業から成果報酬が支払われる仕組みのため、"
                "書類添削・面接対策・年収交渉まで費用負担なしで受けられます。"
            ),
        },
        {
            "q": f"在職中でも{area}の転職相談やオンライン面談は可能ですか？",
            "a": (
                "可能です。多くのエージェントが平日夜や土曜日の面談、"
                "Web・電話でのオンライン面談に対応しています。"
                "情報収集段階からの相談でも問題ありません。"
            ),
        },
    ]


def build_faq_json_ld(faq_items: list[dict[str, str]] | None = None) -> str:
    """Google検索向けのFAQPage構造化データ（JSON-LD）を生成する。"""
    items = faq_items if faq_items else get_default_faq_items()
    entities = []
    for item in items[:3]:
        q = str(item.get("q") or "").strip()
        a = str(item.get("a") or "").strip()
        if not q or not a:
            continue
        entities.append(
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
        )
    if not entities:
        return ""
    data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": entities,
    }
    js = json.dumps(data, ensure_ascii=False)
    return f'<script type="application/ld+json">{js}</script>'


def build_faq_html(faq_items: list[dict[str, str]] | None = None) -> str:
    """記事末尾に配置するFAQ3選（details/summaryアコーディオン形式）を生成する。"""
    items = faq_items if faq_items else get_default_faq_items()
    blocks: list[str] = []
    for item in items[:3]:
        q = esc_attr(item.get("q", ""))
        a = esc_attr(item.get("a", ""))
        if not q or not a:
            continue
        blocks.append(
            f'<details class="faq-item">'
            f'<summary><span>Q. {q}</span></summary>'
            f'<div class="faq-answer">A. {a}</div>'
            f'</details>'
        )
    if not blocks:
        return ""
    return (
        '<section class="faq-section" id="faq">'
        '<h3 style="margin:0 0 14px;font-size:1.1rem;color:#1e3a8a;border:none;padding:0;">'
        '❓ よくある質問（FAQ）'
        '</h3>'
        + "\n".join(blocks)
        + "</section>"
    )


# =====================================================================
# 3問タップ診断ウィジェット（外部通信なし・Vanilla JS完結）
# =====================================================================
def build_diagnosis_widget_html(widget_id: str = "diagWidget") -> str:
    """
    Q1/Q2/Q3の3問タップ診断ウィジェットを生成する。
    設定JSON内の総合案件（AGENTS上位3社）から最適1社（＋併用1社）、推薦理由、
    緑色CTAボタン、ランキング誘導リンク、リセットボタンをアニメーション付きで表示する。
    """
    general_agents, _ = _split_agents_general_and_specialized(AGENTS)
    payload = [
        {
            "name": str(ag.get("name") or ""),
            "catch": str(ag.get("catch") or ""),
            "strong": str(ag.get("strong") or ""),
            "url": str(ag.get("url") or "#"),
            "btn": str(ag.get("btn") or "公式サイトで無料相談する →"),
        }
        for ag in general_agents
    ]
    payload_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    wid = esc_attr(widget_id)
    return f"""
<section class="diag-widget" id="{wid}" data-diag-widget="1" aria-label="3問タップ転職エージェント診断">
  <div class="diag-header">
    <h3 class="diag-title">🎯 3問タップでわかる！おすすめ転職エージェント診断</h3>
    <span class="diag-progress" data-role="progress">0 / 3 問回答中</span>
  </div>
  <div class="diag-step" data-q="q1">
    <div class="diag-question">Q1. 年齢・キャリアステージを教えてください</div>
    <div class="diag-options">
      <button type="button" class="diag-opt-btn" data-q="q1" data-val="young">20代・第二新卒</button>
      <button type="button" class="diag-opt-btn" data-q="q1" data-val="mid">30代・キャリアアップ</button>
      <button type="button" class="diag-opt-btn" data-q="q1" data-val="senior">40代以上・管理職</button>
    </div>
  </div>
  <div class="diag-step" data-q="q2">
    <div class="diag-question">Q2. 転職で最も重視するポイントは？</div>
    <div class="diag-options">
      <button type="button" class="diag-opt-btn" data-q="q2" data-val="income">年収アップ・大手</button>
      <button type="button" class="diag-opt-btn" data-q="q2" data-val="support">未経験・手厚いサポート</button>
      <button type="button" class="diag-opt-btn" data-q="q2" data-val="balance">福岡定着・ワークライフバランス</button>
    </div>
  </div>
  <div class="diag-step" data-q="q3">
    <div class="diag-question">Q3. 希望勤務エリアはどこですか？</div>
    <div class="diag-options">
      <button type="button" class="diag-opt-btn" data-q="q3" data-val="tenjin">天神・博多</button>
      <button type="button" class="diag-opt-btn" data-q="q3" data-val="kitakyushu">北九州</button>
      <button type="button" class="diag-opt-btn" data-q="q3" data-val="kyushu">久留米・その他九州</button>
    </div>
  </div>
  <div class="diag-result" data-role="result" aria-live="polite"></div>
  <script type="application/json" data-role="agents">{payload_json}</script>
</section>
""".strip()


def get_diagnosis_script_html() -> str:
    """全ページ共通で動作するVanilla JS診断ロジック（外部通信なし・スマホ向けランキング誘導対応）。"""
    return """<script>
(function(){
  var widgets = document.querySelectorAll('[data-diag-widget="1"]');
  if (!widgets.length) return;

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function resolveRankingAnchor() {
    var mainRanking = document.getElementById('agentRankingSection');
    if (mainRanking) return '#agentRankingSection';
    var sideRanking = document.getElementById('sidebarRankingSection');
    if (sideRanking) return '#sidebarRankingSection';
    return '#sidebarRankingSection';
  }

  function pickRecommendation(agents, ans) {
    if (!agents || !agents.length) return null;
    var a0 = agents[0];
    var a1 = agents[1] || a0;
    var a2 = agents[2] || a1;

    var mainAg = a0;
    var subAg = a1;
    var reason = '総合力と求人数を兼ね備えており、希望条件に合う案件を幅広く比較しやすいためです。';

    if (ans.q2 === 'income' || ans.q1 === 'senior') {
      mainAg = a1;
      subAg = a0;
      reason = '非公開求人の質と年収交渉力に定評があり、キャリアアップや管理職・大手志向と相性が良いためです。';
    } else if (ans.q2 === 'support' || ans.q1 === 'young') {
      mainAg = a2;
      subAg = a0;
      reason = '書類添削や面接対策など伴走サポートが丁寧で、20代・第二新卒や未経験からの挑戦を後押ししやすいためです。';
    } else if (ans.q2 === 'balance' || ans.q3 === 'kitakyushu' || ans.q3 === 'kyushu') {
      mainAg = a0;
      subAg = a2;
      reason = '九州エリアの案件網羅性とオンライン面談の柔軟さがあり、定着や働き方改善を狙いやすいためです。';
    }
    if (subAg.name === mainAg.name) {
      subAg = agents.find(function(x){ return x.name !== mainAg.name; }) || a1;
    }
    return { mainAg: mainAg, subAg: subAg, reason: reason };
  }

  widgets.forEach(function(w){
    var dataEl = w.querySelector('script[data-role="agents"]');
    var agents = [];
    try { agents = JSON.parse(dataEl ? dataEl.textContent : '[]') || []; } catch (e) { agents = []; }
    var state = { q1: '', q2: '', q3: '' };
    var progressEl = w.querySelector('[data-role="progress"]');
    var resultEl = w.querySelector('[data-role="result"]');
    var btns = w.querySelectorAll('.diag-opt-btn');

    function updateProgress() {
      var cnt = (state.q1 ? 1 : 0) + (state.q2 ? 1 : 0) + (state.q3 ? 1 : 0);
      if (progressEl) {
        progressEl.textContent = cnt === 3 ? '診断完了（3 / 3 問）' : (cnt + ' / 3 問回答中');
      }
    }

    function renderResult() {
      if (!state.q1 || !state.q2 || !state.q3 || !resultEl) return;
      var rec = pickRecommendation(agents, state);
      if (!rec) return;
      var m = rec.mainAg;
      var s = rec.subAg;
      var areaMap = { tenjin: '天神・博多', kitakyushu: '北九州', kyushu: '久留米・その他九州' };
      var areaLabel = areaMap[state.q3] || '福岡県内';
      var rankingHref = resolveRankingAnchor();
      resultEl.innerHTML =
        '<div style="font-size:0.78rem;font-weight:800;color:#16a34a;margin-bottom:4px;">✅ あなたへの最適マッチング結果（' + escapeHtml(areaLabel) + '対応）</div>' +
        '<div style="font-size:1.15rem;font-weight:800;color:#0f172a;margin-bottom:6px;">◎ 最優先おすすめ：' + escapeHtml(m.name) + '</div>' +
        '<p style="margin:0 0 10px;font-size:0.86rem;color:#334155;">' + escapeHtml(rec.reason) + '</p>' +
        '<div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px;margin-bottom:12px;font-size:0.84rem;color:#1e293b;">' +
          '<strong>＋ 併用おすすめ：</strong>' + escapeHtml(s.name) +
          '<div style="font-size:0.78rem;color:#475569;margin-top:2px;">' + escapeHtml(s.catch) + '</div>' +
        '</div>' +
        '<div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;">' +
          '<a href="' + escapeHtml(m.url) + '" target="_blank" rel="nofollow sponsored noopener" class="cta-btn" style="flex:1;min-width:220px;">' + escapeHtml(m.btn) + '</a>' +
          '<button type="button" class="diag-reset-btn" data-role="reset">もう一度診断する</button>' +
        '</div>' +
        '<a href="' + escapeHtml(rankingHref) + '" class="diag-ranking-link" data-role="ranking-link">▼ 総合ランキング・詳しい比較理由を見る</a>';
      resultEl.classList.remove('is-visible');
      void resultEl.offsetWidth;
      resultEl.classList.add('is-visible');

      var rankLink = resultEl.querySelector('[data-role="ranking-link"]');
      if (rankLink) {
        rankLink.addEventListener('click', function(ev){
          var targetId = (rankLink.getAttribute('href') || '').replace(/^#/, '');
          var targetEl = targetId ? document.getElementById(targetId) : null;
          if (targetEl) {
            ev.preventDefault();
            targetEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
          }
        });
      }

      var resetBtn = resultEl.querySelector('[data-role="reset"]');
      if (resetBtn) {
        resetBtn.addEventListener('click', function(){
          state = { q1: '', q2: '', q3: '' };
          btns.forEach(function(b){ b.classList.remove('selected'); });
          resultEl.classList.remove('is-visible');
          resultEl.innerHTML = '';
          updateProgress();
        });
      }
    }

    btns.forEach(function(btn){
      btn.addEventListener('click', function(){
        var q = btn.getAttribute('data-q');
        var val = btn.getAttribute('data-val');
        if (!q || !val) return;
        state[q] = val;
        w.querySelectorAll('.diag-opt-btn[data-q="' + q + '"]').forEach(function(b){
          b.classList.remove('selected');
        });
        btn.classList.add('selected');
        updateProgress();
        renderResult();
      });
    });
  });
})();
</script>"""


def inject_before_second_h2(body_html: str, snippet: str) -> str:
    """
    各記事の2つ目の<h2>の直前にsnippetを自動挿入する。
    <h2>が2つ未満の場合は末尾付近（または先頭）へフォールバックする。
    """
    if not snippet:
        return body_html
    if 'data-diag-widget="1"' in body_html:
        return body_html
    matches = list(re.finditer(r"<h2\b[^>]*>", body_html, flags=re.IGNORECASE))
    if len(matches) >= 2:
        pos = matches[1].start()
        return body_html[:pos] + snippet + "\n" + body_html[pos:]
    if len(matches) == 1:
        return body_html + "\n" + snippet
    return snippet + "\n" + body_html


# =====================================================================
# ランキング順位バッジ・エージェント比較UI
# =====================================================================
RANK_BADGES: dict[int, str] = {
    1: '<span style="background:linear-gradient(135deg,#fbbf24 0%,#f59e0b 100%);color:#fff;font-weight:bold;font-size:0.7rem;padding:2px 8px;border-radius:999px;box-shadow:0 2px 4px rgba(251,191,36,0.4);">1位</span>',
    2: '<span style="background:linear-gradient(135deg,#94a3b8 0%,#64748b 100%);color:#fff;font-weight:bold;font-size:0.7rem;padding:2px 8px;border-radius:999px;box-shadow:0 2px 4px rgba(148,163,184,0.4);">2位</span>',
    3: '<span style="background:linear-gradient(135deg,#d97706 0%,#b45309 100%);color:#fff;font-weight:bold;font-size:0.7rem;padding:2px 8px;border-radius:999px;box-shadow:0 2px 4px rgba(217,119,6,0.4);flex-shrink:0;white-space:nowrap;">3位</span>',
}


def get_rank_badge(idx: int) -> str:
    if idx in RANK_BADGES:
        return RANK_BADGES[idx]
    return (
        f'<span style="background:#e2e8f0;color:#64748b;font-weight:bold;'
        f'font-size:0.7rem;padding:2px 8px;border-radius:999px;">{idx}位</span>'
    )


def build_quick_comparison_table(agents: list[dict[str, Any]] | None = None) -> str:
    """最初の<h2>直前に挿入する「結論ファースト・おすすめ比較早見表（総合上位3社）」を生成する。"""
    top3, _ = _split_agents_general_and_specialized(agents)
    if not top3:
        return ""
    rows: list[str] = []
    for idx, ag in enumerate(top3, start=1):
        rank = int(ag.get("rank", idx) or idx)
        badge = get_rank_badge(rank)
        name = esc_attr(ag.get("name", ""))
        feature = esc_attr(ag.get("catch", ""))
        strong = esc_attr(ag.get("strong", ""))
        url = esc_attr(ag.get("url", "#"))
        rows.append(
            f"<tr>"
            f"<td>{badge}<br><strong>{name}</strong></td>"
            f"<td>{feature}</td>"
            f"<td>{strong}</td>"
            f'<td style="text-align:center;">'
            f'<a href="{url}" target="_blank" rel="nofollow sponsored noopener" class="cta-btn-sm">'
            f"無料登録 →</a>"
            f"</td>"
            f"</tr>"
        )
    return (
        '<div class="quick-table-wrap">'
        '<div style="padding:10px 14px;background:#eff6ff;border-bottom:1px solid #bfdbfe;'
        'font-size:0.88rem;font-weight:700;color:#1e3a8a;">'
        f"⚡ 結論ファースト：{esc_attr(AREA_NAME)}おすすめ比較早見表（総合上位3社・PR）"
        "</div>"
        '<table class="quick-table">'
        "<thead><tr>"
        "<th>エージェント</th><th>特徴</th><th>おすすめな人</th><th style=\"text-align:center;\">公式</th>"
        "</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table>"
        "</div>"
    )


def inject_before_first_h2(body_html: str, snippet: str) -> str:
    """最初の<h2>タグの直前にsnippetを自動挿入する。<h2>がない場合は先頭に配置する。"""
    if not snippet:
        return body_html
    if not body_html:
        return snippet
    if 'class="quick-table-wrap"' in body_html:
        return body_html
    match = re.search(r"<h2\b[^>]*>", body_html, flags=re.IGNORECASE)
    if match:
        pos = match.start()
        return body_html[:pos] + snippet + "\n" + body_html[pos:]
    return snippet + "\n" + body_html


def _render_agent_card(ag: dict[str, Any], badge_html: str, is_specialized: bool = False) -> str:
    name = esc_attr(ag.get("name", ""))
    catch = esc_attr(ag.get("catch", ""))
    area_spec = esc_attr(ag.get("area_spec", ""))
    job_count = esc_attr(ag.get("job_count", ""))
    strong = esc_attr(ag.get("strong", ""))
    url = esc_attr(ag.get("url", "#"))
    btn = esc_attr(ag.get("btn", "公式サイトで詳細を見る →"))

    rank_reason_raw = str(ag.get("rank_reason") or "").strip()
    rank_reason_html = (
        f'<div class="rank-reason-box"><strong>📌 この順位の理由（選定根拠）：</strong>{esc_attr(rank_reason_raw)}</div>'
        if rank_reason_raw and not is_specialized
        else ""
    )
    rating_table_html = _build_rating_table_html(ag) if not is_specialized else ""

    target_audience_raw = str(ag.get("target_audience") or "").strip()
    target_audience_html = (
        f'<div class="target-audience-box"><strong>🎯 対象者・支援内容：</strong>{esc_attr(target_audience_raw)}</div>'
        if target_audience_raw
        else ""
    )

    return (
        f'<div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;'
        f'padding:18px;margin-bottom:14px;box-shadow:0 1px 3px rgba(0,0,0,0.05);">'
        f'<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:8px;">'
        f'{badge_html}<h4 style="margin:0;font-size:1.12rem;border:none;padding:0;">'
        f'<a href="{url}" target="_blank" rel="nofollow sponsored noopener" '
        f'style="color:#1e3a8a;text-decoration:none;">{name}</a></h4></div>'
        f'<p style="margin:0 0 10px;font-size:0.9rem;color:#0f172a;font-weight:bold;">{catch}</p>'
        f'{target_audience_html}'
        f'{rank_reason_html}'
        f'{rating_table_html}'
        f'<div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:6px;'
        f'padding:10px 12px;font-size:0.85rem;line-height:1.6;margin-bottom:12px;">'
        f'<div style="color:#475569;"><strong style="color:#1e293b;">📍 対応：</strong> {area_spec}</div>'
        f'<div style="color:#475569;"><strong style="color:#1e293b;">💼 求人数：</strong> {job_count}</div>'
        f'<div style="color:#475569;"><strong style="color:#1e293b;">✨ 強み：</strong> {strong}</div>'
        f'</div>'
        f'<p style="margin:0;text-align:center;">'
        f'<a href="{url}" target="_blank" rel="nofollow sponsored noopener" class="cta-btn">{btn}</a>'
        f'</p></div>'
    )


def get_agent_ranking_html(is_article_page: bool = False) -> str:
    """
    記事末尾・詳細ページ用のエージェント比較ランキングボックスを生成する。
    総合上位3社（5段階評価スコア表・選定根拠付き）と「特化型サポート枠」を明確に分離して表示する。
    """
    general_agents, specialized_agents = _split_agents_general_and_specialized(AGENTS)
    if not general_agents and not specialized_agents:
        return ""

    cards: list[str] = []
    for idx, ag in enumerate(general_agents, start=1):
        rank = int(ag.get("rank", idx) or idx)
        cards.append(_render_agent_card(ag, get_rank_badge(rank), is_specialized=False))

    specialized_html = ""
    if specialized_agents:
        sp_cards = []
        for ag in specialized_agents:
            label = esc_attr(ag.get("badge_label") or "特化型サポート枠（障害者雇用・配慮ある職場）")
            sp_badge = f'<span class="specialized-badge">{label}</span>'
            sp_cards.append(_render_agent_card(ag, sp_badge, is_specialized=True))
        specialized_html = (
            '<div class="specialized-box">'
            '<h4 style="margin:0 0 6px;font-size:1.02rem;color:#0f766e;border:none;padding:0;">'
            '🧩 特化型サポート枠（目的・状況に応じた提携サービス）</h4>'
            '<p style="margin:0 0 12px;font-size:0.82rem;color:#334155;">'
            '総合3社とあわせて、特定の支援体制や配慮ある職場環境を重視する場合に検討できる専門サービスです。</p>'
            + "".join(sp_cards)
            + "</div>"
        )

    title_text = f"🏆 {AREA_NAME}おすすめ転職エージェント比較ランキング（総合3社・PR）"
    return (
        f'<section id="agentRankingSection" class="ad-box agent-ranking-box" '
        f'style="background:#ffffff;border:2px solid #cbd5e1;'
        f'border-radius:10px;padding:20px;margin:24px 0;box-shadow:0 4px 6px -1px rgba(0,0,0,0.05);">'
        f'<p style="margin:0 0 8px;font-size:0.75rem;color:#64748b;text-align:right;">'
        f'※本ページはプロモーションが含まれています（PR）</p>'
        f'<h3 style="margin:0 0 14px;font-size:1.15rem;color:#1e3a8a;'
        f'border-bottom:2px solid #e2e8f0;padding-bottom:10px;">{esc_attr(title_text)}</h3>'
        f'{"".join(cards)}{specialized_html}</section>'
    )


def build_sidebar_ranking_html() -> str:
    """サイドバー用のコンパクトランキング（総合上位3社・5段階評価＆選定根拠付き）を生成する。"""
    general_agents, _ = _split_agents_general_and_specialized(AGENTS)
    if not general_agents:
        return ""
    items: list[str] = []
    for idx, ag in enumerate(general_agents[:3], start=1):
        rank = int(ag.get("rank", idx) or idx)
        badge = get_rank_badge(rank)
        name = esc_attr(ag.get("name", ""))
        url = esc_attr(ag.get("url", "#"))
        catch = esc_attr(ag.get("catch", ""))
        reason = str(ag.get("rank_reason") or "").strip()
        reason_html = (
            f'<div style="background:#eff6ff;border-left:3px solid #1e3a8a;padding:5px 8px;'
            f'border-radius:4px;font-size:0.72rem;color:#1e293b;margin-bottom:8px;line-height:1.45;">'
            f'<strong>理由：</strong>{esc_attr(reason)}</div>'
            if reason
            else ""
        )
        rating_grid = _build_sidebar_rating_html(ag)
        items.append(
            f'<div style="padding:10px 0;border-bottom:1px dashed #e2e8f0;">'
            f'<div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">'
            f'{badge}<strong style="font-size:0.9rem;color:#0f172a;">{name}</strong></div>'
            f'<p style="margin:0 0 6px;font-size:0.78rem;color:#475569;line-height:1.45;">{catch}</p>'
            f'{rating_grid}'
            f'{reason_html}'
            f'<a href="{url}" target="_blank" rel="nofollow sponsored noopener" '
            f'class="cta-btn-sm" style="width:100%;text-align:center;">公式サイトを見る →</a>'
            f'</div>'
        )
    return (
        '<div id="sidebarRankingSection" class="side-card">'
        f'<h3>🏆 {esc_attr(AREA_NAME)}ランキング</h3>'
        f'{"".join(items)}'
        '</div>'
    )


# =====================================================================
# 会話吹き出しUI・出現順ラベル補完（SVG色コード判定を完全廃止）
# =====================================================================
def generate_speech_bubble_dialogue(
    seeker_text: str = "【ここに悩み・疑問文を記述】",
    editor_text: str = "【ここにプロ視点の具体的アドバイスを記述】",
) -> str:
    seeker_icon = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="48" height="48" '
        'style="flex-shrink:0;border-radius:50%;background:#f1f5f9;border:2px solid #cbd5e1;">'
        '<circle cx="32" cy="28" r="18" fill="#fde68a"/>'
        '<circle cx="25" cy="24" r="3" fill="#374151"/>'
        '<circle cx="39" cy="24" r="3" fill="#374151"/>'
        '<path d="M22 38 Q32 46 42 38" stroke="#374151" stroke-width="2.5" fill="none" stroke-linecap="round"/>'
        '</svg>'
    )
    advisor_icon = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="48" height="48" '
        'style="flex-shrink:0;border-radius:50%;background:#dcfce7;border:2px solid #16a34a;">'
        '<circle cx="32" cy="26" r="16" fill="#86efac"/>'
        '<path d="M16 52 Q32 38 48 52 Z" fill="#1e3a8a"/>'
        '<circle cx="26" cy="22" r="2.5" fill="#166534"/>'
        '<circle cx="38" cy="22" r="2.5" fill="#166534"/>'
        '<path d="M24 34 Q32 38 40 34" stroke="#166534" stroke-width="2.5" fill="none" stroke-linecap="round"/>'
        '</svg>'
    )
    block = (
        '<div class="dialogue-block" style="margin:28px 0;">'
        '<div style="display:flex;gap:12px;align-items:flex-start;margin-bottom:18px;">'
        f'{seeker_icon}'
        '<div style="flex:1;background:#f8fafc;border:1px solid #e2e8f0;border-radius:16px;'
        'padding:14px 16px;position:relative;box-shadow:0 2px 8px rgba(0,0,0,0.04);">'
        f'<strong style="color:#475569;font-size:0.85rem;display:block;margin-bottom:4px;">{esc_attr(SEEKER_PERSONA_TITLE)}</strong>'
        f'<p style="margin:0;color:#1e293b;font-size:0.9rem;line-height:1.7;">{esc_attr(seeker_text)}</p>'
        '</div></div>'
        '<div style="display:flex;gap:12px;align-items:flex-start;flex-direction:row-reverse;">'
        f'{advisor_icon}'
        '<div style="flex:1;background:#f0f9ff;border:1px solid #bae6fd;border-left:4px solid #1e3a8a;'
        'border-radius:16px;padding:14px 16px;position:relative;box-shadow:0 2px 8px rgba(30,58,138,0.06);">'
        f'<strong style="color:#1e3a8a;font-size:0.85rem;display:block;margin-bottom:4px;">{esc_attr(EDITOR_PERSONA_TITLE)}</strong>'
        f'<p style="margin:0;color:#1e293b;font-size:0.9rem;line-height:1.7;">{esc_attr(editor_text)}</p>'
        '</div></div></div>'
    )
    return ensure_dialogue_labels(block)


def ensure_dialogue_labels(body_html: str) -> str:
    """
    SVGの色コード判定を完全に廃止し、会話ブロック内の出現順番
    （1個目=求職者、2個目=編集部、以降交互）で100%確実に縦並びラベルを割り当てる。
    """
    if not body_html:
        return body_html

    container_style = (
        "width:56px;flex-shrink:0;display:flex;flex-direction:column;align-items:center;"
    )
    seeker_label_style = (
        "font-size:0.72rem;font-weight:bold;color:#475569;text-align:center;"
        "margin-top:4px;line-height:1.2;white-space:nowrap;"
    )
    editor_label_style = (
        "font-size:0.72rem;font-weight:bold;color:#1e3a8a;text-align:center;"
        "margin-top:4px;line-height:1.2;white-space:nowrap;"
    )

    cleaned = re.sub(
        r'<span\b[^>]*>\s*(?:求職者|編集部アドバイザー|編集部)\s*</span>',
        "",
        body_html,
        flags=re.DOTALL,
    )

    counter = {"idx": 0}

    def _assign_by_order(match: re.Match[str]) -> str:
        svg_html = match.group(0)
        order = counter["idx"]
        counter["idx"] += 1
        if order % 2 == 0:
            role_text = SEEKER_LABEL_SHORT
            label_style = seeker_label_style
        else:
            role_text = EDITOR_LABEL_SHORT
            label_style = editor_label_style
        return (
            f'<div class="dialogue-avatar" style="{container_style}">'
            f"{svg_html}"
            f'<span style="{label_style}">{role_text}</span>'
            f"</div>"
        )

    cleaned = re.sub(
        r'<div\b[^>]*class="dialogue-avatar"[^>]*>\s*(<svg\b[^>]*>.*?</svg>)\s*</div>',
        r"\1",
        cleaned,
        flags=re.DOTALL,
    )
    return re.sub(r"<svg\b[^>]*>.*?</svg>", _assign_by_order, cleaned, flags=re.DOTALL)


# =====================================================================
# 比較棒グラフ・カテゴリ判定・メタ情報バー・E-E-A-Tボックス
# =====================================================================
def generate_comparison_bar_chart(title: str, items: list[tuple[str, int, str]]) -> str:
    bars = ""
    for label, pct, note in items:
        pct_val = max(0, min(100, int(pct)))
        bars += (
            f'<div style="margin-bottom:14px;">'
            f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">'
            f'<span style="font-weight:bold;color:#1e293b;font-size:0.9rem;">{esc_attr(label)}</span>'
            f'<span style="color:#1e3a8a;font-weight:bold;font-size:0.9rem;">{pct_val}%</span></div>'
            f'<div style="height:14px;background:#e2e8f0;border-radius:7px;overflow:hidden;">'
            f'<div style="width:{pct_val}%;height:100%;background:linear-gradient(90deg,#1e3a8a 0%,#2563eb 100%);border-radius:7px;"></div></div>'
            f'<p style="margin:4px 0 0;font-size:0.78rem;color:#64748b;">{esc_attr(note)}</p></div>'
        )
    return (
        f'<div class="comparison-chart" style="background:#ffffff;border:1px solid #e2e8f0;'
        f'border-radius:12px;padding:20px;margin:24px 0;box-shadow:0 2px 8px rgba(0,0,0,0.04);">'
        f'<h3 style="margin:0 0 16px;font-size:1.05rem;color:#1e3a8a;'
        f'border-bottom:2px solid #e2e8f0;padding-bottom:10px;">📊 {esc_attr(title)}</h3>'
        f"{bars}</div>"
    )


def get_category_label(title: str) -> str:
    t = title.lower()
    if any(w in t for w in ["エージェント", "サイト", "比較", "おすすめ"]):
        return "エージェント比較"
    if any(w in t for w in ["面接", "職務経歴書", "履歴書", "志望動機", "選考"]):
        return "書類・面接対策"
    if any(w in t for w in ["uターン", "iターン", "移住", "ビッグバン"]):
        return "地域・エリア"
    if any(w in t for w in ["20代", "30代", "未経験", "異業種", "女性"]):
        return "キャリア戦略"
    if any(w in t for w in ["年収", "給与", "相場", "手取り"]):
        return "年収・給与相場"
    if any(w in t for w in ["天神", "博多", "北九州", "福岡"]):
        return "地域・エリア"
    return "転職ノウハウ"


def build_article_meta_bar(title: str, date_str: str, body_html: str, update_str: str = "") -> str:
    cat = get_category_label(title)
    text_only = re.sub(r"<[^>]+>", "", body_html or "")
    read_min = max(1, (len(text_only) + 599) // 600)
    update_part = f" / 更新日: {esc_attr(update_str)}" if update_str else ""
    author_name = esc_attr(AUTHOR_PROFILE.get("name", EDITOR_PERSONA_TITLE))
    return (
        '<div class="article-meta-bar" style="display:flex;flex-wrap:wrap;gap:12px;'
        'align-items:center;margin-bottom:16px;padding:12px 16px;background:#f8fafc;'
        'border:1px solid #e2e8f0;border-radius:8px;font-size:0.85rem;color:#475569;">'
        f'<span style="background:#1e3a8a;color:#fff;padding:4px 10px;border-radius:4px;'
        f'font-size:0.75rem;font-weight:bold;">{esc_attr(cat)}</span>'
        f"<span>公開日: {esc_attr(date_str)}{update_part}</span>"
        f"<span>読了目安: 約{read_min}分</span>"
        f"<span>執筆・監修: {author_name}</span>"
        "</div>"
    )


def build_author_policy_box() -> str:
    """config.py の AUTHOR_PROFILE（運営者情報・評価基準・PR表記・免責）を記事末尾に出力する。"""
    name = esc_attr(AUTHOR_PROFILE.get("name", EDITOR_PERSONA_TITLE))
    specialty = esc_attr(AUTHOR_PROFILE.get("specialty", ""))
    desc = esc_attr(AUTHOR_PROFILE.get("description", ""))
    policy = esc_attr(AUTHOR_PROFILE.get("editorial_policy", ""))
    pr = esc_attr(AUTHOR_PROFILE.get("pr_disclosure", ""))
    disclaimer = esc_attr(AUTHOR_PROFILE.get("disclaimer", ""))
    reviewed = esc_attr(AUTHOR_PROFILE.get("last_reviewed_note", ""))
    return (
        '<section class="author-policy-box" style="margin:26px 0;padding:18px;background:#f8fafc;'
        'border:1px solid #cbd5e1;border-radius:10px;font-size:0.85rem;color:#334155;line-height:1.7;">'
        f'<h3 style="margin:0 0 10px;font-size:1rem;color:#1e3a8a;border-bottom:1px solid #cbd5e1;padding-bottom:6px;">'
        f"📝 運営者情報・評価基準・編集方針</h3>"
        f'<p style="margin:0 0 6px;"><strong>運営・監修：</strong>{name}</p>'
        f'<p style="margin:0 0 6px;"><strong>専門領域：</strong>{specialty}</p>'
        f'<p style="margin:0 0 8px;">{desc}</p>'
        f'<p style="margin:0 0 6px;"><strong>評価基準・編集方針：</strong>{policy}</p>'
        f'<p style="margin:0 0 6px;"><strong>広告・PR表記：</strong>{pr}</p>'
        f'<p style="margin:0;"><strong>免責事項：</strong>{disclaimer} {reviewed}</p>'
        "</section>"
    )


# =====================================================================
# 重複排除・関連記事・共通レイアウト
# =====================================================================
def deduplicate_articles(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """URL（path / repo_url）またはタイトルが重複する記事を自動除外する。"""
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    unique: list[dict[str, Any]] = []
    for art in articles or []:
        if not isinstance(art, dict):
            continue
        title = re.sub(r"\s+", " ", str(art.get("title") or "").strip()).lower()
        path = str(art.get("path") or "").strip().lower()
        repo_url = str(art.get("repo_url") or "").strip().lower()
        if not title or not path:
            continue
        if path in seen_urls or (repo_url and repo_url in seen_urls) or title in seen_titles:
            continue
        seen_urls.add(path)
        if repo_url:
            seen_urls.add(repo_url)
        seen_titles.add(title)
        unique.append(art)
    return unique


def get_related_html(curr_title: str, curr_path: str, db: list[dict[str, Any]], prefix: str = "../") -> str:
    deduped = deduplicate_articles(db)
    words = [t.lower() for t in TAGS_LIST] + [
        AREA_NAME.lower(), "転職", "福岡", "天神", "博多", "北九州", "年収", "面接", "エージェント"
    ]
    hits = [w for w in words if w in curr_title.lower()]
    pool = [x for x in deduped if x.get("path") != curr_path]
    scored = []
    for x in pool:
        tl = str(x.get("title") or "").lower()
        sc = sum(1 for w in hits if w in tl)
        scored.append((sc, x))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    picks = [x for _, x in scored[:3]]
    if not picks:
        return ""
    lis = "".join(
        f'<li style="margin-bottom:8px;">'
        f'<a href="{esc_attr(prefix + x["path"])}" style="color:#2563eb;text-decoration:none;">'
        f'{esc_attr(x["title"])}</a></li>'
        for x in picks
    )
    return (
        '<div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;'
        'padding:16px;margin:20px 0;box-shadow:0 1px 3px rgba(0,0,0,0.05);">'
        '<h3 style="margin:0 0 10px;font-size:1rem;color:#1e3a8a;border:none;padding:0;">🔗 関連記事</h3>'
        f'<ul style="margin:0;padding-left:18px;">{lis}</ul></div>'
    )


def _render_shell(
    page_title: str,
    meta_desc: str,
    main_html: str,
    prefix: str = "",
    rel_path: str = "",
    is_article: bool = False,
    extra_head_html: str = "",
    extra_script_html: str = "",
) -> str:
    """全ページ共通のHTMLシェル（濃紺ヘッダー・サイドバー・フッター・3問診断JS）を生成する。"""
    ogp = build_ogp_tags(page_title, meta_desc, rel_path=rel_path, is_article=is_article)
    d1_file = esc_attr(DICT_1.get("html_file", "glossary.html"))
    d2_file = esc_attr(DICT_2.get("html_file", "ai-dict.html"))
    author_name = esc_attr(AUTHOR_PROFILE.get("name", EDITOR_PERSONA_TITLE))
    sidebar_ranking = build_sidebar_ranking_html()
    diag_script = get_diagnosis_script_html()

    logo_val = str(SITE_LOGO or "").strip()
    if logo_val.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".svg")):
        logo_src = logo_val if logo_val.startswith(("http://", "https://", "/")) else f"{prefix}{logo_val.lstrip('/')}"
        logo_inner = f'<img src="{esc_attr(logo_src)}" alt="{esc_attr(SITE_NAME)}">'
    else:
        logo_inner = esc_attr(logo_val)

    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc_attr(page_title)}</title>
<meta name="description" content="{esc_attr(meta_desc[:140])}">
{SVG_FAVICON}
{ogp}
{extra_head_html}
<style>{COMMON_CSS}</style>
</head>
<body>
<header class="site-header">
  <div class="header-inner">
    <div class="site-logo"><a href="{prefix}index.html">{logo_inner}</a></div>
    <nav class="header-nav">
      <a href="{prefix}index.html">トップ</a>
      <a href="{prefix}{d1_file}">{esc_attr(DICT_1.get("title", "転職辞典"))}</a>
      <a href="{prefix}{d2_file}">{esc_attr(DICT_2.get("title", "業界辞典"))}</a>
      <a href="{prefix}privacy.html">運営者情報・ポリシー</a>
    </nav>
  </div>
</header>
<div class="container">
  <main class="main-card">
    {main_html}
  </main>
  <aside class="sidebar">
    {sidebar_ranking}
    <div class="side-card">
      <h3>📚 2大用語辞典</h3>
      <ul style="margin:0;padding-left:18px;font-size:0.86rem;line-height:1.9;">
        <li><a href="{prefix}{d1_file}">{esc_attr(DICT_1.get("title", "転職辞典"))}</a></li>
        <li><a href="{prefix}{d2_file}">{esc_attr(DICT_2.get("title", "業界辞典"))}</a></li>
      </ul>
    </div>
    <div class="side-card">
      <h3>👤 運営・監修</h3>
      <p style="margin:0 0 6px;font-weight:700;color:#0f172a;font-size:0.9rem;">{author_name}</p>
      <p style="margin:0 0 10px;font-size:0.8rem;color:#475569;line-height:1.6;">{esc_attr(AUTHOR_PROFILE.get("description", ""))}</p>
      <a href="{prefix}privacy.html" style="font-size:0.8rem;">評価基準・プライバシーポリシー →</a>
    </div>
  </aside>
</div>
<footer class="site-footer">
  <div class="footer-inner">
    <div><strong>{esc_attr(SITE_NAME)}</strong>（運営：{author_name}）</div>
    <div><a href="{prefix}index.html">トップ</a> ｜ <a href="{prefix}{d1_file}">転職辞典</a> ｜ <a href="{prefix}{d2_file}">業界辞典</a> ｜ <a href="{prefix}privacy.html">運営者情報・免責事項</a> ｜ <a href="{prefix}privacy.html#contact">お問い合わせ</a></div>
    <div style="font-size:0.75rem;color:#94a3b8;line-height:1.6;">
      ※当サイトの一部リンクにはアフィリエイト広告（PR）が含まれます。<br>
      ※当サイトは福岡・九州エリアの転職エージェントを比較・紹介する情報メディアであり、直接の職業紹介や求人斡旋は行っておりません。
    </div>
  </div>
</footer>
{diag_script}
{extra_script_html}
</body>
</html>"""


# =====================================================================
# 各ページビルダー（記事・TOP・2大用語辞典・privacy.html）
# =====================================================================
def build_article_page(
    title: str,
    body_html: str,
    date_str: str,
    rel_path: str,
    db: list[dict[str, Any]] | None = None,
    meta_desc: str = "",
    update_str: str = "",
    faq_items: list[dict[str, str]] | None = None,
) -> str:
    """個別記事HTMLを生成する（比較早見表・2つ目h2直前3問診断・ラベル補完・FAQ・JSON-LD・運営者情報を自動反映）。"""
    clean_body = ensure_dialogue_labels(body_html)
    quick_table = build_quick_comparison_table(AGENTS)
    clean_body = inject_before_first_h2(clean_body, quick_table)
    slug = re.sub(r"[^a-zA-Z0-9_-]", "_", rel_path or "article")
    diag_widget = build_diagnosis_widget_html(widget_id=f"diagArticle_{slug}")
    clean_body = inject_before_second_h2(clean_body, diag_widget)

    meta_bar = build_article_meta_bar(title, date_str, clean_body, update_str=update_str)
    faq_html = build_faq_html(faq_items)
    author_box = build_author_policy_box()
    agent_box = get_agent_ranking_html(is_article_page=True)
    related_html = get_related_html(title, rel_path, db or [], prefix="../")

    article_url = f"{SITE_URL.rstrip('/')}/{rel_path.lstrip('/')}"
    extra_head = build_json_ld(title, date_str, article_url) + "\n" + build_faq_json_ld(faq_items)
    desc = meta_desc or re.sub(r"<[^>]+>", "", clean_body)[:120]

    main_html = (
        f"<h1>{esc_attr(title)}</h1>"
        f"{meta_bar}"
        f'<div class="article-body">{clean_body}</div>'
        f"{faq_html}"
        f"{author_box}"
        f"{agent_box}"
        f"{related_html}"
        '<div class="back-link"><a href="../index.html">← 記事一覧へ戻る</a></div>'
    )
    return _render_shell(
        page_title=f"{title}｜{SITE_NAME}",
        meta_desc=desc,
        main_html=main_html,
        prefix="../",
        rel_path=rel_path,
        is_article=True,
        extra_head_html=extra_head,
    )


def build_index_page(articles: list[dict[str, Any]]) -> str:
    """TOPページHTMLを生成する（3問タップ診断＋新着記事一覧・タグ絞り込みのスリム構成・#noresは初期空）。"""
    unique_articles = deduplicate_articles(articles)
    cards: list[str] = []
    for art in unique_articles:
        title = str(art.get("title") or "")
        path = str(art.get("path") or "")
        date_str = str(art.get("date") or "")
        cat = get_category_label(title)
        raw_tags = art.get("tags") if isinstance(art.get("tags"), list) else []
        clean_tags = [str(t).strip() for t in raw_tags if str(t).strip()]
        data_tags_val = ",".join(t.lower() for t in clean_tags)
        tag_badges_html = (
            '<div class="card-tags">'
            + "".join(f'<span class="card-tag-badge">{esc_attr(t)}</span>' for t in clean_tags)
            + "</div>"
            if clean_tags
            else ""
        )
        cards.append(
            f'<article class="article-card" data-title="{esc_attr(title.lower())}" '
            f'data-cat="{esc_attr(cat)}" data-tags="{esc_attr(data_tags_val)}">'
            f'<div style="display:flex;justify-content:space-between;align-items:center;font-size:0.75rem;color:#64748b;">'
            f'<span style="background:#eff6ff;color:#1e3a8a;padding:2px 8px;border-radius:4px;font-weight:700;">{esc_attr(cat)}</span>'
            f'<span>{esc_attr(date_str)}</span></div>'
            f'<h3><a href="{esc_attr(path)}">{esc_attr(title)}</a></h3>'
            f'{tag_badges_html}'
            f'</article>'
        )

    tags_html = '<button class="tag-btn active" type="button" data-filter="">すべて</button>' + "".join(
        f'<button class="tag-btn" type="button" data-filter="{esc_attr(t.lower())}">{esc_attr(t)}</button>'
        for t in TAGS_LIST
    )
    diag_widget = build_diagnosis_widget_html(widget_id="diagTop")

    # #nores は初期HTMLにテキストを一切持たせず空コンテナにする（SEOクリーン化）
    main_html = (
        f'<h1 style="margin-bottom:8px;">{esc_attr(SITE_NAME)}</h1>'
        f'<p style="margin:0 0 18px;color:#475569;font-size:0.92rem;">{esc_attr(SITE_DESC)}</p>'
        f"{diag_widget}"
        '<h2 style="margin-top:24px;">📰 新着転職ガイド・記事一覧</h2>'
        '<input id="searchInput" class="search-box" type="search" placeholder="キーワードで記事を検索（例：IT、天神、年収、面接）">'
        f'<div class="tag-list">{tags_html}</div>'
        f'<div id="articleGrid" class="article-grid">{"".join(cards)}</div>'
        '<div id="nores"></div>'
    )

    js = """<script>
(function(){
  var input = document.getElementById('searchInput');
  var grid = document.getElementById('articleGrid');
  var nores = document.getElementById('nores');
  var btns = document.querySelectorAll('.tag-btn');
  var activeTag = '';
  function hasTag(csv, target){
    if (!target) return true;
    var parts = String(csv || '').split(',');
    for (var i = 0; i < parts.length; i++){
      if (parts[i].trim() === target) return true;
    }
    return false;
  }
  function filter(){
    var q = (input ? input.value : '').trim().toLowerCase();
    var cards = grid ? grid.querySelectorAll('.article-card') : [];
    var shown = 0;
    cards.forEach(function(c){
      var t = (c.getAttribute('data-title') || '');
      var cat = (c.getAttribute('data-cat') || '').toLowerCase();
      var tags = (c.getAttribute('data-tags') || '').toLowerCase();
      var okQ = !q || t.indexOf(q) !== -1 || cat.indexOf(q) !== -1 || tags.indexOf(q) !== -1;
      var okT = !activeTag || hasTag(tags, activeTag);
      var vis = okQ && okT;
      c.style.display = vis ? '' : 'none';
      if (vis) shown++;
    });
    if (nores) {
      nores.textContent = (shown === 0 && (q || activeTag))
        ? '該当する記事が見つかりませんでした。別のキーワードをお試しください。'
        : '';
      nores.style.padding = nores.textContent ? '20px' : '0';
      nores.style.textAlign = 'center';
      nores.style.color = '#64748b';
    }
  }
  if (input) input.addEventListener('input', filter);
  btns.forEach(function(b){
    b.addEventListener('click', function(){
      btns.forEach(function(x){ x.classList.remove('active'); });
      b.classList.add('active');
      activeTag = (b.getAttribute('data-filter') || '').toLowerCase();
      filter();
    });
  });
})();
</script>"""

    return _render_shell(
        page_title=SITE_NAME,
        meta_desc=SITE_DESC,
        main_html=main_html,
        prefix="",
        rel_path="",
        is_article=False,
        extra_script_html=js,
    )


def build_dictionary_page(dict_conf: dict[str, Any], terms: list[dict[str, Any]]) -> str:
    """2大用語辞典ページ（glossary.html / ai-dict.html）を生成する。"""
    title = str(dict_conf.get("title") or "用語辞典")
    desc = str(dict_conf.get("desc") or "")
    rel_file = str(dict_conf.get("html_file") or "glossary.html")
    seen_terms: set[str] = set()
    cards: list[str] = []
    for item in terms or []:
        if not isinstance(item, dict):
            continue
        term = str(item.get("term") or "").strip()
        if not term or term.lower() in seen_terms:
            continue
        seen_terms.add(term.lower())
        cat = str(item.get("cat") or "基礎知識")
        t_desc = str(item.get("desc") or "")
        cards.append(
            f'<div class="dict-card">'
            f'<div style="font-size:0.75rem;color:#1e3a8a;font-weight:700;margin-bottom:4px;">{esc_attr(cat)}</div>'
            f'<h3 style="margin:0 0 6px;border:none;padding:0;font-size:1.05rem;">{esc_attr(term)}</h3>'
            f'<p style="margin:0;font-size:0.9rem;color:#334155;">{esc_attr(t_desc)}</p>'
            f'</div>'
        )
    main_html = (
        f"<h1>{esc_attr(title)}</h1>"
        f'<p style="margin:0 0 18px;color:#475569;font-size:0.92rem;">{esc_attr(desc)}</p>'
        f'{"".join(cards)}'
        '<div class="back-link"><a href="index.html">← トップページへ戻る</a></div>'
    )
    return _render_shell(
        page_title=f"{title}｜{SITE_NAME}",
        meta_desc=desc or SITE_DESC,
        main_html=main_html,
        prefix="",
        rel_path=rel_file,
        is_article=False,
    )


def build_privacy_page() -> str:
    """運営者情報・評価基準・調査プロセス・プライバシーポリシーページ（privacy.html）を生成する。"""
    name = esc_attr(AUTHOR_PROFILE.get("name", EDITOR_PERSONA_TITLE))
    specialty = esc_attr(AUTHOR_PROFILE.get("specialty", ""))
    desc = esc_attr(AUTHOR_PROFILE.get("description", ""))
    policy = esc_attr(AUTHOR_PROFILE.get("editorial_policy", ""))
    author_box = (
        '<section class="author-policy-box" style="margin:26px 0;padding:18px;background:#f8fafc;'
        'border:1px solid #cbd5e1;border-radius:10px;font-size:0.85rem;color:#334155;line-height:1.7;">'
        '<h3 style="margin:0 0 10px;font-size:1rem;color:#1e3a8a;border-bottom:1px solid #cbd5e1;padding-bottom:6px;">'
        '📝 運営者情報・評価基準・編集方針</h3>'
        f'<p style="margin:0 0 6px;"><strong>運営・監修：</strong>{name}</p>'
        f'<p style="margin:0 0 6px;"><strong>専門領域：</strong>{specialty}</p>'
        f'<p style="margin:0 0 8px;">{desc}</p>'
        f'<p style="margin:0;"><strong>評価基準・編集方針：</strong>{policy}</p>'
        '</section>'
    )
    contact_url = get_contact_url()
    if contact_url:
        contact_cta = (
            f'<p style="margin:14px 0 0;">'
            f'<a href="{esc_attr(contact_url)}" target="_blank" rel="noopener" class="contact-btn">'
            f'お問い合わせフォームを開く（別タブ） →</a></p>'
        )
    else:
        contact_cta = (
            '<p style="margin:14px 0 0;font-size:0.86rem;color:#64748b;">'
            '現在お問い合わせフォームURLが未設定のため、準備完了後にご案内いたします。</p>'
        )
    contact_section = (
        '<section id="contact" class="contact-box">'
        '<h2>📩 お問い合わせ窓口</h2>'
        '<p style="margin:0;color:#334155;font-size:0.92rem;">'
        '記事内容に関するご意見・修正依頼・掲載に関するお問い合わせは、'
        '以下の専用フォームより受け付けております（通常2〜3営業日以内に確認いたします）。'
        '</p>'
        f'{contact_cta}'
        '</section>'
    )
    main_html = (
        "<h1>運営者情報・評価基準・プライバシーポリシー</h1>"
        f"{author_box}"
        "<h2>調査プロセスと編集方針</h2>"
        "<p>当メディアでは、求職者が福岡・九州エリアの転職市場を客観的に把握できるよう、"
        "公的統計データと各サービスの公開情報・独自ヒアリングを組み合わせた評価基準を策定しています。</p>"
        '<table class="methodology-table" aria-label="調査・評価基準プロセス">'
        "<thead><tr><th>調査・評価区分</th><th>参照ソース・手法</th><th>反映内容</th></tr></thead>"
        "<tbody>"
        "<tr><td><strong>公的雇用統計</strong></td>"
        "<td>厚生労働省「一般職業紹介状況」、福岡労働局・ハローワークの公開統計データ</td>"
        "<td>地域別の有効求人倍率、産業別ニーズ、年収水準の背景分析・記事解説に反映</td></tr>"
        "<tr><td><strong>サービス公開情報</strong></td>"
        "<td>各転職エージェントの公式サイト、拠点情報、公開求人数・支援メニュー</td>"
        "<td>対応エリア、得意領域、特化型サポート枠（対象者要件・配慮体制）の事実確認</td></tr>"
        "<tr><td><strong>利用者の口コミ・実態調査</strong></td>"
        "<td>利用者の口コミ傾向・面談フロー・紹介実績に関する独自ヒアリングおよび定期的な情報確認</td>"
        "<td>5段階評価スコア表（求人数・福岡拠点・通いやすさ・サポートの手厚さ・未経験・20代対応・総合バランス）と選定根拠の算出</td></tr>"
        "</tbody></table>"
        "<ul>"
        "<li><strong>中立性・順位の透明性：</strong>広告掲載の有無にかかわらず、地域適合性・支援体制・実績の総合評価に基づき順位と選定理由を明記します。</li>"
        "<li><strong>定期更新・誤記訂正：</strong>求人動向やサービス仕様の変更を確認した際は、記事・ランキング表記を順次見直します。</li>"
        "</ul>"
        "<h2>プライバシーポリシー</h2>"
        "<p>当サイトでは、サイト利用状況の把握および品質向上のためにアクセス解析ツールを利用する場合があります。"
        "収集されるデータは匿名であり、個人を特定するものではありません。</p>"
        "<h2>広告配信・アフィリエイトプログラムについて</h2>"
        f"<p>{esc_attr(AUTHOR_PROFILE.get('pr_disclosure', ''))}</p>"
        "<h2>免責事項</h2>"
        f"<p>{esc_attr(AUTHOR_PROFILE.get('disclaimer', ''))}</p>"
        f"{contact_section}"
        '<div class="back-link"><a href="index.html">← トップページへ戻る</a></div>'
    )
    return _render_shell(
        page_title=f"運営者情報・プライバシーポリシー｜{SITE_NAME}",
        meta_desc=f"{SITE_NAME}の運営者情報、調査プロセス、評価基準、編集方針、プライバシーポリシー、免責事項。",
        main_html=main_html,
        prefix="",
        rel_path="privacy.html",
        is_article=False,
    )
