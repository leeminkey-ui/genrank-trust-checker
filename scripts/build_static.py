#!/usr/bin/env python3
"""Static pre-render (SSG) for AI 추천 신뢰도 검증기.

Why: the site is a hash-routed SPA that loads a 1.6MB JSON snapshot in the
browser, so the first HTML a crawler sees used to contain only a loading
spinner. This script bakes the real report HTML into the page so that
`curl https://.../genrank-trust-checker/` shows the full report without JS,
and creates a dedicated static page per in-depth category (c/{key}/) with its
own title/description/og:image/JSON-LD, plus sitemap.xml, robots.txt and a
1200x630 og-image.png.

It mirrors the scoring functions in app.js exactly (same weights, same
rounding) so the static numbers match the interactive app.

Run:
    python3 scripts/build_static.py
"""
from __future__ import annotations

import html
import json
import math
import re
import shutil
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SNAP = ROOT / "data" / "genrank_snapshot.json"
INDEX = ROOT / "index.html"
CAT_DIR = ROOT / "c"

SITE = "https://www.genrank.com/ko-kr"
BASE_URL = "https://leeminkey-ui.github.io/genrank-trust-checker/"
OG_IMAGE = BASE_URL + "og-image.png"
OG_ALT = "AI 광고세 연말정산 영수증 — 내 AI 추천 믿고 더 낸 광고비 정산 & 광고 0% 커스텀 지침"
SITE_NAME = "AI 광고세 연말정산 영수증"
TEAM = "꽃한소담"
KST = timezone(timedelta(hours=9))

# Same six "이번 주 주목 리포트" cards as app.js (FEATURED).
FEATURED = [
    "software-ai",
    "services-financial-banks",
    "services-financial-insurance",
    "services-health-checkup",
    "products-home-water-purifiers",
    "products-pets-dog-food",
]

TYPE_META = {
    "public": {"label": "공공", "color": "#1f6b4a", "weight": 1.0, "desc": "정부·공공기관·공식 문서"},
    "reference": {"label": "참고 자료", "color": "#2a7f8f", "weight": 0.9, "desc": "백과·위키·사전"},
    "official": {"label": "공식 사이트", "color": "#c8472b", "weight": 0.9, "desc": "브랜드 공식 홈페이지"},
    "media": {"label": "언론", "color": "#3b6ea5", "weight": 0.85, "desc": "뉴스·언론 보도"},
    "directory": {"label": "리뷰·중개", "color": "#7c5cbf", "weight": 0.5, "desc": "리뷰·예약·중개 플랫폼"},
    "shopping": {"label": "쇼핑", "color": "#d48a2a", "weight": 0.5, "desc": "쇼핑몰·상품 페이지"},
    "other": {"label": "기타", "color": "#a39a89", "weight": 0.4, "desc": "기타·분류 전"},
    "portal": {"label": "포털", "color": "#4f9a63", "weight": 0.35, "desc": "포털·블로그 플랫폼"},
    "social": {"label": "소셜", "color": "#d6487e", "weight": 0.3, "desc": "SNS·영상"},
    "community": {"label": "커뮤니티", "color": "#9b5715", "weight": 0.3, "desc": "카페·커뮤니티"},
}
AUTH_TYPES = {"public", "media", "reference", "official"}
SIGNAL_META = {
    "consensus": {"name": "AI 합의도", "weight": 0.30},
    "quality": {"name": "출처 품질", "weight": 0.30},
    "diversity": {"name": "출처 다양성", "weight": 0.15},
    "stability": {"name": "4주 안정성", "weight": 0.25},
}
LEVELS = {
    "green": {"label": "근거 탄탄", "lamp": "초록불"},
    "yellow": {"label": "교차 확인 필요", "lamp": "노랑불"},
    "red": {"label": "근거 취약", "lamp": "빨강불"},
}
LEVEL_COLOR = {"green": "#1f6b4a", "yellow": "#9a6208", "red": "#b3261e"}
GROUP_ORDER = ["food", "money", "tech", "life", "pets", "travel", "daily", "devices"]

USAGE_MOMENT = (
    "AI 답변을 막 받았거나 결제 버튼을 누르기 전 30초 — “AI가 1위라는데 광고 블로그만 베낀 건 아닐까?” "
    "답변을 붙여넣거나 브랜드를 검색해 <b>공신력 출처 비중</b>부터 확인"
)


# ── small helpers (mirror app.js) ────────────────────────────────────────────
def esc(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


# v6: monochrome line icons (same paths as ICONS in app.js) — no emoji in the UI.
ICONS = {
    "grid": '<rect x="4" y="4" width="6.5" height="6.5" rx="1"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1"/>',
    "pulse": '<path d="M3 12h4l2.5-6 4.5 12 2.5-6H21"/>',
    "card": '<rect x="3" y="6" width="18" height="12" rx="2"/><circle cx="12" cy="12" r="2.4"/><path d="M6.5 9.5v5M17.5 9.5v5"/>',
    "bag": '<path d="M5.5 8h13l-1 11h-11l-1-11z"/><path d="M9 8V6.5a3 3 0 0 1 6 0V8"/>',
    "cup": '<path d="M5 9h11v4.5a4.5 4.5 0 0 1-4.5 4.5h-2A4.5 4.5 0 0 1 5 13.5V9z"/><path d="M16 10.5h1.6a2.2 2.2 0 0 1 0 4.4H16"/><path d="M8 3.5v3M11.5 3.5v3"/>',
    "doc": '<path d="M6 3.5h8l4 4V20.5H6z"/><path d="M14 3.5v4h4"/><path d="M9 12h6M9 15.5h4"/>',
    "eye": '<path d="M2.5 12S6 5.8 12 5.8 21.5 12 21.5 12 18 18.2 12 18.2 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.6"/>',
    "cpu": '<rect x="7" y="7" width="10" height="10" rx="1.6"/><path d="M9.5 3v4M14.5 3v4M9.5 17v4M14.5 17v4M3 9.5h4M3 14.5h4M17 9.5h4M17 14.5h4"/>',
    "trend": '<path d="M3.5 17.5l5.5-5.5 4 3.5 6.5-7.5"/><path d="M15 8h5v5"/>',
    "shield": '<path d="M12 3.2l7 2.8v5.2c0 4.3-2.8 7.6-7 9.3-4.2-1.7-7-5-7-9.3V6l7-2.8z"/><path d="M8.8 12l2.2 2.2 4.2-4.4"/>',
    "target": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3.8"/><circle cx="12" cy="12" r="0.9" fill="currentColor" stroke="none"/>',
    "message": '<path d="M4 5.5h16V16H9.5L4 20V5.5z"/><path d="M8 9.5h8M8 12.5h5"/>',
    "share": '<path d="M12 15V4"/><path d="M8 8l4-4 4 4"/><path d="M5 13.5V19h14v-5.5"/>',
    "link": '<path d="M13.5 5H19v5.5"/><path d="M19 5l-8 8"/><path d="M11 6.5H6V19h12.5v-5"/>',
    "refresh": '<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3"/><path d="M19.5 4v4.5H15"/>',
    "flame": '<path d="M12 3.2c.9 3 4.8 4.4 4.8 8.8a4.8 4.8 0 0 1-9.6 0c0-1.8.8-2.8 1.9-3.9.3 1.2 1 2 1.9 2 0-2.8.5-4.9 1-6.9z"/>',
    "bolt": '<path d="M13.5 3L5 13.5h6l-1 7.5 8.5-11h-6l1-7z"/>',
    "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.2 2"/>',
    "calendar": '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M8.5 3v4M15.5 3v4"/>',
    "clipboard": '<rect x="5.5" y="5" width="13" height="15.5" rx="2"/><path d="M9 5V3.8h6V5"/><path d="M9 11h6M9 15h4"/>',
    "check": '<path d="M5 12.5l4.3 4.3L19 7"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
    "chart": '<path d="M4 20V4"/><path d="M4 20h16"/><path d="M7.5 16l4-5 3.5 3 5-7"/>',
    "columns": '<rect x="4" y="5" width="6" height="14" rx="1"/><rect x="14" y="5" width="6" height="14" rx="1"/>',
    "info": '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 7.8h.01"/>',
    "edit": '<path d="M4 20h4L19 9l-4-4L4 16v4z"/><path d="M13.5 6.5l4 4"/>',
    "flower": '<circle cx="12" cy="6" r="2.6"/><circle cx="17.2" cy="9.8" r="2.6"/><circle cx="15.2" cy="15.9" r="2.6"/><circle cx="8.8" cy="15.9" r="2.6"/><circle cx="6.8" cy="9.8" r="2.6"/>',
    "user": '<circle cx="12" cy="8.5" r="3.5"/><path d="M5 20c.8-3.6 3.5-5.5 7-5.5s6.2 1.9 7 5.5"/>',
}


def icon(name: str, cls: str = "") -> str:
    body = ICONS.get(name, ICONS["info"])
    c = f'ico {cls}'.strip()
    return (f'<svg class="{c}" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{body}</svg>')

EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u2300-\u23FF\u2713\u2714]")


def plain_title(s) -> str:
    """External citation titles are data; strip decorative emoji from them so the page carries no emoji icons."""
    return re.sub(r"\s{2,}", " ", EMOJI_RE.sub("", str(s or ""))).strip()


def js_round(v) -> int:
    """JavaScript Math.round semantics (half up) for the values we use."""
    return int(math.floor(float(v) + 0.5))


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def pct(v) -> str:
    return f"{js_round((v or 0) * 100)}%"


def fmt_int(v) -> str:
    return "–" if v is None else f"{int(v):,}"


def ko_date(iso: str) -> str:
    if not iso:
        return ""
    y, m, d = (int(x) for x in str(iso)[:10].split("-"))
    return f"{y}년 {m}월 {d}일"


def short_date(iso: str) -> str:
    if not iso:
        return ""
    _, m, d = (int(x) for x in str(iso)[:10].split("-"))
    return f"{m}/{d}"


def week_no(iso: str) -> str:
    dt = datetime.strptime(str(iso)[:10], "%Y-%m-%d").replace(tzinfo=KST)
    y0 = dt.year
    sat = dt + timedelta(days=6)
    y = y0 + 1 if sat.year > y0 else y0
    jan1 = datetime(y, 1, 1, tzinfo=KST)
    dow = (jan1.weekday() + 1) % 7  # JS getUTCDay(): Sunday = 0
    week1_start = jan1 - timedelta(days=dow)
    n = (dt - week1_start).days // 7 + 1
    return f"{y}-{n:02d}"


def week_chip(iso: str) -> str:
    return f"{week_no(iso)}주 · {ko_date(iso)} 측정"


def kst_datetime(iso: str) -> str:
    try:
        dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone(KST)
        return dt.strftime("%Y-%m-%d %H:%M KST")
    except Exception:  # noqa: BLE001
        return str(iso or "")


def major_ver(v) -> str:
    return str(v if v is not None else "0").split(".")[0]


def genrank_cat(key: str) -> str:
    return f"{SITE}/c/{key}"


def genrank_entity(slug: str) -> str:
    return f"{SITE}/e/{slug}"


def genrank_question(slug: str) -> str:
    return f"{SITE}/q/{slug}"


def group_name(db, gid: str) -> str:
    for g in db.get("groups", []):
        if g["id"] == gid:
            return g["name"]
    return gid


def type_meta(t: str) -> dict:
    return TYPE_META.get(t, TYPE_META["other"])


def baseline_quality(db) -> float:
    types = (db.get("index_sources") or {}).get("types") or {}
    tot = 0
    q = 0.0
    for t, v in types.items():
        tot += v.get("total", 0) or 0
        q += (v.get("total", 0) or 0) * type_meta(t)["weight"]
    return q / tot if tot else 0.45


def sorted_matrix(cat):
    return sorted(cat["matrix"], key=lambda r: (r.get("rank") if r.get("rank") is not None else 999))


# ── trust score (exact port of app.js computeScore) ──────────────────────────
def compute_score(db, cat, slug, baseline=None):
    row = next((r for r in cat["matrix"] if r["slug"] == slug), None)
    if not row:
        return None
    if baseline is None:
        baseline = baseline_quality(db)
    surfaces = cat["surfaces"]
    n = len(surfaces)
    weights = [s.get("weight_pct", js_round((s.get("weight") or 0) * 100)) for s in surfaces]

    w_sum = 0.0
    rel_sum = 0.0
    first_models = 0
    top3_models = 0
    present_models = 0
    per_model = []
    for i in range(n):
        vals = [r["cells"][i][1] for r in cat["matrix"]]
        mx = max(0, *vals)
        m = row["cells"][i][1]
        t = row["cells"][i][0]
        if mx > 0:
            w_sum += weights[i]
            rel_sum += weights[i] * (m / mx)
        if m > 0:
            present_models += 1
        is_first = mx > 0 and m == mx
        if is_first:
            first_models += 1
        distinct = sorted(set(vals), reverse=True)
        is_top3 = m > 0 and distinct.index(m) < 3
        if is_top3:
            top3_models += 1
        per_model.append({
            "index": i, "model_id": surfaces[i]["model_id"], "name": surfaces[i]["name_ko"],
            "weight": weights[i], "trials": t, "mentions": m, "max": mx,
            "rate": (m / t) if t else 0, "rel": (m / mx) if mx else 0,
            "isFirst": is_first, "isTop3": is_top3,
        })
    consensus = 100 * (rel_sum / w_sum) if w_sum else 0.0

    ov = (cat.get("brands") or {}).get(slug)
    cit = cat.get("citations") or {"domains": []}
    cit_by_domain = {d["domain"]: d for d in (cit.get("domains") or [])}
    website = str((ov or {}).get("website") or "")
    if website.lower().startswith("www."):
        website = website[4:]
    website = website.lower()

    def norm_type(domain, t):
        d = str(domain or "").lower()
        if website and (d == website or d.endswith("." + website)):
            return "official"
        return t or "other"

    if ov and isinstance(ov.get("sources"), list) and ov["sources"]:
        scope = "brand"
        rows = [{
            "domain": s["domain"], "type": norm_type(s["domain"], s.get("type")),
            "value": s.get("answers") or 0,
            "urls": (cit_by_domain.get(s["domain"]) or {}).get("urls") or [],
            "by_model": None,
        } for s in ov["sources"]]
        window = "최근 4주 · 상위 10개 도메인"
    else:
        scope = "category"
        rows = [{
            "domain": d["domain"], "type": norm_type(d["domain"], d.get("type")),
            "value": d.get("responses") or 0, "urls": d.get("urls") or [],
            "by_model": d.get("by_model"), "questions": d.get("questions"), "models": d.get("models"),
        } for d in (cit.get("domains") or [])]
        window = "최신 1주 · 상위 20개 도메인"

    rows = [r for r in rows if r["value"] > 0]
    rows.sort(key=lambda r: -r["value"])
    total = sum(r["value"] for r in rows) or 1
    for r in rows:
        r["share"] = r["value"] / total
    raw_quality = sum(r["share"] * type_meta(r["type"])["weight"] for r in rows)
    ratio = (raw_quality / baseline) if baseline else 1.0
    quality = clamp(100 * (0.5 + 0.5 * (ratio - 1)), 0, 100)
    auth_share = sum(r["share"] for r in rows if r["type"] in AUTH_TYPES)
    hhi = sum(r["share"] * r["share"] for r in rows)
    neff = (1 / hhi) if hhi else 1.0
    top1 = rows[0]["share"] if rows else 0.0
    top_domain = rows[0]["domain"] if rows else "–"
    diversity = clamp(100 * min(1, neff / 12), 0, 100)
    type_shares = {}
    for r in rows:
        type_shares[r["type"]] = type_shares.get(r["type"], 0) + r["share"]

    provenance = {
        "scope": scope, "rows": rows, "total": total, "rawQuality": raw_quality,
        "baseline": baseline, "ratio": ratio, "quality": quality, "authShare": auth_share,
        "neff": neff, "top1": top1, "topDomain": top_domain, "diversity": diversity,
        "typeShares": type_shares, "window": window,
    }

    h = cat.get("history") or {}
    stability = None
    stability_info = {
        "seq": [], "excluded": [], "meanChange": None, "latestRank": None,
        "streak": 0, "comparableWeeks": 0,
    }
    if h.get("weeks"):
        versions = h.get("versions") or []
        latest_major = major_ver(versions[-1]) if versions else "0"
        comp_idx = [i for i, v in enumerate(versions) if major_ver(v) == latest_major]
        excluded = [
            {"week": h["weeks"][i], "version": versions[i], "index": i}
            for i, v in enumerate(versions) if major_ver(v) != latest_major
        ]
        ranks = (h.get("ranks") or {}).get(slug) or []
        scores = (h.get("scores") or {}).get(slug) or []
        seq = []
        for i in comp_idx:
            r = ranks[i] if i < len(ranks) else None
            seq.append({
                "week": h["weeks"][i], "version": versions[i], "index": i,
                "rank": r, "est": r if r is not None else h.get("top", 20) + 1,
                "score": scores[i] if i < len(scores) else None,
            })
        mean_change = None
        if len(seq) > 1:
            mean_change = sum(abs(seq[k]["est"] - seq[k - 1]["est"]) for k in range(1, len(seq))) / (len(seq) - 1)
        latest_rank = seq[-1]["est"] if seq else None
        if len(seq) > 1 and latest_rank:
            stability = 100 * (1 - min(1, mean_change / max(5, latest_rank)))
        streak = 0
        for p in reversed(seq):
            if p["rank"] == 1:
                streak += 1
            else:
                break
        stability_info = {
            "seq": seq, "excluded": excluded, "meanChange": mean_change,
            "latestRank": latest_rank, "streak": streak, "comparableWeeks": len(seq),
            "latestMajor": latest_major,
        }

    parts = {"consensus": consensus, "quality": quality, "diversity": diversity}
    if stability is not None:
        parts["stability"] = stability
    wsum = sum(SIGNAL_META[k]["weight"] for k in parts)
    total_score = js_round(sum(SIGNAL_META[k]["weight"] * v for k, v in parts.items()) / wsum)
    level = "green" if total_score >= 75 else "yellow" if total_score >= 60 else "red"

    rank_row = next((r for r in cat.get("rankings", []) if r["slug"] == slug), None)
    return {
        "cat": cat, "slug": slug, "name": row["name"], "id": row["id"],
        "rank": row.get("rank") if row.get("rank") is not None else (rank_row or {}).get("rank"),
        "totalRanked": cat.get("total_ranked"),
        "score": (rank_row or {}).get("score"),
        "prevRank": (rank_row or {}).get("prev"),
        "consensus": consensus, "quality": quality, "diversity": diversity,
        "stability": stability, "total": total_score, "level": level,
        "firstModels": first_models, "top3Models": top3_models, "presentModels": present_models,
        "perModel": per_model, "provenance": provenance, "stabilityInfo": stability_info,
        "weightsUsed": wsum,
    }


# ── HTML fragments (mirror app.js render helpers) ────────────────────────────
def light_pill(level: str) -> str:
    lv = LEVELS[level]
    return (
        f'<span class="light-pill {level}"><span class="light light-{level}" aria-hidden="true">'
        f'<i></i><i></i><i></i></span>{lv["lamp"]} · {lv["label"]}</span>'
    )


def ext_link(href: str, text: str, cls: str = "", title: str = "") -> str:
    t = f' title="{esc(title)}"' if title else ""
    return (
        f'<a class="{cls}" href="{esc(href)}" target="_blank" rel="noopener noreferrer"{t}>'
        f'{text} <span aria-hidden="true">↗</span></a>'
    )


def rank_delta_html(ctx) -> str:
    if ctx["prevRank"] is None:
        return '<span class="pill">새로 진입</span>'
    d = ctx["prevRank"] - ctx["rank"]
    if d > 0:
        return f'<span class="delta-up">▲ {d}계단 (지난주 {ctx["prevRank"]}위)</span>'
    if d < 0:
        return f'<span class="delta-down">▼ {abs(d)}계단 (지난주 {ctx["prevRank"]}위)</span>'
    return f'<span class="muted">지난주와 같은 {ctx["rank"]}위</span>'


def verdict_text(ctx) -> str:
    s = []
    fm = ctx["firstModels"]
    t3 = ctx["top3Models"]
    pm = ctx["presentModels"]
    pv = ctx["provenance"]
    si = ctx["stabilityInfo"]
    if fm >= 5:
        s.append(f"AI 6곳 중 <b>{fm}곳</b>이 4주 동안 이 브랜드를 가장 많이 언급했어요.")
    elif fm >= 1:
        s.append(f"AI 6곳 중 <b>{fm}곳</b>이 1위로 꼽았고, <b>{t3}곳</b>이 상위 3위 안에 넣었어요.")
    elif t3 > 0:
        s.append(f"어느 AI에서도 멘션 1위는 아니지만 <b>{t3}곳</b>에서 상위 3위 안에 꼽혔어요.")
    else:
        s.append("AI 6곳 중 상위 3위 안에 든 곳이 없어요.")
    if pm < 6:
        s.append(f"<b>{6 - pm}곳</b>은 아예 언급하지 않았어요.")
    scope_txt = "이 브랜드를 언급한 답변" if pv["scope"] == "brand" else "이 카테고리 답변"
    s.append(
        f"{scope_txt}의 인용 출처 중 공공·언론·백과·공식 사이트 비중은 <b>{pct(pv['authShare'])}</b>, "
        f"출처 품질은 전체 GenRank 지수 평균의 <b>{pv['ratio']:.2f}배</b>예요."
    )
    if pv["rows"]:
        s.append(
            f"최다 인용 도메인은 <b>{esc(pv['topDomain'])}</b>(<b>{pct(pv['top1'])}</b>)이고, "
            f"실효 출처는 <b>{pv['neff']:.1f}곳</b>이에요."
        )
    if si["comparableWeeks"] >= 2 and si["meanChange"] is not None:
        t = f"최근 {si['comparableWeeks']}주 순위 변동은 평균 <b>{si['meanChange']:.1f}계단</b>"
        if si["streak"] >= 2:
            t += f", <b>{si['streak']}주 연속 1위</b>"
        t += "."
        if si["excluded"]:
            ex = si["excluded"][-1]
            t += f" ({short_date(ex['week'])} 에디션은 방법론 v{esc(ex['version'])}로 비교 기준이 달라 제외)"
        s.append(t)
    return " ".join(s)


def ring_svg(score: int, level: str) -> str:
    r = 46
    c = 2 * math.pi * r
    off = c * (1 - clamp(score, 0, 100) / 100)
    col = LEVEL_COLOR[level]
    return (
        f'<div class="ring" role="img" aria-label="종합 신뢰점수 {score}점 (100점 만점)">'
        f'<svg viewBox="0 0 110 110" aria-hidden="true">'
        f'<circle cx="55" cy="55" r="{r}" fill="none" stroke="#e9dfcd" stroke-width="10"></circle>'
        f'<circle cx="55" cy="55" r="{r}" fill="none" stroke="{col}" stroke-width="10" stroke-linecap="round" '
        f'stroke-dasharray="{c:.1f}" stroke-dashoffset="{off:.1f}"></circle></svg>'
        f'<div class="ring-num"><div><b style="color:{col}">{score}</b><small>신뢰점수 / 100</small></div></div></div>'
    )


def signal_tone(key: str, val) -> str:
    if val is None:
        return ""
    if key == "stability":
        return "tone-green" if val >= 85 else "tone-amber" if val >= 65 else "tone-red"
    return "tone-green" if val >= 70 else "tone-amber" if val >= 50 else "tone-red"


def signal_tile(ctx, key: str, more_href: str = "", more_text: str = "") -> str:
    meta = SIGNAL_META[key]
    w_txt = f"{js_round(meta['weight'] * 100)}%"
    more = (f'<a class="signal-more" href="{esc(more_href)}" target="_blank" rel="noopener noreferrer">'
            f'{esc(more_text)} <span aria-hidden="true">↗</span></a>') if more_href else ""
    if key == "consensus":
        val = ctx["consensus"]
        return (
            f'<div class="signal {signal_tone("consensus", val)}">'
            f'<div class="signal-head"><span>① AI 합의도 <em class="w">{w_txt}</em></span><b>{js_round(val)}</b></div>'
            f'<div class="signal-bar"><i style="width:{clamp(val, 0, 100):.1f}%"></i></div>'
            f'<p class="signal-note"><b>6곳 중 {ctx["firstModels"]}곳</b>이 1위 · {ctx["top3Models"]}곳 TOP3 · '
            f'{ctx["presentModels"]}곳 언급</p>{more}</div>'
        )
    if key == "quality":
        val = ctx["quality"]
        pv = ctx["provenance"]
        scope = "브랜드 언급 답변" if pv["scope"] == "brand" else "카테고리 답변"
        return (
            f'<div class="signal {signal_tone("quality", val)}">'
            f'<div class="signal-head"><span>② 출처 품질 <em class="w">{w_txt}</em></span><b>{js_round(val)}</b></div>'
            f'<div class="signal-bar"><i style="width:{clamp(val, 0, 100):.1f}%"></i></div>'
            f'<p class="signal-note">공신력 출처 <b>{pct(pv["authShare"])}</b> · 전체 지수 평균의 '
            f'<b>{pv["ratio"]:.2f}배</b><br><span class="muted">범위: {scope}</span></p>{more}</div>'
        )
    if key == "diversity":
        val = ctx["diversity"]
        pv = ctx["provenance"]
        return (
            f'<div class="signal {signal_tone("diversity", val)}">'
            f'<div class="signal-head"><span>③ 출처 다양성 <em class="w">{w_txt}</em></span><b>{js_round(val)}</b></div>'
            f'<div class="signal-bar"><i style="width:{clamp(val, 0, 100):.1f}%"></i></div>'
            f'<p class="signal-note">실효 출처 <b>{pv["neff"]:.1f}곳</b> · 최다 <b>{pct(pv["top1"])}</b>'
            f'({esc(pv["topDomain"])})</p>{more}</div>'
        )
    si = ctx["stabilityInfo"]
    val = ctx["stability"]
    if val is not None and si["meanChange"] is not None:
        note = (f'{si["comparableWeeks"]}주 비교 · 평균 변동 <b>{si["meanChange"]:.1f}계단</b>'
                + (f' · <b>{si["streak"]}주 연속 1위</b>' if si["streak"] >= 2 else "")
                + (" · 1주 제외" if si["excluded"] else ""))
    else:
        note = "비교 가능한 주가 부족해 제외"
    return (
        f'<div class="signal {signal_tone("stability", val)}">'
        f'<div class="signal-head"><span>④ 4주 안정성 <em class="w">{w_txt}</em></span>'
        f'<b>{"–" if val is None else js_round(val)}</b></div>'
        f'<div class="signal-bar"><i style="width:{0 if val is None else clamp(val, 0, 100):.1f}%"></i></div>'
        f'<p class="signal-note">{note}</p>{more}</div>'
    )


def type_chip(t: str) -> str:
    m = type_meta(t)
    return f'<span class="type-chip" style="background:{m["color"]}">{esc(m["label"])}</span>'


def model_tops(cat):
    """Per AI: brand mentioned most in that AI's answers (same tie-break as app.js)."""
    rows = sorted_matrix(cat)
    out = []
    for i in range(len(cat["surfaces"])):
        lst = sorted(rows, key=lambda r: (-(r["cells"][i][1]), (r.get("rank") or 999)))
        out.append({"i": i, "first": lst[0], "second": lst[1], "third": lst[2]})
    return out


# ── v3: 보관함·비교 · 횡단 인사이트 · Action Next · 공식 확인처 ───────────────
FACT_LINKS = {
    "consumer24": ("소비자24 · 한국소비자원", "https://www.consumer.go.kr"),
    "foodsafe": ("식품안전나라 · 식약처", "https://www.foodsafetykorea.go.kr"),
    "fine": ("금융소비자 정보포털 파인", "https://fine.fss.or.kr/fine/main/main.do"),
    "ftc": ("공정거래위원회", "https://www.ftc.go.kr"),
    "hira": ("건강보험심사평가원 병원평가", "https://www.hira.or.kr"),
    "kca": ("한국소비자원", "https://www.kca.go.kr"),
    "visitkr": ("한국관광공사 대한민국 구석구석", "https://www.visitkorea.or.kr"),
    "car365": ("자동차365 통합이력조회", "https://www.car365.go.kr"),
    "energy": ("에너지효율등급 · 한국에너지공단", "https://eep.energy.or.kr"),
}
CAT_FACTCHECK = {
    "services-restaurant-brands": ["foodsafe", "consumer24"],
    "places-cafes": ["foodsafe", "consumer24"],
    "products-food-coffee": ["foodsafe", "consumer24"],
    "services-financial-banks": ["fine", "consumer24"],
    "services-financial-creditcards": ["fine", "consumer24"],
    "services-financial-insurance": ["fine", "consumer24"],
    "software-ai": ["consumer24", "ftc"],
    "services-telecom-mobile": ["consumer24", "ftc"],
    "software-ecommerce": ["consumer24", "ftc"],
    "content-tv": ["consumer24", "ftc"],
    "products-beauty": ["foodsafe", "consumer24"],
    "products-health-vitamins": ["foodsafe", "consumer24"],
    "products-home-vacuums": ["consumer24", "energy"],
    "products-home-mattresses": ["consumer24", "kca"],
    "products-home-water-purifiers": ["consumer24", "energy"],
    "products-pets-dog-food": ["foodsafe", "consumer24"],
    "products-pets-cat-food": ["foodsafe", "consumer24"],
    "places-accommodations": ["consumer24", "visitkr"],
    "services-travel-booking": ["consumer24", "visitkr"],
    "services-fitness-gyms": ["consumer24", "ftc"],
    "services-health-checkup": ["hira", "consumer24"],
    "services-health-dental": ["hira", "consumer24"],
    "places-study-cafes": ["consumer24", "ftc"],
    "services-auto-repair": ["car365", "consumer24"],
    "products-electronics-computers": ["consumer24", "energy"],
    "products-electronics-phones": ["consumer24", "kca"],
}
GROUP_FACTCHECK = {
    "food": ["foodsafe", "consumer24"], "money": ["fine", "consumer24"], "tech": ["consumer24", "ftc"],
    "life": ["consumer24", "kca"], "pets": ["foodsafe", "consumer24"], "travel": ["consumer24", "visitkr"],
    "daily": ["consumer24", "kca"], "devices": ["consumer24", "energy"],
}
EXAMPLE_COMPARE = [("software-ai", "chatgpt-2"), ("services-telecom-mobile", "sk텔레콤"), ("products-food-coffee", "스타벅스")]

# 브랜드명이 자동으로 들어가는 공공·공식 확인처 검색 링크 (app.js FACTCHECK_QUERY 와 동일)
FACTCHECK_QUERY = {
    "consumer24": lambda q: f"https://www.consumer.go.kr/user/ftc/consumer/totsearch/441/selectTotSearch.do?q={q}",
    "foodsafe": lambda q: f"https://www.foodsafetykorea.go.kr/portal/search/searchSelect.do?query={q}",
    "fine": lambda q: f"https://www.fss.or.kr/fss/search/search/list.do?query={q}&siteIdKey=fine%40",
    "hira": lambda q: f"https://www.hira.or.kr/co/search.do?query={q}",
}
FACTCHECK_DEEPLINKS = [
    ("consumer24", "소비자24 리콜·피해구제", 1, lambda q: f"https://www.consumer.go.kr/user/ftc/consumer/totsearch/441/selectTotSearch.do?q={q}"),
    ("foodsafe", "식품안전나라 회수·판매중지", 1, lambda q: f"https://www.foodsafetykorea.go.kr/portal/search/searchSelect.do?query={q}"),
    ("fine", "금감원 파인 (FSS 통합검색)", 1, lambda q: f"https://www.fss.or.kr/fss/search/search/list.do?query={q}&siteIdKey=fine%40"),
    ("hira", "심평원 병원평가·통합검색", 1, lambda q: f"https://www.hira.or.kr/co/search.do?query={q}"),
    ("danawa", "다나와 최저가", 3, lambda q: f"https://search.danawa.com/dsearch.php?query={q}"),
    ("naverShop", "네이버 쇼핑 최저가", 3, lambda q: f"https://search.shopping.naver.com/search/all?query={q}"),
    ("naverMap", "네이버 지도 방문자 리뷰", 3, lambda q: f"https://map.naver.com/p/search/{q}"),
]


def factcheck_links_for(brand: str):
    q = urllib.parse.quote(str(brand), safe="")
    return [{"id": i, "label": lb, "step": st, "url": mk(q)} for i, lb, st, mk in FACTCHECK_DEEPLINKS]


def checklist_verdict(level: str, n: int) -> dict:
    if n >= 3:
        return {"key": "safe", "label": "안심 구매", "note": "3단계 교차확인을 모두 마쳤어요. 결제 전 약관·환불 조건만 한 번 더 확인하세요."}
    if n >= 1:
        return {"key": "cross", "label": "교차확인 필요", "note": f"{n}/3단계를 확인했어요. 남은 단계까지 마치면 ‘안심 구매’로 바뀝니다."}
    if level == "green":
        return {"key": "cross", "label": "교차확인 필요", "note": "신호등은 초록불이지만 아직 교차확인 전이에요. 3단계를 직접 확인해 보세요."}
    return {"key": "ad", "label": "광고 편향 주의", "note": "신호등이 노랑·빨강이고 아직 교차확인 전이에요. 공식 확인처와 실제 후기를 먼저 확인하세요."}


def add_days_iso(iso: str, days: int) -> str:
    dt = datetime.strptime(str(iso)[:10], "%Y-%m-%d") + timedelta(days=days)
    return dt.strftime("%Y-%m-%d")


def next_week_start(week_iso: str) -> str:
    return add_days_iso(week_iso, 7)


def expected_ready_date(week_iso: str) -> str:
    return add_days_iso(week_iso, 9)  # 다음 주차 시작(일) + 2일 = 화요일


def fact_links_for(cat, brand=None):
    ids = CAT_FACTCHECK.get(cat["key"]) or GROUP_FACTCHECK.get(cat.get("group")) or ["consumer24", "kca"]
    q = urllib.parse.quote(str(brand), safe="") if brand else ""
    out = []
    for i in ids:
        base = FACT_LINKS.get(i)
        if not base:
            continue
        url = FACTCHECK_QUERY[i](q) if (q and i in FACTCHECK_QUERY) else base[1]
        out.append((base[0], url))
    return out


def action_steps(cat, ctx):
    pv = ctx["provenance"]
    links = fact_links_for(cat, ctx.get("name"))
    grade = ctx["level"]
    if grade == "green":
        return [
            "공식몰·공식 문서에서 가격·약관·성분·구성품을 직접 확인하세요.",
            f"AI가 가장 많이 인용한 도메인 {pv['topDomain']}({pct(pv['top1'])})이 공식·공신력 출처인지 ‘출처 추적’ 탭에서 확인하세요.",
            "GenRank.com 최신 주차에서 이번 주 순위가 유지되는지 다시 확인하세요.",
        ]
    if grade == "yellow":
        return [
            f"인용 1위 도메인 {pv['topDomain']}({pct(pv['top1'])})이 블로그·광고성 글인지 먼저 열어 보세요. 공신력 출처는 {pct(pv['authShare'])}예요.",
            f"{links[0][0]}에서 공식 스펙·인증·피해구제 절차를 교차 확인하세요.",
            "다른 AI나 공식 자료로 한 번 더 확인한 뒤 결정하세요.",
        ]
    return [
        "결제·계약 전 공식 약관과 환불·해지 조건을 먼저 읽어 보세요.",
        f"공신력 출처가 {pct(pv['authShare'])}뿐이에요. {links[0][0]}에서 상담·피해구제 절차를 확인하세요.",
        f"AI 6곳 합의는 {ctx['firstModels']}곳 1위·{ctx['top3Models']}곳 상위 3위예요. 다른 후보와 나란히 비교하고 결정하세요.",
    ]


def action_next_panel(db, cat, ctx):
    links = fact_links_for(cat, ctx.get("name"))
    steps = action_steps(cat, ctx)
    key = cat["key"]
    slug = ctx["slug"]
    lv = LEVELS[ctx["level"]]
    link_html = "".join(ext_link(u, esc(label), "link-chip") for label, u in links)
    return f'''<section class="action-next level-{ctx["level"]}" aria-label="검증 뒤 바로 할 행동">
      <div class="action-head">
        <span class="kicker">Action Next · 검증 뒤 바로 할 행동</span>
        <h3>{esc(ctx["name"])}, 지금 신호등은 <b>{lv["lamp"]}·{lv["label"]}</b> — 이렇게 확인하세요</h3>
      </div>
      <ol class="action-steps">
        {"".join(f"<li>{esc(t)}</li>" for t in steps)}
      </ol>
      <div class="action-links">
        <span class="al-label">공식 확인처</span>
        {link_html}
        {ext_link(genrank_cat(key), "GenRank.com 최신 주차 보기", "link-chip")}
      </div>
      <div class="action-btns">
        <button type="button" class="btn btn-primary" data-copy="summary" data-copy-cat="{esc(key)}" data-copy-slug="{esc(slug)}">한 줄 요약 복사</button>
        <a class="btn btn-ghost" href="{esc(genrank_cat(key))}" target="_blank" rel="noopener noreferrer">GenRank 원문 최신 주차 ↗</a>
        <a class="btn btn-ghost" href="../../#/compare">보관함에서 나란히 비교 →</a>
        <button type="button" class="btn btn-ghost tray-toggle" data-tray-toggle="{esc(key)}:{esc(slug)}" aria-pressed="false">관심 브랜드 저장</button>
      </div>
    </section>'''


def factcheck_panel(db, cat, ctx, local_href=None, note=None):
    key = f"{cat['key']}:{ctx['slug']}"
    links = factcheck_links_for(ctx["name"])
    step1 = [l for l in links if l["step"] == 1]
    step3 = [l for l in links if l["step"] == 3]
    pv = ctx["provenance"]
    top = pv["rows"][0] if pv["rows"] else None
    cited = (top.get("urls") if top else None) or []
    v = checklist_verdict(ctx["level"], 0)
    q0 = (cat.get("questions") or [{}])[0]
    ready = expected_ready_date(db["meta"]["week_start"])
    note = note or "AI 추천은 출발점일 뿐이에요. 아래 3단계를 직접 확인하면 ‘광고 편향’에 속지 않을 수 있어요. 체크한 진행률은 이 브라우저(localStorage)에 저장됩니다."
    step1_html = "".join(
        f'<a class="fc-link" data-fc-link="{esc(l["id"])}" href="{esc(l["url"])}" target="_blank" rel="noopener noreferrer">{esc(l["label"])} <span aria-hidden="true">↗</span></a>'
        for l in step1
    )
    step3_html = "".join(
        f'<a class="fc-link" data-fc-link="{esc(l["id"])}" href="{esc(l["url"])}" target="_blank" rel="noopener noreferrer">{esc(l["label"])} <span aria-hidden="true">↗</span></a>'
        for l in step3
    )
    cited_html = "".join(
        f'<a class="fc-link" data-fc-cited href="{esc(u.get("url", ""))}" target="_blank" rel="noopener noreferrer">인용 원문 {i + 1}: {esc(plain_title(u.get("title")) or u.get("url", ""))} <span aria-hidden="true">↗</span></a>'
        for i, u in enumerate(cited[:2])
    )
    qlink = ext_link(genrank_question(q0["slug"]), "대표 질문 답변 원문", "fc-link") if q0.get("slug") else ""
    report_btn = f'<a class="btn btn-ghost" href="{esc(local_href)}">전체 리포트 보기 →</a>' if local_href else ""
    return f'''<section class="factcheck level-{ctx["level"]}" id="factcheck-{esc(cat["key"])}-{esc(ctx["slug"])}" data-factcheck data-fc-key="{esc(key)}" data-fc-level="{esc(ctx["level"])}" aria-label="구매 전 3단계 팩트체크">
      <div class="fc-head">
        <span class="kicker">구매 전 30초 팩트체크 · 3단계 교차검증</span>
        <h3><b>{esc(ctx["name"])}</b>, 사기 전에 이 3가지만 확인하세요</h3>
        <p class="fc-sub">{esc(note)}</p>
      </div>
      <div class="fc-grid">
        <div class="fc-step" data-fc-step="1">
          <div class="fc-step-head"><span class="fc-no">1</span><b>공공데이터·공식 확인처에서 이력 확인</b></div>
          <p class="fc-step-desc">검색어에 <b>{esc(ctx["name"])}</b>이 자동으로 들어갑니다. 회수·리콜·제재·피해구제·병원평가 이력을 확인하세요.</p>
          <div class="fc-links">{step1_html}</div>
          <label class="fc-check"><input type="checkbox" data-fc-check="1" value="1"> <span>공식 확인처에서 이 브랜드의 문제 이력(회수·제재·피해)이 없다는 것을 확인했어요</span></label>
        </div>
        <div class="fc-step" data-fc-step="2">
          <div class="fc-step-head"><span class="fc-no">2</span><b>AI가 인용한 1위 도메인 원문 확인</b></div>
          <p class="fc-step-desc">이 브랜드를 언급한 AI 답변의 인용 1위는 <b>{esc(pv["topDomain"])}</b>({pct(pv["top1"])})예요. 원문을 열어 광고·협찬·체험단 글인지, 근거가 있는 글인지 확인하세요. 공신력 출처 비중은 <b>{pct(pv["authShare"])}</b>입니다.</p>
          <div class="fc-links">
            {cited_html}
            {ext_link(genrank_cat(cat["key"]), f'GenRank.com {cat["name"]} 인용 출처', "fc-link")}
            {qlink}
          </div>
          <label class="fc-check"><input type="checkbox" data-fc-check="2" value="2"> <span>인용 1위 도메인({esc(pv["topDomain"])})의 글을 직접 열어 광고·협찬 여부와 근거를 확인했어요</span></label>
        </div>
        <div class="fc-step" data-fc-step="3">
          <div class="fc-step-head"><span class="fc-no">3</span><b>최저가·실사용 후기로 교차확인</b></div>
          <p class="fc-step-desc">쇼핑 최저가와 지도·커뮤니티의 실제 방문자 후기를 비교하고, GenRank.com 최신 주차에서 순위가 유지되는지 확인하세요.</p>
          <div class="fc-links">{step3_html}</div>
          <label class="fc-check"><input type="checkbox" data-fc-check="3" value="3"> <span>최저가와 실제 방문자 후기를 교차 확인하고, 공식 약관·환불 조건을 읽었어요</span></label>
        </div>
      </div>
      <div class="fc-progress">
        <div class="fc-progress-head">
          <span class="mini-label">팩트체크 진행률</span>
          <b data-fc-progress>0 / 3</b>
          <div class="fc-bar" aria-hidden="true"><i data-fc-bar style="width:0%"></i></div>
        </div>
        <div class="fc-verdict verdict-{v["key"]}" data-fc-verdict aria-live="polite"><span class="mini-label">최종 판단</span> <b data-fc-verdict-label>{esc(v["label"])}</b> <span data-fc-verdict-note>{esc(v["note"])}</span></div>
      </div>
      <div class="fc-actions">
        <button type="button" class="btn btn-primary" data-ics data-ics-cat="{esc(cat["key"])}" data-ics-slug="{esc(ctx["slug"])}">다음 주 AI 추천 변동 재확인 일정(.ics) 저장</button>
        <button type="button" class="btn btn-ghost" data-share-summary data-fc-cat="{esc(cat["key"])}" data-fc-slug="{esc(ctx["slug"])}">검증 요약 복사/공유</button>
        {report_btn}
      </div>
      <p class="source-note">체크 상태는 이 브라우저에만 저장됩니다(localStorage). JavaScript를 켜면 체크·진행률·최종 판단·.ics 내려받기·요약 공유가 동작해요. ‘.ics 저장’은 다음 주 에디션 예상일({esc(ko_date(ready))} 09:00 KST)에 재확인 일정을 등록합니다.</p>
    </section>'''


def overhype_brands(db, baseline, limit=6):
    all_ctx = []
    for cat in db["categories"].values():
        for r in cat["matrix"]:
            c = compute_score(db, cat, r["slug"], baseline)
            if c and c["firstModels"] >= 3 and c["provenance"]["authShare"] < 0.10:
                all_ctx.append(c)
    all_ctx.sort(key=lambda c: (-c["consensus"], c["provenance"]["authShare"], -c["firstModels"]))
    return len(all_ctx), all_ctx[:limit]


def home_hype_section(db, baseline):
    total, items = overhype_brands(db, baseline, 6)
    cards = []
    for c in items:
        cat = c["cat"]
        cards.append(
            f'<article class="hype-item level-{c["level"]}">'
            f'<div class="hype-top">{light_pill(c["level"])}<span class="hype-cat">{esc(cat["name"])}</span></div>'
            f'<h3 class="hype-name"><a href="c/{esc(cat["key"])}/">{esc(c["name"])}</a></h3>'
            f'<p class="hype-meta">AI 6곳 중 <b>{c["firstModels"]}곳 1위</b> · 공신력 출처 <b>{pct(c["provenance"]["authShare"])}</b> · '
            f'최다 인용 <b>{esc(c["provenance"]["topDomain"])}</b> {pct(c["provenance"]["top1"])}</p>'
            f'<div class="hype-links">'
            f'<a class="link-chip" href="c/{esc(cat["key"])}/">30초 팩트체크 →</a>'
            f'{ext_link(genrank_entity(c["slug"]), "GenRank 브랜드", "link-chip")}'
            f'{ext_link(genrank_cat(cat["key"]), "카테고리", "link-chip")}'
            f'<button type="button" class="link-chip tray-toggle" data-tray-toggle="{esc(cat["key"])}:{esc(c["slug"])}" aria-pressed="false">+ 관심 브랜드 저장</button>'
            f'</div></article>'
        )
    return f'''<section class="section" id="hype">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">01</span>이번 주 AI 과대포장 주의 브랜드</h2>
          <p class="section-sub">AI 6곳 중 <b>3곳 이상이 1위로 꼽았지만</b> 인용 출처 중 공공·언론·백과·공식 사이트 비중이 <b>10% 미만</b>인 브랜드예요. ‘많이 추천됐다’와 ‘근거가 좋다’는 다릅니다. (312개 브랜드 중 {total}개, 상위 {len(items)}개 표시)</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      <div class="hype-grid">{''.join(cards)}</div>
    </section>'''


def home_track_section_static(db, baseline):
    w = db["meta"]["week_start"]
    nw = next_week_start(w)
    ready = expected_ready_date(w)
    examples = []
    for k, s in EXAMPLE_COMPARE:
        cat = db["categories"].get(k)
        if not cat:
            continue
        row = next((r for r in cat["matrix"] if r["slug"] == s), None)
        if row:
            c = compute_score(db, cat, s, baseline)
            if c:
                examples.append(
                    f'<button type="button" class="chip add-chip" data-tray-toggle="{esc(k)}:{esc(s)}"><b>{esc(row["name"])}</b><small>{esc(cat["name"])}</small> 저장</button>'
                )
    return f'''<section class="section" id="track">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">02</span>관심 브랜드 저장 & 주간 변동 추적</h2>
          <p class="section-sub">‘관심 브랜드 저장’으로 최대 3개를 담으면 이 브라우저(localStorage)에 남아, 다시 와도 <b>지난주 → 이번 주 순위 변동</b>을 바로 볼 수 있어요. 다음 주 재확인 일정은 <b>.ics 캘린더 리마인더</b>로 저장됩니다. (다음 주차 {esc(week_no(nw))}주 · {esc(ko_date(nw))} 측정 → {esc(ko_date(ready))}쯤 준비)</p>
        </div>
        <a class="btn btn-ghost" href="#/compare">보관함 열기 →</a>
      </div>
      <div class="panel track-panel">
        <p class="panel-sub">아직 저장한 브랜드가 없어요. 위 ‘이번 주 AI 과대포장 주의 브랜드’의 <b>+ 관심 브랜드 저장</b>이나 리포트의 <b>관심 브랜드 저장</b>을 누르면 여기에 쌓여요. JavaScript를 켜면 저장한 브랜드의 지난주 → 이번 주 순위 변동이 여기에 표시됩니다.</p>
        <div class="empty-suggest">
          <span class="mini-label">예시로 담아보기</span>
          {''.join(examples)}
        </div>
        <p class="source-note">순위 변동은 GenRank.com 최신 두 에디션의 카테고리 순위 차이(지난주 → 이번 주)예요. 저장 목록은 이 브라우저에만 보관됩니다. 출처: GenRank.com</p>
      </div>
    </section>'''


def search_wrap_static():
    suggest = "".join(f'<button type="button" class="chip" data-search-suggest="{esc(k)}">{esc(k)}</button>' for k in ["은행", "보험", "AI", "스타벅스", "강아지 사료", "정수기", "건강검진"])
    return f'''<span id="search" class="anchor-alias" aria-hidden="true"></span><div class="search-wrap" id="search-wrap">
        <div class="search-box">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="M20 20l-4-4"></path></svg>
          <input id="search-input" type="search" autocomplete="off" placeholder="카테고리나 브랜드 검색 — 예: 은행, 강아지 사료, 스타벅스, 신용카드" aria-label="카테고리 또는 브랜드 검색">
          <button type="button" class="search-go" id="search-go">검증하기</button>
        </div>
        <div id="search-results" class="search-results" hidden>
          <div id="search-result-list"></div>
          <div id="empty-state" class="search-empty" hidden>
            <p><b>“<span id="empty-query"></span>”</b> 검색 결과가 없어요. 26개 심층 카테고리·상위 브랜드·622개 전체 카테고리 이름으로 찾을 수 있어요.</p>
            <div class="empty-suggest">
              <span class="mini-label">이런 검색어는 어떠세요?</span>
              {suggest}
            </div>
            <div class="empty-actions">
              <button type="button" class="btn btn-primary btn-sm" data-search-reset>검색어 지우기</button>
              <button type="button" class="btn btn-ghost btn-sm" data-search-suggest="ChatGPT">ChatGPT 검증해 보기</button>
            </div>
          </div>
        </div>
      </div>
      <p class="noscript-hint small muted">검색·필터·팩트체크 체크·.ics 내려받기는 JavaScript를 켜면 바로 동작합니다. JavaScript가 없어도 아래 리포트·링크는 그대로 읽을 수 있어요.</p>'''


def edition_check_html(db):
    w = db["meta"]["week_start"]
    return f'''<div class="edition-check" id="edition-check">
        <span class="pill" id="edition-pill">스냅샷 {esc(week_no(w))}주 · {esc(ko_date(w))} 측정</span>
        <button type="button" class="btn btn-ghost btn-sm" id="check-edition-btn">최신 주차 확인</button>
        <p class="edition-status" id="edition-status" data-state="static" role="status" aria-live="polite">GenRank 한국 지수는 매주 일요일 00:00(KST) 새 주차가 시작돼요. ‘최신 주차 확인’은 브라우저에서 GenRank API를 직접 부르지 않고(키 노출·CORS 불가) 주차 달력과 스냅샷 메타데이터를 대조해 새 주차 여부를 알려줘요.</p>
      </div>'''


def status_region_html(root: str = "") -> str:
    return f'''  <div id="app-status" class="app-status">
    <div id="slow-loading-banner" class="load-status" role="status" aria-live="polite" data-slow-threshold-ms="1200" hidden>
      <div><strong id="slow-loading-title">불러오는 중…</strong><p id="slow-loading-text">GenRank.com 스냅샷 응답이 평소보다 느려요. {root and "이 페이지의 정적 리포트는 그대로 읽을 수 있고, "}로딩이 끝나면 검색·비교·인사이트가 활성화됩니다.</p></div>
      <div class="load-error-actions"><button type="button" class="btn btn-ghost btn-sm" id="slow-retry">다시 시도</button></div>
    </div>
    <div id="error-banner" class="load-error" role="alert" hidden>
      <div><strong id="error-title">데이터를 불러오지 못했어요</strong><p id="error-text">GenRank.com 스냅샷을 읽지 못했어요. 잠시 후 ‘다시 시도’를 눌러 주세요.</p></div>
      <div class="load-error-actions"><button type="button" class="btn btn-primary" id="retry-load">다시 시도</button><a class="btn btn-ghost" id="error-json-link" href="{root}data/genrank_snapshot.json" target="_blank" rel="noopener">스냅샷 JSON 열기</a></div>
    </div>
  </div>'''


def compute_insights(db, baseline):
    cats = list(db["categories"].values())
    all_ctx = []
    for cat in cats:
        for r in cat["matrix"]:
            c = compute_score(db, cat, r["slug"], baseline)
            if c:
                all_ctx.append(c)
    unanimous = sorted([c for c in all_ctx if c["firstModels"] == 6], key=lambda c: c["provenance"]["authShare"])
    weak_all = [c for c in all_ctx if c["top3Models"] == 6 and c["provenance"]["authShare"] < 0.10]
    weak_all.sort(key=lambda c: (c["provenance"]["authShare"], -c["firstModels"], -c["consensus"]))
    weak = weak_all[:10]

    churn = []
    for cat in cats:
        h = cat.get("history") or {}
        versions = h.get("versions") or []
        if not h.get("weeks") or not versions:
            continue
        latest_major = major_ver(versions[-1])
        comp = [i for i, v in enumerate(versions) if major_ver(v) == latest_major]
        if len(comp) < 2:
            continue
        slugs = [r["slug"] for r in sorted_matrix(cat)[:12]]
        total = 0.0
        n = 0
        mover = None
        for slug in slugs:
            ranks = (h.get("ranks") or {}).get(slug) or []
            seq = []
            for i in comp:
                r = ranks[i] if i < len(ranks) else None
                seq.append({"week": h["weeks"][i], "rank": r, "est": r if r is not None else h.get("top", 20) + 1})
            if len(seq) < 2:
                continue
            ch = sum(abs(seq[k]["est"] - seq[k - 1]["est"]) for k in range(1, len(seq))) / (len(seq) - 1)
            total += ch
            n += 1
            if mover is None or ch > mover["ch"]:
                nm = next((r["name"] for r in cat["matrix"] if r["slug"] == slug), slug)
                mover = {"slug": slug, "name": nm, "ch": ch, "seq": seq}
        if not n:
            continue
        stabs = [compute_score(db, cat, s, baseline)["stability"] for s in slugs]
        stabs = [v for v in stabs if v is not None]
        churn.append({
            "cat": cat, "avgChange": total / n, "mover": mover, "weeks": len(comp),
            "avgStability": (sum(stabs) / len(stabs)) if stabs else None,
        })
    churn.sort(key=lambda x: -x["avgChange"])

    order = [m["model_id"] for m in db["models"]]
    agg = {mid: {"total": 0, "types": {}} for mid in order}
    for cat in cats:
        cit = cat.get("citations") or {}
        types = cit.get("types") or {}
        mo = cit.get("model_order") or order
        for t, v in types.items():
            arr = v.get("responses") or []
            for idx, mid in enumerate(mo):
                a = agg.get(mid)
                if not a:
                    continue
                val = arr[idx] if idx < len(arr) else 0
                a["total"] += val
                a["types"][t] = a["types"].get(t, 0) + val
    names = {m["model_id"]: m.get("name_ko") or m["model_id"] for m in db["models"]}
    ai_bias = []
    for mid in order:
        a = agg[mid]
        tot = a["total"]
        if not tot:
            continue
        ty = a["types"]
        g = lambda t: ty.get(t, 0)  # noqa: E731
        auth = sum(g(t) for t in ("public", "media", "reference", "official"))
        ai_bias.append({
            "mid": mid, "name": names.get(mid, mid), "total": tot, "types": ty,
            "typeShares": {t: v / tot for t, v in ty.items() if v > 0},
            "authShare": auth / tot, "portalShare": g("portal") / tot, "socialShare": g("social") / tot,
            "communityShare": g("community") / tot, "shoppingShare": g("shopping") / tot,
            "directoryShare": g("directory") / tot, "otherShare": g("other") / tot,
        })
    ai_bias.sort(key=lambda x: -x["authShare"])
    return {"allCount": len(all_ctx), "unanimous": unanimous, "weak": weak, "weakCount": len(weak_all),
            "churn": churn, "aiBias": ai_bias}


def stack_bar_html(type_shares, extra=""):
    entries = sorted([(t, v) for t, v in type_shares.items() if v > 0], key=lambda x: -x[1])
    if not entries:
        return ""
    segs = "".join(
        f'<span class="seg" style="width:{v * 100:.1f}%;background:{type_meta(t)["color"]}" '
        f'title="{esc(type_meta(t)["label"])} {pct(v)}"></span>' for t, v in entries
    )
    return f'<div class="stack-bar {extra}" role="img" aria-label="출처 유형별 비중">{segs}</div>'


def compare_table_html(db, ctxs, example=True):
    if not ctxs:
        return ""
    brand_head = "".join(
        f'<th scope="col" class="cmp-brand"><a class="cmp-name" href="c/{esc(c["cat"]["key"])}/">{esc(c["name"])}</a>'
        f'<span class="cmp-cat">{esc(c["cat"]["name"])} · GenRank {c["rank"]}위</span>'
        + ("" if example else f'<button type="button" class="cmp-remove" data-tray-remove="{esc(c["cat"]["key"])}:{esc(c["slug"])}">빼기</button>')
        + f'<span class="cmp-gr"><a class="cmp-ext" href="{esc(genrank_entity(c["slug"]))}" target="_blank" rel="noopener noreferrer">GenRank 브랜드 <span aria-hidden="true">↗</span></a> · '
        + f'<a class="cmp-ext" href="{esc(genrank_cat(c["cat"]["key"]))}" target="_blank" rel="noopener noreferrer">카테고리 <span aria-hidden="true">↗</span></a></span>'
        + '</th>'
        for c in ctxs
    )
    def week_cell(c):
        delta = rank_delta_html(c)
        if c.get("prevRank") is None:
            return f'<span class="cmp-week">새로 진입</span> {delta}'
        return f'<span class="cmp-week">{c["prevRank"]}위 → {c["rank"]}위</span> {delta}'
    def genrank_cell(c):
        cat = c["cat"]
        q0 = (cat.get("questions") or [{}])[0]
        qlink = ext_link(genrank_question(q0["slug"]), "대표 질문", "link-chip") if q0.get("slug") else ""
        return (f'<div class="cmp-actions">{ext_link(genrank_entity(c["slug"]), "브랜드 페이지", "link-chip")}'
                f'{ext_link(genrank_cat(cat["key"]), "카테고리 전체 순위", "link-chip")}{qlink}</div>')
    def row(label, fn):
        cells = "".join(f"<td>{fn(c)}</td>" for c in ctxs)
        return f'<tr><th scope="row" class="cmp-label">{label}</th>{cells}</tr>'
    def low(pv):
        ts = pv["typeShares"]
        return ts.get("portal", 0) + ts.get("social", 0) + ts.get("community", 0)
    def rest(pv):
        ts = pv["typeShares"]
        return ts.get("shopping", 0) + ts.get("directory", 0) + ts.get("other", 0)
    def score_cell(c):
        lv = LEVELS[c["level"]]
        return (f'<div class="cmp-score"><b style="color:{LEVEL_COLOR[c["level"]]}">{c["total"]}</b>'
                f'<small>/ 100</small></div>{light_pill(c["level"])}')
    def consensus_cell(c):
        return (f'<div class="cmp-num"><b>{js_round(c["consensus"])}</b>'
                f'<span class="signal-bar sm"><i style="width:{clamp(c["consensus"], 0, 100):.1f}%"></i></span></div>'
                f'<span class="cmp-note">{c["firstModels"]}/6곳 1위 · {c["top3Models"]}/6곳 상위 3위 · {c["presentModels"]}/6곳 언급</span>')
    def first_ai_cell(c):
        names = [esc(m["name"]) for m in c["perModel"] if m["isFirst"]]
        return f'<span class="cmp-ai-list">{" · ".join(names)}</span>' if names else f'<span class="muted">없음 (상위 3위 {c["top3Models"]}곳)</span>'
    def quality_cell(c):
        pv = c["provenance"]
        return (f'<div class="cmp-num"><b>{js_round(c["quality"])}</b>'
                f'<span class="signal-bar sm"><i style="width:{clamp(c["quality"], 0, 100):.1f}%"></i></span></div>'
                f'<span class="cmp-note">공신력 출처 <b>{pct(pv["authShare"])}</b> · 전체 지수 평균의 {pv["ratio"]:.2f}배</span>')
    def structure_cell(c):
        pv = c["provenance"]
        return (f'{stack_bar_html(pv["typeShares"], "sm")}'
                f'<span class="cmp-note">공신력 <b>{pct(pv["authShare"])}</b> · 블로그·SNS·커뮤니티 {pct(low(pv))} · 쇼핑·중개·기타 {pct(rest(pv))}</span>')
    def domain_cell(c):
        pv = c["provenance"]
        return (f'<b class="cmp-domain">{esc(pv["topDomain"])}</b> '
                f'<span class="cmp-note">{pct(pv["top1"])} · 실효 출처 {pv["neff"]:.1f}곳 (다양성 {js_round(c["diversity"])})</span>')
    def stability_cell(c):
        si = c["stabilityInfo"]
        if c["stability"] is None or si["meanChange"] is None:
            return '<span class="muted">비교 가능한 주 부족</span>'
        streak = f' · <b>{si["streak"]}주 연속 1위</b>' if si["streak"] >= 2 else ""
        return (f'<div class="cmp-num"><b>{js_round(c["stability"])}</b>'
                f'<span class="signal-bar sm"><i style="width:{clamp(c["stability"], 0, 100):.1f}%"></i></span></div>'
                f'<span class="cmp-note">{si["comparableWeeks"]}주 비교 · 평균 변동 {si["meanChange"]:.1f}계단{streak}</span>')
    def scope_cell(c):
        pv = c["provenance"]
        txt = "브랜드 언급 답변 (4주 · 상위 10개 도메인)" if pv["scope"] == "brand" else "카테고리 전체 답변 (최신 1주 · 상위 20개 도메인)"
        return f'<span class="cmp-note">{txt}</span>'
    def action_cell(c):
        cat = c["cat"]
        links = fact_links_for(cat, c.get("name"))[:1]
        ext = "".join(f'<a class="cmp-ext" href="{esc(u)}" target="_blank" rel="noopener noreferrer">{esc(label)} ↗</a>' for label, u in links)
        return (f'<div class="cmp-actions"><a class="link-chip" href="c/{esc(cat["key"])}/">리포트 열기 →</a>'
                f'<button type="button" class="link-chip copy-btn" data-copy="summary" data-copy-cat="{esc(cat["key"])}" data-copy-slug="{esc(c["slug"])}">한 줄 요약 복사</button></div>{ext}')
    return f'''<table class="compare-table cmp-table">
      <thead><tr><th scope="col" class="cmp-label">비교 항목</th>{brand_head}</tr></thead>
      <tbody>
        {row("종합 신뢰점수", score_cell)}
        {row("주간 변동 (지난주 → 이번 주)", week_cell)}
        {row("AI 합의도", consensus_cell)}
        {row("1위로 꼽은 AI", first_ai_cell)}
        {row("출처 품질", quality_cell)}
        {row("출처 구조", structure_cell)}
        {row("최다 인용 도메인", domain_cell)}
        {row("4주 안정성", stability_cell)}
        {row("출처 데이터 범위", scope_cell)}
        {row("GenRank 원문", genrank_cell)}
        {row("다음 행동", action_cell)}
      </tbody>
    </table>'''


def finding_cards_html(db, ins):
    u = ins["unanimous"]
    top = ins["churn"][0]
    by_portal = sorted(ins["aiBias"], key=lambda x: -x["portalShare"])[0]
    by_shop = sorted(ins["aiBias"], key=lambda x: -x["shoppingShare"])[0]
    by_auth = ins["aiBias"][0]
    def path(m):
        return " → ".join((f"{p['rank']}위" if p["rank"] is not None else f"{p['est']}위 밖") for p in m["seq"])
    u_txt = " · ".join(
        f'<a href="{esc(genrank_entity(c["slug"]))}" target="_blank" rel="noopener noreferrer"><b>{esc(c["name"])} <span aria-hidden="true">↗</span></b></a>'
        f'(<a href="c/{esc(c["cat"]["key"])}/">{esc(c["cat"]["name"])}</a>) 공신력 출처 <b>{pct(c["provenance"]["authShare"])}</b>' for c in u
    )
    return f'''<div class="finding-grid">
        <div class="finding-card">
          <span class="fno">① 만장일치의 역설</span>
          <h3>AI 6곳 만장일치 1위는<br>312개 브랜드 중 단 <b>{len(u)}개</b></h3>
          <p>{u_txt}. 6곳 모두 상위 3위 안에 꼽혔지만 공신력 출처가 10% 미만인 브랜드는 <b>{ins["weakCount"]}개</b>였어요.</p>
          <a class="fmore" href="insights/">근거가 약한 만장일치 브랜드 보기 →</a>
        </div>
        <div class="finding-card">
          <span class="fno">② 4주 순위 변동</span>
          <h3>가장 흔들린 카테고리는<br><b>{esc(top["cat"]["name"])}</b></h3>
          <p>상위 12개 브랜드 평균 순위 변동 <b>{top["avgChange"]:.1f}계단</b> (비교 가능 {top["weeks"]}주). 최대 변동 브랜드 <b>{esc(top["mover"]["name"])}</b> {path(top["mover"])}.</p>
          <a class="fmore" href="insights/">변동폭 큰 카테고리 순위 보기 →</a>
        </div>
        <div class="finding-card">
          <span class="fno">③ AI별 출처 편향</span>
          <h3>같은 질문에도 AI마다<br>인용하는 출처가 다르다</h3>
          <p><b>{esc(by_portal["name"])}</b> 인용의 <b>{pct(by_portal["portalShare"])}</b>가 포털·블로그, <b>{esc(by_shop["name"])}</b>은 <b>{pct(by_shop["shoppingShare"])}</b>가 쇼핑 페이지. 공신력 출처 비중이 가장 높은 AI는 <b>{esc(by_auth["name"])}({pct(by_auth["authShare"])})</b>.</p>
          <a class="fmore" href="insights/">AI별 출처 편향 자세히 보기 →</a>
        </div>
      </div>'''


def grade_guide_cards():
    return [
        ("green", "초록불 · 근거 탄탄", ["공식몰·공식 문서에서 가격·약관·성분·구성품을 직접 확인", "AI가 가장 많이 인용한 도메인이 공식·공신력 출처인지 확인", "GenRank.com 최신 주차에서 순위가 유지되는지 재확인"], "예: 공식 판매 페이지 · 제품 보증서 · GenRank 최신 에디션"),
        ("yellow", "노랑불 · 교차 확인 필요", ["인용 1위 도메인이 블로그·광고성 글인지 먼저 열어 보기", "공식 스펙·인증·환불 조건을 공식몰·소비자24에서 교차 확인", "다른 AI나 공식 자료로 한 번 더 확인 후 결정"], "예: 소비자24 · 식품안전나라 · 금융소비자 정보포털 파인"),
        ("red", "빨강불 · 근거 취약", ["결제·계약 전 공식 약관·환불·해지 조건 먼저 읽기", "소비자24(1372 상담)에서 피해구제 절차 확인", "AI 6곳 합의가 얼마나 갈리는지 보고 다른 후보와 나란히 비교"], "예: 한국소비자원 · 공정거래위원회 · 자동차365"),
    ]


def grade_guide_html():
    out = []
    for level, title, steps, ex in grade_guide_cards():
        lis = "".join(f"<li>{esc(s)}</li>" for s in steps)
        out.append(
            f'<div class="grade-card level-{level}"><div class="grade-head">{light_pill(level)}</div>'
            f'<h3>{esc(title)}</h3><ol class="grade-steps">{lis}</ol><p class="grade-ex">{esc(ex)}</p>'
            f'<div class="grade-extra"><a href="#/compare">나란히 비교하기 →</a> <span aria-hidden="true">·</span> '
            f'<a href="{SITE}/sources" target="_blank" rel="noopener noreferrer">GenRank.com 출처 페이지 <span aria-hidden="true">↗</span></a></div></div>'
        )
    return "".join(out)


def insights_blocks_html(db, ins, root=""):
    """The three cross-cutting insight blocks, shared by the home section and the /insights/ page."""
    u = ins["unanimous"]
    weak = ins["weak"]
    churn = ins["churn"]
    bias = ins["aiBias"]
    by_portal = sorted(bias, key=lambda x: -x["portalShare"])[0]
    by_social = sorted(bias, key=lambda x: -x["socialShare"])[0]
    by_shop = sorted(bias, key=lambda x: -x["shoppingShare"])[0]
    by_auth = bias[0]
    def path(m):
        return " → ".join((f"{p['rank']}위" if p["rank"] is not None else f"{p['est']}위 밖") for p in m["seq"])
    u_rows = "".join(
        f'<tr><td><a href="{root}c/{esc(c["cat"]["key"])}/"><b>{esc(c["name"])}</b></a> '
        f'<a class="gr-mini" href="{esc(genrank_entity(c["slug"]))}" target="_blank" rel="noopener noreferrer">GenRank <span aria-hidden="true">↗</span></a>'
        f'<small class="cell-sub">{esc(c["cat"]["name"])}</small></td>'
        f'<td class="num"><b>{c["total"]}</b> {light_pill(c["level"])}</td>'
        f'<td class="num"><b>6 / 6</b></td>'
        f'<td class="num"><b class="warn-num">{pct(c["provenance"]["authShare"])}</b></td>'
        f'<td class="num">{js_round(c["quality"])}</td>'
        f'<td><b>{esc(c["provenance"]["topDomain"])}</b> <span class="muted small">{pct(c["provenance"]["top1"])}</span></td>'
        f'<td class="num">{c["provenance"]["neff"]:.1f}곳</td></tr>' for c in u
    )
    w_rows = "".join(
        f'<tr><td><a href="{root}c/{esc(c["cat"]["key"])}/"><b>{esc(c["name"])}</b></a> '
        f'<a class="gr-mini" href="{esc(genrank_entity(c["slug"]))}" target="_blank" rel="noopener noreferrer">GenRank <span aria-hidden="true">↗</span></a> '
        f'<a class="gr-mini" href="{esc(genrank_cat(c["cat"]["key"]))}" target="_blank" rel="noopener noreferrer">카테고리 <span aria-hidden="true">↗</span></a>'
        f'<small class="cell-sub">{esc(c["cat"]["name"])} · GenRank {c["rank"]}위</small></td>'
        f'<td class="num"><b>{c["total"]}</b> {light_pill(c["level"])}</td>'
        f'<td class="num">{c["firstModels"]} / 6</td>'
        f'<td class="num"><b class="warn-num">{pct(c["provenance"]["authShare"])}</b></td>'
        f'<td class="num">{js_round(c["quality"])}</td>'
        f'<td><b>{esc(c["provenance"]["topDomain"])}</b> <span class="muted small">{pct(c["provenance"]["top1"])}</span></td></tr>' for c in weak
    )
    c_rows = "".join(
        f'<tr><td class="metric">{i + 1}</td>'
        f'<td><a href="{root}c/{esc(x["cat"]["key"])}/"><b>{esc(x["cat"]["name"])}</b></a> '
        f'<a class="gr-mini" href="{esc(genrank_cat(x["cat"]["key"]))}" target="_blank" rel="noopener noreferrer">GenRank <span aria-hidden="true">↗</span></a></td>'
        f'<td class="num"><b>{x["avgChange"]:.1f}계단</b></td>'
        f'<td class="num">{x["weeks"]}주</td>'
        f'<td><b>{esc(x["mover"]["name"])}</b> '
        f'<a class="gr-mini" href="{esc(genrank_entity(x["mover"]["slug"]))}" target="_blank" rel="noopener noreferrer">GenRank <span aria-hidden="true">↗</span></a>'
        f'<small class="cell-sub">{path(x["mover"])}</small></td>'
        f'<td class="num">{"–" if x["avgStability"] is None else js_round(x["avgStability"])}</td></tr>'
        for i, x in enumerate(churn[:8])
    )
    b_rows = "".join(
        f'<tr><th scope="row">{esc(b["name"])}</th>'
        f'<td class="num"><b>{pct(b["authShare"])}</b></td><td class="num">{pct(b["portalShare"])}</td>'
        f'<td class="num">{pct(b["socialShare"] + b["communityShare"])}</td>'
        f'<td class="num">{pct(b["shoppingShare"])}</td><td class="num">{pct(b["directoryShare"])}</td>'
        f'<td class="num">{pct(b["otherShare"])}</td><td class="num">{fmt_int(b["total"])}</td></tr>' for b in bias
    )
    b_bars = "".join(
        f'<div class="bias-row"><span class="mname">{esc(b["name"])}</span>'
        f'<div class="bias-track">{stack_bar_html(b["typeShares"], "inline")}</div>'
        f'<span class="mval">{fmt_int(b["total"])}건</span></div>' for b in bias
    )
    start_week = esc(short_date(db["meta"]["week_start"]))
    return f'''<section class="section" id="paradox-unanimous">
      <div class="section-head"><div>
        <h2 class="section-title"><span class="num">①</span>만장일치의 역설 — 6곳이 모두 꼽았는데 근거가 약하다</h2>
        <p class="section-sub">312개 브랜드 중 AI 6곳 모두가 1위로 꼽은 브랜드는 단 {len(u)}개. 그런데 두 브랜드 모두 공신력 출처(공공·언론·백과·공식) 비중이 낮습니다.</p>
      </div><span class="source-seal">출처: GenRank.com</span></div>
      <div class="panel">
        <div class="panel-title">AI 6곳 만장일치 1위 — 단 {len(u)}개 브랜드</div>
        <div class="heat-wrap" style="margin-top:10px">
          <table class="compare-table insight-table">
            <thead><tr><th>브랜드</th><th>신뢰점수</th><th>1위 지목</th><th>공신력 출처</th><th>출처 품질</th><th>최다 인용 도메인</th><th>실효 출처</th></tr></thead>
            <tbody>{u_rows}</tbody>
          </table>
        </div>
        <p class="source-note">공신력 출처 = 공공 + 언론 + 참고 자료 + 공식 사이트 비중. 출처: GenRank.com · 엔티티 개요 sources (4주 · 상위 10개 도메인)</p>
      </div>
      <div class="panel">
        <div class="panel-title">6곳 모두 상위 3위 안에 꼽았지만 공신력 출처 10% 미만 — {ins["weakCount"]}개 중 상위 10</div>
        <p class="panel-sub">‘AI가 여러 곳에서 추천했다’는 이유만으로 안심하기 어렵다는 걸 보여주는 브랜드들이에요. 카테고리 1위가 아닌 브랜드는 카테고리 전체 인용 출처로 계산했어요.</p>
        <div class="heat-wrap" style="margin-top:10px">
          <table class="compare-table insight-table">
            <thead><tr><th>브랜드 (카테고리)</th><th>신뢰점수</th><th>1위 지목</th><th>공신력 출처</th><th>출처 품질</th><th>최다 인용 도메인</th></tr></thead>
            <tbody>{w_rows}</tbody>
          </table>
        </div>
        <p class="source-note">상위 3개 브랜드는 브랜드 언급 답변 기준(4주), 그 외는 카테고리 전체 답변 기준(최신 1주)이에요. 출처: GenRank.com</p>
      </div>
      <div class="callout tip"><strong>읽는 법</strong> — AI 6곳이 같은 말을 해도, 그 근거가 블로그·포털에 몰려 있으면 합의는 품질을 보장하지 않아요. ‘만장일치’ 대신 리포트의 <b>출처 추적</b> 탭에서 인용 도메인을 확인하세요.</div>
    </section>

    <section class="section" id="paradox-churn">
      <div class="section-head"><div>
        <h2 class="section-title"><span class="num">②</span>4주 사이 가장 흔들린 카테고리</h2>
        <p class="section-sub">같은 대형 방법론 버전으로 비교 가능한 최근 {churn[0]["weeks"]}주 동안, 카테고리 상위 12개 브랜드의 주간 순위가 평균 몇 계단 움직였을까요. 변동폭이 클수록 ‘이번 주 1위’가 다음 주에도 유지될지 불확실해요.</p>
      </div></div>
      <div class="panel">
        <div class="heat-wrap">
          <table class="compare-table insight-table">
            <thead><tr><th>#</th><th>카테고리</th><th>평균 순위 변동</th><th>비교 주</th><th>가장 많이 움직인 브랜드</th><th>평균 안정성 점수</th></tr></thead>
            <tbody>{c_rows}</tbody>
          </table>
        </div>
        <p class="source-note">평균 순위 변동 = 상위 12개 브랜드의 비교 가능 주간 순위 변화 절댓값 평균. 대형 방법론 버전이 다른 주는 제외. 출처: GenRank.com · <code>/categories/{{key}}/history</code></p>
      </div>
    </section>

    <section class="section" id="paradox-bias">
      <div class="section-head"><div>
        <h2 class="section-title"><span class="num">③</span>AI별 출처 편향 — 같은 질문에도 AI마다 인용하는 곳이 다르다</h2>
        <p class="section-sub">26개 카테고리 전체 답변에서 AI별로 인용한 출처 유형의 구성이에요 (최신 주 {start_week}). 가중치·유형 분류는 GenRank.com 기준입니다.</p>
      </div><span class="source-seal">출처: GenRank.com</span></div>
      <div class="panel">
        <div class="bias-bars">{b_bars}</div>
        <div class="heat-wrap" style="margin-top:14px">
          <table class="compare-table insight-table bias-table">
            <thead><tr><th>AI</th><th>공신력<br><small>공공·언론·백과·공식</small></th><th>포털·블로그</th><th>소셜·커뮤니티</th><th>쇼핑</th><th>리뷰·중개</th><th>기타</th><th>인용 응답</th></tr></thead>
            <tbody>{b_rows}</tbody>
          </table>
        </div>
        <div class="callout tip" style="margin-top:12px"><strong>눈여겨볼 점</strong> — 공신력 출처 비중이 가장 높은 AI는 <b>{esc(by_auth["name"])}({pct(by_auth["authShare"])})</b>예요. 반면 <b>{esc(by_portal["name"])}</b>은 인용의 <b>{pct(by_portal["portalShare"])}</b>가 포털·블로그, <b>{esc(by_social["name"])}</b>은 <b>{pct(by_social["socialShare"])}</b>가 소셜, <b>{esc(by_shop["name"])}</b>은 <b>{pct(by_shop["shoppingShare"])}</b>가 쇼핑 페이지를 인용했어요. 같은 질문에 답해도 AI마다 ‘근거의 취향’이 이렇게 다릅니다.</div>
        <p class="source-note">한 답변이 여러 유형의 출처를 인용하면 유형별로 각각 집계돼 비중 합계가 100%를 넘을 수 있어요. 출처: GenRank.com · <code>/categories/{{key}}/citations</code> (26개 카테고리 합산 · 최신 주)</p>
      </div>
    </section>'''


# ── shared head / header / footer ────────────────────────────────────────────
ICON_SVG = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
    "%3Crect width='64' height='64' rx='16' fill='%23C8472B'/%3E%3Cg fill='%23FFF6E8'%3E"
    "%3Ccircle cx='32' cy='18' r='8'/%3E%3Ccircle cx='45' cy='29' r='8'/%3E"
    "%3Ccircle cx='40' cy='46' r='8'/%3E%3Ccircle cx='24' cy='46' r='8'/%3E"
    "%3Ccircle cx='19' cy='29' r='8'/%3E%3C/g%3E%3Ccircle cx='32' cy='33' r='7' fill='%23F2B544'/%3E%3C/svg%3E"
)


def head_block(*, title: str, desc: str, canonical: str, css_href: str, jsonld: dict | None = None,
               og_type: str = "website") -> str:
    lines = [
        '  <meta charset="utf-8">',
        '  <meta name="viewport" content="width=device-width, initial-scale=1">',
        f'  <title>{esc(title)}</title>',
        f'  <meta name="description" content="{esc(desc)}">',
        '  <meta name="theme-color" content="#F6F1E7">',
        f'  <link rel="canonical" href="{esc(canonical)}">',
        f'  <meta property="og:site_name" content="{esc(SITE_NAME)}">',
        f'  <meta property="og:locale" content="ko_KR">',
        f'  <meta property="og:title" content="{esc(title)}">',
        f'  <meta property="og:description" content="{esc(desc)}">',
        f'  <meta property="og:type" content="{esc(og_type)}">',
        f'  <meta property="og:url" content="{esc(canonical)}">',
        f'  <meta property="og:image" content="{OG_IMAGE}">',
        '  <meta property="og:image:width" content="1200">',
        '  <meta property="og:image:height" content="630">',
        f'  <meta property="og:image:alt" content="{esc(OG_ALT)}">',
        '  <meta name="twitter:card" content="summary_large_image">',
        f'  <meta name="twitter:title" content="{esc(title)}">',
        f'  <meta name="twitter:description" content="{esc(desc)}">',
        f'  <meta name="twitter:image" content="{OG_IMAGE}">',
        f'  <link rel="icon" href="{ICON_SVG}">',
        '  <link rel="preconnect" href="https://fonts.googleapis.com">',
        '  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
        '  <link rel="stylesheet" as="style" crossorigin href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">',
        '  <link href="https://fonts.googleapis.com/css2?family=Noto+Serif+KR:wght@600;700;900&display=swap" rel="stylesheet">',
        f'  <link rel="stylesheet" href="{css_href}">',
    ]
    if jsonld is not None:
        body = json.dumps(jsonld, ensure_ascii=False, indent=2).replace("</", "<\\/")
        lines.append(f'  <script type="application/ld+json">\n{body}\n  </script>')
    return "\n".join(lines)


def topbar(root: str) -> str:
    home = f"{root}" if root else "#/"
    quiz = f"{root}#weekly-strip" if root else "#weekly-strip"
    diagnose = f"{root}#diagnose" if root else "#diagnose"
    brands = f"{root}#search" if root else "#search"
    how = f"{root}#how" if root else "#how"
    insights = f"{root}insights/" if root else "insights/"
    tray = f"{root}#/compare" if root else "#/compare"
    return f'''  <a class="skip-link" href="#app">본문으로 건너뛰기</a>

  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="{home}" aria-label="AI 광고세 연말정산 영수증 홈">
        <svg class="brand-mark" viewBox="0 0 64 64" aria-hidden="true">
          <rect width="64" height="64" rx="16" fill="#C2401F"></rect>
          <g fill="#FFF6E8">
            <circle cx="32" cy="18" r="8"></circle><circle cx="45" cy="29" r="8"></circle>
            <circle cx="40" cy="46" r="8"></circle><circle cx="24" cy="46" r="8"></circle>
            <circle cx="19" cy="29" r="8"></circle>
          </g>
          <circle cx="32" cy="33" r="7" fill="#F2B544"></circle>
        </svg>
        <span class="brand-text">
          <strong>AI 광고세 연말정산 영수증</strong>
          <small>AI 추천 광고비 정산 · 광고 0% 지침 · 꽃한소담</small>
        </span>
      </a>
      <div class="topbar-right">
        <a class="topbar-link" href="{home}">영수증</a>
        <a class="topbar-link" href="{diagnose}">30초 진단</a>
        <a class="topbar-link" href="{quiz}">주간 챌린지</a>
        <a class="topbar-link" href="{brands}">팩트체크</a>
        <a class="topbar-link" href="{insights}">인사이트</a>
        <a class="topbar-link topbar-tray" href="{tray}" aria-label="관심 브랜드 보관함">보관함 <span class="tray-count" id="tray-count" hidden>0</span></a>
        <a class="topbar-link" href="{how}">판단 기준</a>
        <a class="topbar-link" href="https://www.genrank.com/ko-kr/sources" target="_blank" rel="noopener">GenRank 원본 ↗</a>
        <span class="source-seal" aria-label="출처: GenRank.com">출처: GenRank.com</span>
      </div>
    </div>
    <nav class="topbar-mobile" aria-label="주요 메뉴">
      <a href="{home}">영수증</a>
      <a href="{diagnose}">30초 진단</a>
      <a href="{quiz}">주간 챌린지</a>
      <a href="{brands}">팩트체크</a>
      <a href="{insights}">인사이트</a>
      <a href="{tray}">보관함</a>
      <a href="{how}">판단 기준</a>
    </nav>
  </header>'''


def footer(root: str, data_info: str) -> str:
    home = f"{root}" if root else "#/"
    return f'''  <footer class="site-footer">
    <div class="footer-inner">
      <div class="footer-brand">
        <strong>AI 광고세 연말정산 영수증 — 내 AI 추천 믿고 더 낸 광고비 정산</strong>
        <p>내가 쓰는 AI·월 지출·사는 분야·믿는 정도 4가지만 고르면 GenRank.com의 실제 인용 데이터로 올해 추정 광고 프리미엄을 영수증으로 계산하고, AI 광고 0% 커스텀 지침(.txt)을 만들어 드립니다.<br>GenRank.com이 매주 AI 서비스 6곳에 같은 질문을 하고 모은 답변·인용 데이터를 역추적합니다.</p>
      </div>
      <div class="footer-links">
        <a href="https://www.genrank.com/ko-kr" target="_blank" rel="noopener">GenRank.com 홈 ↗</a>
        <a href="https://www.genrank.com/ko-kr/sources" target="_blank" rel="noopener">AI가 인용한 출처 ↗</a>
        <a href="https://www.genrank.com/methodology" target="_blank" rel="noopener">GenRank 방법론 ↗</a>
        <a href="https://www.genrank.com/api/v2/docs.md" target="_blank" rel="noopener">API v2 문서 ↗</a>
        <a href="{home}">홈으로</a>
      </div>
      <div class="footer-meta">
        <span class="footer-seal">출처: GenRank.com</span>
        <span id="footer-data-info">{esc(data_info)}</span>
        <span>제작: 꽃한소담 · GenRank.com 개발 공모전 2027</span>
      </div>
    </div>
  </footer>'''


def data_info_text(db) -> str:
    m = db["meta"]
    return f"데이터 기준: {m['week_start']} ({week_no(m['week_start'])}주) · 방법론 v{m['methodology_version']} · 스냅샷 {kst_datetime(m['generated_at'])}"


# ── home (static #app) ───────────────────────────────────────────────────────
def featured_card(db, cat, baseline) -> str:
    first = sorted_matrix(cat)[0]
    ctx = compute_score(db, cat, first["slug"], baseline)
    q0 = (cat.get("questions") or [{}])[0]
    q_link = ""
    if q0.get("slug"):
        t = q0.get("text") or ""
        q_txt = t if len(t) <= 26 else t[:26] + "…"
        q_link = (f'<a class="gr-link" href="{esc(genrank_question(q0["slug"]))}" target="_blank" rel="noopener noreferrer">'
                  f'질문: {esc(q_txt)} <span aria-hidden="true">↗</span></a>')
    return f'''<article class="cat-card featured-card">
  <a class="cat-card-main" href="c/{esc(cat["key"])}/">
  <div class="cat-card-top">
    <span class="cat-group">{esc(group_name(db, cat.get("group")))}</span>
    {light_pill(ctx["level"])}
  </div>
  <div>
    <div class="cat-name">{esc(cat["name"])}</div>
  </div>
  <p class="cat-tagline">{esc(cat.get("tagline", ""))}</p>
  <p class="verdict-inline">{verdict_text(ctx)}</p>
  <div class="cat-card-foot">
    <div class="brand-line"><small>GenRank 1위 브랜드</small><b>{esc(first["name"])}</b></div>
    <div class="score-mini"><b style="color:{LEVEL_COLOR[ctx["level"]]}">{ctx["total"]}</b><small>신뢰점수 / 100</small></div>
  </div>
  </a>
  <div class="cat-card-links">
    <a class="gr-link" href="{esc(genrank_entity(first["slug"]))}" target="_blank" rel="noopener noreferrer">1위 {esc(first["name"])} GenRank <span aria-hidden="true">↗</span></a>
    <a class="gr-link" href="{esc(genrank_cat(cat["key"]))}" target="_blank" rel="noopener noreferrer">{esc(cat["name"])} 카테고리 <span aria-hidden="true">↗</span></a>
    {q_link}
  </div>
</article>'''


def consensus_summary_table(db, cats, baseline) -> str:
    surfaces = cats[0]["surfaces"]
    head = "".join(
        f'<th>{esc(s["name_ko"])}<small>가중치 {s["weight_pct"]}%</small></th>' for s in surfaces
    )
    rows_html = []
    for cat in cats:
        tops = model_tops(cat)
        names = {t["first"]["slug"] for t in tops}
        cells = []
        for t in tops:
            f = t["first"]
            i = t["i"]
            rate = f["cells"][i][1] / f["cells"][i][0] if f["cells"][i][0] else 0
            cells.append(
                f'<td><a href="{esc(genrank_entity(f["slug"]))}" target="_blank" rel="noopener noreferrer"><b>{esc(f["name"])} <span aria-hidden="true">↗</span></b></a>'
                f'<small style="display:block;color:var(--ink-3)">언급 {pct(rate)}</small></td>'
            )
        agree = ('<span class="pill pill-green">6곳 모두 같은 1위</span>' if len(names) == 1
                 else f'<span class="pill pill-amber">1위가 {len(names)}갈래</span>')
        rows_html.append(
            f'<tr><th scope="row"><a href="c/{esc(cat["key"])}/">{esc(cat["name"])}</a> '
            f'<a class="gr-mini" href="{esc(genrank_cat(cat["key"]))}" target="_blank" rel="noopener noreferrer">GenRank <span aria-hidden="true">↗</span></a></th>'
            + "".join(cells)
            + f'<td class="heat-first">{agree}</td></tr>'
        )
    return f'''<div class="heat-wrap">
  <table class="heat-table static-consensus-table">
    <thead><tr><th style="text-align:left">카테고리 (이번 주 주목 6개)</th>{head}<th>AI 6곳 합의</th></tr></thead>
    <tbody>
      {''.join(rows_html)}
    </tbody>
  </table>
</div>
<p class="source-note">각 AI가 4주 동안 그 카테고리 답변에서 <b>가장 많이 언급한 브랜드</b>(1위)와 그 AI의 답변 중 언급 비율이에요. 6곳이 같은 브랜드를 꼽았는지 한눈에 비교할 수 있어요. 브랜드 이름을 누르면 GenRank.com 브랜드 페이지로 이동합니다. 출처: GenRank.com · <code>/categories/{{key}}/matrix</code></p>'''


def example_section(db, baseline) -> str:
    cat = db["categories"]["software-ai"]
    ctx = compute_score(db, cat, "chatgpt-2", baseline)
    ix = db["index_sources"]
    ix_domains = ix.get("domains") or []
    gr_idx = next((i for i, d in enumerate(ix_domains) if d["domain"] == "genrank.com"), -1)
    gr = ix_domains[gr_idx] if gr_idx >= 0 else None
    pv = ctx["provenance"]
    def _dom_cell(r):
        urls = r.get("urls") or []
        if urls and urls[0].get("url"):
            return (f'<a href="{esc(urls[0]["url"])}" target="_blank" rel="noopener noreferrer">'
                    f'<b>{esc(r["domain"])} <span aria-hidden="true">↗</span></b></a>')
        return f'<b>{esc(r["domain"])}</b>'

    dom_rows = "".join(
        f'<tr{" style=\"background:var(--accent-soft)\"" if r["domain"] == "genrank.com" else ""}>'
        f'<td class="metric">{i + 1}</td><td>{_dom_cell(r)}</td><td>{type_chip(r["type"])}</td>'
        f'<td>{fmt_int(r["value"])}개 답변</td><td class="metric">{pct(r["share"])}</td></tr>'
        for i, r in enumerate(pv["rows"][:5])
    )
    gr_callout = ""
    if gr:
        gr_callout = (
            f'<div class="callout tip" style="margin-top:12px">눈여겨볼 점 — ChatGPT를 언급한 답변의 인용 도메인 '
            f'{gr_idx + 1}위가 <b>genrank.com</b>({fmt_int(next((r["value"] for r in pv["rows"] if r["domain"] == "genrank.com"), 0))}개 답변)이고, '
            f'전체 GenRank 지수에서도 <b>genrank.com이 인용 {gr_idx + 1}위({fmt_int(gr["responses"])}개 답변)</b>이에요. '
            f'AI가 브랜드를 추천할 때 GenRank.com의 순위 데이터 자체를 근거로 인용하기 시작했다는 뜻이에요.</div>'
        )
    return f'''<div class="verdict-card level-{ctx["level"]}">
  <div class="verdict-main">
    <div class="verdict-top">
      {ring_svg(ctx["total"], ctx["level"])}
      <div class="verdict-title">
        <span class="kicker">실제 검증 예시 — 이 브랜드, 믿어도 될까요?</span>
        <h2>{esc(ctx["name"])}</h2>
        <div class="verdict-rank">
          {light_pill(ctx["level"])}
          <span>GenRank <b>{ctx["rank"]}위</b> / {fmt_int(ctx["totalRanked"])}개 브랜드</span>
          <span class="tabular">· 점수 {ctx["score"]}</span>
          {rank_delta_html(ctx)}
        </div>
      </div>
    </div>
    <p class="verdict-sentence">{verdict_text(ctx)}</p>
    <div class="verdict-links">
      {ext_link(genrank_entity("chatgpt-2"), "GenRank.com에서 ChatGPT 보기", "btn btn-ghost")}
      {ext_link(genrank_question(cat["questions"][0]["slug"]), "GenRank.com 대표 질문 보기", "btn btn-ghost") if cat.get("questions") else ""}
      <a class="btn btn-primary" href="c/software-ai/">AI 및 자동화 심층 리포트 보기 →</a>
    </div>
  </div>
  <div class="signals">
    {signal_tile(ctx, "consensus", genrank_cat("software-ai"), "AI 6곳 합의 자세히")}
    {signal_tile(ctx, "quality", genrank_cat("software-ai"), "출처 추적 자세히")}
    {signal_tile(ctx, "diversity", genrank_cat("software-ai"), "도메인 구성 보기")}
    {signal_tile(ctx, "stability", genrank_cat("software-ai"), "4주 순위 흐름")}
  </div>
</div>
<div class="panel" style="margin-top:14px">
  <div class="panel-title">ChatGPT를 언급한 AI 답변은 어디를 인용했나 <span class="pill">상위 5개 도메인</span></div>
  <p class="panel-sub">‘AI가 1위라고 추천한 근거’가 어떤 사이트에 기대고 있는지 보여줘요. 공신력 출처(공공·언론·백과·공식 사이트) 비중은 {pct(pv["authShare"])}, 최다 인용 도메인은 {esc(pv["topDomain"])}({pct(pv["top1"])})예요.</p>
  <table class="compare-table" style="margin-top:10px">
    <thead><tr><th>#</th><th>인용 도메인</th><th>유형</th><th>답변 수</th><th>비중</th></tr></thead>
    <tbody>{dom_rows}</tbody>
  </table>
  {gr_callout}
  <p class="source-note">출처: GenRank.com · 엔티티 개요 sources(최근 4주·상위 10개 도메인) · <code>/sources?language=ko</code></p>
</div>'''


def all_categories_static(db, cats, baseline, root_prefix: str, exclude_key: str | None = None) -> str:
    order = {g["id"]: i for i, g in enumerate(db.get("groups", []))}
    ordered = sorted(cats, key=lambda c: (order.get(c.get("group"), 99), list(db["categories"]).index(c["key"])))
    items = []
    for cat in ordered:
        if exclude_key and cat["key"] == exclude_key:
            continue
        first = sorted_matrix(cat)[0]
        ctx = compute_score(db, cat, first["slug"], baseline)
        href = f"{root_prefix}{cat['key']}/"
        items.append(
            f'<div class="allcat-item">'
            f'<a class="allcat-main" href="{esc(href)}">'
            f'<b>{esc(cat["name"])}</b>'
            f'<span class="badge">{ctx["total"]}점 · {LEVELS[ctx["level"]]["lamp"]}</span>'
            f'<small>1위 {esc(first["name"])}</small></a>'
            f'<a class="allcat-gr" href="{esc(genrank_cat(cat["key"]))}" target="_blank" rel="noopener noreferrer" aria-label="{esc(cat["name"])} GenRank.com 카테고리">GenRank <span aria-hidden="true">↗</span></a></div>'
        )
    return f'<div class="allcats-list">{"".join(items)}</div>'


def home_insights_section(db, baseline) -> str:
    ins = compute_insights(db, baseline)
    return f'''<section class="section" id="insights">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">06</span>데이터의 새로운 발견 — AI별 출처 편향 & 역설 리포트</h2>
          <p class="section-sub">단순 카테고리 랭킹을 넘어, 26개 심층 카테고리·312개 브랜드를 가로질러 4주 데이터를 교차 분석했습니다. 만장일치의 배신, 흔들리는 순위, AI마다 다른 출처 취향을 한눈에 보세요.</p>
        </div>
        <a class="btn btn-primary" href="insights/">전체 인사이트 보기 →</a>
      </div>
      {finding_cards_html(db, ins)}
    </section>'''


def home_compare_guide_section(db, baseline) -> str:
    ctxs = []
    for k, s in EXAMPLE_COMPARE:
        cat = db["categories"].get(k)
        if cat:
            c = compute_score(db, cat, s, baseline)
            if c:
                ctxs.append(c)
    return f'''<section class="section" id="compare-guide">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">07</span>내 관심 브랜드 보관함 & 나란히 비교</h2>
          <p class="section-sub">검색 결과나 리포트에서 브랜드를 최대 3개까지 보관함에 담으면, 신뢰점수·AI 6곳 합의·출처 구조·4주 안정성을 한 표에서 나란히 비교할 수 있어요. 담은 브랜드는 이 브라우저에 저장되고, 주소 하나(?compare=…)로 공유됩니다.</p>
        </div>
      </div>
      <div class="panel compare-guide">
        <ol class="guide-steps">
          <li><b>담기</b> — 검색 결과의 ‘+ 보관함’ 또는 리포트의 ‘보관함에 담기’ (최대 3개)</li>
          <li><b>비교</b> — 신뢰점수 · AI별 1위 · 공신력 vs 블로그·커뮤니티·쇼핑 비중 · 4주 순위 변동을 한 표로</li>
          <li><b>공유</b> — ‘공유 링크 복사’로 ?compare= 주소를 보내면 같은 비교 표가 열림 · localStorage로 다시 찾아와도 유지</li>
        </ol>
        <div class="mini-label">예시 비교 — ChatGPT · SK텔레콤 · 스타벅스</div>
        <div class="heat-wrap">{compare_table_html(db, ctxs, example=True)}</div>
        <p class="source-note">모든 수치는 GenRank.com API v2 스냅샷({esc(week_chip(db["meta"]["week_start"]))})을 이 앱의 산식으로 계산한 값이에요. JavaScript를 켜면 보관함에 직접 담아 비교할 수 있어요.</p>
      </div>
    </section>'''


def home_action_section() -> str:
    return f'''<section class="section" id="action">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">09</span>검증 뒤 바로 할 행동 — 신호등별 다음 단계</h2>
          <p class="section-sub">점수를 보고 끝내지 않도록, 신호등 등급마다 실제로 할 수 있는 다음 행동과 공식 확인처를 안내합니다. 모든 리포트의 <b>Action Next</b> 패널에 이 브랜드의 인용 도메인에 맞춰 자동으로 보여줘요.</p>
        </div>
      </div>
      <div class="grade-grid">{grade_guide_html()}</div>
    </section>'''


# ── v5: AI 낚시 판별력 퀴즈 (정적 프리렌더) ──────────────────────────────────
import quiz_bank as qbank  # noqa: E402  (same directory as this script)

HOME_TITLE = "AI 광고세 연말정산 영수증 — 내 AI 추천 믿고 더 낸 광고비 정산 & 광고 0% 커스텀 지침 | GenRank.com 데이터"
HOME_DESC = (
    "내가 주로 쓰는 AI·월간 AI 참고 지출·자주 묻고 사는 분야·AI 추천 신뢰도 4가지만 고르면 10초 만에 ‘올해 내가 AI 추천을 믿고 더 낸 추정 광고 프리미엄’과 월별 광고 노출 리스크를 종이 영수증으로 계산합니다. "
    "GenRank.com API v2 2026-52주 스냅샷의 26개 분야·312개 추천 브랜드·AI 6곳의 실제 인용 유형과 공신력 출처 비중으로 계산하고, 선택한 AI와 약한 분야·상업 도메인을 막아 주는 ‘AI 광고 0% 커스텀 지침(.txt)’ 1클릭 다운로드·복사, "
    "영수증 공유 링크, 결제 전 점검 .ics 일정을 바로 내려받습니다. 로그인·API 키·설치 없이 시작하고, 30초 답변 자가진단·주간 블라인드스팟 챌린지·브랜드 팩트체크·26개 분야·305개 브랜드별 공신력 출처 리포트까지 이어집니다."
)
CAT_FIELD_MAP = {k: fd["id"] for fd in qbank.FIELD_DEFS if fd["cats"] for k in fd["cats"]}


def safe_url(u: str) -> str:
    u = str(u or "")
    return u if u.startswith("https://") or u.startswith("http://") else "#"


def quiz_type_def(bank, tid: str) -> dict:
    return (bank.get("types") or {}).get(tid) or {"label": tid, "icon": "info", "weakness": "", "prescription": "", "prompt": ""}


def quiz_field_def(bank, fid: str) -> dict:
    fs = bank.get("fields") or []
    return next((f for f in fs if f["id"] == fid), fs[0] if fs else {"id": "all", "label": "전체 믹스", "icon": "grid", "desc": ""})


def weekly_starter_id(bank, field: str = "all") -> str | None:
    ws = (bank.get("meta") or {}).get("week_start")
    return ((bank.get("weekly_starters") or {}).get(ws) or {}).get(field) or (bank.get("starters") or {}).get(field)


def quiz_q(bank, qid: str):
    return next((q for q in (bank.get("questions") or []) if q["id"] == qid), None)


def quiz_evidence_html(ev: dict) -> str:
    if not ev or (not isinstance(ev.get("rows"), list) and not isinstance(ev.get("candidates"), list)):
        return ""
    if ev.get("kind") == "compare":
        groups = []
        for c in ev.get("candidates") or []:
            rows = []
            for r in c.get("rows") or []:
                val = max(2, int(r.get("value") or 0))
                rows.append(
                    f'<div class="ev-row{" hl" if r.get("highlight") else ""}">'
                    f'<span class="ev-label">{esc(r.get("label"))}</span>'
                    f'<span class="ev-track"><i style="width:{val}%;background:{esc(r.get("color") or "#c8472b")}"></i></span>'
                    f'<span class="ev-val tabular">{esc(r.get("value", 0))}{esc(r.get("unit") or "%")}</span></div>'
                )
            groups.append(f'<div class="ev-group"><h4>{esc(c.get("label"))}</h4>{"".join(rows)}</div>')
        cap = f'<div class="ev-caption">{esc(ev.get("caption"))}</div>' if ev.get("caption") else ""
        note = f'<p class="ev-note">{esc(ev.get("note"))}</p>' if ev.get("note") else ""
        return f'<div class="quiz-evidence ev-compare">{cap}<div class="ev-groups">{"".join(groups)}</div>{note}</div>'
    is_rank = ev.get("kind") == "rank"
    rows = []
    for r in ev.get("rows") or []:
        val = max(2, int(r.get("barPct") if is_rank else r.get("value")) or 0)
        sub = f'<small>{esc(r.get("sub"))}</small>' if r.get("sub") else ""
        txt = r.get("text") or f'{r.get("value")}위' if is_rank else f'{r.get("value", 0)}{r.get("unit") or "%"}'
        rows.append(
            f'<div class="ev-row{" hl" if r.get("highlight") else ""}">'
            f'<span class="ev-label">{esc(r.get("label"))}{sub}</span>'
            f'<span class="ev-track"><i style="width:{val}%;background:{esc(r.get("color") or "#c8472b")}"></i></span>'
            f'<span class="ev-val tabular">{esc(txt)}</span></div>'
        )
    cap = f'<div class="ev-caption">{esc(ev.get("caption"))}</div>' if ev.get("caption") else ""
    note = f'<p class="ev-note">{esc(ev.get("note"))}</p>' if ev.get("note") else ""
    return f'<div class="quiz-evidence ev-bars">{cap}{"".join(rows)}{note}</div>'


def quiz_reveal_html(q: dict) -> str:
    links = "".join(
        f'<a class="link-chip" href="{esc(safe_url(l.get("url")))}" target="_blank" rel="noopener noreferrer">{esc(l.get("label"))} <span aria-hidden="true">↗</span></a>'
        for l in (q.get("links") or [])
    )
    report = (f'<a class="link-chip" href="#/c/{esc(q.get("cat_key"))}">{esc(q.get("cat_name"))} 브랜드 팩트체크 →</a>'
              if q.get("cat_key") else "")
    return (f'<p class="reveal-text">{esc(q.get("reveal"))}</p>'
            f'{quiz_evidence_html(q.get("evidence") or {})}'
            f'<div class="reveal-links"><span class="mini-label">GenRank.com 원문</span>{links}{report}</div>')


def quiz_blind_bars_html(o: dict, revealed: bool = False) -> str:
    bars = [b for b in ((o.get("blind") or {}).get("bars") or []) if (b.get("value") or 0) > 0 or b.get("label") == "공신력"]
    out = []
    for b in bars:
        val = max(0, int(b.get("value") or 0))
        vtxt = f'{esc(b.get("value"))}%' if revealed else "?"
        out.append(
            f'<span class="blind-bar-row"><span class="bbr-label">{esc(b.get("label"))}</span>'
            f'<span class="bbr-track"><i style="width:{val}%;background:{esc(b.get("color") or "#c8472b")}"></i></span>'
            f'<span class="bbr-val tabular">{vtxt}</span></span>'
        )
    return f'<span class="blind-bars">{"".join(out)}</span>'


def quiz_options_html(q: dict, answered: bool = False, pick_id: str | None = None) -> str:
    is_blind = q.get("type") == "blind-top"
    out = []
    for o in q.get("options") or []:
        oid = o.get("id", "")
        is_ans = answered and oid == q.get("answer")
        is_pick = answered and pick_id == oid
        cls = (" is-answer" if is_ans else " is-picked-wrong" if is_pick else " is-dim") if answered else ""
        dis = " disabled" if answered else ""
        marks = ('<span class="qo-mark">정답</span>' if is_ans else
                 '<span class="qo-mark wrong">내 선택</span>' if is_pick else "")
        if is_blind:
            b = o.get("blind") or {}
            head_name = (f'후보 {esc(oid.upper())} = {esc(o.get("name"))}' if answered else f'후보 {esc(oid.upper())}')
            auth_badge = f'<span class="qo-auth-badge">공신력 {esc(o.get("authPct"))}%</span>' if answered else ""
            out.append(
                f'<button type="button" class="quiz-option quiz-blind-opt{cls}" data-quiz-option="{esc(oid)}"{dis}>'
                f'<span class="qo-blind-head"><span class="qo-id">{esc(oid.upper())}</span>'
                f'<span class="qo-text">{head_name}</span>{auth_badge}</span>'
                f'<span class="blind-pop">AI 6곳 중 1위 <b>{esc(b.get("firstModels", 0))}곳</b> · 4주 순위 <b>{esc(b.get("rank", "–"))}위</b></span>'
                f'{quiz_blind_bars_html(o, answered)}{marks}</button>'
            )
        else:
            out.append(
                f'<button type="button" class="quiz-option{cls}" data-quiz-option="{esc(oid)}"{dis}>'
                f'<span class="qo-id">{esc(oid.upper())}</span>'
                f'<span class="qo-text">{esc(o.get("text"))}</span>{marks}</button>'
            )
    return f'<div class="quiz-options{" quiz-options-blind" if is_blind else ""}" role="group" aria-label="선택지">{"".join(out)}</div>'


def quiz_grades_html(bank) -> str:
    """v6: 등급 카드 격자 대신 한 줄 등급표."""
    items = []
    for g in bank.get("grades") or []:
        mc = g.get("minCorrect", 0)
        rule = "5문제 모두 정답" if mc >= 5 else "0~1문제 정답" if mc == 0 else f"{mc}문제 정답"
        items.append(
            f'<li class="qgrade g-{esc(g.get("id"))}"><span class="qg-badge">{esc(g.get("id"))}</span>'
            f'<span class="qg-name">{esc(g.get("name"))}</span><span class="qg-rule">{esc(rule)}</span></li>'
        )
    return ('<div class="quiz-grades" aria-label="등급표">'
            '<span class="mini-label">AI 낚시 판별력 등급표 · 5라운드 정답 수</span>'
            f'<ol class="quiz-grade-list">{"".join(items)}</ol></div>')


def weekly_strip_static(db, bank) -> str:
    ws = db["meta"]["week_start"]
    return f'''<div class="issue-strip" id="weekly-issue-strip" role="status" aria-live="polite">
        <span class="is-item is-lead">{icon("calendar")} 이번 주 AI 블라인드스팟 챌린지 <b>{esc(week_no(ws))}주</b> <small>{esc(ko_date(ws))} 측정</small></span>
        <span class="is-item">{icon("flame")} 연속 <b id="weekly-streak">–</b>주</span>
        <span class="is-item">{icon("clock")} 새 문제 <b>매주 일요일 00:00 KST</b></span>
        <span class="is-spacer"></span>
        <span class="is-item is-ai">{icon("cpu")} 내 AI <b id="myai-inline">고르기</b> <a class="is-link" href="#myai">편향 면역 프로필 →</a></span>
      </div>'''


def quiz_idle_static(bank, field: str = "all") -> str:
    q = quiz_q(bank, weekly_starter_id(bank, field))
    if not q:
        return '<div class="quiz-card quiz-missing"><div class="panel-title">퀴즈를 준비하지 못했어요</div></div>'
    tdef = quiz_type_def(bank, q.get("type"))
    fdef = quiz_field_def(bank, field)
    wl = week_no((bank.get("meta") or {}).get("week_start") or "")
    chips = "".join(
        f'<button type="button" class="chip quiz-field-chip" data-quiz-field="{esc(f.get("id"))}" aria-pressed="{"true" if f.get("id") == field else "false"}">'
        f'{icon(f.get("icon") or "grid")} {esc(f.get("label"))} <small>{f.get("count", 0)}</small></button>'
        for f in (bank.get("fields") or [])
    )
    return f'''<div class="quiz-card" data-quiz-card data-quiz-phase="idle" data-quiz-mode="weekly" data-question-id="{esc(q.get("id"))}" data-quiz-type="{esc(q.get("type"))}">
      <div class="quiz-topline">
        <span class="quiz-round-chip">ROUND <b>1</b> / 5</span>
        <span class="quiz-week-chip">{icon("calendar")} 이번 주 챌린지 · {esc(wl)}주</span>
        <span class="quiz-type-chip type-{esc(q.get("type"))}">{icon(tdef.get("icon") or "info")} {esc(tdef.get("label"))}</span>
        <span class="quiz-cat-chip">{esc(q.get("cat_name"))}</span>
        <span class="quiz-best-chip">첫 도전이에요</span>
      </div>
      <div class="quiz-field-row" role="group" aria-label="분야 선택">
        <span class="quiz-field-label">분야</span>
        {chips}
      </div>
      <p class="quiz-field-desc"><b>{esc(fdef.get("label"))}</b> — {esc(fdef.get("desc"))}</p>
      <h2 class="quiz-prompt">{esc(q.get("prompt"))}</h2>
      {quiz_options_html(q, False, None)}
      <p class="quiz-hint">선택지를 누르면 바로 시작. 이번 주 5문제는 누가 풀어도 같고, 매주 일요일 00:00 KST에 새 문제로 바뀝니다.</p>
      <div class="quiz-rules" aria-label="게임 규칙">
        <span class="rule-chip">{icon("target")} 5라운드</span>
        <span class="rule-chip">{icon("flame")} 콤보 점수 (최대 1,000점)</span>
        <span class="rule-chip">{icon("bolt")} 즉시 반전 해설</span>
        <span class="rule-chip">{icon("link")} GenRank.com 원문 링크</span>
        <span class="rule-chip">{icon("share")} 내 등급 카드 공유</span>
      </div>
      {quiz_grades_html(bank)}
      <details class="quiz-static-reveal">
        <summary>정답·해설 미리보기 (스포일러 주의)</summary>
        <div class="quiz-reveal-body">{quiz_reveal_html(q)}</div>
      </details>
    </div>'''


DIAGNOSE_SAMPLE = (
    "가정용 정수기라면 코웨이 아이콘 정수기 3이 리뷰에서 가장 많이 언급되고, "
    "SK매직 초소형 플러스 직수 정수기와 청호나이스, 쿠쿠 인스퓨어 MINI100 정수기, 브리타 정수기도 함께 추천됩니다. "
    "집 구조와 관리 방식에 따라 다르니 공식 홈페이지에서 설치 조건과 필터 교체 비용을 확인해 보세요."
)


def diagnose_section_static(db) -> str:
    return f'''    <section class="section diagnose" id="diagnose" aria-label="30초 복붙 자가진단">
      <div class="section-head">
        <div>
          <span class="kicker">AI 답변을 막 받았나요?</span>
          <h2 class="section-title"><span class="num">A</span>30초 복붙 자가진단 — 방금 받은 AI 답변을 그대로 붙여넣으세요</h2>
          <p class="section-sub">AI 6곳(ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭)이 뱉은 답변을 통째로 붙여넣으면, 그 안에 나온 브랜드를 GenRank.com 312개 브랜드와 대조해 <b>공신력 출처가 약한 브랜드</b>부터 표시하고 다음에 물어볼 질문까지 만들어 드려요. 결제 버튼을 누르기 전 30초. 붙여넣은 글은 서버로 보내지 않고 이 브라우저 안에서만 대조합니다.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      <div class="diagnose-box">
        <label class="diagnose-label" for="paste-input">AI 답변 붙여넣기</label>
        <textarea id="paste-input" class="diagnose-input" rows="4" placeholder="방금 AI가 준 답변을 그대로 붙여넣으세요. 예: “가정용 정수기라면 코웨이 아이콘 정수기 3이… SK매직… 청호나이스…”"></textarea>
        <div class="diagnose-actions">
          <button type="button" class="btn btn-primary" id="paste-go">{icon("clipboard")} 이 답변 점검하기</button>
          <button type="button" class="btn btn-ghost" id="paste-sample">예시 답변 넣어보기</button>
          <button type="button" class="btn btn-ghost" id="paste-clear">지우기</button>
          <span class="diagnose-privacy">{icon("shield")} 서버 전송 없음 · 이 브라우저에서만 대조</span>
        </div>
        <div id="paste-result" class="diagnose-result" aria-live="polite"></div>
      </div>
      <p class="source-note">대조 대상: GenRank.com API v2 스냅샷의 26개 심층 카테고리·312개 브랜드(카테고리별 상위 12개). 브랜드 이름이 글 안에 그대로 나온 경우만 찾고, 신뢰점수·신호등은 이 앱의 자체 산식입니다. 출처: GenRank.com</p>
    </section>'''


def myai_section_static(db) -> str:
    chips = "".join(
        f'<button type="button" class="chip myai-chip" data-myai="{esc(m["model_id"])}" aria-pressed="false">{icon("cpu")} {esc(m["name_ko"])}</button>'
        for m in db.get("models", [])
    )
    return f'''    <section class="section myai" id="myai" aria-label="내 AI 편향 면역 프로필">
      <div class="section-head">
        <div>
          <span class="kicker">같은 질문, AI마다 근거가 다릅니다</span>
          <h2 class="section-title"><span class="num">B</span>내 AI 편향 면역 프로필</h2>
          <p class="section-sub">요즘 가장 자주 묻는 AI를 하나 고르세요. 그 AI가 26개 카테고리에서 실제로 어떤 출처를 인용했는지(GenRank.com 최신 주)와 이번 주 챌린지에서 내가 틀린 함정 유형을 겹쳐, <b>이번 주 방어 포인트</b>와 <b>가드 프롬프트</b>를 보여 드려요.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      <div class="myai-picker" role="group" aria-label="내가 자주 쓰는 AI 고르기">{chips}</div>
      <div id="ai-profile" class="ai-profile" aria-live="polite">
        <p class="ap-empty">{icon("cpu")} AI를 고르면 이 AI의 <b>공신력 출처 비중</b>·<b>가장 약한 분야</b>·<b>이번 주 내 방어 포인트</b>·<b>가드 프롬프트</b>가 여기에 나타납니다.</p>
      </div>
      <p class="source-note">출처: GenRank.com · 26개 카테고리 AI 답변의 인용 출처 유형 합산(최신 주 {esc(short_date(db["meta"]["week_start"]))}) · AI별 가중치는 <a href="https://www.genrank.com/methodology" target="_blank" rel="noopener noreferrer">GenRank 방법론</a> 기준입니다.</p>
    </section>'''


def quiz_section_static(db, bank) -> str:
    meta = db["meta"]
    return f'''    <section class="section quiz-hero" id="weekly-strip" aria-label="이번 주 AI 블라인드스팟 챌린지">
      <span id="quiz" class="anchor-alias" aria-hidden="true"></span>
      <div class="section-head">
        <div>
          <span class="kicker">GenRank.com API v2 · {esc(week_chip(meta["week_start"]))} · 실제 데이터</span>
          <h2 class="section-title"><span class="num">A</span>이번 주 AI 블라인드스팟 챌린지 — 이 AI 추천, 광고 몇 %일까?</h2>
          <p class="section-sub">AI에게 <b>“뭐가 좋아?”</b>라고 물어 답을 받은 직후 — <b>이번 주 5문제</b>로 AI 추천의 4가지 함정(광고 블로그·인기 착시·AI 편향·순위 급등)을 맞혀 보세요. 문제·해설·근거는 전부 GenRank.com의 실제 데이터예요.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      {weekly_strip_static(db, bank)}
      <p class="noscript-hint small muted">퀴즈 풀이·복붙 자가진단·내 AI 면역 프로필은 JavaScript를 켜면 바로 동작해요. JavaScript가 없어도 이번 주 첫 문제·선택지·정답 해설·근거·GenRank.com 원문 링크는 아래에 그대로 있어요.</p>
      <div id="quiz-app" class="quiz-app">{quiz_idle_static(bank, "all")}</div>
    </section>'''


def quiz_mode_tabs_static() -> str:
    return receipt_tabs_html()


def quiz_cta_link(cat_key: str) -> str:
    fid = CAT_FIELD_MAP.get(cat_key, "all")
    return f'<a class="btn btn-primary" href="../../?field={esc(fid)}#quiz">{icon("calendar")} 이 분야 이번 주 챌린지 풀어보기</a>'


def home_app_html(db, bank) -> str:
    meta = db["meta"]
    baseline = baseline_quality(db)
    cats = list(db["categories"].values())
    featured = [db["categories"][k] for k in FEATURED if k in db["categories"]]
    m = db["models"]
    how_cards = f'''
      <div class="how-grid">
        <div class="how-card"><span class="hnum">① · 30%</span><h3>AI 합의도</h3><div class="wbar" aria-hidden="true"><i style="width:30%"></i></div><p>같은 질문에 AI 6곳이 모두 같은 브랜드를 1위로 꼽았는지 봐요. 각 AI에서 이 브랜드의 4주간 언급 수가 그 AI의 최다 언급 브랜드에 얼마나 가까운지(0~1)를 AI별 가중치로 평균하고 100점 만점으로 환산합니다.</p></div>
        <div class="how-card"><span class="hnum">② · 30%</span><h3>출처 품질</h3><div class="wbar" aria-hidden="true"><i style="width:30%"></i></div><p>AI 답변이 근거로 인용한 도메인의 유형을 점수화해요. 공공 1.0 · 공식 사이트 0.9 · 참고 자료 0.9 · 언론 0.85 · 리뷰·중개 0.5 · 쇼핑 0.5 · 기타 0.4 · 포털 0.35 · 소셜·커뮤니티 0.3. 전체 GenRank 지수 평균을 50점으로 놓고 상대 환산합니다.</p></div>
        <div class="how-card"><span class="hnum">③ · 15%</span><h3>출처 다양성</h3><div class="wbar" aria-hidden="true"><i style="width:15%"></i></div><p>한두 도메인에만 기대지 않았는지 봐요. 도메인별 인용 비중으로 ‘실효 출처 수’(1 ÷ Σp²)를 구해 12곳이면 100점, 그보다 적으면 비례해서 낮아집니다.</p></div>
        <div class="how-card"><span class="hnum">④ · 25%</span><h3>4주 안정성</h3><div class="wbar" aria-hidden="true"><i style="width:25%"></i></div><p>지난 4주 에디션에서 순위가 얼마나 흔들렸는지 봐요. 100 × (1 − 평균 순위 변동 ÷ max(5, 현재 순위)). 단, 대형 방법론 버전이 다른 주는 비교하지 않고 제외합니다.</p></div>
      </div>'''
    chat_cat = db["categories"]["software-ai"]
    chat_ctx = compute_score(db, chat_cat, "chatgpt-2", baseline)
    return f'''
    {receipt_section_static(db)}

    {receipt_discovery_static(db)}

    {quiz_section_static(db, bank)}

    {diagnose_section_static(db)}

    {myai_section_static(db)}

    <section class="section brands-intro" id="brands">
      <div class="section-head">
        <div>
          <span class="kicker">이미 브랜드 이름이 정해졌다면</span>
          <h2 class="section-title"><span class="num">C</span>브랜드 팩트체크 — AI 추천 브랜드의 출처를 역추적</h2>
          <p class="section-sub">영수증에서 궁금해진 분야·브랜드를 검색해 30초 팩트체크로 이어 보세요. AI 6곳의 합의·인용 출처·4주 순위 흔들림을 ‘신뢰도 신호등’으로 보여주고, 구매 전 3단계 확인까지 안내해요.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      {search_wrap_static()}
      <div class="quick-chips">
        <span class="qc-label">바로 검증해보기</span>
        <a class="chip" href="c/software-ai/">AI 추천</a>
        <a class="chip" href="c/services-financial-banks/">은행 추천</a>
        <a class="chip" href="c/services-financial-insurance/">보험</a>
        <a class="chip" href="c/services-health-checkup/">건강검진</a>
        <a class="chip" href="c/products-home-water-purifiers/">정수기</a>
        <a class="chip" href="c/products-pets-dog-food/">강아지 사료</a>
      </div>
      {edition_check_html(db)}
      <div class="moment-banner" role="note">
        <span class="moment-tag">이럴 때 쓰세요</span>
        <p>{USAGE_MOMENT}.</p>
      </div>
    </section>

    {home_hype_section(db, baseline)}

    {home_track_section_static(db, baseline)}

    <section class="section" id="featured">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">03</span>이번 주 주목 리포트</h2>
          <p class="section-sub">“AI가 1등이라고 했는데 정말 괜찮은 걸까?” 궁금해지는 카테고리의 1위 브랜드를 먼저 검증해 보세요. 실제 브랜드·신뢰점수·신호등·핵심 출처 근거를 카드마다 정리했습니다.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      <div class="featured-grid">
        {''.join(featured_card(db, cat, baseline) for cat in featured)}
      </div>
    </section>

    <section class="section" id="consensus-summary">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">04</span>AI 6곳 합의 요약 — 같은 질문, 같은 1위?</h2>
          <p class="section-sub">ChatGPT(가중치 {m[0]["weight_pct"]}%)·네이버 AI 브리핑({m[1]["weight_pct"]}%)·Claude({m[2]["weight_pct"]}%)·Gemini({m[3]["weight_pct"]}%)·구글 AI 개요({m[4]["weight_pct"]}%)·네이버 AI탭({m[5]["weight_pct"]}%). 6곳이 입을 모았는지, 갈렸는지 한 표로 비교하세요.</p>
        </div>
      </div>
      {consensus_summary_table(db, featured, baseline)}
    </section>

    <section class="section" id="example">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">05</span>실제 검증 예시 — “AI가 1위라는데, 광고 블로그만 베낀 건 아닐까?”</h2>
          <p class="section-sub">AI 6곳 만장일치 1위인 ChatGPT(73점 · 노란불)를 열어 보면, 인용의 43%가 blog.naver.com이고 공신력 출처 비중은 0%예요. 그리고 그 인용 목록 4위에 genrank.com이 있습니다. 아래 <b>3단계 팩트체크</b>를 직접 눌러 보세요.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      {example_section(db, baseline)}
      {factcheck_panel(db, chat_cat, chat_ctx, local_href="c/software-ai/", note=f"AI 6곳 만장일치 1위인데도 공신력 출처는 {pct(chat_ctx['provenance']['authShare'])}예요. 아래 3단계를 직접 확인해 보세요. 체크한 진행률은 이 브라우저(localStorage)에 저장됩니다.")}
    </section>

    {home_insights_section(db, baseline)}

    {home_compare_guide_section(db, baseline)}

    <section class="section" id="browse">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">08</span>26개 심층 카테고리 — 검증 리포트 모음</h2>
          <p class="section-sub">각 카테고리 페이지에는 1위 브랜드·신뢰점수·신호등·AI 6곳 순위·상위 인용 도메인·대표 질문이 정적 HTML로 들어 있습니다. 검색 없이 크롤러도 그대로 읽을 수 있어요.</p>
        </div>
      </div>
      {all_categories_static(db, cats, baseline, "c/")}
    </section>

    {home_action_section()}

    <section class="section" id="how">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">10</span>신뢰도는 이렇게 판단해요</h2>
          <p class="section-sub">점수는 GenRank.com 원천 데이터를 이 앱이 자체 산식으로 계산한 것이며, GenRank.com의 공식 점수와는 달라요. 모든 계산 과정을 공개합니다.</p>
        </div>
      </div>
      {how_cards}
      <div class="formula">
        <b>종합 신뢰점수</b> = 0.30 × 합의도 + 0.30 × 출처 품질 + 0.15 × 다양성 + 0.25 × 안정성
        <span class="muted">(안정성을 계산할 수 없을 때는 나머지 신호로 가중치를 재분배)</span><br>
        <b>신뢰도 신호등</b> : <span class="pill pill-green">75점 이상 · 초록불</span> <span class="pill pill-amber">60~74점 · 노랑불</span> <span class="pill pill-red">60점 미만 · 빨강불</span>
      </div>
      <div class="panel" style="margin-top:14px">
        <div class="panel-title">꼭 알아두세요 — 데이터의 한계</div>
        <ul class="limit-list" style="margin-top:10px">
          <li>AI 6곳은 GenRank.com이 매주 측정하는 패널(ChatGPT {m[0]["weight_pct"]}% · 네이버 AI 브리핑 {m[1]["weight_pct"]}% · Claude {m[2]["weight_pct"]}% · Gemini {m[3]["weight_pct"]}% · 구글 AI 개요 {m[4]["weight_pct"]}% · 네이버 AI탭 {m[5]["weight_pct"]}%)의 결과예요. AI 답변은 매주 달라질 수 있고, 이 앱은 <b>{esc(week_chip(meta["week_start"]))}</b> 스냅샷을 보여줍니다.</li>
          <li>브랜드별 ‘인용 출처’는 GenRank가 상위 3개 브랜드에 제공하는 엔티티 개요 기준(4주·상위 10개 도메인)이고, 그 외 브랜드는 카테고리 전체 답변의 출처(최신 1주·상위 20개 도메인)로 대신 계산해요. 범위는 리포트에 항상 표시됩니다.</li>
          <li>GenRank 소스 유형의 ‘기타’에는 브랜드 공식 홈페이지와 분류되지 않은 사이트가 섞여 있어요. 공식 홈페이지 도메인이 확인되면 별도로 ‘공식 사이트’로 분류했습니다.</li>
          <li>최근 4주 중 {esc(short_date(meta["week_start"]))} 이전 에디션들은 방법론 대형 버전이 바뀌어(4.3 → 7.x) 순위를 직접 비교하지 않았어요. 그래서 안정성은 같은 대형 버전인 최근 3주로 계산합니다.</li>
          <li>“신뢰점수”는 품질 보증이 아니라 <b>의사결정을 돕는 참고 신호</b>예요. 중요한 소비·계약 전에는 공식 문서·약관·직접 후기를 함께 확인하세요.</li>
          <li><b>새 주차 갱신 절차</b> — GenRank.com 한국 지수는 매주 일요일 00:00(KST) 새 주차가 시작되고 에디션은 보통 이틀 뒤 완료돼요. 이 스냅샷은 <code>scripts/fetch_data.py --check-new-week</code>(새 주차 확인)와 <code>scripts/weekly_update.sh</code>(새 주차일 때만 refresh → verify → build → 커밋·푸시)를 로컬 cron으로 주기 실행해 갱신합니다. GitHub Actions 자동 배포는 설정돼 있지 않아요. 첫 화면의 ‘최신 주차 확인’은 브라우저에서 API 키 없이(GenRank API는 CORS 없음) 주차 달력과 스냅샷 메타데이터를 대조해 새 주차 시점인지 알려줍니다.</li>
        </ul>
        <div class="source-note">원천 데이터 <b>출처: GenRank.com</b> (API v2 · 방법론 v{esc(meta["methodology_version"])}) · 스냅샷 생성 {esc(kst_datetime(meta["generated_at"]))}</div>
      </div>
    </section>'''


# ── category page ────────────────────────────────────────────────────────────
def category_page(db, cat, baseline) -> str:
    key = cat["key"]
    rows = sorted_matrix(cat)
    top = rows[0]
    ctx = compute_score(db, cat, top["slug"], baseline)
    tops = model_tops(cat)
    names = {t["first"]["slug"] for t in tops}
    canonical = f"{BASE_URL}c/{key}/"
    sp = cat.get("spotlight") or {}
    q0 = (cat.get("questions") or [{}])[0]

    title = f"{cat['name']} AI 추천 1위 {top['name']} 살까 말까? — 신뢰점수 {ctx['total']}점 {LEVELS[ctx['level']]['lamp']} | {SITE_NAME}"
    desc = (
        f"{cat['name']}에서 AI 6곳(ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭)이 "
        f"가장 많이 언급한 브랜드는 {top['name']}. 종합 신뢰점수 {ctx['total']}점·{LEVELS[ctx['level']]['lamp']}"
        f"({LEVELS[ctx['level']]['label']}), 인용 출처 1위 {ctx['provenance']['topDomain']}({pct(ctx['provenance']['top1'])}), "
        f"대표 질문 “{sp.get('text') or q0.get('text', '')}”. 구매 전 30초 광고 편향 팩트체크 3단계·공공데이터 딥링크·.ics 재확인 일정 제공. 출처: GenRank.com"
    )

    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "name": title,
                "url": canonical,
                "description": desc,
                "inLanguage": "ko",
                "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": BASE_URL},
                "primaryImageOfPage": {"@type": "ImageObject", "url": OG_IMAGE, "width": 1200, "height": 630},
                "about": {"@type": "Thing", "name": f"{cat['name']} AI 추천 브랜드"},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "홈", "item": BASE_URL},
                    {"@type": "ListItem", "position": 2, "name": cat["name"], "item": canonical},
                ],
            },
            {
                "@type": "ItemList",
                "name": f"{cat['name']} GenRank 상위 12개 브랜드",
                "itemListElement": [
                    {
                        "@type": "ListItem", "position": r.get("rank") or i + 1,
                        "name": r["name"], "url": genrank_entity(r["slug"]),
                    }
                    for i, r in enumerate(rows[:12])
                ],
            },
        ],
    }
    head = head_block(title=title, desc=desc, canonical=canonical, css_href="../../styles.css",
                      jsonld=jsonld, og_type="article")

    # top 12 ranking table
    rank_rows = []
    for r in rows[:12]:
        c = compute_score(db, cat, r["slug"], baseline)
        rank_rows.append(
            f'<tr><td class="metric">{r.get("rank", "–")}</td>'
            f'<td><a href="{esc(genrank_entity(r["slug"]))}" target="_blank" rel="noopener noreferrer"><b>{esc(r["name"])}</b> ↗</a></td>'
            f'<td class="tabular">{r.get("score", "–")}</td>'
            f'<td class="tabular"><b style="color:{LEVEL_COLOR[c["level"]]}">{c["total"]}</b></td>'
            f'<td>{light_pill(c["level"])}</td>'
            f'<td class="tabular">{c["firstModels"]} / 6</td></tr>'
        )

    # AI model cards
    model_cards = []
    for t in tops:
        f = t["first"]
        s = cat["surfaces"][t["i"]]
        rate = f["cells"][t["i"]][1] / f["cells"][t["i"]][0] if f["cells"][t["i"]][0] else 0
        model_cards.append(
            f'<div class="model-card{" is-match" if f["slug"] == top["slug"] else ""}">'
            f'<div class="model-card-head"><b>{esc(s["name_ko"])}</b><span>가중치 {s["weight_pct"]}%</span></div>'
            f'<div class="model-top"><span class="medal">1</span><span class="bname">{esc(f["name"])}</span>'
            f'<span class="rate">{pct(rate)}</span></div>'
            f'<div class="model-mini">2위 {esc(t["second"]["name"])} · 3위 {esc(t["third"]["name"])}</div>'
            f'<div class="model-mini">언급 {f["cells"][t["i"]][1]}회 / 측정 {f["cells"][t["i"]][0]}회</div></div>'
        )

    # heat matrix (top 12 × 6 AI)
    max_rate = max(
        (cell[1] / cell[0] if cell[0] else 0) for r in rows for cell in r["cells"]
    ) or 0.0001
    heat_head = "".join(
        f'<th>{esc(s["name_ko"])}<small>가중치 {s["weight_pct"]}%</small></th>' for s in cat["surfaces"]
    )
    heat_rows = []
    for r in rows[:12]:
        c = compute_score(db, cat, r["slug"], baseline)
        cells = []
        for i, cell in enumerate(r["cells"]):
            t_cnt, m_cnt = cell
            rate = t_cnt and m_cnt / t_cnt or 0
            is_top = all(o["cells"][i][1] <= m_cnt for o in rows) and m_cnt > 0
            alpha = min(0.85, 0.08 + (rate / max_rate) * 0.72)
            color = "#fffaf2" if alpha > 0.55 else "var(--ink)"
            cells.append(
                f'<td class="heat-cell{" top" if is_top else ""}" style="background:rgba(200,71,43,{alpha:.2f});color:{color}" '
                f'title="{esc(cat["surfaces"][i]["name_ko"])}: {m_cnt}회 언급 / {t_cnt}회 측정">{js_round(rate * 100)}%</td>'
            )
        heat_rows.append(
            f'<tr><th scope="row"><span class="hrank">{r.get("rank", "–")}</span> <span class="hname">{esc(r["name"])}</span></th>'
            + "".join(cells)
            + f'<td class="heat-first">{c["firstModels"]} / 6</td></tr>'
        )

    # citations table
    pv = ctx["provenance"]
    cit_rows = []
    for i, r in enumerate(pv["rows"][:10]):
        hi = ' style="background:var(--accent-soft)"' if r["domain"] == "genrank.com" else ""
        urls = r.get("urls") or []
        dom_txt = f'<b>{esc(r["domain"])}</b>'
        if urls and urls[0].get("url"):
            dom_txt = (f'<a href="{esc(urls[0]["url"])}" target="_blank" rel="noopener noreferrer">'
                       f'<b>{esc(r["domain"])} <span aria-hidden="true">↗</span></b></a>')
        cit_rows.append(
            f'<tr{hi}><td class="metric">{i + 1}</td><td>{dom_txt}</td>'
            f'<td>{type_chip(r["type"])}</td><td>{fmt_int(r["value"])}개 답변</td>'
            f'<td class="metric">{pct(r["share"])}</td></tr>'
        )
    ix = db["index_sources"]
    ix_domains = ix.get("domains") or []
    gr_idx = next((i for i, d in enumerate(ix_domains) if d["domain"] == "genrank.com"), -1)
    gr_callout = ""
    if gr_idx >= 0:
        gr_callout = (
            f'<p class="source-note">참고: 전체 GenRank 지수에서 genrank.com은 인용 {gr_idx + 1}위'
            f'({fmt_int(ix_domains[gr_idx]["responses"])}개 답변)예요.</p>'
        )

    # questions
    q_items = "".join(
        f'<div class="q-item"><span class="qmark" aria-hidden="true">Q</span>'
        f'<a href="{esc(genrank_question(q["slug"]))}" target="_blank" rel="noopener noreferrer">{esc(q["text"])} '
        f'<span aria-hidden="true">↗</span></a>'
        f'<span class="qmeta">{q.get("weeks_measured") and str(q["weeks_measured"]) + "주 측정" or ""}</span></div>'
        for q in (cat.get("questions") or [])
    )
    sp_tops = []
    for r in (sp.get("responses") or []):
        if r.get("entities"):
            mi = next((s for s in cat["surfaces"] if s["model_id"] == r["model_id"]), None)
            if mi:
                sp_tops.append(f'<li><b>{esc(mi["name_ko"])}</b> → 1위 {esc(r["entities"][0]["name"])}</li>')
    sp_block = ""
    if sp:
        sp_block = (
            f'<p class="spotlight-q">“{esc(sp.get("text", ""))}”</p>'
            f'<p class="panel-sub">GenRank.com 질문 페이지: '
            f'{ext_link(genrank_question(sp["slug"]), esc(sp.get("text", "")))}</p>'
            + (f'<ul class="limit-list" style="margin-top:8px">{"".join(sp_tops)}</ul>' if sp_tops else "")
        )

    # stability table
    h = cat.get("history") or {}
    si = ctx["stabilityInfo"]
    weeks = h.get("weeks") or []
    versions = h.get("versions") or []
    ranks = (h.get("ranks") or {}).get(top["slug"]) or []
    scores = (h.get("scores") or {}).get(top["slug"]) or []
    stab_head = "".join(
        f'<th>{esc(short_date(w))} ({week_no(w)}주)<small>방법론 v{esc(versions[i] if i < len(versions) else "")}</small></th>'
        for i, w in enumerate(weeks)
    )
    stab_cells = "".join(
        f'<td{" style=\"background:var(--paper-2);color:var(--ink-3)\"" if i < len(versions) and major_ver(versions[i]) != major_ver(versions[-1] if versions else "") else ""}>'
        f'{"–" if i >= len(ranks) or ranks[i] is None else str(ranks[i]) + "위"}'
        f'<small style="display:block">{"–" if i >= len(scores) or scores[i] is None else str(scores[i]) + "점"}</small></td>'
        for i in range(len(weeks))
    )
    excluded_note = ""
    if si["excluded"]:
        ex = si["excluded"][-1]
        excluded_note = f" · {short_date(ex['week'])} 에디션은 방법론 v{esc(ex['version'])}로 비교 기준이 달라 제외"
    stab_summary = "비교 가능한 주가 부족해 안정성 계산에서 제외했어요."
    if ctx["stability"] is not None and si["meanChange"] is not None:
        stab_summary = (
            f'최근 {si["comparableWeeks"]}주 순위 변동은 평균 <b>{si["meanChange"]:.1f}계단</b>'
            + (f', <b>{si["streak"]}주 연속 1위</b>' if si["streak"] >= 2 else "")
            + f'. 안정성 점수 <b>{js_round(ctx["stability"])}점</b>.{excluded_note}'
        )

    app_html = f'''  <main id="app" tabindex="-1" data-static="1">
    <nav class="crumbs" aria-label="경로">
      <a href="../../">홈</a><span class="sep">/</span>
      <span>{esc(group_name(db, cat.get("group")))}</span><span class="sep">/</span>
      <span class="cur">{esc(cat["name"])}</span>
    </nav>

    <header class="report-head">
      <div class="report-title">
        <div>
          <div class="report-kicker">{esc(group_name(db, cat.get("group")))} · 심층 검증 리포트</div>
          <h1>{esc(cat["name"])} — AI 추천 1위는?</h1>
          <p>{esc(cat.get("tagline", ""))}</p>
        </div>
      </div>
      <div class="head-meta">
        <span class="pill">{esc(week_chip(cat["week_start"]))}</span>
        <span class="pill">방법론 v{esc(cat["methodology_version"])}</span>
        {ext_link(genrank_cat(key), "GenRank.com 전체 순위", "btn btn-primary")}
      </div>
    </header>

    <nav class="tabs" aria-label="이 페이지의 목차">
      <a class="tab active" href="#ranking">① 상위 12개 브랜드</a>
      <a class="tab" href="#ai-ranking">② AI 6곳 순위</a>
      <a class="tab" href="#citations">③ 인용 출처</a>
      <a class="tab" href="#questions">④ 대표 질문</a>
      <a class="tab" href="#stability">⑤ 4주 안정성</a>
      <a class="tab" href="../../">홈에서 검색</a>
    </nav>

    <section class="verdict-card level-{ctx["level"]}" aria-label="신뢰도 요약">
      <div class="verdict-main">
        <div class="verdict-top">
          {ring_svg(ctx["total"], ctx["level"])}
          <div class="verdict-title">
            <span class="kicker">이 브랜드, 믿어도 될까요? — GenRank 1위</span>
            <h2>{esc(ctx["name"])}</h2>
            <div class="verdict-rank">
              {light_pill(ctx["level"])}
              <span>GenRank <b>{ctx["rank"]}위</b> / {fmt_int(ctx["totalRanked"])}개 브랜드</span>
              {f'<span class="tabular">· 점수 {ctx["score"]}</span>' if ctx["score"] is not None else ""}
              {rank_delta_html(ctx)}
            </div>
          </div>
        </div>
        <p class="verdict-sentence">{verdict_text(ctx)}</p>
        <div class="verdict-links">
          {quiz_cta_link(key)}
          {ext_link(genrank_entity(top["slug"]), "GenRank.com에서 이 브랜드 보기", "btn btn-ghost")}
          {ext_link(genrank_cat(key), "GenRank.com 전체 순위 보기", "btn btn-ghost")}
          <a class="btn btn-ghost" href="../../">홈에서 다른 카테고리 검색</a>
        </div>
      </div>
      <div class="signals">
        {signal_tile(ctx, "consensus", genrank_cat(key), "GenRank.com 매트릭스")}
        {signal_tile(ctx, "quality", genrank_cat(key), "GenRank.com 순위")}
        {signal_tile(ctx, "diversity", genrank_cat(key), "GenRank.com 순위")}
        {signal_tile(ctx, "stability", genrank_cat(key), "GenRank.com 순위")}
      </div>
    </section>

    {action_next_panel(db, cat, ctx)}

    {factcheck_panel(db, cat, ctx)}

    <div class="panel" id="ranking" style="margin-top:16px">
      <div class="panel-head">
        <div>
          <div class="panel-title">GenRank 상위 12개 브랜드 — 신뢰점수 & 신호등</div>
          <p class="panel-sub">{esc(cat["name"])}에서 AI 6곳이 4주 동안 가장 많이 언급한 상위 12개 브랜드예요. 신뢰점수는 이 앱의 자체 산식(합의도 30% · 출처 품질 30% · 다양성 15% · 안정성 25%)으로 계산했습니다.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      <div class="heat-wrap">
        <table class="compare-table">
          <thead><tr><th>순위</th><th>브랜드</th><th>GenRank 점수</th><th>신뢰점수 / 100</th><th>신호등</th><th>AI 6곳 1위 지목</th></tr></thead>
          <tbody>{''.join(rank_rows)}</tbody>
        </table>
      </div>
      <p class="source-note">출처: GenRank.com · <code>/categories/{esc(key)}/matrix</code> · <code>/categories/{esc(key)}/rankings</code> · 기준 {esc(week_chip(cat["week_start"]))} · 방법론 v{esc(cat["methodology_version"])}</p>
    </div>

    <div class="panel" id="ai-ranking" style="margin-top:14px">
      <div class="panel-head">
        <div>
          <div class="panel-title">AI 6곳이 꼽은 1위는? <span class="pill {'pill-green' if len(names) == 1 else 'pill-amber'}">{'6곳 모두 같은 1위' if len(names) == 1 else f'1위가 {len(names)}갈래로 갈림'}</span></div>
          <p class="panel-sub">4주 동안 각 AI의 답변에서 이 카테고리 브랜드가 가장 많이 언급된 곳이에요. (언급 횟수 기준, 동률이면 종합 순위 우선)</p>
        </div>
      </div>
      <div class="model-cards">{''.join(model_cards)}</div>
      <div class="heat-wrap" style="margin-top:14px">
        <table class="heat-table">
          <thead><tr><th style="text-align:left">브랜드 (GenRank 순위)</th>{heat_head}<th>1위 지목</th></tr></thead>
          <tbody>{''.join(heat_rows)}</tbody>
        </table>
      </div>
      <p class="source-note">숫자는 4주 동안 그 AI의 답변에서 브랜드가 언급된 비율(언급 수 ÷ 측정 수), 붉은 테두리는 그 AI에서 가장 많이 언급된 브랜드예요. 출처: GenRank.com · <code>/categories/{esc(key)}/matrix</code> (4주 window {esc(cat.get("matrix_window", {}).get("from_week", ""))}~{esc(cat.get("matrix_window", {}).get("to_week", ""))})</p>
    </div>

    <div class="panel" id="citations" style="margin-top:14px">
      <div class="panel-head">
        <div>
          <div class="panel-title">{'이 브랜드를 언급한 답변은 어디를 인용했나' if pv["scope"] == "brand" else '이 카테고리 답변은 어디를 인용했나'} <span class="pill">{'브랜드별 출처' if pv["scope"] == "brand" else '카테고리 전체 기준'}</span></div>
          <p class="panel-sub">{esc(pv["window"])} 기준. 공신력 출처 = 공공 + 언론 + 참고 자료 + 공식 사이트. 상위 3개 브랜드만 브랜드별 개요가 제공되어, 그 외 브랜드는 카테고리 전체 답변의 출처로 대신 계산합니다.</p>
        </div>
      </div>
      <p class="qledger"><b>공신력 출처 비중 {pct(pv["authShare"])}</b> <span>공공·언론·백과·공식</span> · 전체 지수 평균 대비 <b>{pv["ratio"]:.2f}배</b> <span>(평균 = 50점 환산)</span> · 실효 출처 <b>{pv["neff"]:.1f}곳</b> <span>1 ÷ Σ(비중²)</span> · 최다 도메인 집중 <b>{pct(pv["top1"])}</b> <span>{esc(pv["topDomain"])}</span></p>
      <div class="heat-wrap" style="margin-top:12px">
        <table class="compare-table">
          <thead><tr><th>#</th><th>인용 도메인</th><th>유형</th><th>답변 수</th><th>비중</th></tr></thead>
          <tbody>{''.join(cit_rows)}</tbody>
        </table>
      </div>
      {gr_callout}
      <p class="source-note">출처: GenRank.com · {('엔티티 개요 sources (4주)' if pv['scope'] == 'brand' else f'/categories/{esc(key)}/citations ({esc(cat.get("citations", {}).get("week_start", ""))} 주간)')}</p>
    </div>

    <div class="panel" id="questions" style="margin-top:14px">
      <div class="panel-head">
        <div>
          <div class="panel-title">AI에게 실제로 묻는 질문 <span class="pill">{len(cat.get("questions") or [])}개</span></div>
          <p class="panel-sub">GenRank.com은 이 카테고리에서 아래 질문들을 매주 AI 6곳에 똑같이 묻습니다.</p>
        </div>
        <span class="pill pill-accent">대표 질문</span>
      </div>
      {sp_block}
      <div class="q-list" style="margin-top:12px">{q_items}</div>
      <p class="source-note">출처: GenRank.com · <code>/categories/{esc(key)}/questions</code></p>
    </div>

    <div class="panel" id="stability" style="margin-top:14px">
      <div class="panel-head">
        <div>
          <div class="panel-title">{esc(top["name"])}의 4주 순위 흐름 — {esc(week_chip(cat["week_start"]))}</div>
          <p class="panel-sub">{stab_summary}</p>
        </div>
      </div>
      <div class="heat-wrap">
        <table class="compare-table">
          <thead><tr><th>브랜드</th>{stab_head}</tr></thead>
          <tbody><tr><td><b>{esc(top["name"])}</b> (순위 · GenRank 점수)</td>{stab_cells}</tr></tbody>
        </table>
      </div>
      <p class="source-note">출처: GenRank.com · <code>/categories/{esc(key)}/history</code> · 대형 방법론 버전이 다른 주는 비교에서 제외합니다. · {ext_link(genrank_cat(key), "GenRank.com에서 이 카테고리 순위 이력 보기")}</p>
    </div>

    <div class="genrank-links">
      <span class="gl-label">GenRank.com 연결</span>
      <a class="link-chip" href="{esc(genrank_cat(key))}" target="_blank" rel="noopener noreferrer">{esc(cat["name"])} 전체 순위 <span aria-hidden="true">↗</span></a>
      <a class="link-chip" href="{esc(genrank_entity(top["slug"]))}" target="_blank" rel="noopener noreferrer">{esc(top["name"])} 페이지 <span aria-hidden="true">↗</span></a>
      {f'<a class="link-chip" href="{esc(genrank_question(q0["slug"]))}" target="_blank" rel="noopener noreferrer">대표 질문 페이지 <span aria-hidden="true">↗</span></a>' if q0.get("slug") else ""}
      {''.join(f'<a class="link-chip" href="{esc(genrank_question(q["slug"]))}" target="_blank" rel="noopener noreferrer">{esc(q["text"][:22] + "…" if len(q["text"]) > 22 else q["text"])} <span aria-hidden="true">↗</span></a>' for q in (cat.get("questions") or [])[1:3])}
      <a class="link-chip" href="{SITE}/sources" target="_blank" rel="noopener noreferrer">AI가 인용한 출처 <span aria-hidden="true">↗</span></a>
      <a class="link-chip" href="https://www.genrank.com/methodology" target="_blank" rel="noopener noreferrer">GenRank 방법론 <span aria-hidden="true">↗</span></a>
      <span class="source-seal" style="margin-left:auto">출처: GenRank.com</span>
    </div>
    <p class="source-note" style="border:0">스냅샷 기준: {esc(week_chip(cat["week_start"]))} · 방법론 v{esc(cat["methodology_version"])} · 원천 데이터 출처: GenRank.com (API v2) · 스냅샷 생성 {esc(kst_datetime(db["meta"]["generated_at"]))} · 이 리포트의 신뢰점수는 이 앱의 자체 산식으로 계산한 값입니다.</p>

    <section class="section" id="brand-pages">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">+</span>이 분야 AI 추천 브랜드 12개 — 브랜드별 공신력 출처 페이지</h2>
          <p class="section-sub">브랜드마다 공신력 출처 비중·최다 인용 도메인·GenRank.com 원문 링크를 정적 HTML로 정리했습니다.</p>
        </div>
      </div>
      {brand_pages_links_html(cat, "../")}
    </section>

    <section class="section" id="more-cats">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">+</span>다른 심층 카테고리 25개</h2>
          <p class="section-sub">AI가 1위로 추천한 브랜드가 어디서 왔는지 카테고리별로 확인하세요.</p>
        </div>
      </div>
      {all_categories_static(db, list(db["categories"].values()), baseline, "../", exclude_key=key)}
    </section>
  </main>'''

    return f'''<!DOCTYPE html>
<html lang="ko" data-root="../../" data-cat="{esc(key)}">
<head>
{head}
</head>
<body>
{topbar("../../")}

{status_region_html("../../")}

{app_html}

{footer("../../", data_info_text(db))}

  <noscript>
    <div class="noscript">이 페이지는 GenRank.com 스냅샷을 정적 HTML로 미리 렌더링했습니다. JavaScript를 켜면 검색과 탭 전환이 가능해집니다.</div>
  </noscript>

  <script src="../../app.js" defer></script>
</body>
</html>
'''


# ── /insights/ page: 횡단 인사이트 정적 페이지 ────────────────────────────────
def insights_page(db) -> str:
    baseline = baseline_quality(db)
    ins = compute_insights(db, baseline)
    u = ins["unanimous"]
    churn = ins["churn"]
    bias = ins["aiBias"]
    by_portal = sorted(bias, key=lambda x: -x["portalShare"])[0]
    canonical = f"{BASE_URL}insights/"
    title = "데이터의 새로운 발견 — AI별 출처 편향 & 역설 리포트 | AI 추천 신뢰도 검증기"
    desc = (
        f"26개 심층 카테고리·312개 브랜드 횡단 분석. AI 6곳 만장일치 1위는 {len(u)}개뿐, "
        f"6곳 모두 상위 3위인데 공신력 출처 10% 미만 {ins['weakCount']}개, 가장 흔들린 카테고리 {churn[0]['cat']['name']}(평균 {churn[0]['avgChange']:.1f}계단), "
        f"{by_portal['name']} 인용의 {pct(by_portal['portalShare'])}가 포털·블로그. 출처: GenRank.com"
    )
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage", "name": title, "url": canonical, "description": desc, "inLanguage": "ko",
                "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": BASE_URL},
                "primaryImageOfPage": {"@type": "ImageObject", "url": OG_IMAGE, "width": 1200, "height": 630},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "홈", "item": BASE_URL},
                    {"@type": "ListItem", "position": 2, "name": "인사이트", "item": canonical},
                ],
            },
        ],
    }
    head = head_block(title=title, desc=desc, canonical=canonical, css_href="../styles.css", jsonld=jsonld, og_type="article")
    app_html = f'''  <main id="app" tabindex="-1" data-static="1" data-page="insights">
    <nav class="crumbs" aria-label="경로"><a href="../">홈</a><span class="sep">/</span><span class="cur">데이터의 새로운 발견 · 인사이트</span></nav>
    <header class="page-head insight-head">
      <span class="eyebrow">데이터의 새로운 발견 · 26개 카테고리 · 312개 브랜드 횡단 분석</span>
      <h1>AI가 만장일치로 추천해도, <em>근거는 비어 있을 수 있다</em></h1>
      <p class="lede">단순 카테고리 랭킹을 넘어 26개 심층 카테고리 데이터를 가로질러 교차 분석했습니다. ① 만장일치인데 출처가 약한 브랜드, ② 4주 사이 가장 흔들린 카테고리, ③ AI마다 다른 인용 출처 취향을 한 화면에서 확인하세요.</p>
      <p class="lede-facts">312개 브랜드 중 <b>AI 6곳 만장일치 1위</b>는 <b>{len(u)}개</b>뿐이고, 6곳 모두 상위 3위에 꼽혔는데도 <b>공신력 출처가 10% 미만</b>인 브랜드는 <b>{ins["weakCount"]}개</b>. 가장 흔들린 카테고리 <b>{esc(churn[0]["cat"]["name"])}</b>의 주간 평균 순위 변동은 <b>{churn[0]["avgChange"]:.1f}계단</b>, <b>{esc(by_portal["name"])}</b> 인용의 <b>{pct(by_portal["portalShare"])}</b>는 포털·블로그입니다.</p>
    </header>

    {insights_blocks_html(db, ins, root="../")}

    <section class="section" id="insights-next">
      <div class="panel insight-next">
        <div class="panel-title">이 발견을 내 선택에 적용하려면</div>
        <p class="panel-sub">관심 있는 브랜드를 보관함에 담아 신뢰점수·출처 구조·4주 안정성을 나란히 비교하고, 리포트의 ‘Action Next’에서 공식 확인처로 이어가세요.</p>
        <div class="compare-toolbar"><a class="btn btn-primary" href="../#/compare">보관함 · 나란히 비교 →</a><a class="btn btn-ghost" href="../">홈에서 카테고리 검색</a><a class="btn btn-ghost" href="../c/software-ai/">ChatGPT 리포트 보기 →</a></div>
        <p class="source-note">원천 데이터 출처: GenRank.com API v2 · {esc(week_chip(db["meta"]["week_start"]))} · 방법론 v{esc(db["meta"]["methodology_version"])} · 스냅샷 {esc(kst_datetime(db["meta"]["generated_at"]))} · 모든 수치는 이 앱의 자체 산식으로 계산했습니다.</p>
      </div>
    </section>
  </main>'''
    return f'''<!DOCTYPE html>
<html lang="ko" data-root="../" data-page="insights">
<head>
{head}
</head>
<body>
{topbar("../")}

{status_region_html("../")}

{app_html}

{footer("../", data_info_text(db))}

  <noscript>
    <div class="noscript">이 페이지는 GenRank.com 스냅샷을 정적 HTML로 미리 렌더링했습니다. JavaScript를 켜면 검색과 탭 전환이 가능해집니다.</div>
  </noscript>

  <script src="../app.js" defer></script>
</body>
</html>
'''


# ── og-image.png (1200×630) ──────────────────────────────────────────────────
def build_og_image(db) -> None:
    W, H = 1200, 630
    paper = (246, 241, 231)
    ink = (43, 36, 27)
    ink2 = (92, 80, 63)
    accent = (200, 71, 43)
    gold = (242, 181, 68)
    green = (31, 107, 74)
    stats = receipt_stats(db)
    dcalc = receipt_calc(stats, RECEIPT_DEFAULT["ais"], RECEIPT_DEFAULT["spend"], RECEIPT_DEFAULT["cats"], RECEIPT_DEFAULT["trust"])
    wcat = stats["worst"]

    img = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(img)

    def font(path: str, size: int):
        try:
            return ImageFont.truetype(path, size)
        except Exception:  # noqa: BLE001
            return ImageFont.load_default()

    sans = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
    serif = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"
    f_title = font(serif, 50)
    f_title2 = font(serif, 38)
    f_brand = font(serif, 25)
    f_sub = font(sans, 20)
    f_small = font(sans, 17)
    f_chip = font(sans, 18)
    f_url = font(sans, 18)
    f_rc_label = font(sans, 16)
    f_rc_total = font(serif, 38)
    f_rc_mono = font(sans, 17)

    d.rounded_rectangle([24, 24, W - 24, H - 24], radius=28, outline=(222, 211, 192), width=2)
    d.rounded_rectangle([24, 24, 42, H - 24], radius=10, fill=accent)

    bx, by = 92, 84
    d.rounded_rectangle([bx - 32, by - 32, bx + 32, by + 32], radius=14, fill=accent)
    for dx, dy in [(0, -16), (16, -5), (11, 14), (-11, 14), (-16, -5)]:
        d.ellipse([bx + dx - 7, by + dy - 7, bx + dx + 7, by + dy + 7], fill=(255, 246, 232))
    d.ellipse([bx - 7, by - 7, bx + 7, by + 7], fill=gold)
    d.text((bx + 48, by - 28), "AI 광고세 연말정산 영수증", font=f_brand, fill=ink)
    d.text((bx + 48, by + 5), "GenRank.com 개발 공모전 2027 · 꽃한소담", font=f_small, fill=ink2)

    d.text((92, 150), "AI 광고세 연말정산 영수증", font=f_title, fill=ink)
    d.text((92, 218), "내 AI 추천 믿고 더 낸 광고비 정산", font=f_title2, fill=accent)
    d.text((94, 286), "4가지만 고르면 10초, 올해 추정 광고 프리미엄 계산", font=f_sub, fill=ink2)
    d.text((94, 318), "GenRank.com 실측 인용 · AI 광고 0% 커스텀 지침(.txt)", font=f_sub, fill=ink2)

    # receipt mock (right)
    rx0, ry0, rx1, ry1 = 806, 58, 1150, 540
    d.rounded_rectangle([rx0, ry0, rx1, ry1], radius=8, fill=(253, 249, 240), outline=(210, 198, 176), width=2)
    yy = ry0 + 16
    x = rx0
    while x < rx1:
        d.rectangle([x, ry1 - 8, min(x + 8, rx1), ry1], fill=(210, 198, 176))
        x += 16
    d.text((rx0 + 20, yy), "AI 광고세 연말정산 영수증", font=f_rc_label, fill=ink)
    yy += 34
    d.line([rx0 + 18, yy, rx1 - 18, yy], fill=(160, 148, 128), width=2)
    yy += 14
    d.text((rx0 + 20, yy), "ChatGPT · 월 700,000원", font=f_rc_mono, fill=ink2)
    yy += 27
    d.text((rx0 + 20, yy), "뷰티 및 퍼스널케어 · 2~3개 비교", font=f_rc_mono, fill=ink2)
    yy += 30
    d.line([rx0 + 18, yy, rx1 - 18, yy], fill=(160, 148, 128), width=2)
    yy += 18
    d.text((rx0 + 20, yy), "광고 노출 위험 R", font=f_rc_label, fill=ink2)
    d.text((rx1 - 20, yy), rc_pct1(dcalc["R"]), font=f_rc_mono, fill=ink, anchor="ra")
    yy += 26
    d.text((rx0 + 20, yy), "상업·비공신력 인용 비중", font=f_rc_label, fill=ink2)
    d.text((rx1 - 20, yy), rc_pct1(dcalc["cats"][0]["ai"][0]["share"]), font=f_rc_mono, fill=ink, anchor="ra")
    yy += 28
    d.line([rx0 + 18, yy, rx1 - 18, yy], fill=(160, 148, 128), width=2)
    yy += 16
    d.text((rx0 + 20, yy), "올해 추정 광고 프리미엄", font=f_rc_label, fill=ink2)
    yy += 28
    d.text((rx0 + 20, yy), rc_krw(dcalc["premiumYear"]), font=f_rc_total, fill=accent)
    yy += 62
    d.text((rx0 + 20, yy), f"월 노출 리스크 {rc_krw(dcalc['exposureMonth'])}/월", font=f_rc_label, fill=ink2)
    yy += 26
    d.text((rx0 + 20, yy), "자체 추정 산식 · GenRank 공식 지표 아님", font=f_rc_label, fill=ink2)

    chips = [
        ("추정 광고 프리미엄 1클릭 계산", accent),
        (f"공신력 10% 미만 브랜드 {stats['lowRows']}/{stats['brandRows']}", ink),
        ("AI 광고 0% 커스텀 지침(.txt)", green),
        (f"가장 심한 함정 {wcat['name']} {wcat['lowCount']}/12", ink),
    ]
    x, y = 94, 392
    for label, col in chips:
        tw = d.textlength(label, font=f_chip)
        w = int(tw + 28)
        if x + w > rx0 - 24:
            x = 94
            y += 52
        d.rounded_rectangle([x, y, x + w, y + 40], radius=12, fill=(255, 250, 242), outline=col, width=2)
        d.text((x + 14, y + 8), label, font=f_chip, fill=col)
        x += w + 12

    d.line([94, 548, W - 94, 548], fill=(222, 211, 192), width=2)
    d.text((94, 566), "출처: GenRank.com · API v2 · 2026-52주", font=f_url, fill=ink2)
    url = "leeminkey-ui.github.io/genrank-trust-checker/"
    d.text((W - 94, 566), url, font=f_url, fill=accent, anchor="ra")

    img.save(ROOT / "og-image.png", "PNG", optimize=True)
    print(f"✓ og-image.png ({W}×{H})")


# ── sitemap / robots ─────────────────────────────────────────────────────────
def build_sitemap(db) -> None:
    lastmod = db["meta"]["week_start"]
    cats = [f"{BASE_URL}c/{k}/" for k in db["categories"]]
    brands = [f"{BASE_URL}e/{s}/" for s in brand_rows_index(db)]
    urls = [BASE_URL, f"{BASE_URL}insights/"] + cats + brands

    def prio(u: str) -> str:
        if u == BASE_URL:
            return "1.0"
        if u.endswith("insights/"):
            return "0.9"
        if "/c/" in u:
            return "0.8"
        if "/e/" in u:
            return "0.6"
        return "0.7"

    items = "\n".join(
        f"  <url><loc>{u}</loc><lastmod>{lastmod}</lastmod><changefreq>weekly</changefreq>"
        f"<priority>{prio(u)}</priority></url>"
        for u in urls
    )
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{items}\n</urlset>\n",
        encoding="utf-8",
    )
    (ROOT / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n\n"
        f"Sitemap: {BASE_URL}sitemap.xml\n",
        encoding="utf-8",
    )
    print(f"✓ sitemap.xml ({len(urls)} URLs: home 1 · insights 1 · c/ {len(cats)} · e/ {len(brands)}) · robots.txt")


# ═══════════════════════════════════════════════════════════════════════════
# v7: AI 광고세 연말정산 영수증 — 계산 모델 · 영수증 · 커스텀 지침 · 발견 표 · 브랜드 페이지
# ═══════════════════════════════════════════════════════════════════════════
RECEIPT_TITLE = "AI 광고세 연말정산 영수증 — 내 AI 추천 믿고 더 낸 광고비 정산 & 광고 0% 커스텀 지침"
RECEIPT_APP_NAME = "AI 광고세 연말정산 영수증"

RECEIPT_GROUPS = [
    {"id": "digital", "name": "가전·디지털", "keys": [
        "software-ai", "services-telecom-mobile", "software-ecommerce", "content-tv",
        "products-electronics-computers", "products-electronics-phones", "products-home-vacuums"]},
    {"id": "beauty", "name": "뷰티·생활", "keys": [
        "products-beauty", "products-health-vitamins", "products-home-mattresses", "products-home-water-purifiers"]},
    {"id": "health", "name": "건강·교육·생활", "keys": [
        "services-health-checkup", "services-health-dental", "places-study-cafes",
        "services-auto-repair", "services-fitness-gyms"]},
    {"id": "food", "name": "외식·여행", "keys": [
        "services-restaurant-brands", "places-cafes", "products-food-coffee",
        "places-accommodations", "services-travel-booking"]},
    {"id": "money", "name": "돈과 금융", "keys": [
        "services-financial-banks", "services-financial-creditcards", "services-financial-insurance"]},
    {"id": "pets", "name": "반려동물", "keys": [
        "products-pets-dog-food", "products-pets-cat-food"]},
]
RECEIPT_CATS = [k for g in RECEIPT_GROUPS for k in g["keys"]]
RECEIPT_CAT_INDEX = {k: i for i, k in enumerate(RECEIPT_CATS)}
COMM_TYPES = ("portal", "social", "community", "shopping", "directory")
COMM_TYPE_KO = {"portal": "포털·블로그", "social": "SNS·영상", "community": "커뮤니티",
                "shopping": "쇼핑몰", "directory": "리뷰·중개"}
TRUST_LEVELS = [
    {"id": "impulse", "label": "추천 1위 바로 구매", "short": "1위 바로 구매", "mult": 1.0,
     "desc": "AI가 1위라고 하면 바로 결제해요"},
    {"id": "compare", "label": "2~3개 비교", "short": "2~3개 비교", "mult": 0.6,
     "desc": "후보 2~3개를 비교한 뒤 결정해요"},
    {"id": "verify", "label": "항상 원문 검증", "short": "원문 검증", "mult": 0.25,
     "desc": "공식 원문·공공데이터를 확인하고 결정해요"},
]
PREMIUM_FACTOR = 0.5
RECEIPT_SPEND_PRESETS = [300000, 700000, 1500000, 3000000]
RECEIPT_DEFAULT = {"ais": [0], "spend": 700000, "cats": [RECEIPT_CAT_INDEX["products-beauty"]], "trust": 1}
RECEIPT_ISSUE_DATE = "2026-12-28"


def rc_round(v) -> int:
    return int(math.floor(float(v) + 0.5))


def rc_pct1(v) -> str:
    return f"{rc_round((v or 0) * 1000) / 10:.1f}%"


def rc_krw(v) -> str:
    return f"{rc_round(v):,}원"


def rc_hash(token: str) -> int:
    h = 2166136261
    for ch in str(token):
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def rc_barcode_svg(token: str) -> str:
    h = rc_hash(token)
    rects = []
    x = 0
    for i in range(48):
        h = (h * 1103515245 + 12345) & 0x7FFFFFFF
        w = 1 + ((h >> 8) % 3)
        if i % 2 == 0:
            rects.append(f'<rect x="{x}" y="0" width="{w}" height="34"/>')
        x += w + 1
    return (f'<svg class="rc-barcode-svg" viewBox="0 0 {x} 34" preserveAspectRatio="none" role="img" '
            f'aria-label="영수증 바코드 {esc(token)}">' + "".join(rects) + "</svg>")


def receipt_token(ais, spend, cats, trust) -> str:
    spend_man = rc_round(spend / 10000)
    return f"v1_{'.'.join(str(a) for a in ais)}_{spend_man}_{'.'.join(str(c) for c in cats)}_{trust}"


_receipt_stats_cache = None


def receipt_stats(db, baseline=None) -> dict:
    """26개 분야 × 6곳 AI의 인용 유형 비중과 상위 12개 브랜드 공신력 출처 비중을 계산한다.
    앱(app.js receiptStats)과 동일한 정의를 쓴다."""
    global _receipt_stats_cache
    if _receipt_stats_cache is not None:
        return _receipt_stats_cache
    if baseline is None:
        baseline = baseline_quality(db)
    models = [{"id": m["model_id"], "name": m["name_ko"], "weight": m["weight_pct"]} for m in db["models"]]
    cats = {}
    for key in RECEIPT_CATS:
        cat = db["categories"][key]
        t = cat.get("citations", {}).get("types", {})
        ms = []
        for i in range(len(models)):
            tot = 0
            for v in t.values():
                arr = v.get("responses") or []
                tot += arr[i] if i < len(arr) else 0
            comm = 0
            for k in COMM_TYPES:
                if k in t:
                    arr = t[k].get("responses") or []
                    comm += arr[i] if i < len(arr) else 0
            ms.append({"total": tot, "comm": comm, "share": (comm / tot) if tot else 0.0})
        brands = []
        rows = sorted_matrix(cat)
        for i, r in enumerate(rows):
            ctx = compute_score(db, cat, r["slug"], baseline)
            pv = ctx["provenance"]
            brands.append({
                "slug": r["slug"], "name": r["name"], "rank": r.get("rank") or i + 1,
                "score": ctx["total"], "level": ctx["level"], "auth": pv["authShare"],
                "topDomain": pv["topDomain"], "top1": pv["top1"], "scope": pv["scope"],
            })
        low = sum(1 for b in brands if b["auth"] < 0.10)
        doms = [d for d in (cat.get("citations", {}).get("domains") or []) if d.get("type") in COMM_TYPES]
        doms.sort(key=lambda d: -(d.get("responses") or 0))
        cats[key] = {
            "key": key, "name": cat["name"], "group": cat.get("group") or "",
            "models": ms, "brands": brands,
            "lowCount": low, "lowShare": low / len(brands) if brands else 0.0,
            "avgAuth": (sum(b["auth"] for b in brands) / len(brands)) if brands else 0.0,
            "commDomains": [{"domain": d["domain"], "type": d["type"], "responses": d.get("responses") or 0}
                            for d in doms[:10]],
        }
    # 전체 AI별 합산
    overall = []
    for i, m in enumerate(models):
        total = sum(c["models"][i]["total"] for c in cats.values())
        comm = sum(c["models"][i]["comm"] for c in cats.values())
        overall.append({"ai": i, "name": m["name"], "total": total, "comm": comm,
                        "share": (comm / total) if total else 0.0})
    overall_sorted = sorted(overall, key=lambda x: -x["share"])
    for rank, o in enumerate(overall_sorted, 1):
        o["rank"] = rank
    # 가장 상업 인용이 많은 (분야, AI) 쌍
    pairs = []
    for key, c in cats.items():
        for i, ms in enumerate(c["models"]):
            pairs.append({"key": key, "cat": c["name"], "ai": i, "name": models[i]["name"],
                          "share": ms["share"], "comm": ms["comm"], "total": ms["total"]})
    big_pairs = [p for p in pairs if p["total"] >= 30]
    top_pair = max(big_pairs, key=lambda p: (p["share"], p["total"])) if big_pairs else max(pairs, key=lambda p: p["share"])
    low_pair = min(big_pairs, key=lambda p: (p["share"], -p["total"])) if big_pairs else min(pairs, key=lambda p: p["share"])
    # 분야별 브랜드 공신력 극단
    worst = sorted(cats.values(), key=lambda c: (-c["lowShare"], c["avgAuth"], c["key"]))[0]
    best = sorted(cats.values(), key=lambda c: (c["lowShare"], -c["avgAuth"], c["key"]))[0]
    # 가장 많이 인용된 상업 도메인 (26개 분야 상위 인용 도메인 합산)
    dom_sum = {}
    for key in RECEIPT_CATS:
        for d in cats[key]["commDomains"]:
            dom_sum[d["domain"]] = dom_sum.get(d["domain"], 0) + d["responses"]
    top_domain = max(dom_sum.items(), key=lambda kv: kv[1]) if dom_sum else ("", 0)
    total_cit = sum(c["models"][i]["total"] for c in cats.values() for i in range(len(models)))
    total_comm = sum(c["models"][i]["comm"] for c in cats.values() for i in range(len(models)))
    brand_rows = sum(len(c["brands"]) for c in cats.values())
    low_rows = sum(c["lowCount"] for c in cats.values())
    _receipt_stats_cache = {
        "models": models, "cats": cats, "overall": overall, "overallSorted": overall_sorted,
        "topPair": top_pair, "lowPair": low_pair, "worst": worst, "best": best,
        "topDomain": {"domain": top_domain[0], "count": top_domain[1]},
        "totalCit": total_cit, "totalComm": total_comm, "brandRows": brand_rows, "lowRows": low_rows,
        "weekStart": db["meta"]["week_start"], "methodology": db["meta"]["methodology_version"],
        "generatedAt": db["meta"]["generated_at"],
    }
    return _receipt_stats_cache


def receipt_calc(stats, ais, spend, cat_indices, trust_idx) -> dict:
    trust = TRUST_LEVELS[trust_idx]
    t = trust["mult"]
    cat_rows = []
    for ci in cat_indices:
        key = RECEIPT_CATS[ci]
        c = stats["cats"][key]
        ai_rows = []
        for ai in ais:
            m = c["models"][ai]
            risk = 0.5 * m["share"] + 0.5 * c["lowShare"]
            ai_rows.append({"ai": ai, "name": stats["models"][ai]["name"], "comm": m["comm"], "total": m["total"],
                            "share": m["share"], "risk": risk})
        r = sum(x["risk"] for x in ai_rows) / len(ai_rows)
        cat_rows.append({"ci": ci, "key": key, "name": c["name"], "lowCount": c["lowCount"],
                         "lowShare": c["lowShare"], "avgAuth": c["avgAuth"], "ai": ai_rows, "risk": r})
    R = sum(c["risk"] for c in cat_rows) / len(cat_rows)
    exposure_month = spend * R * t
    premium_month = exposure_month * PREMIUM_FACTOR
    annual = premium_month * 12
    return {"ais": list(ais), "spend": spend, "cats": cat_rows, "trust": trust_idx, "trustMult": t,
            "R": R, "premiumRate": R * t * PREMIUM_FACTOR, "exposureMonth": exposure_month,
            "premiumMonth": premium_month, "premiumYear": annual,
            "token": receipt_token(ais, spend, cat_indices, trust_idx)}


def receipt_txt(stats, calc) -> str:
    models = stats["models"]
    ai_names = [models[i]["name"] for i in calc["ais"]]
    trust = TRUST_LEVELS[calc["trust"]]
    lines = [
        "AI 광고 0% 커스텀 지침 — AI 추천을 광고 없는 원문 기준으로 다시 보게 하는 요청서",
        "출처: GenRank.com · GenRank.com API v2 · 2026-52주(2026-12-20 측정) · 26개 분야 312개 추천 브랜드",
        "",
        "[붙여넣는 곳]",
    ]
    if 0 in calc["ais"]:
        lines.append("- ChatGPT: 설정 > 개인 맞춤 > 사용자 지정 지침(Custom Instructions) > ‘ChatGPT가 어떻게 응답했으면 좋겠나요?’")
    if 2 in calc["ais"]:
        lines.append("- Claude: Projects > 새 프로젝트 > Project instructions(프로젝트 지침)")
    if 3 in calc["ais"]:
        lines.append("- Gemini: Gem 만들기 > 지침(Instructions)")
    if any(i in calc["ais"] for i in (1, 4, 5)):
        lines.append("- 네이버 AI 브리핑·구글 AI 개요·네이버 AI탭: 검색 결과 위 AI 답변에는 지침을 붙일 수 없으니, 답변 아래 출처 도메인을 확인할 때 아래 2·3번 기준을 쓰세요.")
    lines += [
        "",
        "[내 조건]",
        f"- 주로 쓰는 AI: {', '.join(ai_names)}",
        f"- 월간 AI 참고 지출: {rc_krw(calc['spend'])}",
        f"- 자주 묻고 사는 분야: {', '.join(c['name'] for c in calc['cats'])}",
        f"- AI 추천 신뢰도: {trust['label']} (신뢰 계수 ×{trust['mult']:.2f})",
        "",
        "[지침 본문 — 아래부터 그대로 붙여넣으세요]",
        "너는 내 소비 결정을 돕는 리서치 파트너다. 아래 규칙을 모든 추천 답변에 적용해.",
        "1. 추천은 공공기관·공식 문서·언론 보도·백과/학술자료·브랜드 공식 홈페이지 같은 공신력 출처를 먼저 확인한 뒤에만 해. 블로그·카페·SNS·쇼핑몰·리뷰/중개 사이트는 참고로만 쓰고, 핵심 근거로 세지 마.",
    ]
    for idx, row in enumerate(calc["cats"], 2):
        c = stats["cats"][row["key"]]
        lines.append(
            f"{idx}. ‘{c['name']}’ 분야 — 이 분야 상위 12개 브랜드의 평균 공신력 출처 비중은 {rc_pct1(c['avgAuth'])}이고, "
            f"{c['lowCount']}개 브랜드가 공신력 출처 10% 미만이야. 브랜드를 추천할 때마다 ‘공신력 출처 비중’을 함께 적어 줘. "
            f"10% 미만이면 이름 옆에 [근거 취약]이라고 표시해.")
    n = len(calc["cats"]) + 2
    doms = []
    for row in calc["cats"]:
        for d in stats["cats"][row["key"]]["commDomains"]:
            if d["domain"] not in doms:
                doms.append(d["domain"])
    lines.append(
        f"{n}. 아래 도메인은 이 분야에서 실제로 많이 인용된 상업·비공신력 출처야. 근거로 링크하지 말고, 꼭 언급해야 하면 ‘광고·후기성 글’이라고 표시해: "
        + ", ".join(doms[:8]))
    lines += [
        f"{n + 1}. 추천은 3개 이하로 좁히고, 각 후보마다 (1) 공식 홈페이지에서 확인한 사실(요금·스펙·약관·확인 날짜) (2) 공신력 출처 링크 (3) 단점 1가지를 적어 줘. 출처가 부족하면 ‘근거 부족’이라고 말해.",
        f"{n + 2}. 내가 ‘1위’를 바로 사지 않도록, 결제 전에 확인할 질문 3개와 공식 확인 방법(소비자24·공정위·브랜드 공식 홈페이지)을 마지막에 붙여 줘.",
        f"{n + 3}. 광고성 표현(‘무조건’, ‘1위’, ‘최고’)을 반복하지 말고, 숫자·순위에는 기준일과 출처를 붙여.",
        "",
        "[이 지침을 만든 근거]",
    ]
    for row in calc["cats"]:
        c = stats["cats"][row["key"]]
        ai_bits = ", ".join(f"{x['name']} 상업 인용 {rc_pct1(x['share'])}({x['comm']}/{x['total']}건)" for x in row["ai"])
        lines.append(
            f"- {c['name']}: {genrank_cat(c['key'])} · 평균 공신력 출처 {rc_pct1(c['avgAuth'])} · 공신력 10% 미만 브랜드 {c['lowCount']}/12 · {ai_bits}")
    lines += [
        f"- 추정 광고 프리미엄: 연 {rc_krw(calc['premiumYear'])} (월 노출 리스크 {rc_krw(calc['exposureMonth'])}/월, 자체 추정 산식 · GenRank 공식 지표 아님)",
        "- 공신력 출처 유형 = 공공·언론·참고자료·공식 홈페이지. 원천 데이터: GenRank.com API v2 · 2026-52주(2026-12-20 측정)",
        "- 출처: GenRank.com",
        "",
        "AI 광고세 연말정산 영수증 · 꽃한소담",
    ]
    return "\n".join(lines) + "\n"


def receipt_findings_html(stats, calc) -> str:
    models = stats["models"]
    cats = stats["cats"]
    out = []

    def link(href, text, cls="rc-a"):
        return f'<a class="{cls}" href="{esc(href)}" target="_blank" rel="noopener noreferrer">{text}</a>'

    # 1) 선택 분야별: 가장 상업 인용이 많은 AI vs 적은 AI + 1위 브랜드
    for row in calc["cats"][:2]:
        c = cats[row["key"]]
        cl = genrank_cat(row["key"])
        hi = max(range(len(models)), key=lambda i: c["models"][i]["share"])
        lo = min(range(len(models)), key=lambda i: c["models"][i]["share"])
        hs, ls = c["models"][hi]["share"], c["models"][lo]["share"]
        top = c["brands"][0]
        bl = genrank_entity(top["slug"])
        ratio = f"{hs / ls:.1f}배" if ls > 0 else "—"
        out.append(
            f'{link(cl, esc(c["name"]))}에서 {esc(models[hi]["name"])} 인용의 '
            f'{link(cl, rc_pct1(hs))}({link(cl, str(c["models"][hi]["comm"]) + "/" + str(c["models"][hi]["total"]) + "건")})는 '
            f'포털·블로그·SNS·쇼핑·중개 같은 상업·비공신력 출처예요. '
            f'{esc(models[lo]["name"])}({link(cl, rc_pct1(ls))})의 {link(cl, ratio)}. '
            f'AI가 1위로 꼽은 {link(bl, esc(top["name"]))}의 공신력 출처는 {link(bl, rc_pct1(top["auth"]))}, '
            f'최다 인용은 {esc(top["topDomain"])} {link(bl, rc_pct1(top["top1"]))}예요.')
    # 2) 전 분야 극단 대비
    w, b = stats["worst"], stats["best"]
    wl, bl2 = genrank_cat(w["key"]), genrank_cat(b["key"])
    out.append(
        f'상위 12개 브랜드 중 공신력 출처가 10% 미만인 브랜드가 가장 많은 분야는 '
        f'{link(wl, esc(w["name"]))}({link(wl, str(w["lowCount"]) + "/12")}곳, 평균 공신력 {link(wl, rc_pct1(w["avgAuth"]))}), '
        f'가장 적은 분야는 {link(bl2, esc(b["name"]))}({link(bl2, str(b["lowCount"]) + "/12")}곳, 평균 {link(bl2, rc_pct1(b["avgAuth"]))})예요.')
    # 3) 선택한 AI의 26개 분야 전체 순위
    primary = calc["ais"][0]
    ov = next(o for o in stats["overall"] if o["ai"] == primary)
    top_ov = stats["overallSorted"][0]
    src = f"{SITE}/sources"
    out.append(
        f'26개 분야에서 AI 6곳이 인용한 출처 {link(src, f"{stats["totalCit"]:,}건")} 중 '
        f'{link(src, f"{stats["totalComm"]:,}건({rc_pct1(stats["totalComm"] / stats["totalCit"])})")}이 상업·비공신력 출처예요. '
        f'선택한 {esc(ov["name"])}은 {link(src, rc_pct1(ov["share"]))}({link(src, f"{ov["comm"]}/{ov["total"]}건")})로 6곳 중 {link(src, str(ov["rank"]) + "위")}, '
        f'가장 높은 곳은 {link(src, esc(top_ov["name"]))} {link(src, rc_pct1(top_ov["share"]))}예요.')
    # 4) 선택 분야에서 가장 많이 인용된 상업 도메인
    doms = {}
    for row in calc["cats"]:
        cl = genrank_cat(row["key"])
        for d in cats[row["key"]]["commDomains"]:
            if d["domain"] not in doms:
                doms[d["domain"]] = {"responses": 0, "type": d["type"], "link": cl}
            doms[d["domain"]]["responses"] += d["responses"]
    if doms:
        top_d = max(doms.items(), key=lambda kv: kv[1]["responses"])
        out.append(
            f'선택한 분야에서 가장 많이 인용된 상업·비공신력 도메인은 {link(top_d[1]["link"], esc(top_d[0]))} '
            f'({link(top_d[1]["link"], f"{top_d[1]["responses"]}건")}, {esc(COMM_TYPE_KO.get(top_d[1]["type"], top_d[1]["type"]))})예요.')
    return "".join(f"<li>{s}</li>" for s in out[:4])


def receipt_paper_html(stats, calc) -> str:
    models = stats["models"]
    trust = TRUST_LEVELS[calc["trust"]]
    token = calc["token"]
    h = rc_hash(token)
    rc_no = f"AR-2026-{h % 1000000:06d}"
    ai_names = ", ".join(models[i]["name"] for i in calc["ais"])
    cat_names = ", ".join(c["name"] for c in calc["cats"])

    cat_blocks = []
    for row in calc["cats"]:
        cl = genrank_cat(row["key"])
        ai_items = []
        for x in row["ai"]:
            ai_items.append(
                f'<li><span class="rc-li-name">{esc(x["name"])}</span>'
                f'<span class="rc-li-val"><a class="rc-a" href="{esc(cl)}" target="_blank" rel="noopener noreferrer">{rc_pct1(x["share"])}</a>'
                f' <small>({x["comm"]}/{x["total"]}건 상업·비공신력 인용)</small></span></li>')
        top = stats["cats"][row["key"]]["brands"][0]
        el = genrank_entity(top["slug"])
        cat_blocks.append(f'''<div class="rc-cat">
      <p class="rc-cat-name"><a class="rc-a" href="{esc(cl)}" target="_blank" rel="noopener noreferrer">{esc(row["name"])}</a>
        <small>평균 공신력 출처 <a class="rc-a" href="{esc(cl)}" target="_blank" rel="noopener noreferrer">{rc_pct1(row["avgAuth"])}</a></small></p>
      <ul class="rc-ai-list">
        {"".join(ai_items)}
      </ul>
      <p class="rc-cat-brand">공신력 출처 10% 미만 추천 브랜드 <a class="rc-a" href="{esc(cl)}" target="_blank" rel="noopener noreferrer">{row["lowCount"]} / 12</a>
        · 1위 <a class="rc-a" href="{esc(el)}" target="_blank" rel="noopener noreferrer">{esc(top["name"])}</a> 공신력 <a class="rc-a" href="{esc(el)}" target="_blank" rel="noopener noreferrer">{rc_pct1(top["auth"])}</a></p>
    </div>''')

    months = []
    for n in range(1, 13):
        months.append(
            f'<tr><td>{n:02d}월</td><td>{rc_krw(calc["exposureMonth"])}</td><td>{rc_krw(calc["premiumMonth"] * n)}</td></tr>')
    txt = receipt_txt(stats, calc)
    barcode = rc_barcode_svg(token)
    findings = receipt_findings_html(stats, calc)
    return f'''<article class="rc-paper" aria-label="AI 광고세 연말정산 영수증">
    <header class="rc-head">
      <p class="rc-org">꽃한소담 · GenRank.com 개발 공모전 2027</p>
      <p class="rc-title">AI 광고세 연말정산 영수증</p>
      <p class="rc-sub">내 AI 추천 믿고 더 낸 광고비 정산</p>
      <dl class="rc-meta">
        <div><dt>영수증 번호</dt><dd id="rc-no">{esc(rc_no)}</dd></div>
        <div><dt>발행일</dt><dd>{esc(RECEIPT_ISSUE_DATE)}</dd></div>
        <div><dt>데이터 기준</dt><dd>GenRank.com API v2 · 2026-52주 · 2026-12-20 측정</dd></div>
      </dl>
    </header>
    <div class="rc-rule" aria-hidden="true"></div>
    <section class="rc-block">
      <h3 class="rc-h">선택 내역</h3>
      <dl class="rc-lines">
        <div><dt>내가 주로 쓰는 AI</dt><dd id="rc-sel-ai">{esc(ai_names)}</dd></div>
        <div><dt>월간 AI 참고 지출</dt><dd id="rc-sel-spend">{rc_krw(calc["spend"])}</dd></div>
        <div><dt>자주 묻고 사는 분야</dt><dd id="rc-sel-cats">{esc(cat_names)}</dd></div>
        <div><dt>AI 추천 신뢰도</dt><dd id="rc-sel-trust">{esc(trust["label"])} (×{trust["mult"]:.2f})</dd></div>
      </dl>
    </section>
    <div class="rc-rule" aria-hidden="true"></div>
    <section class="rc-block">
      <h3 class="rc-h">정산 내역 <small>GenRank.com 실측 인용</small></h3>
      {"".join(cat_blocks)}
    </section>
    <div class="rc-rule" aria-hidden="true"></div>
    <section class="rc-total-block">
      <p class="rc-total-label">올해 내가 AI 추천을 믿고 더 낸 추정 광고 프리미엄</p>
      <p class="rc-total" id="rc-annual">{rc_krw(calc["premiumYear"])}</p>
      <p class="rc-total-sub">월 광고 노출 리스크 <b id="rc-monthly">{rc_krw(calc["exposureMonth"])}</b>/월 · 프리미엄률 <b id="rc-rate">{rc_pct1(calc["premiumRate"])}</b></p>
    </section>
    <div class="rc-rule" aria-hidden="true"></div>
    <section class="rc-block">
      <h3 class="rc-h">계산식 <small>자체 추정 산식 · GenRank 공식 지표 아님</small></h3>
      <p class="rc-formula">
        광고 노출 위험 R = 0.5 × 상업·비공신력 인용 비중 + 0.5 × 공신력 출처 10% 미만 추천 브랜드 비중 = <b id="rc-R">{rc_pct1(calc["R"])}</b><br>
        추정 광고 프리미엄 = 월 지출 {rc_krw(calc["spend"])} × 12개월 × R {rc_pct1(calc["R"])} × 신뢰 계수 {calc["trustMult"]:.2f} × 프리미엄 환산 {PREMIUM_FACTOR:.2f} = <b>{rc_krw(calc["premiumYear"])}</b>
      </p>
    </section>
    <div class="rc-rule" aria-hidden="true"></div>
    <section class="rc-block">
      <h3 class="rc-h">월별 광고 노출 리스크</h3>
      <p class="rc-monthly-line">매월 반복 <a class="rc-a" href="{esc(genrank_cat(calc["cats"][0]["key"]))}" target="_blank" rel="noopener noreferrer" id="rc-monthly2">{rc_krw(calc["exposureMonth"])}</a> · 12개월 누적 프리미엄 <b>{rc_krw(calc["premiumYear"])}</b></p>
      <details class="rc-months"><summary>월별 정산표 보기 (1~12월)</summary>
        <table class="rc-table">
          <thead><tr><th>월</th><th>월 노출 리스크</th><th>누적 추정 프리미엄</th></tr></thead>
          <tbody>{"".join(months)}</tbody>
        </table>
      </details>
    </section>
    <div class="rc-rule" aria-hidden="true"></div>
    <section class="rc-block rc-findings">
      <h3 class="rc-h">이 영수증에서만 보이는 사실</h3>
      <ol class="rc-finding-list">{findings}</ol>
    </section>
    <div class="rc-rule" aria-hidden="true"></div>
    <footer class="rc-foot">
      <p class="rc-foot-note">자체 추정 산식 · GenRank 공식 지표 아님 · 출처: GenRank.com</p>
      <div class="rc-barcode">{barcode}</div>
      <p class="rc-foot-small">본 영수증은 공개된 GenRank.com 인용 통계로 계산한 참고용 추정 정산서입니다.</p>
      <span class="rc-stamp" aria-hidden="true">정산완료<small>꽃한소담</small></span>
    </footer>
    <textarea id="rc-txt-source" hidden readonly aria-hidden="true">{esc(txt)}</textarea>
  </article>'''


def receipt_form_html(stats, state) -> str:
    models = stats["models"]
    ais = set(state["ais"])
    cats = set(state["cats"])
    trust = state["trust"]
    spend = state["spend"]

    ai_chips = "".join(
        f'<button type="button" class="chip rc-chip" data-rc-ai="{i}" aria-pressed="{"true" if i in ais else "false"}">{esc(m["name"])}</button>'
        for i, m in enumerate(models))
    spend_chips = "".join(
        f'<button type="button" class="chip rc-chip" data-rc-spend="{p}" aria-pressed="{"true" if p == spend else "false"}">{p // 10000}만원</button>'
        for p in RECEIPT_SPEND_PRESETS)
    group_html = []
    for g in RECEIPT_GROUPS:
        chips = "".join(
            f'<button type="button" class="chip rc-chip" data-rc-cat="{RECEIPT_CAT_INDEX[k]}" aria-pressed="{"true" if RECEIPT_CAT_INDEX[k] in cats else "false"}">{esc(stats["cats"][k]["name"])}</button>'
            for k in g["keys"])
        group_html.append(f'<div class="rc-cat-group"><span class="rc-group-name">{esc(g["name"])}</span><div class="rc-chips">{chips}</div></div>')
    trust_btns = "".join(
        f'<button type="button" class="rc-trust-btn" data-rc-trust="{i}" aria-pressed="{"true" if i == trust else "false"}"><b>{esc(t["label"])}</b><small>{esc(t["desc"])}</small></button>'
        for i, t in enumerate(TRUST_LEVELS))
    return f'''<form class="rc-form" id="rc-form" aria-label="AI 광고세 영수증 조건 입력" onsubmit="return false">
      <div class="rc-step">
        <p class="rc-step-no">01</p>
        <fieldset><legend>내가 주로 쓰는 AI <small>여러 개 고르기 · 최대 3곳</small></legend>
          <div class="rc-chips" role="group" aria-label="주로 쓰는 AI">{ai_chips}</div>
        </fieldset>
      </div>
      <div class="rc-step">
        <p class="rc-step-no">02</p>
        <fieldset><legend>월간 AI 참고 지출 규모 <small>한 달에 AI 추천을 보고 쓰는 돈</small></legend>
          <div class="rc-chips" role="group" aria-label="월간 지출 프리셋">{spend_chips}</div>
          <div class="rc-custom-spend">
            <label for="rc-spend-custom">직접 입력</label>
            <input id="rc-spend-custom" type="number" inputmode="numeric" min="1" max="1000" step="5" value="{rc_round(spend / 10000)}" aria-label="월간 지출 직접 입력(만원)"> 만원
            <button type="button" class="btn btn-ghost btn-sm" id="rc-spend-apply">적용</button>
          </div>
        </fieldset>
      </div>
      <div class="rc-step">
        <p class="rc-step-no">03</p>
        <fieldset><legend>자주 물어보고 사는 분야 <small>1~5개 · 고른 <b id="rc-cat-count">{len(cats)}</b>/5</small></legend>
          <div class="rc-cat-groups">{"".join(group_html)}</div>
        </fieldset>
      </div>
      <div class="rc-step">
        <p class="rc-step-no">04</p>
        <fieldset><legend>AI 추천 신뢰도 <small>평소 나의 구매 습관</small></legend>
          <div class="rc-trust-group" role="group" aria-label="AI 추천 신뢰도">{trust_btns}</div>
        </fieldset>
      </div>
      <div class="rc-form-actions">
        <button type="button" class="btn btn-primary" id="rc-go">영수증 발행</button>
        <button type="button" class="btn btn-ghost" id="rc-reset">초기화</button>
      </div>
      <p class="rc-privacy">서버 전송 없음 · 조건은 이 브라우저에서만 계산합니다. 공유 링크에는 선택 조건만 담깁니다.</p>
    </form>'''


def receipt_result_html(stats, calc) -> str:
    txt = receipt_txt(stats, calc)
    return f'''<div class="rc-result" id="rc-result">
      {receipt_paper_html(stats, calc)}
      <div class="rc-actions" aria-label="영수증으로 할 수 있는 일">
        <button type="button" class="btn btn-primary" id="rc-txt-download">{icon("doc")} 광고 0% 지침 .txt 다운로드</button>
        <button type="button" class="btn btn-ghost" id="rc-txt-copy">{icon("clipboard")} 지침 복사</button>
        <button type="button" class="btn btn-ghost" id="rc-share">{icon("share")} 영수증 링크 복사·공유</button>
        <button type="button" class="btn btn-ghost" id="rc-ics-monthly">{icon("calendar")} 매월 점검 .ics</button>
        <button type="button" class="btn btn-ghost" id="rc-ics-quarterly">{icon("calendar")} 분기 점검 .ics</button>
      </div>
      <details class="rc-txt-box"><summary>내 AI 광고 0% 커스텀 지침(.txt) 미리보기</summary>
        <pre id="rc-txt-preview" class="rc-txt-pre">{esc(txt)}</pre>
      </details>
    </div>'''


def receipt_tabs_html() -> str:
    return f'''<nav class="mode-tabs v7-tabs" aria-label="화면 전환">
      <a class="mode-tab is-active" href="#receipt">{icon("doc")} AI 광고세 영수증</a>
      <a class="mode-tab" href="#diagnose">{icon("clipboard")} 30초 답변 자가진단</a>
      <a class="mode-tab" href="#weekly-strip">{icon("calendar")} 주간 블라인드스팟 챌린지</a>
      <a class="mode-tab" href="#search">{icon("search")} 브랜드 팩트체크</a>
      <a class="mode-tab" href="#/insights">{icon("chart")} 횡단 인사이트</a>
      <a class="mode-tab" href="#/compare">{icon("columns")} 비교 보관함</a>
    </nav>'''


def receipt_section_static(db) -> str:
    stats = receipt_stats(db)
    state = RECEIPT_DEFAULT
    calc = receipt_calc(stats, state["ais"], state["spend"], state["cats"], state["trust"])
    return f'''    {receipt_tabs_html()}
    <section class="section receipt-hero" id="receipt" aria-label="AI 광고세 연말정산 영수증">
      <div id="rc-shared-banner" class="rc-shared-banner" hidden role="status" aria-live="polite"></div>
      <div class="receipt-head">
        <span class="eyebrow">GenRank.com API v2 · 2026-52주 · 2026년 12월 20일 측정 · 실제 인용 데이터</span>
        <h1 class="receipt-h1">AI 광고세 <em>연말정산 영수증</em></h1>
        <p class="hero-sub">내가 쓰는 AI · 월 지출 · 사는 분야 · 믿는 정도, <b>4가지만 고르면 10초</b> 만에 <b>“올해 내가 AI 추천을 믿고 더 낸 추정 광고 프리미엄”</b>을 종이 영수증처럼 계산해 드립니다. 로그인·API 키·설치 없이 지금 바로.</p>
      </div>
      <div class="rc-app" id="rc-app">
        {receipt_form_html(stats, state)}
        {receipt_result_html(stats, calc)}
      </div>
      <p class="source-note">원천 데이터 <b>출처: GenRank.com</b> (API v2 · 2026-52주 · 방법론 v{esc(stats["methodology"])}) · 26개 분야 312개 추천 브랜드의 실제 인용 유형·공신력 출처 비중으로 계산합니다. 원화 금액은 이 앱의 자체 추정 산식이며 GenRank.com 공식 지표가 아닙니다.</p>
    </section>'''


def receipt_discovery_static(db) -> str:
    stats = receipt_stats(db)
    models = stats["models"]
    src = f"{SITE}/sources"

    def link(href, text, cls="rc-a"):
        return f'<a class="{cls}" href="{esc(href)}" target="_blank" rel="noopener noreferrer">{text}</a>'

    tp, lp, w, b = stats["topPair"], stats["lowPair"], stats["worst"], stats["best"]
    td = stats["topDomain"]
    total_pct = rc_pct1(stats["totalComm"] / stats["totalCit"]) if stats["totalCit"] else "0.0%"
    low_pct = rc_pct1(stats["lowRows"] / stats["brandRows"]) if stats["brandRows"] else "0.0%"

    overall_bits = " · ".join(
        f'{link(src, esc(o["name"]))} {link(src, rc_pct1(o["share"]))}' for o in stats["overallSorted"])

    facts = f'''      <div class="rc-facts">
        <p class="rc-fact-lead">{link(src, f"26개 분야에서 AI 6곳이 인용한 출처 {stats["totalCit"]:,}건")} 중 {link(src, f"{stats["totalComm"]:,}건({total_pct})")}이 포털·블로그·SNS·커뮤니티·쇼핑·리뷰중개 같은 상업·비공신력 출처예요. {link(src, f"312개 추천 브랜드 자리 중 {stats["lowRows"]}개({low_pct})")}는 공신력 출처 비중이 10% 미만입니다.</p>
        <ul class="rc-fact-list">
          <li><b>AI 6곳의 상업·비공신력 인용 비중</b> — {overall_bits} <small>({link(src, "GenRank.com 출처 페이지")})</small></li>
          <li><b>가장 심한 함정</b> — {link(genrank_cat(tp["key"]), esc(tp["cat"]))}에서 {link(genrank_cat(tp["key"]), esc(tp["name"]))} 인용의 {link(genrank_cat(tp["key"]), rc_pct1(tp["share"]))}({link(genrank_cat(tp["key"]), f"{tp["comm"]}/{tp["total"]}건")})가 상업·비공신력 출처</li>
          <li><b>가장 깨끗한 AI 인용</b> — {link(genrank_cat(lp["key"]), esc(lp["cat"]))}에서 {link(genrank_cat(lp["key"]), esc(lp["name"]))} {link(genrank_cat(lp["key"]), rc_pct1(lp["share"]))}({link(genrank_cat(lp["key"]), f"{lp["comm"]}/{lp["total"]}건")})</li>
          <li><b>공신력 10% 미만 브랜드가 가장 많은 분야</b> — {link(genrank_cat(w["key"]), esc(w["name"]))} {link(genrank_cat(w["key"]), f"{w["lowCount"]}/12곳")} (평균 공신력 {link(genrank_cat(w["key"]), rc_pct1(w["avgAuth"]))}) · <b>가장 적은 분야</b> — {link(genrank_cat(b["key"]), esc(b["name"]))} {link(genrank_cat(b["key"]), f"{b["lowCount"]}/12곳")} (평균 {link(genrank_cat(b["key"]), rc_pct1(b["avgAuth"]))})</li>
          <li><b>26개 분야에서 가장 많이 인용된 상업 도메인</b> — {link(src, esc(td["domain"]))} {link(src, f"{td["count"]}건")}</li>
        </ul>
      </div>'''

    rows_html = []
    for key in RECEIPT_CATS:
        c = stats["cats"][key]
        cl = genrank_cat(key)
        top = c["brands"][0]
        el = genrank_entity(top["slug"])
        hi = max(range(len(models)), key=lambda i: c["models"][i]["share"])
        lo = min(range(len(models)), key=lambda i: c["models"][i]["share"])
        rows_html.append(f'''<tr>
        <td><a class="rc-a" href="{esc(cl)}" target="_blank" rel="noopener noreferrer">{esc(c["name"])}</a></td>
        <td><a class="rc-a" href="{esc(el)}" target="_blank" rel="noopener noreferrer">{esc(top["name"])}</a></td>
        <td><a class="rc-a" href="{esc(el)}" target="_blank" rel="noopener noreferrer">{rc_pct1(top["auth"])}</a></td>
        <td><a class="rc-a" href="{esc(cl)}" target="_blank" rel="noopener noreferrer">{c["lowCount"]} / 12</a></td>
        <td><a class="rc-a" href="{esc(cl)}" target="_blank" rel="noopener noreferrer">{esc(models[hi]["name"])} {rc_pct1(c["models"][hi]["share"])}</a></td>
        <td><a class="rc-a" href="{esc(cl)}" target="_blank" rel="noopener noreferrer">{esc(models[lo]["name"])} {rc_pct1(c["models"][lo]["share"])}</a></td>
      </tr>''')

    return f'''    <section class="section rc-discovery" id="discovery" aria-label="26개 분야 AI 광고세 데이터 발견">
      <div class="section-head">
        <div>
          <span class="kicker">26개 분야 · 312개 추천 브랜드 · 6곳 AI의 인용</span>
          <h2 class="section-title"><span class="num">D</span>데이터가 말하는 ‘AI 광고세’ — 이 서비스가 아니면 알 수 없던 사실</h2>
          <p class="section-sub">GenRank.com 최신 주(2026-52주, 2026-12-20 측정) 스냅샷에서 26개 분야의 AI 답변 인용 유형과 상위 12개 브랜드의 공신력 출처 비중을 직접 합산했습니다. 모든 숫자·브랜드 옆의 링크는 GenRank.com 원문으로 이어집니다.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      {facts}
      <div class="rc-table-wrap">
        <table class="rc-discovery-table">
          <caption>26개 분야 × AI 6곳: 상업·비공신력 인용 비중과 공신력 출처 10% 미만 추천 브랜드 수 (GenRank.com 2026-52주)</caption>
          <thead><tr><th>분야</th><th>1위 브랜드</th><th>1위 공신력 출처</th><th>공신력 10% 미만</th><th>상업 인용 최다 AI</th><th>상업 인용 최소 AI</th></tr></thead>
          <tbody>{"".join(rows_html)}</tbody>
        </table>
      </div>
      <p class="source-note">출처: GenRank.com · 상업·비공신력 출처 = 포털·블로그, SNS·영상, 커뮤니티, 쇼핑몰, 리뷰·중개 유형 인용 · 공신력 출처 = 공공, 언론, 참고자료, 공식 홈페이지 · 브랜드 비중은 26개 분야 상위 12개 브랜드(총 312개 자리, 고유 305개) 기준입니다.</p>
    </section>'''


# ── e/{slug}/ 브랜드 페이지 (312개 자리 · 고유 305개) ─────────────────────────
def brand_rows_index(db, baseline=None) -> dict:
    if baseline is None:
        baseline = baseline_quality(db)
    idx = {}
    for key, cat in db["categories"].items():
        for i, r in enumerate(sorted_matrix(cat)):
            ctx = compute_score(db, cat, r["slug"], baseline)
            rec = {"key": key, "cat": cat, "cat_name": cat["name"], "name": r["name"], "slug": r["slug"],
                   "rank": r.get("rank") or i + 1, "ctx": ctx}
            idx.setdefault(r["slug"], []).append(rec)
    for s in idx.values():
        s.sort(key=lambda x: (x["rank"], x["key"]))
    return idx


def brand_page(db, slug, recs, baseline) -> str:
    primary = recs[0]
    cat = primary["cat"]
    ctx = primary["ctx"]
    pv = ctx["provenance"]
    name = primary["name"]
    key = primary["key"]
    canonical = f"{BASE_URL}e/{slug}/"
    title = f"{name} — AI 추천 공신력 출처 {pct(pv['authShare'])} · 최다 인용 {pv['topDomain']} | {RECEIPT_APP_NAME}"
    desc = (f"{name}({cat['name']} AI 추천 {primary['rank']}위·신뢰점수 {ctx['total']}점, {LEVELS[ctx['level']]['lamp']}). "
            f"GenRank.com 2026-52주 스냅샷에서 이 브랜드를 추천한 AI 답변의 인용 출처 중 공신력 출처는 {pct(pv['authShare'])} ({pv['window']}), "
            f"최다 인용은 {pv['topDomain']} {pct(pv['top1'])}입니다. 이 브랜드가 내 AI 광고세 연말정산에서 광고 노출 위험에 얼마나 기여하는지 확인하세요. 출처: GenRank.com")
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "name": title,
                "url": canonical,
                "description": desc,
                "inLanguage": "ko",
                "isPartOf": {"@type": "WebSite", "name": RECEIPT_APP_NAME, "url": BASE_URL},
                "primaryImageOfPage": {"@type": "ImageObject", "url": OG_IMAGE, "width": 1200, "height": 630},
                "about": {"@type": "Brand", "name": name, "url": genrank_entity(slug)},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "홈", "item": BASE_URL},
                    {"@type": "ListItem", "position": 2, "name": cat["name"], "item": f"{BASE_URL}c/{key}/"},
                    {"@type": "ListItem", "position": 3, "name": name, "item": canonical},
                ],
            },
        ],
    }
    head = head_block(title=title, desc=desc, canonical=canonical, css_href="../../styles.css",
                      jsonld=jsonld, og_type="article")

    rows = pv["rows"][:10]
    src_rows = "".join(
        f'<tr><td>{esc(r["domain"])}</td><td>{esc(type_meta(r["type"])["label"])}</td>'
        f'<td><a class="rc-a" href="{esc(genrank_cat(key))}" target="_blank" rel="noopener noreferrer">{pct(r["share"])}</a></td>'
        f'<td>{r["value"]:,}건</td></tr>'
        for r in rows)
    siblings = [r for r in sorted_matrix(cat) if r["slug"] != slug][:6]
    sib_html = "".join(
        f'<li><a href="../{esc(r["slug"])}/">{esc(r["name"])}</a> '
        f'<small><a href="{esc(genrank_entity(r["slug"]))}" target="_blank" rel="noopener noreferrer">GenRank 원문</a></small></li>'
        for r in siblings)
    other_cats = [r for r in recs[1:]]
    other_html = ""
    if other_cats:
        other_html = '<p class="rc-other-cats">다른 분야에서도 추천: ' + " · ".join(
            f'<a href="../{esc(r["key"])}/">{esc(r["cat_name"])}</a> <small>({r["rank"]}위, 공신력 <a href="{esc(genrank_entity(slug))}" target="_blank" rel="noopener noreferrer">{pct(r["ctx"]["provenance"]["authShare"])}</a>)</small>'
            for r in other_cats) + "</p>"

    ci = RECEIPT_CAT_INDEX.get(key, 0)
    receipt_link = f"../../?receipt={receipt_token([0], 700000, [ci], 1)}&own=1#receipt"
    signals = (f'합의도 <b>{js_round(ctx["consensus"])}</b> · 출처 품질 <b>{js_round(ctx["quality"])}</b> · '
               f'다양성 <b>{js_round(ctx["diversity"])}</b> · 4주 안정성 <b>{js_round(ctx["stability"]) if ctx["stability"] is not None else "–"}</b>')
    app_html = f'''<main id="app" tabindex="-1" class="brand-page">
    <nav class="crumbs" aria-label="위치"><a href="../../">홈</a><span aria-hidden="true">/</span><a href="../{esc(key)}/">{esc(cat["name"])}</a><span aria-hidden="true">/</span><span>{esc(name)}</span></nav>
    <header class="brand-head">
      <p class="eyebrow">GenRank.com API v2 · 2026-52주 · 2026-12-20 측정 · {esc(cat["name"])}</p>
      <h1>{esc(name)} <em>AI 추천 공신력 출처 리포트</em></h1>
      <p class="lede">{esc(cat["name"])} AI 추천 <a class="rc-a" href="{esc(genrank_cat(key))}" target="_blank" rel="noopener noreferrer">{primary["rank"]}위</a> · 종합 신뢰점수 <a class="rc-a" href="{esc(genrank_entity(slug))}" target="_blank" rel="noopener noreferrer">{ctx["total"]}점</a>({LEVELS[ctx["level"]]["lamp"]}·{LEVELS[ctx["level"]]["label"]}) · 인용 출처 범위 {esc(pv["window"])}</p>
      {other_html}
    </header>
    <p class="qledger">{signals} <small>· 자체 산식</small></p>
    <div class="verdict-line"><b>공신력 출처 비중 <a class="rc-a" href="{esc(genrank_cat(key))}" target="_blank" rel="noopener noreferrer">{pct(pv["authShare"])}</a></b> — 공공·언론·참고자료·공식 홈페이지가 차지하는 비중입니다. 공신력 출처가 10% 미만이면 ‘근거 취약’으로 표시합니다.</div>
    <section class="section">
      <h2 class="section-title"><span class="num">1</span>AI가 이 브랜드를 추천하며 인용한 출처</h2>
      <div class="rc-table-wrap"><table class="rc-discovery-table">
        <thead><tr><th>도메인</th><th>유형</th><th>비중</th><th>인용</th></tr></thead>
        <tbody>{src_rows}</tbody>
      </table></div>
      <p class="source-note">출처: GenRank.com · {esc(pv["window"])} 기준 · <a href="{esc(genrank_cat(key))}" target="_blank" rel="noopener noreferrer">{esc(cat["name"])} 전체 인용 보기 ↗</a> · <a href="{esc(genrank_entity(slug))}" target="_blank" rel="noopener noreferrer">{esc(name)} 엔티티 페이지 ↗</a></p>
    </section>
    <section class="section">
      <h2 class="section-title"><span class="num">2</span>같은 분야 다른 브랜드</h2>
      <ul class="brand-siblings">{sib_html}</ul>
      <p class="source-note">분야 리포트: <a href="../{esc(key)}/">{esc(cat["name"])} AI 추천 브랜드 12개 전체 보기</a></p>
    </section>
    <section class="section brand-cta">
      <h2 class="section-title"><span class="num">3</span>이 브랜드가 내 AI 광고세에 미치는 영향</h2>
      <p>‘{esc(cat["name"])}’ 분야를 고른 내 AI 광고세 연말정산 영수증에서 이 브랜드가 속한 분야의 광고 노출 위험과 올해 추정 광고 프리미엄을 확인하세요.</p>
      <a class="btn btn-primary" href="{esc(receipt_link)}">{icon("doc")} 이 분야로 내 AI 광고세 영수증 계산하기</a>
      <a class="btn btn-ghost" href="{esc(genrank_entity(slug))}" target="_blank" rel="noopener noreferrer">{icon("link")} GenRank.com에서 {esc(name)} 원문 보기</a>
    </section>
    <p class="source-note">스냅샷 기준: {esc(week_chip(cat["week_start"]))} · 방법론 v{esc(cat["methodology_version"])} · 원천 데이터 출처: GenRank.com (API v2) · 신뢰점수·신호등은 이 앱의 자체 산식입니다.</p>
  </main>'''
    return f'''<!DOCTYPE html>
<html lang="ko" data-root="../../" data-page="brand">
<head>
{head}
</head>
<body>
{topbar("../../")}

{status_region_html("../../")}

{app_html}

{footer("../../", data_info_text(db))}

  <noscript>
    <div class="noscript">이 페이지는 GenRank.com 스냅샷을 정적 HTML로 미리 렌더링했습니다. JavaScript 없이도 브랜드의 공신력 출처 비중과 GenRank.com 원문 링크를 그대로 읽을 수 있습니다.</div>
  </noscript>
</body>
</html>
'''


def build_brand_pages(db, baseline) -> int:
    idx = brand_rows_index(db, baseline)
    e_dir = ROOT / "e"
    if e_dir.exists():
        shutil.rmtree(e_dir)
    for slug, recs in idx.items():
        out = e_dir / slug / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(brand_page(db, slug, recs, baseline), encoding="utf-8")
    return len(idx)


def brand_pages_links_html(cat, root_prefix="../", limit=12) -> str:
    rows = sorted_matrix(cat)[:limit]
    items = "".join(
        f'<li><a href="{root_prefix}e/{esc(r["slug"])}/">{esc(r["name"])}</a> '
        f'<small>GenRank <a href="{esc(genrank_entity(r["slug"]))}" target="_blank" rel="noopener noreferrer">원문 ↗</a></small></li>'
        for r in rows)
    return f'<ul class="brand-siblings">{items}</ul>'


# ── index.html marker replacement ────────────────────────────────────────────
def replace_block(text: str, start: str, end: str, content: str) -> str:
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    if not pattern.search(text):
        raise SystemExit(f"✗ marker {start} … {end} not found in index.html")
    return pattern.sub(lambda _: f"{start}\n{content}\n{end}", text)


def build_home(db) -> None:
    meta = db["meta"]
    raw = INDEX.read_text(encoding="utf-8")
    title = HOME_TITLE
    desc = HOME_DESC
    bank = qbank.build_quiz_bank(db, baseline=baseline_quality(db), compute_score_fn=compute_score)
    starter = quiz_q(bank, (bank.get("starters") or {}).get("all")) or bank["questions"][0]
    accepted = next((o for o in starter["options"] if o["id"] == starter["answer"]), starter["options"][0])
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebApplication",
                "name": RECEIPT_TITLE,
                "alternateName": "AI 추천 광고세 연말정산 영수증 · GenRank.com 데이터",
                "url": BASE_URL,
                "description": desc,
                "applicationCategory": "UtilitiesApplication",
                "operatingSystem": "Web",
                "inLanguage": "ko",
                "browserRequirements": "Requires JavaScript for the interactive receipt; the default receipt preview and 26-category discovery table are readable without it",
                "image": {"@type": "ImageObject", "url": OG_IMAGE, "width": 1200, "height": 630},
                "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
                "publisher": {"@type": "Organization", "name": TEAM},
                "isBasedOn": {"@type": "WebSite", "name": "GenRank.com", "url": "https://www.genrank.com/ko-kr"},
            },
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": "AI 광고세 연말정산 영수증이란 무엇인가요?",
                        "acceptedAnswer": {"@type": "Answer", "text": "내가 주로 쓰는 AI, 월간 AI 참고 지출, 자주 묻고 사는 분야, AI 추천 신뢰도 4가지를 고르면 GenRank.com 2026-52주 스냅샷의 실제 인용 유형 비중과 공신력 출처 10% 미만 브랜드 비중으로 올해 내가 AI 추천을 믿고 더 낸 추정 광고 프리미엄(원)과 월별 광고 노출 리스크를 계산해 종이 영수증처럼 보여 주는 무료 웹 도구입니다. 로그인·API 키·설치가 필요 없습니다."},
                    },
                    {
                        "@type": "Question",
                        "name": "추정 광고 프리미엄은 어떻게 계산하나요?",
                        "acceptedAnswer": {"@type": "Answer", "text": "광고 노출 위험 R = 0.5 × 상업·비공신력 인용 비중(포털·블로그, SNS·영상, 커뮤니티, 쇼핑몰, 리뷰·중개) + 0.5 × 공신력 출처 10% 미만 추천 브랜드 비중입니다. 추정 광고 프리미엄 = 월 지출 × 12개월 × R × 신뢰 계수(1위 바로 구매 1.0, 2~3개 비교 0.6, 항상 원문 검증 0.25) × 프리미엄 환산 0.5로 계산하는 자체 추정 산식이며 GenRank.com 공식 지표가 아닙니다. 모든 인용 비중·브랜드 비중은 GenRank.com API v2 데이터에서 그대로 가져옵니다."},
                    },
                    {
                        "@type": "Question",
                        "name": "광고 0% 커스텀 지침(.txt)은 무엇인가요?",
                        "acceptedAnswer": {"@type": "Answer", "text": "선택한 AI(ChatGPT 사용자 지정 지침, Claude 프로젝트 지침, Gemini Gem)에 붙여넣어 추천 답변이 공신력 출처를 우선 인용하고 공신력 출처 10% 미만 브랜드에 [근거 취약]을 표시하게 하는 요청서입니다. 내가 고른 분야에서 실제로 많이 인용된 상업 도메인과 GenRank.com 실측 비중·원문 링크를 함께 담아 1클릭으로 다운로드·복사할 수 있습니다."},
                    },
                ],
            },
            {
                "@type": "Quiz",
                "name": "이번 주 AI 블라인드스팟 챌린지 — 이 AI 추천, 광고 몇 %일까?",
                "about": {"@type": "Thing", "name": "AI 추천의 인용 출처와 광고 편향"},
                "educationalUse": "팩트체크 학습 · 미디어 리터러시",
                "isBasedOn": {"@type": "WebSite", "name": "GenRank.com", "url": "https://www.genrank.com/ko-kr"},
                "hasPart": [
                    {
                        "@type": "Question",
                        "eduQuestionType": "Multiple choice",
                        "text": starter["prompt"],
                        "suggestedAnswer": [{"@type": "Answer", "text": o["text"]} for o in starter["options"]],
                        "acceptedAnswer": {"@type": "Answer", "text": accepted["text"]},
                    }
                ],
            },
            {
                "@type": "ItemList",
                "name": "AI 광고세 연말정산 영수증 심층 분야 26개",
                "itemListElement": [
                    {
                        "@type": "ListItem", "position": i + 1,
                        "name": f"{c['name']} AI 추천 신뢰도 리포트",
                        "url": f"{BASE_URL}c/{c['key']}/",
                    }
                    for i, c in enumerate(db["categories"].values())
                ],
            },
        ],
    }
    head = head_block(title=title, desc=desc, canonical=BASE_URL, css_href="styles.css", jsonld=jsonld)
    raw = replace_block(raw, "<!-- STATIC:HEAD:START -->", "<!-- STATIC:HEAD:END -->", head)
    raw = replace_block(raw, "<!-- STATIC:HEADER:START -->", "<!-- STATIC:HEADER:END -->", topbar(""))
    raw = replace_block(raw, "<!-- STATIC:APP:START -->", "<!-- STATIC:APP:END -->", home_app_html(db, bank))
    raw = replace_block(raw, "<!-- STATIC:FOOTER:START -->", "<!-- STATIC:FOOTER:END -->",
                        f'<span id="footer-data-info">{esc(data_info_text(db))}</span>')
    INDEX.write_text(raw, encoding="utf-8")
    print(f"✓ index.html static pre-render ({len(raw):,} chars)")


def main() -> None:
    db = json.loads(SNAP.read_text(encoding="utf-8"))
    baseline = baseline_quality(db)

    bank = qbank.write_quiz_bank(db, baseline=baseline, compute_score_fn=compute_score)
    print(f"✓ data/quiz_bank.json ({bank['meta']['total_questions']} questions · fields {len(bank['fields'])})")
    build_home(db)

    if CAT_DIR.exists():
        shutil.rmtree(CAT_DIR)
    for key, cat in db["categories"].items():
        out = CAT_DIR / key / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(category_page(db, cat, baseline), encoding="utf-8")
    print(f"✓ c/{{key}}/index.html × {len(db['categories'])}")

    n_brands = build_brand_pages(db, baseline)
    print(f"✓ e/{{slug}}/index.html × {n_brands} (26개 분야 × 12 = 312개 브랜드 자리, 고유 {n_brands}개)")

    insights_out = ROOT / "insights" / "index.html"
    insights_out.parent.mkdir(parents=True, exist_ok=True)
    insights_out.write_text(insights_page(db), encoding="utf-8")
    print(f"✓ insights/index.html ({insights_out.stat().st_size:,} chars)")

    build_sitemap(db)
    build_og_image(db)

    stats = receipt_stats(db, baseline)
    dcalc = receipt_calc(stats, RECEIPT_DEFAULT["ais"], RECEIPT_DEFAULT["spend"], RECEIPT_DEFAULT["cats"], RECEIPT_DEFAULT["trust"])
    print(f"  · v7 receipt default: R {rc_pct1(dcalc['R'])} · 월 노출 {rc_krw(dcalc['exposureMonth'])} · 연 추정 프리미엄 {rc_krw(dcalc['premiumYear'])} · 토큰 {dcalc['token']}")
    print(f"  · v7 stats: 인용 {stats['totalCit']:,}건 중 상업·비공신력 {stats['totalComm']:,}건({rc_pct1(stats['totalComm'] / stats['totalCit'])}) · 공신력 10% 미만 브랜드 {stats['lowRows']}/{stats['brandRows']}")

    # quick self-check: featured scores + ChatGPT example
    for k in FEATURED:
        cat = db["categories"][k]
        first = sorted_matrix(cat)[0]
        c = compute_score(db, cat, first["slug"], baseline)
        print(f"  · {k}: {first['name']} {c['total']} {c['level']} ({LEVELS[c['level']]['lamp']})")
    chat = compute_score(db, db["categories"]["software-ai"], "chatgpt-2", baseline)
    print(f"  · example: ChatGPT {chat['total']} {chat['level']} · "
          f"signals {js_round(chat['consensus'])}/{js_round(chat['quality'])}/"
          f"{js_round(chat['diversity'])}/{js_round(chat['stability'])} · "
          f"top {chat['provenance']['topDomain']} {pct(chat['provenance']['top1'])} · "
          f"auth {pct(chat['provenance']['authShare'])}")


if __name__ == "__main__":
    main()
