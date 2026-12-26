#!/usr/bin/env python3
"""GenRank.com API v2 → AI 추천 신뢰도 검증기 snapshot builder.

Usage:
    GENRANK_API_KEY=... python3 scripts/fetch_data.py            # uses cached responses when present
    GENRANK_API_KEY=... python3 scripts/fetch_data.py --refresh  # ignore cache (weekly refresh)
    GENRANK_API_KEY=... python3 scripts/fetch_data.py --check-new-week   # /runs와 비교해 새 에디션 여부만 확인
    GENRANK_API_KEY=... python3 scripts/fetch_data.py --max-seconds 250   # stop politely, resume later
    GENRANK_API_KEY=... python3 scripts/fetch_data.py --categories services-financial-banks

--check-new-week exit codes:
    0  a newer completed edition exists on GenRank.com (snapshot is behind)
    1  snapshot is up to date with the latest completed edition
    2  could not check (missing key / snapshot / API error)

The API key is read from os.environ["GENRANK_API_KEY"] only. It is never
printed, logged, or written to any file. Raw API responses are cached under
.cache/api/ (git-ignored) so an interrupted run resumes where it stopped and
so the 30 requests/minute limit is respected.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "api"
OUT_FILE = ROOT / "data" / "genrank_snapshot.json"

API_BASE = "https://www.genrank.com/api/v2"
SITE_BASE = "https://www.genrank.com/ko-kr"
LANG = "ko"

# 26 consumer verticals chosen for everyday "AI가 1위라고 했는데 믿어도 되나?" questions.
GROUPS = [
    {"id": "food", "name": "먹고 마시기", "emoji": "🍽️"},
    {"id": "money", "name": "돈과 금융", "emoji": "💰"},
    {"id": "tech", "name": "IT·디지털", "emoji": "💻"},
    {"id": "life", "name": "쇼핑·생활", "emoji": "🛍️"},
    {"id": "pets", "name": "반려동물", "emoji": "🐾"},
    {"id": "travel", "name": "여행·레저", "emoji": "🧳"},
    {"id": "daily", "name": "건강·교육·생활", "emoji": "🏙️"},
    {"id": "devices", "name": "전자기기", "emoji": "📱"},
]

CATEGORIES = [
    # key, group, emoji, tagline
    ("services-restaurant-brands", "food", "🍗", "치킨·버거·떡볶이, AI 6곳이 꼽은 1등은 어디일까?"),
    ("places-cafes", "food", "🥐", "컴포즈·투썸·메가커피, 디저트 카페 추천은 믿어도 될까?"),
    ("products-food-coffee", "food", "☕", "스타벅스 다음으로 AI가 추천하는 커피는?"),
    ("services-financial-banks", "money", "🏦", "카카오뱅크 vs 토스뱅크 vs KB국민은행, 은행 추천의 근거는?"),
    ("services-financial-creditcards", "money", "💳", "신한카드 vs 삼성카드, 카드 추천은 블로그 후기일까 공식 자료일까?"),
    ("services-financial-insurance", "money", "🛡️", "현대해상·삼성화재·KB손보, 보험 추천 근거 추적"),
    ("software-ai", "tech", "🤖", "AI가 추천하는 AI 서비스는 무엇이고, 왜 그럴까?"),
    ("services-telecom-mobile", "tech", "📶", "SKT·KT·LG유플러스, 통신사 추천은 편향돼 있지 않을까?"),
    ("software-ecommerce", "tech", "🛒", "쿠팡·Cafe24·아임웹, 이커머스 1위는 누구의 추천일까?"),
    ("content-tv", "tech", "📺", "넷플릭스·TVING·런닝맨, 스트리밍 추천의 출처는?"),
    ("products-beauty", "life", "💄", "화장품·스킨케어 추천, 성분 근거인가 광고인가?"),
    ("products-health-vitamins", "life", "💊", "정관장·센트룸·고려은단, 영양제 추천은 공식 자료일까?"),
    ("products-home-vacuums", "life", "🧹", "로보락·LG·다이슨, 청소기 추천의 근거 지도"),
    ("products-home-mattresses", "life", "🛏️", "템퍼·시몬스·에이스침대, 매트리스 추천은 믿어도 될까?"),
    ("products-home-water-purifiers", "life", "💧", "코웨이·SK매직, 정수기 추천은 렌탈 후기일까?"),
    ("products-pets-dog-food", "pets", "🐶", "로얄캐닌·지위픽, 강아지 사료 1위의 출처를 추적"),
    ("products-pets-cat-food", "pets", "🐱", "고양이 사료 추천, AI 6곳의 의견은 일치할까?"),
    ("places-accommodations", "travel", "🏨", "신라호텔·파라다이스시티, 호텔 추천은 예약 사이트일까?"),
    ("services-travel-booking", "travel", "✈️", "여기어때·아고다·스카이스캐너, 예약 앱 추천의 근거는?"),
    ("services-fitness-gyms", "travel", "🏋️", "스포애니·짐박스, 헬스장 추천은 커뮤니티 여론일까?"),
    ("services-health-checkup", "daily", "🩺", "한국의학연구소·서울아산, 건강검진 추천은 공공 자료일까?"),
    ("services-health-dental", "daily", "🦷", "치과 추천, AI는 어떤 근거로 병원을 고를까?"),
    ("places-study-cafes", "daily", "📚", "자심·르하임·TOZ, 스터디카페 1위는 믿어도 될까?"),
    ("services-auto-repair", "daily", "🔧", "블루핸즈·공임나라, 자동차 정비소 추천의 출처는?"),
    ("products-electronics-computers", "devices", "💻", "LG그램·레노버·씽크패드, 노트북 추천의 근거는?"),
    ("products-electronics-phones", "devices", "📲", "갤럭시·아이폰, 스마트폰 추천은 스펙일까 리뷰일까?"),
]

# Korean labels for GenRank.com source types (matching the public sources page).
TYPE_LABELS = {
    "portal": "포털",
    "social": "소셜",
    "community": "커뮤니티",
    "directory": "리뷰·중개",
    "shopping": "쇼핑",
    "media": "언론",
    "reference": "참고 자료",
    "public": "공공",
    "other": "기타",
}

# Friendly Korean display names for the six AI surfaces (matched by provider/collection).
MODEL_KO = {
    "openai/gpt-6-luna": "ChatGPT",
    "serpapi/naver-ai-overview": "네이버 AI 브리핑",
    "anthropic/claude-haiku-5.5": "Claude",
    "google/gemini-3.5-flash-lite": "Gemini",
    "serpapi/google-ai-overview": "구글 AI 개요",
    "serpapi/naver-ai-mode": "네이버 AI탭",
}

MIN_INTERVAL = float(os.environ.get("GENRANK_MIN_INTERVAL", "2.1"))  # seconds → < 30 req/min
_last_call = [0.0]


def _cache_path(url: str) -> Path:
    return CACHE / (hashlib.sha1(url.encode("utf-8")).hexdigest()[:20] + ".json")


def api_get(path: str, refresh: bool = False, **params):
    """GET {API_BASE}{path}?language=ko&... with on-disk caching and polite retries."""
    params.setdefault("language", LANG)
    qs = urllib.parse.urlencode(params, doseq=True)
    safe_path = urllib.parse.quote(path, safe="/")
    url = f"{API_BASE}{safe_path}?{qs}"
    cf = _cache_path(url)
    if cf.exists() and not refresh:
        return json.loads(cf.read_text(encoding="utf-8"))

    key = os.environ.get("GENRANK_API_KEY", "")
    if not key:
        raise SystemExit("GENRANK_API_KEY is not set in the environment.")

    req = urllib.request.Request(
        url,
        headers={"Authorization": "Bearer " + key, "Accept": "application/json"},
    )
    for attempt in range(6):
        gap = time.time() - _last_call[0]
        if gap < MIN_INTERVAL:
            time.sleep(MIN_INTERVAL - gap)
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                _last_call[0] = time.time()
                data = json.loads(res.read().decode("utf-8"))
                cf.parent.mkdir(parents=True, exist_ok=True)
                cf.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                return data
        except urllib.error.HTTPError as err:
            _last_call[0] = time.time()
            retry_after = int(err.headers.get("Retry-After", "10") or "10")
            if err.code in (429, 503):
                print(f"  · HTTP {err.code} — waiting {retry_after}s", file=sys.stderr)
                time.sleep(min(retry_after, 90) + 1)
                continue
            if err.code == 404:
                print(f"  · HTTP 404 for {path}", file=sys.stderr)
                return None
            raise
        except Exception as err:  # noqa: BLE001 — transient network errors
            _last_call[0] = time.time()
            print(f"  · network error ({type(err).__name__}) — retry {attempt + 1}", file=sys.stderr)
            time.sleep(3)
    raise RuntimeError(f"request failed after retries: {path}")


def strip_meta(obj):
    return {k: v for k, v in obj.items() if k != "meta"} if isinstance(obj, dict) else obj


def build_models(models_resp):
    out = []
    for m in models_resp["models"]:
        out.append({
            "model_id": m["model_id"],
            "name": m["name"],
            "name_ko": MODEL_KO.get(m["model_id"], m["name"]),
            "provider": m["provider"],
            "weight": m["weight"],
            "weight_pct": round(m["weight"] * 100),
            "collection": m["collection"],
            "web_search": m.get("web_search", True),
        })
    return out


def build_category(key, meta, surfaces_models):
    rankings = api_get(f"/categories/{key}/rankings", limit=15)
    if rankings is None:
        return None
    week = rankings["week_start"]
    prev_week = rankings.get("previous_week")
    methodology = rankings.get("methodology_version")
    model_order = [m["model_id"] for m in surfaces_models]

    # rankings (top 15)
    rank_rows = []
    for r in rankings["rankings"]:
        rank_rows.append({
            "id": r["id"], "slug": r["slug"], "name": r["name"],
            "rank": r["rank"], "score": round(r["score"], 1), "prev": r.get("previous_rank"),
        })

    # matrix: mentions per AI surface over the 4-week window
    matrix_raw = api_get(f"/categories/{key}/matrix", limit=12)
    surfaces = []
    m_rows = []
    if matrix_raw:
        surfaces = [
            {"model_id": s["model_id"], "name": s["name"],
             "name_ko": MODEL_KO.get(s["model_id"], s["name"]),
             "weight": s["weight"], "weight_pct": round(s["weight"] * 100) if s["weight"] <= 1 else s["weight"]}
            for s in matrix_raw["surfaces"]
        ]
        m_order = [s["model_id"] for s in matrix_raw["surfaces"]]
        for row in matrix_raw["rows"]:
            cell_map = {c["model_id"]: c for c in row["cells"]}
            cells = [[cell_map.get(mid, {}).get("trials", 0), cell_map.get(mid, {}).get("mentions", 0)] for mid in m_order]
            m_rows.append({
                "id": row["id"], "slug": row["slug"], "name": row["name"],
                "rank": row.get("rank"), "cells": cells,
                "total": [row["total"]["trials"], row["total"]["mentions"]],
            })
        matrix_window = matrix_raw.get("window", {})
    else:
        matrix_window = {}

    # citations: what sources AI answers in this category cite (one week)
    cit_raw = api_get(f"/categories/{key}/citations", limit=20, urls=3)
    citations = None
    if cit_raw:
        c_order = [a["model_id"] for a in cit_raw.get("answers", [])] or model_order
        answers = [{
            "model_id": a["model_id"], "asked": a["asked"], "answers": a["answers"],
            "cited_answers": a["cited_answers"],
        } for a in cit_raw.get("answers", [])]
        types_out = {}
        for t in cit_raw.get("types", []):
            bm = {b["model_id"]: b for b in t.get("by_model", [])}
            types_out[t["type"]] = {
                "responses": [bm.get(mid, {}).get("responses", 0) for mid in c_order],
                "total": sum(bm.get(mid, {}).get("responses", 0) for mid in c_order),
            }
        domains = []
        for d in cit_raw.get("domains", []):
            bm = {b["model_id"]: b for b in d.get("by_model", [])}
            domains.append({
                "domain": d["domain"], "type": d["type"], "responses": d["responses"],
                "questions": d.get("questions"), "models": d.get("models"),
                "by_model": [bm.get(mid, {}).get("responses", 0) for mid in c_order],
                "urls": [{"url": u["url"], "title": u.get("title"), "responses": u.get("responses")}
                         for u in d.get("urls", [])],
            })
        citations = {
            "week_start": cit_raw.get("week_start"),
            "weeks": cit_raw.get("weeks", [])[:4],
            "model_order": c_order,
            "answers": answers,
            "types": types_out,
            "domains": domains,
        }

    # history: 4 kept editions, top 20 entities → ranks over time + methodology breaks
    hist_raw = api_get(f"/categories/{key}/history", weeks=4, top=20)
    history = None
    if hist_raw:
        weeks = hist_raw.get("weeks", [])
        week_starts = [w["week_start"] for w in weeks]
        versions = [w.get("methodology_version") for w in weeks]
        ent_map = {e["id"]: e for e in hist_raw.get("entities", [])}
        ranks, scores = {}, {}
        for e in hist_raw.get("entities", []):
            ranks[e["slug"]] = [None] * len(week_starts)
            scores[e["slug"]] = [None] * len(week_starts)
        for p in hist_raw.get("points", []):
            if p["week_start"] not in week_starts:
                continue
            idx = week_starts.index(p["week_start"])
            ent = ent_map.get(p["entity_id"])
            if not ent:
                continue
            ranks.setdefault(ent["slug"], [None] * len(week_starts))[idx] = p["rank"]
            scores.setdefault(ent["slug"], [None] * len(week_starts))[idx] = round(p["score"], 1)
        history = {
            "weeks": week_starts,
            "versions": versions,
            "top": 20,
            "entities": [{"slug": e["slug"], "name": e["name"], "rank": e.get("current_rank")}
                         for e in hist_raw.get("entities", [])],
            "ranks": ranks,
            "scores": scores,
        }

    # questions of the category (for the "실제 질문" list)
    q_raw = api_get(f"/categories/{key}/questions", limit=12)
    questions = []
    spotlight_raw = None
    if q_raw:
        for q in q_raw.get("questions", []):
            if q.get("status") != "active":
                continue
            questions.append({
                "slug": q["slug"], "text": q["text"], "intent": q.get("intent"),
                "weeks_measured": q.get("weeks_measured"),
            })
        # spotlight = highest-ranked active question → fetch raw answers from all six AI surfaces
        if questions:
            sq = questions[0]["slug"]
            spot = api_get(f"/questions/{sq}/results")
            if spot:
                responses = []
                for r in spot.get("responses", []):
                    responses.append({
                        "model_id": r["model_id"],
                        "status": r.get("status"),
                        "entities": [{"slug": e["slug"], "name": e["name"], "rank": e.get("rank")}
                                     for e in (r.get("entities") or [])[:10]],
                        "citations": [{"url": c["url"], "domain": c.get("domain"), "title": c.get("title"),
                                       "type": c.get("type")}
                                      for c in (r.get("citations") or [])[:12]],
                        "excerpt": (r.get("response_text") or "").strip()[:1500],
                    })
                spotlight_raw = {
                    "slug": spot["question"]["slug"],
                    "text": spot["question"]["text"],
                    "week_start": spot.get("week_start"),
                    "responses": responses,
                }

    # brand-level overviews for the top three brands (entity-specific sources & site signals)
    brand_overviews = {}
    for r in rank_rows[:3]:
        ov = api_get(f"/entities/{r['id']}/overview")
        if not ov:
            continue
        ent = ov.get("entity") or {}
        site = ent.get("site") or {}
        reading = site.get("reading") or {}
        links = site.get("links") or {}
        cited = links.get("cited") or {}
        trend_main = None
        for tr in ov.get("trend") or []:
            if (tr.get("category") or {}).get("key") == key:
                trend_main = [{"week": p["week_start"], "version": p.get("methodology_version"),
                               "rank": p.get("rank"), "total": p.get("total")} for p in tr.get("points", [])]
                break
        brand_overviews[r["slug"]] = {
            "id": ent.get("id") or r["id"],
            "slug": ent.get("slug") or r["slug"],
            "name": ent.get("name") or r["name"],
            "description": ent.get("description"),
            "website": ent.get("website"),
            "type": ent.get("type"),
            "score_summary": ent.get("score_summary") or {},
            "site": {
                "host": site.get("host"),
                "cited_answers": site.get("cited_answers"),
                "robots": reading.get("robots"),
                "https": reading.get("https"),
                "llms_txt": reading.get("llms_txt"),
                "sitemap": reading.get("sitemap"),
                "linking_domains": links.get("linking_domains"),
                "web_rank": (links.get("rank") or {}).get("harmonic"),
                "cited_count": cited.get("count"),
            } if site else None,
            "categories": [{"key": c["key"], "name": c.get("name_ko"), "rank": c.get("rank"),
                            "total": c.get("total"), "score": round(c.get("score", 0), 1),
                            "mentions_4w": c.get("mentions_4w"), "questions": c.get("questions")}
                           for c in (ov.get("categories") or [])[:4]],
            "co_mentions": [{"slug": c["slug"], "name": c["name"], "answers": c.get("answers")}
                            for c in (ov.get("co_mentions") or [])[:6]],
            "sources": [{"domain": s["domain"], "type": s.get("type"), "answers": s.get("answers"),
                         "questions": s.get("questions"), "surfaces": s.get("surfaces")}
                        for s in (ov.get("sources") or [])[:10]],
            "questions": [{"slug": q["slug"], "text": q["text"],
                          "inclusion_rate_4w": q.get("inclusion_rate_4w"),
                          "mean_rank": q.get("mean_rank")}
                         for q in (ov.get("questions") or [])[:4]],
            "trend": trend_main,
        }

    return {
        "key": key,
        "name": rankings["category"]["name_ko"],
        "name_en": rankings["category"].get("name_en"),
        "level": rankings["category"].get("level"),
        "week_start": week,
        "previous_week": prev_week,
        "methodology_version": methodology,
        "total_ranked": rankings.get("total"),
        "surfaces": surfaces,
        "rankings": rank_rows,
        "matrix_window": matrix_window,
        "matrix": m_rows,
        "citations": citations,
        "history": history,
        "questions": questions,
        "spotlight": spotlight_raw,
        "brands": brand_overviews,
    }


def build_category_index(cats_resp):
    out = []
    for c in cats_resp["categories"]:
        out.append({
            "key": c["key"],
            "name": c["name_ko"],
            "level": c["level"],
            "parent": c.get("parent_key"),
            "questions": c.get("questions", 0),
            "brands": c.get("brands", 0),
            "leaders": [{"id": l["id"], "slug": l["slug"], "name": l["name"]}
                        for l in (c.get("leaders") or [])[:3]],
        })
    return out


def check_new_week() -> int:
    """Compare the snapshot's edition week with GenRank.com /runs (latest completed edition).

    Returns 0 when a newer completed edition is available, 1 when up to date, 2 on error.
    """
    if not OUT_FILE.exists():
        print("✗ snapshot not found — run scripts/fetch_data.py first", file=sys.stderr)
        return 2
    try:
        snap = json.loads(OUT_FILE.read_text(encoding="utf-8"))
    except Exception as err:  # noqa: BLE001
        print(f"✗ cannot read snapshot: {type(err).__name__}: {err}", file=sys.stderr)
        return 2
    snap_week = (snap.get("meta") or {}).get("week_start")
    if not snap_week:
        print("✗ snapshot meta.week_start is missing", file=sys.stderr)
        return 2
    try:
        runs = api_get("/runs", refresh=True, weeks=6)
    except SystemExit as err:  # GENRANK_API_KEY missing
        print(f"✗ {err}", file=sys.stderr)
        return 2
    except Exception as err:  # noqa: BLE001
        print(f"✗ /runs request failed: {type(err).__name__}: {err}", file=sys.stderr)
        return 2
    run_list = (runs or {}).get("runs") or []
    completed = [r.get("week_start") for r in run_list if r.get("status") == "completed" and r.get("week_start")]
    running = [r for r in run_list if r.get("status") == "running"]
    if not completed:
        print("✗ /runs returned no completed edition", file=sys.stderr)
        return 2
    latest = max(completed)
    for r in running:
        print(f"  · running: {r.get('week_start')} ({r.get('questions_completed')}/{r.get('questions_total')})")
    if latest > snap_week:
        print(f"NEW_WEEK latest_completed={latest} snapshot={snap_week}")
        return 0
    print(f"UP_TO_DATE snapshot={snap_week} latest_completed={latest}")
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="ignore the on-disk cache and re-fetch")
    ap.add_argument("--check-new-week", action="store_true",
                    help="compare snapshot week with /runs and exit 0 if a newer completed edition exists, 1 if up to date, 2 on error")
    ap.add_argument("--max-seconds", type=float, default=0, help="stop starting new API calls after N seconds (0 = no limit)")
    ap.add_argument("--categories", default="", help="comma-separated category keys to include (default: all curated)")
    ap.add_argument("--only-base", action="store_true", help="fetch only index-level endpoints and exit")
    args = ap.parse_args()

    if args.check_new_week:
        sys.exit(check_new_week())

    started = time.time()

    def out_of_time():
        return args.max_seconds > 0 and (time.time() - started) > args.max_seconds

    selected = CATEGORIES
    if args.categories:
        wanted = [k.strip() for k in args.categories.split(",") if k.strip()]
        selected = [c for c in CATEGORIES if c[0] in wanted]

    CACHE.mkdir(parents=True, exist_ok=True)

    print("· index: /categories, /models, /runs, /sources, /methodology")
    cats_resp = api_get("/categories", refresh=args.refresh, limit=1000)
    models_resp = api_get("/models", refresh=args.refresh)
    runs_resp = api_get("/runs", refresh=args.refresh, weeks=4)
    sources_resp = api_get("/sources", refresh=args.refresh, limit=20)
    meth_resp = api_get("/methodology", refresh=args.refresh)

    base_models = build_models(models_resp)

    if args.only_base:
        print("base endpoints cached.")
        return

    snapshot = None
    prev_snapshot = {}
    if OUT_FILE.exists():
        try:
            prev_snapshot = json.loads(OUT_FILE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            prev_snapshot = {}

    categories_out = dict(prev_snapshot.get("categories") or {})

    # A category with every raw response cached is rebuilt without any network call.
    for idx, (key, group, emoji, tagline) in enumerate(selected, 1):
        if out_of_time():
            print("· time budget reached — rerun to continue (cache is kept).")
            break
        print(f"[{idx}/{len(selected)}] {key}")
        try:
            cat = build_category(key, None, base_models)
        except Exception as err:  # noqa: BLE001
            print(f"  ! skipped {key}: {type(err).__name__}: {err}", file=sys.stderr)
            continue
        if cat is None:
            print(f"  ! no ranking data for {key}", file=sys.stderr)
            continue
        cat["group"] = group
        cat["emoji"] = emoji
        cat["tagline"] = tagline
        cat["site_url"] = f"{SITE_BASE}/c/{key}"
        categories_out[key] = cat

    # Only write the snapshot when we have all selected categories (or on final pass).
    missing = [k for k, *_ in selected if k not in categories_out]
    if missing and not out_of_time():
        print(f"still missing {len(missing)} categories: {missing}")

    # Assemble snapshot
    week_start = None
    for c in categories_out.values():
        if c.get("week_start"):
            week_start = max(week_start or "", c["week_start"])

    sources_compact = None
    if sources_resp:
        s_models = [s["model_id"] for s in sources_resp.get("surfaces", [])]
        types_out = {}
        for t in sources_resp.get("types", []):
            bm = {b["model_id"]: b for b in t.get("by_model", [])}
            types_out[t["type"]] = {
                "responses": [bm.get(mid, {}).get("responses", 0) for mid in s_models],
                "total": sum(bm.get(mid, {}).get("responses", 0) for mid in s_models),
            }
        sources_compact = {
            "week_start": sources_resp.get("week_start"),
            "weeks": sources_resp.get("weeks", [])[:4],
            "model_order": s_models,
            "surfaces": [{"model_id": s["model_id"], "asked": s["asked"], "answers": s["answers"],
                          "cited_answers": s["cited_answers"]} for s in sources_resp.get("surfaces", [])],
            "types": types_out,
            "domains": [{"domain": d["domain"], "type": d["type"], "responses": d["responses"],
                         "questions": d.get("questions")}
                        for d in sources_resp.get("domains", [])[:20]],
        }

    snapshot = {
        "meta": {
            "source": "GenRank.com",
            "source_notice": "출처: GenRank.com",
            "api": "GenRank.com API v2",
            "api_docs": "https://www.genrank.com/api/v2/docs.md",
            "site": "https://www.genrank.com/ko-kr",
            "language": LANG,
            "team": "꽃한소담",
            "app": "AI 추천 신뢰도 검증기",
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "week_start": week_start,
            "methodology_version": (meth_resp or {}).get("current", {}).get("version")
                                    or runs_resp["meta"].get("methodology_version"),
            "methodology_next": (meth_resp or {}).get("next"),
            "categories_included": len(categories_out),
            "schedule": {
                "cadence": "weekly",
                "week_start": "sunday_00:00_kst",
                "edition_ready_days": 2,
                "check_command": "python3 scripts/fetch_data.py --check-new-week",
                "update_command": "scripts/weekly_update.sh",
                "note": "GenRank.com Korean index: a week starts Sunday 00:00 KST; the edition completes a day or two after. This snapshot is refreshed by scripts/weekly_update.sh (local cron or manual); no GitHub Actions workflow is configured.",
            },
            "categories_total": cats_resp.get("total"),
            "questions_total": sum((s.get("asked") or 0) for s in (sources_resp or {}).get("surfaces", [])[:1])
                               or None,
            "runs": [{"week_start": r["week_start"], "status": r["status"],
                      "questions_total": r.get("questions_total"),
                      "questions_completed": r.get("questions_completed")}
                     for r in (runs_resp or {}).get("runs", [])],
        },
        "models": base_models,
        "type_labels": TYPE_LABELS,
        "index_sources": sources_compact,
        "groups": GROUPS,
        "category_index": build_category_index(cats_resp),
        "categories": categories_out,
    }

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size_kb = OUT_FILE.stat().st_size / 1024
    print(f"saved {OUT_FILE.relative_to(ROOT)} — {len(categories_out)} categories, {size_kb:.0f} KB")
    print("DONE" if not missing else f"PARTIAL ({len(missing)} left)")


if __name__ == "__main__":
    main()
