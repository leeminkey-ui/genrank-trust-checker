#!/usr/bin/env python3
"""v9 무결성 검사 — 데이터·정적 산출물·API 키 유출 0.

실행: python3 scripts/verify_v9.py   (문제 없으면 exit 0)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
fails = []


def ok(cond, msg):
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def main():
    cd = json.loads((ROOT / "data" / "course_data.json").read_text(encoding="utf-8"))
    rk = json.loads((ROOT / "data" / "genrank_v9_rankings.json").read_text(encoding="utf-8"))
    ok(rk["edition"]["week_start"] == cd["meta"]["edition_week"], f"에디션 일치: {cd['meta']['edition_week']}")
    ok(len(cd["areas"]) == 5, f"권역 5곳: {[a['id'] for a in cd['areas']]}")
    ids = {p["id"] for p in cd["places"]}
    ok(len(ids) == len(cd["places"]), f"장소 id 중복 없음 ({len(ids)}곳)")
    for p in cd["places"]:
        gr = p["gr"]
        cat = rk["categories"].get(gr["cat"])
        if not cat:
            fails.append(f"분야 없음: {p['id']} {gr['cat']}")
            continue
        hit = next((r for r in cat["rankings"] if r["slug"] == gr["slug"]), None)
        if not hit or hit["rank"] != gr["rank"] or abs(hit["score"] - gr["score"]) > 0.1:
            fails.append(f"GenRank 순위 불일치: {p['id']} {gr['cat']} {gr['slug']} {gr['rank']}")
        if not (33 < p["lat"] < 39 and 124 < p["lng"] < 130):
            fails.append(f"좌표 범위 밖: {p['id']} {p['lat']},{p['lng']}")
        if not p.get("address"):
            fails.append(f"주소 없음: {p['id']}")
        if p["price"] <= 0 and p["type"] != "spot":
            fails.append(f"가격 없음: {p['id']}")
    ok(not [f for f in fails if "불일치" in f or "없음" in f or "범위" in f], f"장소 {len(cd['places'])}곳 GenRank·좌표·주소 정합")
    for a in cd["areas"]:
        for t in ("cafe", "food", "spot", "stay"):
            ok(len(a["pools"][t]) >= (2 if t in ("spot", "stay") else 3), f"{a['id']} {t} 후보 {len(a['pools'][t])}곳")
    # 정적 산출물
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    ok("출처: GenRank.com" in idx, "index.html에 출처: GenRank.com")
    ok('"@type": "FAQPage"' in idx or '"@type":"FAQPage"' in idx, "index.html FAQ JSON-LD")
    ok("FAQPage" in idx and "WebApplication" in idx and "application/ld+json" in idx, "index.html JSON-LD (WebApplication+FAQ)")
    ok(idx.count('class="stop') >= 5 and "sum-bar" in idx, "index.html 정적 타임라인·요약 바 프리렌더")
    ok('property="og:image"' in idx, "OpenGraph 이미지")
    cats = [d for d in (ROOT / "c").iterdir() if (d / "index.html").exists()]
    ents = [d for d in (ROOT / "e").iterdir() if (d / "index.html").exists()]
    courses = [d for d in (ROOT / "course").iterdir() if (d / "index.html").exists()]
    ok(len(cats) == 32, f"c/ 분야 페이지 {len(cats)}개")
    ok(len(ents) >= 305, f"e/ 브랜드 페이지 {len(ents)}개")
    ok(len(courses) == 5, f"course/ 권역 페이지 {len(courses)}개")
    sm = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    ok(sm.count("<url>") == 1 + len(cats) + len(ents) + len(courses) + 1, f"sitemap URL {sm.count('<url>')}개 = 페이지 수와 일치")
    # 이모지 0
    emoji = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u2300-\u23FF]")
    src = (ROOT / "app.js").read_text(encoding="utf-8") + (ROOT / "styles.css").read_text(encoding="utf-8") + idx
    ok(not emoji.search(src), "app.js·styles.css·index.html 이모지 0")
    # API 키 유출 0 (grk_ 로 시작하는 문자열)
    leak = []
    for path in [ROOT / "index.html", ROOT / "app.js", ROOT / "styles.css", ROOT / "data" / "course_data.json",
                 ROOT / "data" / "genrank_v9_rankings.json", ROOT / "README.md"]:
        if path.exists() and re.search(r"grk_[A-Za-z0-9]{8,}", path.read_text(encoding="utf-8")):
            leak.append(path.name)
    ok(not leak, f"파일 내 API 키 문자열 없음 ({leak})")
    print()
    if fails:
        print(f"FAILED {len(fails)}")
        for f in fails[:20]:
            print(" -", f)
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
