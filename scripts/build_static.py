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
OG_ALT = "AI 추천 신뢰도 검증기 — AI가 1위라고 추천한 그 브랜드, 근거는 어디서 왔을까요?"
SITE_NAME = "AI 추천 신뢰도 검증기"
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
    "병원·보험·가전·사료 고를 때 — “AI가 1위라는데 광고 블로그만 베낀 건 아닐까?” "
    "검색 한 번으로 <b>3초 만에 팩트체크</b>"
)


# ── small helpers (mirror app.js) ────────────────────────────────────────────
def esc(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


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
            return f"{g['emoji']} {g['name']}"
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
    how = f"{root}#how" if root else "#how"
    return f'''  <a class="skip-link" href="#app">본문으로 건너뛰기</a>

  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="{home}" aria-label="AI 추천 신뢰도 검증기 홈">
        <svg class="brand-mark" viewBox="0 0 64 64" aria-hidden="true">
          <rect width="64" height="64" rx="16" fill="#C8472B"></rect>
          <g fill="#FFF6E8">
            <circle cx="32" cy="18" r="8"></circle><circle cx="45" cy="29" r="8"></circle>
            <circle cx="40" cy="46" r="8"></circle><circle cx="24" cy="46" r="8"></circle>
            <circle cx="19" cy="29" r="8"></circle>
          </g>
          <circle cx="32" cy="33" r="7" fill="#F2B544"></circle>
        </svg>
        <span class="brand-text">
          <strong>AI 추천 신뢰도 검증기</strong>
          <small>꽃한소담 · GenRank.com 데이터</small>
        </span>
      </a>
      <div class="topbar-right">
        <a class="topbar-link" href="{how}">판단 기준</a>
        <a class="topbar-link" href="https://www.genrank.com/ko-kr/sources" target="_blank" rel="noopener">GenRank 원본 ↗</a>
        <span class="source-seal" aria-label="출처: GenRank.com">출처: GenRank.com</span>
      </div>
    </div>
  </header>'''


def footer(root: str, data_info: str) -> str:
    home = f"{root}" if root else "#/"
    return f'''  <footer class="site-footer">
    <div class="footer-inner">
      <div class="footer-brand">
        <strong>AI 추천 신뢰도 검증기</strong>
        <p>병원·보험·가전·사료 고를 때 “AI가 1위라는데 광고 블로그만 베낀 건 아닐까?” 3초 만에 팩트체크.<br>GenRank.com이 매주 AI 서비스 6곳에 같은 질문을 하고 모은 답변·인용 데이터를 역추적합니다.</p>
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
    return f'''<a class="cat-card featured-card" href="c/{esc(cat["key"])}/">
  <div class="cat-card-top">
    <span class="cat-emoji" aria-hidden="true">{cat.get("emoji", "✿")}</span>
    {light_pill(ctx["level"])}
  </div>
  <div>
    <div class="cat-group">{esc(group_name(db, cat.get("group")))}</div>
    <div class="cat-name">{esc(cat["name"])}</div>
  </div>
  <p class="cat-tagline">{esc(cat.get("tagline", ""))}</p>
  <p class="verdict-inline">{verdict_text(ctx)}</p>
  <div class="cat-card-foot">
    <div class="brand-line"><small>GenRank 1위 브랜드</small><b>{esc(first["name"])}</b></div>
    <div class="score-mini"><b style="color:{LEVEL_COLOR[ctx["level"]]}">{ctx["total"]}</b><small>신뢰점수 / 100</small></div>
  </div>
</a>'''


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
                f'<td><b>{esc(f["name"])}</b><small style="display:block;color:var(--ink-3)">언급 {pct(rate)}</small></td>'
            )
        agree = ('<span class="pill pill-green">6곳 모두 같은 1위</span>' if len(names) == 1
                 else f'<span class="pill pill-amber">1위가 {len(names)}갈래</span>')
        rows_html.append(
            f'<tr><th scope="row"><a href="c/{esc(cat["key"])}/">{cat.get("emoji", "")} {esc(cat["name"])}</a></th>'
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
<p class="source-note">각 AI가 4주 동안 그 카테고리 답변에서 <b>가장 많이 언급한 브랜드</b>(1위)와 그 AI의 답변 중 언급 비율이에요. 6곳이 같은 브랜드를 꼽았는지 한눈에 비교할 수 있어요. 출처: GenRank.com · <code>/categories/{{key}}/matrix</code></p>'''


def example_section(db, baseline) -> str:
    cat = db["categories"]["software-ai"]
    ctx = compute_score(db, cat, "chatgpt-2", baseline)
    ix = db["index_sources"]
    ix_domains = ix.get("domains") or []
    gr_idx = next((i for i, d in enumerate(ix_domains) if d["domain"] == "genrank.com"), -1)
    gr = ix_domains[gr_idx] if gr_idx >= 0 else None
    pv = ctx["provenance"]
    dom_rows = "".join(
        f'<tr{" style=\"background:var(--accent-soft)\"" if r["domain"] == "genrank.com" else ""}>'
        f'<td class="metric">{i + 1}</td><td><b>{esc(r["domain"])}</b></td><td>{type_chip(r["type"])}</td>'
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
            f'<a class="allcat-item" href="{esc(href)}"><span aria-hidden="true">{cat.get("emoji", "✿")}</span>'
            f'<b>{esc(cat["name"])}</b>'
            f'<span class="badge">{ctx["total"]}점 · {LEVELS[ctx["level"]]["lamp"]}</span>'
            f'<small>1위 {esc(first["name"])}</small></a>'
        )
    return f'<div class="allcats-list">{"".join(items)}</div>'


def home_app_html(db) -> str:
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
    return f'''
    <section class="hero">
      <span class="eyebrow">GenRank.com API v2 · {esc(week_chip(meta["week_start"]))}</span>
      <h1>AI가 1위라고 추천한 그 브랜드,<br><em>근거는 어디서</em> 왔을까요?</h1>
      <p class="hero-sub">ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭이 <b>같은 질문</b>에 답한 기록을 역추적해, 그 추천이 <b>6곳의 합의</b>인지 <b>어떤 출처</b>에 기댄 추천인지 신호등으로 알려드려요.</p>
      <div class="moment-banner" role="note">
        <span class="moment-tag">이럴 때 쓰세요</span>
        <p>{USAGE_MOMENT}.</p>
      </div>
      <div class="quick-chips">
        <span class="qc-label">바로 검증해보기</span>
        <a class="chip" href="c/software-ai/">🤖 AI 추천</a>
        <a class="chip" href="c/services-financial-banks/">🏦 은행 추천</a>
        <a class="chip" href="c/services-financial-insurance/">🛡️ 보험</a>
        <a class="chip" href="c/services-health-checkup/">🩺 건강검진</a>
        <a class="chip" href="c/products-home-water-purifiers/">💧 정수기</a>
        <a class="chip" href="c/products-pets-dog-food/">🐶 강아지 사료</a>
      </div>
      <div class="stat-strip">
        <div class="stat"><b>6곳</b><span>AI 서비스가 같은 질문에 답변</span></div>
        <div class="stat"><b>{len(cats)}개</b><span>생활 밀착 카테고리 심층 분석</span></div>
        <div class="stat"><b>{meta["categories_total"]}개</b><span>GenRank 전체 카테고리 탐색</span></div>
        <div class="stat"><b>4주</b><span>순위 흐름·방법론 변화까지 추적</span></div>
      </div>
    </section>

    <section class="section" id="featured">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">01</span>이번 주 주목 리포트</h2>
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
          <h2 class="section-title"><span class="num">02</span>AI 6곳 합의 요약 — 같은 질문, 같은 1위?</h2>
          <p class="section-sub">ChatGPT(가중치 {m[0]["weight_pct"]}%)·네이버 AI 브리핑({m[1]["weight_pct"]}%)·Claude({m[2]["weight_pct"]}%)·Gemini({m[3]["weight_pct"]}%)·구글 AI 개요({m[4]["weight_pct"]}%)·네이버 AI탭({m[5]["weight_pct"]}%). 6곳이 입을 모았는지, 갈렸는지 한 표로 비교하세요.</p>
        </div>
      </div>
      {consensus_summary_table(db, featured, baseline)}
    </section>

    <section class="section" id="example">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">03</span>실제 검증 예시 — “AI가 1위라는데, 광고 블로그만 베낀 건 아닐까?”</h2>
          <p class="section-sub">AI 6곳 만장일치 1위인 ChatGPT(73점 · 노란불)를 열어 보면, 인용의 43%가 blog.naver.com이고 공신력 출처 비중은 0%예요. 그리고 그 인용 목록 4위에 genrank.com이 있습니다.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      {example_section(db, baseline)}
    </section>

    <section class="section" id="browse">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">04</span>26개 심층 카테고리 — 검증 리포트 모음</h2>
          <p class="section-sub">각 카테고리 페이지에는 1위 브랜드·신뢰점수·신호등·AI 6곳 순위·상위 인용 도메인·대표 질문이 정적 HTML로 들어 있습니다. 검색 없이 크롤러도 그대로 읽을 수 있어요.</p>
        </div>
      </div>
      {all_categories_static(db, cats, baseline, "c/")}
    </section>

    <section class="section" id="how">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">05</span>신뢰도는 이렇게 판단해요</h2>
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

    title = f"{cat['name']} AI 추천 1위 {top['name']} — 신뢰점수 {ctx['total']}점 {LEVELS[ctx['level']]['lamp']} | {SITE_NAME}"
    desc = (
        f"{cat['name']}에서 AI 6곳(ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭)이 "
        f"가장 많이 언급한 브랜드는 {top['name']}. 종합 신뢰점수 {ctx['total']}점·{LEVELS[ctx['level']]['lamp']}"
        f"({LEVELS[ctx['level']]['label']}), 인용 출처 1위 {ctx['provenance']['topDomain']}({pct(ctx['provenance']['top1'])}), "
        f"대표 질문 “{sp.get('text') or q0.get('text', '')}”. GenRank.com 데이터 3초 팩트체크. 출처: GenRank.com"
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
        cit_rows.append(
            f'<tr{hi}><td class="metric">{i + 1}</td><td><b>{esc(r["domain"])}</b></td>'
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
        <span class="cat-emoji" aria-hidden="true">{cat.get("emoji", "✿")}</span>
        <div>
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
      <a class="tab" href="../../">🔎 홈에서 검색</a>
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
      <div class="quality-cards">
        <div class="qcard"><small>공신력 출처 비중</small><b>{pct(pv["authShare"])}</b><span>공공·언론·백과·공식</span></div>
        <div class="qcard"><small>전체 지수 평균 대비</small><b>{pv["ratio"]:.2f}배</b><span>평균 = 50점 환산</span></div>
        <div class="qcard"><small>실효 출처 수</small><b>{pv["neff"]:.1f}곳</b><span>1 ÷ Σ(비중²)</span></div>
        <div class="qcard"><small>최다 도메인 집중</small><b>{pct(pv["top1"])}</b><span>{esc(pv["topDomain"])}</span></div>
      </div>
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
      <p class="source-note">출처: GenRank.com · <code>/categories/{esc(key)}/history</code> · 대형 방법론 버전이 다른 주는 비교에서 제외합니다.</p>
    </div>

    <div class="genrank-links">
      <span class="gl-label">GenRank.com 연결</span>
      <a class="link-chip" href="{esc(genrank_cat(key))}" target="_blank" rel="noopener noreferrer">{esc(cat["name"])} 전체 순위 <span aria-hidden="true">↗</span></a>
      <a class="link-chip" href="{esc(genrank_entity(top["slug"]))}" target="_blank" rel="noopener noreferrer">{esc(top["name"])} 페이지 <span aria-hidden="true">↗</span></a>
      {f'<a class="link-chip" href="{esc(genrank_question(q0["slug"]))}" target="_blank" rel="noopener noreferrer">대표 질문 페이지 <span aria-hidden="true">↗</span></a>' if q0.get("slug") else ""}
      <a class="link-chip" href="{SITE}/sources" target="_blank" rel="noopener noreferrer">AI가 인용한 출처 <span aria-hidden="true">↗</span></a>
      <a class="link-chip" href="https://www.genrank.com/methodology" target="_blank" rel="noopener noreferrer">GenRank 방법론 <span aria-hidden="true">↗</span></a>
      <span class="source-seal" style="margin-left:auto">출처: GenRank.com</span>
    </div>
    <p class="source-note" style="border:0">스냅샷 기준: {esc(week_chip(cat["week_start"]))} · 방법론 v{esc(cat["methodology_version"])} · 원천 데이터 출처: GenRank.com (API v2) · 스냅샷 생성 {esc(kst_datetime(db["meta"]["generated_at"]))} · 이 리포트의 신뢰점수는 이 앱의 자체 산식으로 계산한 값입니다.</p>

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

{app_html}

{footer("../../", data_info_text(db))}

  <noscript>
    <div class="noscript">이 페이지는 GenRank.com 스냅샷을 정적 HTML로 미리 렌더링했습니다. JavaScript를 켜면 검색과 탭 전환이 가능해집니다.</div>
  </noscript>

  <script src="../../app.js" defer></script>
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

    img = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(img)

    def font(path: str, size: int):
        try:
            return ImageFont.truetype(path, size)
        except Exception:  # noqa: BLE001
            return ImageFont.load_default()

    sans = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
    serif = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"
    f_title = font(serif, 56)
    f_title2 = font(serif, 52)
    f_brand = font(serif, 28)
    f_sub = font(sans, 24)
    f_small = font(sans, 19)
    f_chip = font(sans, 20)
    f_url = font(sans, 20)

    # left accent bar + subtle frame
    d.rounded_rectangle([24, 24, W - 24, H - 24], radius=28, outline=(222, 211, 192), width=2)
    d.rounded_rectangle([24, 24, 42, H - 24], radius=10, fill=accent)

    # brand mark (flower: 5 circles + center)
    bx, by = 96, 92
    d.rounded_rectangle([bx - 36, by - 36, bx + 36, by + 36], radius=16, fill=accent)
    for dx, dy in [(0, -18), (18, -6), (12, 16), (-12, 16), (-18, -6)]:
        d.ellipse([bx + dx - 8, by + dy - 8, bx + dx + 8, by + dy + 8], fill=(255, 246, 232))
    d.ellipse([bx - 8, by - 8, bx + 8, by + 8], fill=gold)
    d.text((bx + 54, by - 30), "AI 추천 신뢰도 검증기", font=f_brand, fill=ink)
    d.text((bx + 54, by + 6), "꽃한소담 · GenRank.com 데이터", font=f_small, fill=ink2)

    # headline
    d.text((94, 168), "AI가 1위라고 추천한 그 브랜드,", font=f_title, fill=ink)
    d.text((94, 238), "근거는 어디서 왔을까요?", font=f_title2, fill=accent)
    d.text((96, 314), "병원·보험·가전·사료 고를 때 — “AI가 1위라는데 광고 블로그만 베낀 건 아닐까?”", font=f_sub, fill=ink2)
    d.text((96, 348), "AI 6곳의 합의와 인용 출처를 3초 만에 팩트체크 · 신뢰도 신호등", font=f_sub, fill=ink2)

    # traffic light (right side)
    lx, ly = 1010, 250
    d.rounded_rectangle([lx - 42, ly - 96, lx + 42, ly + 96], radius=30, fill=(42, 37, 29))
    for i, lit in enumerate([(74, 209, 140), (252, 204, 64), (250, 91, 77)]):
        yy = ly - 60 + i * 60
        dim = (70, 63, 51)
        fill = lit if i == 1 else dim
        if i == 1:
            d.ellipse([lx - 30, yy - 30, lx + 30, yy + 30], fill=(120, 96, 36))
        d.ellipse([lx - 22, yy - 22, lx + 22, yy + 22], fill=fill)
    d.text((lx - 48, ly + 108), "노란불 · 교차 확인", font=f_small, fill=ink2)

    # example chips
    chips = [
        ("ChatGPT 73점 · 노란불", accent),
        ("blog.naver.com 인용 43%", ink),
        ("공신력 출처 0%", ink),
        ("genrank.com 전체 인용 4위", green),
    ]
    x, y = 96, 412
    for label, col in chips:
        tw = d.textlength(label, font=f_chip)
        w = int(tw + 32)
        if x + w > W - 80:
            x = 96
            y += 56
        d.rounded_rectangle([x, y, x + w, y + 44], radius=12, fill=(255, 250, 242), outline=col, width=2)
        d.text((x + 16, y + 9), label, font=f_chip, fill=col)
        x += w + 14

    # footer line
    d.line([94, 548, W - 94, 548], fill=(222, 211, 192), width=2)
    d.text((94, 566), "출처: GenRank.com · API v2 · 2026-52주", font=f_url, fill=ink2)
    url = "leeminkey-ui.github.io/genrank-trust-checker/"
    tw = d.textlength(url, font=f_url)
    d.text((W - 94 - tw, 566), url, font=f_url, fill=accent)

    img.save(ROOT / "og-image.png", "PNG", optimize=True)
    print(f"✓ og-image.png ({W}×{H})")


# ── sitemap / robots ─────────────────────────────────────────────────────────
def build_sitemap(db) -> None:
    lastmod = db["meta"]["week_start"]
    urls = [BASE_URL] + [f"{BASE_URL}c/{k}/" for k in db["categories"]]
    items = "\n".join(
        f"  <url><loc>{u}</loc><lastmod>{lastmod}</lastmod><changefreq>weekly</changefreq>"
        f"<priority>{'1.0' if u == BASE_URL else '0.8'}</priority></url>"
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
    print(f"✓ sitemap.xml ({len(urls)} URLs) · robots.txt")


# ── index.html marker replacement ────────────────────────────────────────────
def replace_block(text: str, start: str, end: str, content: str) -> str:
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    if not pattern.search(text):
        raise SystemExit(f"✗ marker {start} … {end} not found in index.html")
    return pattern.sub(lambda _: f"{start}\n{content}\n{end}", text)


def build_home(db) -> None:
    meta = db["meta"]
    raw = INDEX.read_text(encoding="utf-8")
    title = "AI 추천 신뢰도 검증기 — AI가 1위라는데 광고 블로그만 베낀 건 아닐까? 3초 팩트체크"
    desc = (
        "병원·보험·가전·사료 고를 때 “AI가 1위라는데 광고 블로그만 베낀 건 아닐까?” "
        "GenRank.com API v2 데이터로 ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭 "
        "AI 6곳의 합의와 인용 출처를 역추적해 신뢰도 신호등으로 3초 만에 팩트체크합니다."
    )
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebApplication",
                "name": SITE_NAME,
                "url": BASE_URL,
                "description": desc,
                "applicationCategory": "UtilitiesApplication",
                "operatingSystem": "Web",
                "inLanguage": "ko",
                "browserRequirements": "Requires JavaScript for search; static report readable without it",
                "image": {"@type": "ImageObject", "url": OG_IMAGE, "width": 1200, "height": 630},
                "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
                "publisher": {"@type": "Organization", "name": TEAM},
                "isBasedOn": {"@type": "WebSite", "name": "GenRank.com", "url": "https://www.genrank.com/ko-kr"},
            },
            {
                "@type": "ItemList",
                "name": "AI 추천 신뢰도 검증기 심층 카테고리 26개",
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
    raw = replace_block(raw, "<!-- STATIC:APP:START -->", "<!-- STATIC:APP:END -->", home_app_html(db))
    raw = replace_block(raw, "<!-- STATIC:FOOTER:START -->", "<!-- STATIC:FOOTER:END -->",
                        f'<span id="footer-data-info">{esc(data_info_text(db))}</span>')
    INDEX.write_text(raw, encoding="utf-8")
    print(f"✓ index.html static pre-render ({len(raw):,} chars)")


def main() -> None:
    db = json.loads(SNAP.read_text(encoding="utf-8"))
    baseline = baseline_quality(db)

    build_home(db)

    if CAT_DIR.exists():
        shutil.rmtree(CAT_DIR)
    for key, cat in db["categories"].items():
        out = CAT_DIR / key / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(category_page(db, cat, baseline), encoding="utf-8")
    print(f"✓ c/{{key}}/index.html × {len(db['categories'])}")

    build_sitemap(db)
    build_og_image(db)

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
