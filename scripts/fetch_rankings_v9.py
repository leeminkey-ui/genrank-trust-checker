#!/usr/bin/env python3
"""GenRank.com API v2 → data/genrank_v9_rankings.json (한국어 지수 주간 갱신).

Usage:
    GENRANK_API_KEY=... python3 scripts/fetch_rankings_v9.py            # 캐시 사용 (.cache/v9api)
    GENRANK_API_KEY=... python3 scripts/fetch_rankings_v9.py --refresh  # 새 에디션 강제 수집

가져오는 분야 (9개):
  places-cafes · services-restaurant-brands · places-dining · places-dining-korean ·
  places-dining-western · places-dining-japanese · places-travel-attractions(300) ·
  places-travel-beaches(40) · places-accommodations(100)

각 요청 사이 6.5초 대기(분당 10회 미만). API 키는 환경변수에서만 읽고 파일·로그에 쓰지 않는다.
API 키가 없으면 기존 data/genrank_v9_rankings.json 을 그대로 둔다.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "v9api"
OUT = ROOT / "data" / "genrank_v9_rankings.json"
BASE = "https://www.genrank.com/api/v2"

# key → (limit, offset 목록)
CATS = {
    "places-cafes": [(100, [0])],
    "services-restaurant-brands": [(100, [0])],
    "places-dining": [(40, [0])],
    "places-dining-korean": [(40, [0])],
    "places-dining-western": [(40, [0])],
    "places-dining-japanese": [(40, [0])],
    "places-travel-attractions": [(100, [0, 100, 200])],
    "places-travel-beaches": [(40, [0])],
    "places-accommodations": [(100, [0])],
}


def api_get(key, limit, offset, key_env, refresh=False):
    params = {"language": "ko", "limit": limit, "offset": offset}
    url = f"{BASE}/categories/{urllib.parse.quote(key)}/rankings?" + urllib.parse.urlencode(params)
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".json")
    if f.exists() and not refresh:
        return json.loads(f.read_text(encoding="utf-8"))
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + key_env, "Accept": "application/json",
                                                "User-Agent": "genrank-weekend-planner/1.0"})
    last = None
    for _ in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                data = json.load(r)
            f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            time.sleep(6.5)
            return data
        except Exception as ex:  # noqa: BLE001
            last = ex
            time.sleep(10)
    raise SystemExit(f"API error {key}: {last}")


def main():
    refresh = "--refresh" in sys.argv
    key_env = os.environ.get("GENRANK_API_KEY", "")
    if not key_env:
        print("GENRANK_API_KEY 없음 — 기존 data/genrank_v9_rankings.json 유지")
        return 0
    out = {"edition": None, "categories": {}}
    for key, parts in CATS.items():
        merged = {}
        total = None
        ed = None
        for limit, offsets in parts:
            for off in offsets:
                d = api_get(key, limit, off, key_env, refresh)
                m = d.get("meta", {})
                ed = ed or {"week_start": d.get("week_start"), "previous_week": d.get("previous_week"),
                            "methodology_version": d.get("methodology_version"), "api_version": m.get("api_version")}
                total = d.get("total", total)
                for r in d.get("rankings", []):
                    merged[r["rank"]] = {"rank": r["rank"], "slug": r["slug"], "name": r["name"],
                                         "score": r["score"], "prev": r.get("previous_rank")}
        name = d.get("category", {}).get("name_ko")
        out["categories"][key] = {"key": key, "name": name, "total": total,
                                  "rankings": [merged[i] for i in sorted(merged)]}
        if out["edition"] is None:
            out["edition"] = ed
        print(f"  {key}: {len(merged)}개 (총 {total}) · {ed['week_start']}")
    OUT.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(f"✓ {OUT.name} 갱신 — 에디션 {out['edition']['week_start']} · 방법론 v{out['edition']['methodology_version']}")
    print("다음: python3 scripts/build_course_data.py && python3 scripts/build_v9.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
