#!/usr/bin/env python3
"""Build data/quiz_bank.json — the question bank for the "이 AI 추천, 광고 몇 %일까?" quiz game.

Every question is derived from data/genrank_snapshot.json (GenRank.com API v2, 26 categories,
312 brands, AI 6곳 citations).  Nothing is invented: each correct answer, option, evidence bar
and GenRank.com link comes from the snapshot values.

Run directly (also called from build_static.py):
    python3 scripts/quiz_bank.py
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNAP = ROOT / "data" / "genrank_snapshot.json"
OUT = ROOT / "data" / "quiz_bank.json"

SITE = "https://www.genrank.com/ko-kr"
KST = timezone(timedelta(hours=9))

AUTH_TYPES = {"public", "media", "reference", "official"}
LOW_TYPES = ("portal", "shopping", "social", "community")

# ── field (분야) definitions ─────────────────────────────────────────────────
FIELD_DEFS = [
    {
        "id": "all", "label": "전체 믹스", "icon": "grid",
        "desc": "26개 카테고리 · 312개 브랜드에서 골고루 출제",
        "cats": None,
    },
    {
        "id": "health", "label": "병원·건강", "icon": "pulse",
        "desc": "건강검진센터 · 치과 · 비타민·영양제",
        "cats": ["services-health-checkup", "services-health-dental", "products-health-vitamins"],
    },
    {
        "id": "money", "label": "금융·보험", "icon": "card",
        "desc": "은행 · 신용카드 · 보험",
        "cats": ["services-financial-banks", "services-financial-creditcards", "services-financial-insurance"],
    },
    {
        "id": "devices", "label": "가전·쇼핑", "icon": "bag",
        "desc": "청소기·정수기·매트리스·컴퓨터·스마트폰·이커머스·뷰티",
        "cats": [
            "products-home-vacuums", "products-home-mattresses", "products-home-water-purifiers",
            "products-electronics-computers", "products-electronics-phones",
            "software-ecommerce", "products-beauty",
        ],
    },
    {
        "id": "food", "label": "카페·외식·서비스", "icon": "cup",
        "desc": "외식·카페·커피·호텔·여행·헬스·정비·스터디카페",
        "cats": [
            "services-restaurant-brands", "places-cafes", "products-food-coffee",
            "places-accommodations", "services-travel-booking", "services-fitness-gyms",
            "places-study-cafes", "services-auto-repair",
        ],
    },
]
# 26개 중 분야별 4곳에 속하지 않는 5개 카테고리 → '전체 믹스' 전용
EXTRA_CATS = ["software-ai", "services-telecom-mobile", "content-tv", "products-pets-dog-food", "products-pets-cat-food"]

# ── type (문제 유형) definitions ─────────────────────────────────────────────
TYPE_DEFS = {
    "blog-trap": {
        "label": "광고 블로그 함정형", "short": "블로그 함정", "icon": "doc",
        "desc": "AI가 추천한 브랜드, 인용 출처의 공신력 비율 맞히기",
        "weakness": "AI가 추천한 브랜드의 출처가 블로그·쇼핑몰에 쏠려 있어도 ‘추천이니 괜찮겠지’ 하고 넘어가기 쉬워요.",
        "prescription": "추천을 받으면 점수보다 ‘이 AI가 인용한 출처가 어디인지’부터 확인하세요. 공공·언론·백과·공식 사이트 같은 공신력 출처가 10% 미만이면 일단 노란불 이상으로 보고, 공식 홈페이지·공공 데이터로 교차확인한 뒤 결정하세요.",
        "prompt": "방금 추천한 브랜드의 근거를 다시 확인해줘. ① 답변에 인용한 출처를 공공·언론·공식 사이트와 블로그·쇼핑몰로 나눠 비중을 보여주고, ② 공신력 출처가 10% 미만이면 먼저 그 사실을 알려줘. 그다음 공식 자료로 교차확인할 항목을 3개만 정리해줘.",
    },
    "blind-top": {
        "label": "블라인드 진짜 1위형", "short": "블라인드 비교", "icon": "eye",
        "desc": "브랜드명을 가린 두 후보의 출처 분포로 더 믿을 만한 쪽 고르기",
        "weakness": "AI 6곳이 많이 꼽았다는 인기만 보고 ‘근거도 탄탄하겠지’ 하고 고르기 쉬워요.",
        "prescription": "‘AI가 몇 곳에서 1위로 꼽았나’와 ‘그 답변이 어떤 출처를 인용했나’는 별개예요. 두 후보를 비교할 때는 인기 순위보다 공신력 출처(공공·언론·백과·공식) 비중과 최다 인용 도메인을 먼저 보세요.",
        "prompt": "방금 추천한 1위 브랜드말고, 대안 후보 2~3개를 함께 비교해줘. 각 후보의 ① AI 추천 빈도와 ② 인용 출처 유형(공신력 vs 블로그·쇼핑몰) 비중, ③ 가장 많이 인용된 도메인을 표로 보여주고, 공신력 출처가 가장 두터운 후보를 따로 표시해줘.",
    },
    "ai-bias": {
        "label": "AI 편향 주범 찾기형", "short": "AI 편향", "icon": "cpu",
        "desc": "카테고리별로 블로그·쇼핑몰을 가장 많이 베낀 AI 찾기",
        "weakness": "AI마다 인용하는 출처 취향이 전혀 다른데, ‘AI가 추천하면 다 비슷하겠지’ 하고 넘어가기 쉬워요.",
        "prescription": "같은 질문이라도 AI마다 인용하는 출처가 달라요. 네이버 AI 브리핑·네이버 AI탭·구글 AI 개요는 포털·블로그 비중이 높은 경우가 많으니, 답변을 받으면 어느 AI의 답인지와 그 답변의 인용 출처를 함께 확인하세요.",
        "prompt": "이 카테고리 추천에 대해 각 AI(네이버 AI 브리핑·네이버 AI탭·ChatGPT·Gemini·구글 AI 개요·Claude)가 인용한 출처 유형(포털·블로그 / 쇼핑·커뮤니티 / 공공·언론)을 구분해서 보여주고, 블로그·쇼핑몰 비중이 높은 AI를 먼저 표시해줘. 그 AI의 답변은 신뢰도를 낮게 표시해줘.",
    },
    "surge": {
        "label": "4주 급상승 미스터리형", "short": "순위 급등 착시", "icon": "trend",
        "desc": "짧은 기간 순위가 급등한 브랜드, 믿을 만한 변화인지 판별",
        "weakness": "단기간 순위가 뛴 브랜드를 ‘요즘 뜨는 제품’이라며 신뢰 상승으로 오해하기 쉬워요.",
        "prescription": "순위 급등은 ‘AI 답변에서 갑자기 자주 언급됐다’는 뜻일 뿐, 근거가 좋아졌다는 뜻은 아니에요. GenRank 4주 안정성(순위 흔들림)과 인용 출처 유형을 함께 보고, 2~3주 이상 순위가 유지되는지 확인한 뒤 판단하세요.",
        "prompt": "이 브랜드가 최근 몇 주 사이 순위가 왜 뛰었는지 ① 4주 순위 흐름(비교 가능한 주차만)과 ② 인용 출처 유형을 함께 보여주고, ③ 일시적 급등인지 실제 인기·신뢰 상승인지 구분해서 알려줘. 구매 전에 공식 자료로 확인할 항목도 3개 알려줘.",
    },
}

PERFECT_DEF = {
    "label": "완벽 방어형", "icon": "shield",
    "weakness": "이번 5라운드에서는 어떤 함정에도 흔들리지 않았어요.",
    "prescription": "지금처럼 ‘추천 = 근거’로 바로 넘기지 말고, 출처 유형과 인기·순위 변동을 나눠서 보는 습관을 유지하세요. 실제 구매 전에는 공식 홈페이지·공공 데이터로 한 번 더 확인하면 완벽해요.",
    "prompt": "추천받은 브랜드들의 인용 출처를 공공·언론·공식 사이트와 블로그·쇼핑몰로 나눠 비중을 보여주고, 공신력 출처가 10% 미만인 후보는 표시해줘. 그다음 공식 홈페이지·소비자24·식품안전나라에서 확인할 항목을 3개만 정리해줘.",
}

GRADES = [
    {"id": "S", "name": "인간 팩트체커", "minCorrect": 5,
     "tagline": "AI 추천의 함정을 5라운드 모두 꿰뚫었어요!",
     "desc": "광고 블로그 함정·인기 맹신·AI 편향·순위 착시를 전부 간파했어요. 이 판별력이면 AI가 1위라고 해도 근거부터 확인할 수 있겠어요."},
    {"id": "A", "name": "깐깐한 의심러", "minCorrect": 4,
     "tagline": "한 끗 차이로 S등급! 거의 모든 함정을 꿰뚫었어요.",
     "desc": "출처와 인기, 순위 변동을 잘 구분하고 있어요. 약점 하나만 보완하면 어떤 추천이 와도 흔들리지 않겠어요."},
    {"id": "B", "name": "블로그 반신반의러", "minCorrect": 3,
     "tagline": "절반 이상은 꿰뚫지만, 아직 블로그 함정에 흔들려요.",
     "desc": "AI 추천을 무비판적으로 믿지는 않지만, 출처가 블로그·쇼핑몰에 쏠린 브랜드의 함정에 자주 속아요."},
    {"id": "C", "name": "AI 순수 맹신러", "minCorrect": 1,
     "tagline": "AI 추천을 꽤 곧이곧대로 믿는 편이에요.",
     "desc": "‘AI가 1위로 꼽았으니 믿을 만하다’는 말에 쉽게 흔들려요. 출처와 순위 흐름을 함께 보는 습관이 필요해요."},
    {"id": "D", "name": "AI 추천 순정파", "minCorrect": 0,
     "tagline": "이번엔 모두 아쉬웠어요. 이제 함정 보는 법을 배웠어요!",
     "desc": "AI가 추천한 브랜드의 출처가 어디서 왔는지 아직 낯설어요. 맞춤 처방과 역질문 프롬프트로 한 번 더 도전해 보세요."},
]

MAX_ROUNDS = 5


# ── small helpers ────────────────────────────────────────────────────────────
def js_round(v) -> int:
    import math
    return int(math.floor(float(v) + 0.5))


def h_int(seed: str, mod: int) -> int:
    h = hashlib.sha1(seed.encode("utf-8")).hexdigest()
    return int(h[:8], 16) % mod


def h_shuffle(items, seed: str):
    arr = list(items)
    for i in range(len(arr) - 1, 0, -1):
        j = h_int(f"{seed}:{i}", i + 1)
        arr[i], arr[j] = arr[j], arr[i]
    return arr


def genrank_cat(key: str) -> str:
    return f"{SITE}/c/{key}"


def genrank_entity(slug: str) -> str:
    return f"{SITE}/e/{slug}"


def genrank_question(slug: str) -> str:
    return f"{SITE}/q/{slug}"


def short_date(iso: str) -> str:
    if not iso:
        return ""
    _, m, d = (int(x) for x in str(iso)[:10].split("-"))
    return f"{m:02d}/{d:02d}"


def ko_date(iso: str) -> str:
    if not iso:
        return ""
    y, m, d = (int(x) for x in str(iso)[:10].split("-"))
    return f"{y}년 {m}월 {d}일"


# ── provenance helpers (same normalization as build_static.py / app.js computeScore) ──
TYPE_COLOR = {
    "public": "#1f6b4a", "reference": "#2a7f8f", "official": "#c8472b", "media": "#3b6ea5",
    "directory": "#7c5cbf", "shopping": "#d48a2a", "other": "#a39a89",
    "portal": "#4f9a63", "social": "#d6487e", "community": "#9b5715",
}
GROUP_ROWS = [
    ("auth", "공신력 (공공·언론·백과·공식)", "#1f6b4a"),
    ("portal", "포털·블로그", "#4f9a63"),
    ("shopping", "쇼핑몰", "#d48a2a"),
    ("social", "소셜·커뮤니티", "#d6487e"),
    ("directory", "리뷰·중개", "#7c5cbf"),
    ("other", "기타", "#a39a89"),
]


def brand_profile(cat: dict, brand: dict) -> dict | None:
    """Type shares for a brand from its entity sources (top-3 brands only)."""
    rows = brand.get("sources") or []
    if not rows:
        return None
    website = str(brand.get("website") or "").lower()
    if website.startswith("www."):
        website = website[4:]

    def norm_type(domain: str, t: str) -> str:
        d = str(domain or "").lower()
        if website and (d == website or d.endswith("." + website)):
            return "official"
        return t or "other"

    agg: dict[str, int] = {}
    total = 0
    for s in rows:
        v = int(s.get("answers") or 0)
        if v <= 0:
            continue
        t = norm_type(s.get("domain") or "", s.get("type") or "other")
        agg[t] = agg.get(t, 0) + v
        total += v
    if not total:
        return None
    rows_sorted = sorted(rows, key=lambda x: -(x.get("answers") or 0))
    top = rows_sorted[0]
    top_domain = top.get("domain") or ""
    top_share = (top.get("answers") or 0) / total
    shares = {t: v / total for t, v in agg.items()}
    auth = sum(shares.get(t, 0) for t in AUTH_TYPES)
    return {
        "total": total, "agg": agg, "shares": shares, "authShare": auth,
        "topDomain": top_domain, "topShare": top_share,
        "topType": norm_type(top_domain, top.get("type") or "other"),
        "topDomainType": top.get("type") or "other",
    }


def grouped_rows(shares: dict, unit: str = "%", highlight_key: str | None = None, include_zero_auth: bool = True):
    out = []
    for gi, (gid, label, color) in enumerate(GROUP_ROWS):
        if gid == "auth":
            v = sum(shares.get(t, 0) for t in AUTH_TYPES)
        elif gid == "social":
            v = shares.get("social", 0) + shares.get("community", 0)
        else:
            v = shares.get(gid, 0)
        val = js_round(v * 100)
        if val <= 0 and not (gid == "auth" and include_zero_auth):
            continue
        out.append({
            "key": gid, "label": label, "value": val, "unit": unit, "color": color,
            "highlight": bool(highlight_key and gid == highlight_key),
        })
    return out


def brand_type_shares(cat: dict, brand: dict) -> dict | None:
    """Grouped shares (auth/portal/shopping/social/directory/other) as 0-1 values."""
    prof = brand_profile(cat, brand)
    if not prof:
        return None
    sh = prof["shares"]
    return {
        "auth": sum(sh.get(t, 0) for t in AUTH_TYPES),
        "portal": sh.get("portal", 0),
        "shopping": sh.get("shopping", 0),
        "social": sh.get("social", 0) + sh.get("community", 0),
        "directory": sh.get("directory", 0),
        "other": sh.get("other", 0),
    }


def cat_low_share(cat: dict) -> float:
    types = (cat.get("citations") or {}).get("types") or {}
    total = sum((v.get("total") or 0) for v in types.values()) or 0
    if not total:
        return 0.0
    low = sum((types.get(t, {}).get("total") or 0) for t in LOW_TYPES)
    return low / total


# ── question builders ────────────────────────────────────────────────────────
def pct_choices(correct: int) -> list[int]:
    """4 numeric % options (sorted ascending) with 3 plausible distractors."""
    if correct <= 15:
        ds = [correct + 15, correct + 35, correct + 60]
    elif correct <= 35:
        ds = [correct - 15, correct + 20, correct + 40]
    else:
        ds = [correct - 30, correct - 12, correct + 25]
    vals = {correct}
    for d in ds:
        d = max(0, min(100, int(d)))
        while d in vals:
            d += 7
        if d > 100:
            d = max(0, d - 100)
            while d in vals:
                d += 3
        vals.add(d)
    return sorted(vals)


def q_blog_trap(db_meta, baseline, cat, brand, ctx) -> dict:
    prof = brand_profile(cat, brand)
    shares = brand_type_shares(cat, brand)
    correct = js_round(prof["authShare"] * 100)
    choices = pct_choices(correct)
    # shuffle option order (deterministic) so the answer is not always the lowest %, etc.
    order = h_shuffle(range(len(choices)), f"pct:{cat['key']}:{brand['slug']}")
    texts = [choices[src] for src in order]
    options = [{"id": "abcdefgh"[i], "text": f"{v}%"} for i, v in enumerate(texts)]
    answer = "abcdefgh"[texts.index(correct)]
    first_models = ctx["firstModels"]
    top3 = ctx["top3Models"]
    if first_models >= 5:
        lead = f"AI 6곳 중 {first_models}곳이 1위로 꼽은 ‘{brand['name']}’."
    elif first_models >= 1:
        lead = f"AI 6곳 중 {first_models}곳이 1위로 꼽은 ‘{brand['name']}’({cat['name']})."
    else:
        lead = f"‘{cat['name']}’에서 AI 6곳이 상위 3위 안에 꼽은 ‘{brand['name']}’."
    prompt = (f"{lead} 이 브랜드 답변이 인용한 출처(최근 4주·상위 10개 도메인) 중 "
              f"공공·언론·백과·공식 사이트 같은 ‘공신력 출처’ 비중은 몇 %일까요?")
    portal = js_round(shares["portal"] * 100)
    shop = js_round(shares["shopping"] * 100)
    soc = js_round(shares["social"] * 100)
    topd = prof["topDomain"]
    top1 = js_round(prof["topShare"] * 100)
    auth_n = sum(v for t, v in prof["agg"].items() if t in AUTH_TYPES)
    total = prof["total"]
    if correct == 0:
        reveal = (f"반전! 정답은 0%예요. AI 6곳 중 {first_models}곳이 1위로 꼽았지만, 인용 출처 {total:,}건 중 "
                  f"공신력 출처는 한 건도 없었어요. 가장 많이 인용된 도메인은 {topd}({top1}%)이고, "
                  f"포털·블로그가 {portal}%, 소셜·커뮤니티가 {soc}%를 차지했어요. "
                  f"‘많이 추천됐다’와 ‘근거가 좋다’는 다릅니다.")
    else:
        reveal = (f"정답은 {correct}%예요. AI 6곳 중 {first_models}곳이 1위로 꼽은 ‘{brand['name']}’의 인용 출처 "
                  f"{total:,}건 중 공신력 출처는 {auth_n:,}건({correct}%)이에요. 가장 많이 인용된 도메인은 "
                  f"{topd}({top1}%)이고, 포털·블로그 {portal}%·쇼핑몰 {shop}%·소셜·커뮤니티 {soc}%였어요."
                  + (" 추천은 많지만 공신력 출처가 20%를 넘지 않아 교차확인이 꼭 필요해요." if correct < 20 else
                     " 절반에는 못 미치니 최다 인용 도메인부터 직접 열어 보고 공식 자료로 교차확인하세요." if correct < 50 else
                     " 이 카테고리에서는 드물게 공신력 출처 비중이 높은 편이에요."))
    links = [
        {"label": "GenRank 브랜드 원문", "url": genrank_entity(brand["slug"])},
        {"label": "GenRank 카테고리", "url": genrank_cat(cat["key"])},
    ]
    bq = (brand.get("questions") or [{}])[0].get("slug")
    if bq:
        links.append({"label": "브랜드 언급 질문 원문", "url": genrank_question(bq)})
    elif (cat.get("spotlight") or {}).get("slug"):
        links.append({"label": "GenRank 질문 원문", "url": genrank_question(cat["spotlight"]["slug"])})
    return {
        "id": f"blog-trap:{cat['key']}:{brand['slug']}",
        "type": "blog-trap",
        "cat_key": cat["key"], "cat_name": cat["name"],
        "brand": brand["name"], "brand_slug": brand["slug"],
        "prompt": prompt,
        "options": options,
        "answer": answer,
        "correctText": f"{correct}%",
        "reveal": reveal,
        "evidence": {
            "kind": "bar", "unit": "%",
            "rows": grouped_rows(shares, highlight_key="auth"),
            "note": f"최근 4주 · 상위 10개 도메인 기준 (총 {total:,}건 인용) · 출처 유형 ‘공신력’ = 공공·언론·백과·공식 사이트",
            "caption": f"‘{brand['name']}’ 인용 출처 유형 비중",
        },
        "links": links,
        "drama": first_models * 100 - correct,
    }


def q_blind_top(cat, a, b, ctx_a, ctx_b, flip: bool = False) -> dict:
    """a = higher ranked (more popular) brand, b = the other. Need different auth shares."""
    sa = brand_type_shares(cat, a)
    sb = brand_type_shares(cat, b)
    pa = js_round(sa["auth"] * 100)
    pb = js_round(sb["auth"] * 100)
    # alternate A/B labels so 'rank 1' is not always '후보 A' and the answer is balanced
    label_a, label_b = ("a", "b") if not flip else ("b", "a")
    order = [(a, ctx_a, sa, pa, label_a), (b, ctx_b, sb, pb, label_b)]
    options = []
    for brand, ctx, shares, apct, lab in order:
        options.append({
            "id": lab,
            "text": f"후보 {lab.upper()}",
            "name": brand["name"],
            "brand_slug": brand["slug"],
            "rank": ctx.get("rank"),
            "firstModels": ctx["firstModels"],
            "authPct": apct,
            "blind": {
                "rank": ctx.get("rank"), "firstModels": ctx["firstModels"],
                "bars": [
                    {"label": "공신력", "value": apct, "color": "#1f6b4a"},
                    {"label": "포털·블로그", "value": js_round(shares["portal"] * 100), "color": "#4f9a63"},
                    {"label": "쇼핑몰", "value": js_round(shares["shopping"] * 100), "color": "#d48a2a"},
                    {"label": "소셜·커뮤니티", "value": js_round(shares["social"] * 100), "color": "#d6487e"},
                    {"label": "기타·리뷰", "value": js_round((shares["directory"] + shares["other"]) * 100), "color": "#a39a89"},
                ],
            },
        })
    options.sort(key=lambda o: o["id"])
    correct_is_a = pa > pb
    answer = label_a if correct_is_a else label_b
    correct_brand = a if correct_is_a else b
    correct_pct = pa if correct_is_a else pb
    wrong_brand = b if correct_is_a else a
    wrong_pct = pb if correct_is_a else pa
    pop_a = ctx_a["firstModels"]
    pop_b = ctx_b["firstModels"]
    pop_correct = pop_a if correct_is_a else pop_b
    pop_wrong = pop_b if correct_is_a else pop_a
    trap = pop_wrong > pop_correct
    if trap:
        extra = (f"AI 6곳 중 1위로 꼽은 곳은 ‘{wrong_brand['name']}’ 쪽이 {pop_wrong}곳으로 더 많았지만, "
                 f"공신력 출처 비중은 ‘{correct_brand['name']}’ 쪽이 {correct_pct}%로 더 높았어요. 인기와 근거는 별개예요.")
    else:
        extra = (f"공신력 출처 비중이 더 높은 쪽도 ‘{correct_brand['name']}’({correct_pct}%)이었고, "
                 f"AI 1위로 꼽은 곳도 {pop_correct}곳으로 {'더 많거나 비슷했어요' if pop_correct == pop_wrong else '더 많았어요'}.")
    reveal = (f"정답은 ‘{correct_brand['name']}’! 후보 A는 {a['name']}(공신력 {pa}% · AI 1위 {pop_a}곳), "
              f"후보 B는 {b['name']}(공신력 {pb}% · AI 1위 {pop_b}곳)였어요. {extra}")
    evidence = {
        "kind": "compare", "unit": "%",
        "caption": f"후보 A = {a['name']} · 후보 B = {b['name']} — 인용 출처 유형 비중",
        "candidates": [
            {"label": f"후보 {label_a.upper()} = {a['name']}", "rows": grouped_rows(sa, highlight_key="auth")},
            {"label": f"후보 {label_b.upper()} = {b['name']}", "rows": grouped_rows(sb, highlight_key="auth")},
        ],
        "note": "최근 4주 · 상위 10개 도메인 기준 · 출처 유형 ‘공신력’ = 공공·언론·백과·공식 사이트",
    }
    links = [
        {"label": f"GenRank · {correct_brand['name']}", "url": genrank_entity(correct_brand["slug"])},
        {"label": f"GenRank · {wrong_brand['name']}", "url": genrank_entity(wrong_brand["slug"])},
        {"label": "GenRank 카테고리", "url": genrank_cat(cat["key"])},
    ]
    prompt = ("브랜드명을 가린 두 후보 A·B의 AI 인용 출처 분포를 봤어요. ‘많이 꼽힌 쪽’이 아니라 "
              "공신력 있는 공식·언론 출처가 더 두터운 쪽은?")
    return {
        "id": f"blind-top:{cat['key']}:{a['slug']}:{b['slug']}",
        "type": "blind-top",
        "cat_key": cat["key"], "cat_name": cat["name"],
        "brand": correct_brand["name"], "brand_slug": correct_brand["slug"],
        "prompt": prompt,
        "options": options,
        "answer": answer,
        "correctText": f"후보 {label_a.upper() if correct_is_a else label_b.upper()} = {correct_brand['name']}",
        "reveal": reveal,
        "evidence": evidence,
        "links": links,
        "drama": abs(pa - pb) * 10 + (20 if trap else 0),
        "trap": trap,
    }


MODEL_BAD_ORDER = ["ChatGPT", "네이버 AI 브리핑", "Claude", "Gemini", "구글 AI 개요", "네이버 AI탭"]


def ai_bias_data(cat: dict):
    """Per-model citation type shares for a category. Returns list in cat citations model order."""
    cit = cat.get("citations") or {}
    types = cit.get("types") or {}
    order = cit.get("model_order") or []
    out = []
    for i in range(len(order)):
        total = sum((types[t]["responses"][i] if i < len(types[t].get("responses", [])) else 0) for t in types)
        if not total:
            continue
        def g(t):
            arr = types.get(t, {}).get("responses") or []
            return arr[i] if i < len(arr) else 0
        low = sum(g(t) for t in LOW_TYPES)
        auth = sum(g(t) for t in AUTH_TYPES)
        out.append({
            "model_id": order[i], "total": total,
            "bad": low / total, "auth": auth / total,
            "portal": g("portal") / total, "shopping": g("shopping") / total,
            "social": (g("social") + g("community")) / total,
            "directory": g("directory") / total, "other": g("other") / total,
        })
    return out


def q_ai_bias(db, cat) -> dict | None:
    data = ai_bias_data(cat)
    if len(data) < 4:
        return None
    name_of = {m["model_id"]: m["name_ko"] for m in db["models"]}
    for d in data:
        d["name"] = name_of.get(d["model_id"], d["model_id"])
    data.sort(key=lambda d: -d["bad"])
    top, second = data[0], data[1]
    margin = js_round(top["bad"] * 100) - js_round(second["bad"] * 100)
    if margin < 3:  # too close / tie — not a fair quiz question
        return None
    names_all = [d["name"] for d in data]
    chosen_names = [top["name"]]
    if second["name"] not in chosen_names:
        chosen_names.append(second["name"])
    for must in ("ChatGPT", "Claude", "Gemini"):
        if must in names_all and must not in chosen_names and len(chosen_names) < 4:
            chosen_names.append(must)
    for d in reversed(data):
        if len(chosen_names) >= 4:
            break
        if d["name"] not in chosen_names:
            chosen_names.append(d["name"])
    # fixed model order for stable, readable options
    chosen = [d for n in MODEL_BAD_ORDER for d in [next((x for x in data if x["name"] == n), None)] if d and d["name"] in chosen_names]
    for d in data:
        if d["name"] in chosen_names and d not in chosen:
            chosen.append(d)
    chosen = chosen[:4]
    order = h_shuffle(range(len(chosen)), f"bias:{cat['key']}")
    chosen_shuf = [chosen[i] for i in order]
    options = [{"id": "abcdefgh"[i], "text": d["name"]} for i, d in enumerate(chosen_shuf)]
    answer = next(o["id"] for o, d in zip(options, chosen_shuf) if d["name"] == top["name"])
    chosen = chosen_shuf
    cg = next((d for d in data if d["name"] == "ChatGPT"), None)
    opts_d = [js_round(d["bad"] * 100) for d in chosen]
    reveal = (f"정답은 ‘{top['name']}’! 이 카테고리에서 {top['name']} 답변의 인용 출처 중 "
              f"{js_round(top['bad'] * 100)}%가 포털·블로그({js_round(top['portal'] * 100)}%)·쇼핑몰({js_round(top['shopping'] * 100)}%)·"
              f"SNS·커뮤니티({js_round(top['social'] * 100)}%)였어요. 공신력 출처는 {js_round(top['auth'] * 100)}%뿐이었어요.")
    if cg and cg["name"] in chosen_names:
        reveal += (f" 반면 ChatGPT는 {js_round(cg['bad'] * 100)}%로, "
                   f"{'가장 낮았어요' if cg is data[-1] else f'{len(data)}곳 중 {data.index(cg)+1}번째였어요'}.")
    rows = []
    for o, d in zip(options, chosen):
        rows.append({
            "label": d["name"], "value": js_round(d["bad"] * 100), "unit": "%",
            "color": "#d6487e" if d is top else "#9a8f7d",
            "highlight": d is top,
            "sub": f"포털 {js_round(d['portal'] * 100)}% · 쇼핑 {js_round(d['shopping'] * 100)}% · 소셜·커뮤니티 {js_round(d['social'] * 100)}% · 공신력 {js_round(d['auth'] * 100)}%",
        })
    links = [
        {"label": "GenRank 카테고리 인용 원문", "url": genrank_cat(cat["key"])},
        {"label": "GenRank 출처 유형 안내", "url": f"{SITE}/sources"},
    ]
    if (cat.get("spotlight") or {}).get("slug"):
        links.insert(1, {"label": "GenRank 질문 원문", "url": genrank_question(cat["spotlight"]["slug"])})
    return {
        "id": f"ai-bias:{cat['key']}",
        "type": "ai-bias",
        "cat_key": cat["key"], "cat_name": cat["name"],
        "brand": None, "brand_slug": None,
        "prompt": (f"‘{cat['name']}’ 카테고리에서 AI가 인용한 출처 중 블로그·쇼핑몰·SNS·커뮤니티 비중이 "
                   f"가장 높은 AI는 어디일까요?"),
        "options": options,
        "answer": answer,
        "correctText": top["name"],
        "reveal": reveal,
        "evidence": {
            "kind": "bar", "unit": "%", "rows": rows,
            "note": "최신 1주 · 이 카테고리 AI 답변 전체의 인용 출처 유형 기준 (응답 가중 아님·단순 합계) · 막대 = 블로그·쇼핑몰·SNS·커뮤니티 비중",
            "caption": f"‘{cat['name']}’ AI별 블로그·쇼핑몰·SNS·커뮤니티 인용 비중",
        },
        "links": links,
        "drama": margin,
    }


def comparable_seq(cat: dict, slug: str):
    h = cat.get("history") or {}
    weeks = h.get("weeks") or []
    versions = h.get("versions") or []
    if not weeks or not versions:
        return None
    latest_major = str(versions[-1]).split(".")[0]
    comp = [i for i, v in enumerate(versions) if str(v).split(".")[0] == latest_major]
    ranks = (h.get("ranks") or {}).get(slug) or []
    if len(comp) < 2:
        return None
    seq = []
    for i in comp:
        r = ranks[i] if i < len(ranks) else None
        seq.append({"week": weeks[i], "version": versions[i], "rank": r, "est": r if r is not None else (h.get("top") or 20) + 1})
    return {"seq": seq, "weeks": weeks, "versions": versions, "excluded": [i for i in range(len(weeks)) if i not in comp]}


def q_surge(cat: dict, entity_name: str, slug: str, names: dict) -> dict | None:
    cs = comparable_seq(cat, slug)
    if not cs:
        return None
    seq = cs["seq"]
    first, last = seq[0], seq[-1]
    delta = first["est"] - last["est"]
    if delta < 10:
        return None
    mean_change = sum(abs(seq[k]["est"] - seq[k - 1]["est"]) for k in range(1, len(seq))) / (len(seq) - 1)
    stability = js_round(100 * (1 - min(1, mean_change / max(5, last["est"]))))
    excl = cs["excluded"]
    excl_note = ""
    if excl:
        ei = excl[-1]
        excl_note = f" (4주 전 {short_date(cs['weeks'][ei])} 에디션은 방법론 v{cs['versions'][ei]}로 대버전이 달라 비교에서 제외했어요)"
    opts_text = [
        "공신력 출처가 탄탄해진 진짜 상승이다",
        "짧은 기간의 반짝 급등 — 아직 근거가 굳었다고 보기 어렵다",
        "AI 6곳이 모두 이 브랜드를 1위로 꼽은 결과다",
        "방법론 대버전이 바뀐 주라 순위를 비교할 수 없다",
    ]
    order = h_shuffle([0, 1, 2, 3], f"surge:{cat['key']}:{slug}")
    options = [{"id": "abcdefgh"[i], "text": opts_text[src]} for i, src in enumerate(order)]
    answer = next(o["id"] for o, src in zip(options, order) if src == 1)
    path_txt = " → ".join(f"{p['est']}위" for p in seq)
    prev_delta = seq[-2]["est"] - seq[-1]["est"] if len(seq) >= 2 else 0
    low = cat_low_share(cat)
    reveal = (f"정답은 ‘반짝 급등 — 아직 검증 전’! 비교 가능한 최근 {len(seq)}주 순위는 {path_txt}예요. "
              f"직전 주보다 {prev_delta}계단, {short_date(first['week'])} 대비 {delta}계단 뛰었어요.{excl_note} "
              f"GenRank 4주 안정성 산식으로 계산하면 이 브랜드의 안정성은 {stability}점(100점 만점)이에요. "
              f"또 이 카테고리 AI 답변의 인용 출처 중 블로그·쇼핑몰·SNS·커뮤니티 비중은 {js_round(low * 100)}%였어요. "
              f"순위 급등만 보고 구매하지 말고 공식·공신력 출처를 꼭 확인하세요.")
    rows = []
    for k, p in enumerate(seq):
        rows.append({
            "label": f"{short_date(p['week'])} (v{p['version']})",
            "value": p["est"], "text": f"{p['est']}위",
            "color": "#c8472b" if k == len(seq) - 1 else "#b9a98c",
            "highlight": k == len(seq) - 1,
        })
    max_rank = max(r["value"] for r in rows) or 1
    for r in rows:
        r["barPct"] = js_round(r["value"] / max_rank * 100)
    links = [
        {"label": "GenRank 브랜드 원문", "url": genrank_entity(slug)},
        {"label": "GenRank 카테고리", "url": genrank_cat(cat["key"])},
    ]
    if (cat.get("spotlight") or {}).get("slug"):
        links.append({"label": "GenRank 질문 원문", "url": genrank_question(cat["spotlight"]["slug"])})
    return {
        "id": f"surge:{cat['key']}:{slug}",
        "type": "surge",
        "cat_key": cat["key"], "cat_name": cat["name"],
        "brand": entity_name, "brand_slug": slug,
        "prompt": (f"‘{cat['name']}’의 ‘{entity_name}’. 비교 가능한 최근 {len(seq)}주 사이 "
                   f"{first['est']}위 → {last['est']}위로 {delta}계단 급등했어요. 이 급등을 어떻게 읽는 게 맞을까요?"),
        "options": options,
        "answer": answer,
        "correctText": opts_text[1],
        "reveal": reveal,
        "evidence": {
            "kind": "rank", "unit": "위", "rows": rows,
            "caption": f"‘{entity_name}’ 최근 {len(seq)}주 순위 (막대가 짧을수록 상위)",
            "note": "낮을수록 좋은 순위(1위가 최고) · 비교 가능한 같은 방법론 대버전 주차만 · GenRank.com history 기준",
            "stability": stability, "delta": delta,
        },
        "links": links,
        "drama": delta,
    }


# ── main builder ─────────────────────────────────────────────────────────────
def build_quiz_bank(db: dict, baseline: float | None = None, compute_score_fn=None) -> dict:
    if baseline is None or compute_score_fn is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("build_static_mod", Path(__file__).with_name("build_static.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # noqa: S301
        baseline = mod.baseline_quality(db)
        compute_score_fn = mod.compute_score

    cats = db["categories"]
    cat_to_field: dict[str, str] = {}
    for fd in FIELD_DEFS:
        if fd["cats"]:
            for k in fd["cats"]:
                cat_to_field[k] = fd["id"]
    for k in EXTRA_CATS:
        cat_to_field[k] = "all"

    questions: list[dict] = []
    seen_ids: set[str] = set()

    def add(q, primary_field: str):
        if not q or q["id"] in seen_ids:
            return
        seen_ids.add(q["id"])
        q["field"] = primary_field
        q["fields"] = ["all"] if primary_field == "all" else ["all", primary_field]
        questions.append(q)

    # ── ① blog-trap: every top-3 brand with entity sources (78 brands) ──
    for key, cat in cats.items():
        field = cat_to_field.get(key, "all")
        for slug, brand in (cat.get("brands") or {}).items():
            if not brand_profile(cat, brand):
                continue
            ctx = compute_score_fn(db, cat, slug, baseline)
            if not ctx:
                continue
            add(q_blog_trap(db["meta"], baseline, cat, brand, ctx), field)

    # ── ② blind-top: pairs within a category (top-3 brands), auth gap >= 5pp ──
    pair_no = 0
    for key, cat in cats.items():
        field = cat_to_field.get(key, "all")
        items = []
        for slug, brand in (cat.get("brands") or {}).items():
            sh = brand_type_shares(cat, brand)
            ctx = compute_score_fn(db, cat, slug, baseline)
            if not sh or not ctx:
                continue
            items.append((ctx.get("rank") or 99, brand, sh, ctx))
        items.sort(key=lambda x: x[0])
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                r_a, a, sa, ca = items[i]
                r_b, b, sb, cb = items[j]
                pa, pb = js_round(sa["auth"] * 100), js_round(sb["auth"] * 100)
                if abs(pa - pb) < 5:
                    continue
                add(q_blind_top(cat, a, b, ca, cb, flip=(pair_no % 2 == 1)), field)
                pair_no += 1

    # ── ③ ai-bias: category citation bias (margin >= 3pp) ──
    for key, cat in cats.items():
        field = cat_to_field.get(key, "all")
        add(q_ai_bias(db, cat), field)

    # ── ④ surge: comparable-week rank jumps >= 10 places ──
    for key, cat in cats.items():
        field = cat_to_field.get(key, "all")
        h = cat.get("history") or {}
        names = {e["slug"]: e["name"] for e in (h.get("entities") or [])}
        for slug, ranks in (h.get("ranks") or {}).items():
            if not ranks or any(not isinstance(x, int) for x in ranks):
                continue
            add(q_surge(cat, names.get(slug, slug), slug, names), field)

    # ── curate per field: keep the bank rich but focused ──
    def pick_for_field(field: str, per_type: int) -> list[str]:
        out = []
        pool = [q for q in questions if field in q["fields"]]
        for t in ("blog-trap", "blind-top", "ai-bias", "surge"):
            tq = [q for q in pool if q["type"] == t]
            if t == "blog-trap":
                # most dramatic (high consensus + low auth) + highest auth + spread in between
                by_drama = sorted(tq, key=lambda q: (-q["drama"], q["id"]))
                by_auth = sorted(tq, key=lambda q: (q["drama"], q["id"]))
                chosen = []
                if by_drama:
                    chosen.append(by_drama[0])
                    chosen.append(by_auth[0])
                    middle = by_drama[1:-1]
                    step = max(1, len(middle) // max(1, per_type - 2))
                    for k in range(0, len(middle), step):
                        chosen.append(middle[k])
                        if len(chosen) >= per_type:
                            break
                seen = set()
                res = []
                for q in chosen:
                    if q["id"] not in seen:
                        seen.add(q["id"]); res.append(q["id"])
                out += res[:per_type]
            else:
                tq_sorted = sorted(tq, key=lambda q: (-q["drama"], q["id"]))
                out += [q["id"] for q in tq_sorted[:per_type]]
        return out

    keep_ids: set[str] = set()
    for fd in FIELD_DEFS:
        fid = fd["id"]
        per_type = 5 if fid == "all" else 4
        keep_ids.update(pick_for_field(fid, per_type))

    # ── starters (idle preview question) per field (always kept) ──
    starters = {}
    for fd in FIELD_DEFS:
        fid = fd["id"]
        pool = [q for q in questions if fid in q["fields"]]
        bt = [q for q in pool if q["type"] == "blog-trap"]
        bt.sort(key=lambda q: (-q["drama"], q["id"]))
        if fid == "all" and any(q["id"] == "blog-trap:software-ai:chatgpt-2" for q in bt):
            starters[fid] = "blog-trap:software-ai:chatgpt-2"
        else:
            starters[fid] = bt[0]["id"] if bt else (pool[0]["id"] if pool else None)
        if starters[fid]:
            keep_ids.add(starters[fid])

    curated = [q for q in questions if q["id"] in keep_ids]
    for q in curated:
        q["fields"] = ["all"] if q["field"] == "all" else ["all", q["field"]]
        q.pop("drama", None)

    # ── counts ──
    counts = {}
    for fd in FIELD_DEFS:
        fid = fd["id"]
        pool = [q for q in curated if fid in q["fields"]]
        counts[fid] = {
            "total": len(pool),
            **{t: sum(1 for q in pool if q["type"] == t) for t in TYPE_DEFS},
        }

    # ── weekly challenge: 같은 주에는 누가 풀어도 같은 5문제의 1라운드 (주차가 바뀌면 새 문제) ──
    week_start = db["meta"]["week_start"]
    weekly_starters: dict[str, dict[str, str]] = {week_start: {}}
    for fd in FIELD_DEFS:
        fid = fd["id"]
        pool = [q for q in curated if fid in q["fields"]]
        bt = sorted([q for q in pool if q["type"] == "blog-trap"], key=lambda q: q["id"])
        cand = bt or sorted(pool, key=lambda q: q["id"])
        if not cand:
            continue
        idx = h_int(f"weekly:{week_start}:{fid}", len(cand))
        weekly_starters[week_start][fid] = cand[idx]["id"]

    fields_out = []
    for fd in FIELD_DEFS:
        fields_out.append({
            "id": fd["id"], "label": fd["label"], "icon": fd["icon"], "desc": fd["desc"],
            "cats": fd["cats"], "count": counts[fd["id"]]["total"],
            "starter": starters[fd["id"]],
            "weekly_starter": weekly_starters[week_start].get(fd["id"]),
        })

    type_out = {}
    for tid, td in TYPE_DEFS.items():
        type_out[tid] = {k: v for k, v in td.items()}

    warnings = []
    for fd in fields_out:
        c = counts[fd["id"]]
        for t in TYPE_DEFS:
            if c[t] == 0:
                warnings.append(f"field {fd['id']} has 0 questions of type {t}")

    bank = {
        "meta": {
            "source": "GenRank.com",
            "source_notice": "출처: GenRank.com",
            "week_start": db["meta"]["week_start"],
            "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
            "snapshot_generated_at": db["meta"]["generated_at"],
            "methodology_version": db["meta"]["methodology_version"],
            "categories": len(cats),
            "brands": sum(len(c.get("brands") or {}) for c in cats.values()),
            "total_questions": len(curated),
            "max_rounds": MAX_ROUNDS,
        },
        "fields": fields_out,
        "types": type_out,
        "perfect": PERFECT_DEF,
        "grades": GRADES,
        "starters": starters,
        "weekly_starters": weekly_starters,
        "questions": curated,
        "warnings": warnings,
    }
    return bank


def write_quiz_bank(db: dict | None = None, baseline: float | None = None, compute_score_fn=None) -> dict:
    if db is None:
        db = json.loads(SNAP.read_text(encoding="utf-8"))
    bank = build_quiz_bank(db, baseline=baseline, compute_score_fn=compute_score_fn)
    OUT.write_text(json.dumps(bank, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return bank


if __name__ == "__main__":
    bank = write_quiz_bank()
    print(f"✓ data/quiz_bank.json ({OUT.stat().st_size:,} bytes) · {bank['meta']['total_questions']} questions")
    for fd in bank["fields"]:
        c = next((x for x in bank["fields"] if x["id"] == fd["id"]), fd)
        print(f"  · {fd['id']:8s} {fd['label']:12s} total={fd['count']} starter={fd['starter']}")
    for w in bank.get("warnings", []):
        print("  ⚠", w)
