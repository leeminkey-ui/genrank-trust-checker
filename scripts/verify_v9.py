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
BASE_URL = "https://leeminkey-ui.github.io/genrank-trust-checker/"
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
    # 이모지 — v9.4 파탄 시뮬레이터 UI에서 계획서에 지정된 허용 목록 외 0
    emoji = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u2300-\u23FF]")
    ALLOWED_EMOJI = ["⚡", "🌧️", "⏰", "🚇", "🍜", "💸", "☔", "😴", "✨", "💥"]

    def strip_allowed(s):
        for e in ALLOWED_EMOJI:
            s = s.replace(e, "")
        return s

    src = (ROOT / "app.js").read_text(encoding="utf-8") + (ROOT / "styles.css").read_text(encoding="utf-8") + idx
    ok(not emoji.search(strip_allowed(src)), "app.js·styles.css·index.html 허용 목록 외 이모지 0 (⚡🌧️⏰🚇🍜💸☔😴✨💥만 사용)")
    # GenRank.com API v2 연동·주간 자동 갱신·상태 안내 (v9.1 보완)
    appjs = (ROOT / "app.js").read_text(encoding="utf-8")
    ok("https://www.genrank.com/api/v2" in appjs and "/runs?language=ko" in appjs,
       "app.js — GenRank.com API v2 엔드포인트(/runs?language=ko) 호출 코드")
    ok(all(x in appjs for x in ("'slow-loading-banner'", "'error-banner'", "'empty-banner'", "'api_refresh'",
                                'id="empty-state"', "'clear_filter'", 'data-act="filter"', "다시 시도")),
       "app.js — 느린 응답·API 오류·빈 결과·다시 시도·후보 검색 빈 상태")
    ok('id="api-bar"' in idx and 'id="api-status"' in idx and 'id="slow-loading-banner"' in idx
       and 'id="error-banner"' in idx and 'id="empty-banner"' in idx and 'id="api-info-banner"' in idx,
       "index.html — API v2 상태 바·느린 응답/오류/빈 결과 배너 프리렌더")
    ok(idx.count("원문 보기") >= 6 and 'class="find-links"' in idx and 'stop-link-src' in idx,
       f"index.html — 결과 옆 GenRank 원문 보기 링크 {idx.count('원문 보기')}개(+발견 카드 원문 링크)")
    ok("원문 보기" in appjs and "cand-links" in appjs and "find-links" in appjs,
       "app.js — 정류장·교체 후보·발견 카드 인라인 GenRank 원문 링크")
    st_path = ROOT / "data" / "genrank_api_status.json"
    st = json.loads(st_path.read_text(encoding="utf-8")) if st_path.exists() else {}
    ok(st.get("edition_week") == cd["meta"]["edition_week"] and st.get("source") == "GenRank.com API v2",
       f"data/genrank_api_status.json — API v2 호출 기록(에디션 {st.get('edition_week')}, 확인 {st.get('checked_at_kst')})")
    fetch = ROOT / "scripts" / "fetch_genrank_api.py"
    fsrc = fetch.read_text(encoding="utf-8") if fetch.exists() else ""
    ok(fetch.exists() and "https://www.genrank.com/api/v2" in fsrc and "/runs?language=ko" in fsrc
       and "/categories/" in fsrc and "GENRANK_API_KEY" in fsrc and "Retry-After" in fsrc and "EmptyResultError" in fsrc,
       "scripts/fetch_genrank_api.py — 실제 API v2 호출·재시도·빈 응답 거부")
    wf = ROOT / "docs" / "refresh-genrank.workflow.yml"
    wsrc = wf.read_text(encoding="utf-8") if wf.exists() else ""
    ok(wf.exists() and "cron:" in wsrc and "workflow_dispatch" in wsrc and "secrets.GENRANK_API_KEY" in wsrc
       and "fetch_genrank_api.py" in wsrc,
       "docs/refresh-genrank.workflow.yml — 주간 cron·수동 실행·시크릿 환경변수")
    ok((ROOT / "scripts" / "weekly_refresh.sh").exists(), "scripts/weekly_refresh.sh — 주간 갱신 스크립트")

    # ── v9.2 ① 하위 페이지별 고유 SEO 태그·실제 OG 이미지 ──────────────────────
    import urllib.parse
    sys.path.insert(0, str(ROOT / "scripts"))
    import course_core as cc
    pages = [ROOT / "index.html"] + [d / "index.html" for d in cats] + [d / "index.html" for d in ents] + \
            [d / "index.html" for d in courses] + [ROOT / "insights" / "index.html"]
    titles, descs, seo_bad, og_missing = {}, {}, [], []
    og_refs = set()
    for pg in pages:
        rel = pg.parent.relative_to(ROOT).as_posix()
        url = BASE_URL + ("" if rel == "." else rel + "/")
        t = pg.read_text(encoding="utf-8")
        head = t[:t.index("</head>")]
        mt = re.search(r"<title>([^<]+)</title>", head)
        md = re.search(r'<meta name="description" content="([^"]+)">', head)
        mot = re.search(r'<meta property="og:title" content="([^"]+)">', head)
        mod = re.search(r'<meta property="og:description" content="([^"]+)">', head)
        moi = re.search(r'<meta property="og:image" content="([^"]+)">', head)
        mti = re.search(r'<meta name="twitter:image" content="([^"]+)">', head)
        mc = re.search(r'<link rel="canonical" href="([^"]+)">', head)
        if not all([mt, md, mot, mod, moi, mti, mc]):
            seo_bad.append(rel)
            continue
        title, desc, ogi = mt.group(1), md.group(1), moi.group(1)
        if mot.group(1) != title or mod.group(1) != desc or mti.group(1) != ogi or mc.group(1) != url:
            seo_bad.append(rel)
        if not (ogi.startswith(BASE_URL + "og/") or ogi == BASE_URL + "og-image.png"):
            og_missing.append(ogi)
        local = ROOT / urllib.parse.unquote(ogi.replace(BASE_URL, ""))
        if not local.exists() or local.stat().st_size < 8000:
            og_missing.append(ogi)
        og_refs.add(ogi)
        titles.setdefault(title, []).append(rel)
        descs.setdefault(desc, []).append(rel)
    dup_t = [k for k, v in titles.items() if len(v) > 1]
    dup_d = [k for k, v in descs.items() if len(v) > 1]
    ok(not seo_bad, f"모든 페이지({len(pages)}) <title>·description·og:title·og:description·og:image·twitter:image·canonical 일치 (불일치 {len(seo_bad)}: {seo_bad[:3]})")
    ok(not dup_t, f"페이지별 <title> 고유 ({len(titles)}종 / {len(pages)}페이지, 중복 {len(dup_t)})")
    ok(not dup_d, f"페이지별 <meta description> 고유 ({len(descs)}종 / {len(pages)}페이지, 중복 {len(dup_d)})")
    ok(not og_missing and len(og_refs) == 38,
       f"OG 이미지 38종(기본 1 · 권역 5 · 분야 32) 실존 파일 연결, 누락 0 ({len(og_refs)}종, 문제 {len(og_missing)})")
    ok(len(list((ROOT / "og").glob("area-*.png"))) == 5 and len(list((ROOT / "og").glob("cat-*.png"))) == 32,
       "og/area-*.png ×5 · og/cat-*.png ×32 파일 존재")

    # ── v9.2 ② 정적 index.html(JS 끔) 자체의 인라인 GenRank 원문 링크 ─────────────
    tl = re.search(r'<ol class="timeline" id="timeline">(.*?)</ol>', idx, re.S)
    tl_stops = re.findall(r'<li class="stop.*?</li>', tl.group(1), re.S) if tl else []
    stop_links_ok = len(tl_stops) == 5 and all(
        ('href="https://www.genrank.com/ko-kr/e/' in st and 'href="https://www.genrank.com/ko-kr/c/' in st and 'target="_blank"' in st and "noopener" in st)
        for st in tl_stops)
    ok(stop_links_ok, f"정적 index.html 타임라인 정류장 {len(tl_stops)}곳 모두 e/{{slug}}·c/{{key}} 클릭 링크(target=_blank rel=noopener)")
    fdm = re.search(r'<div class="findings" id="findings">(.*?)</div>\s*</section>', idx, re.S)
    f_arts = re.findall(r'<article class="find.*?</article>', fdm.group(1), re.S) if fdm else []
    f_linked = [a for a in f_arts if ('href="https://www.genrank.com/ko-kr/e/' in a and 'href="https://www.genrank.com/ko-kr/c/' in a)]
    ok(len(f_arts) >= 4 and len(f_linked) == len(f_arts),
       f"정적 발견 카드 {len(f_arts)}개 모두 GenRank e/·c/ 원문 링크 포함 (링크 있는 카드 {len(f_linked)})")
    ok(len(re.findall(r'href="https://www\.genrank\.com/ko-kr/e/', idx)) >= 20
       and len(re.findall(r'href="https://www\.genrank\.com/ko-kr/c/', idx)) >= 20,
       f"정적 index.html GenRank 링크 e/ {len(re.findall(r'href=.https://www\.genrank\.com/ko-kr/e/', idx))}개 · c/ {len(re.findall(r'href=.https://www\.genrank\.com/ko-kr/c/', idx))}개")

    # ── v9.2 ③ 주간 AI 추천 검증 리포트 — 실데이터 재계산과 일치 ────────────────
    rep_path = ROOT / "data" / "weekly_report.json"
    rep = json.loads(rep_path.read_text(encoding="utf-8")) if rep_path.exists() else {}
    ok(rep_path.exists() and rep.get("edition") == cd["meta"]["edition_week"] and rep.get("scope", {}).get("courses") == 10,
       f"data/weekly_report.json (에디션 {rep.get('edition')}, {rep.get('scope', {}).get('courses')}개 코스 {rep.get('scope', {}).get('stops')}정류장)")
    M = cc.Model(cd)
    calc = {"naive": {"km": 0.0, "min": 0, "transit": 0, "perPerson": 0, "hard": 0, "wait": 0, "outCourses": 0},
            "route": {"km": 0.0, "min": 0, "transit": 0, "perPerson": 0, "hard": 0, "wait": 0, "outCourses": 0}}
    for days, budget in ((1, 100000), (2, 200000)):
        for a in cd["areas"]:
            for key in ("naive", "route"):
                c = M.naive_ai(a["id"], days, 2, budget) if key == "naive" else M.build(a["id"], days, 2, budget, "route", {})
                t = c["total"]
                calc[key]["km"] += t["km"]; calc[key]["min"] += t["min"]; calc[key]["transit"] += t["transit"]
                calc[key]["perPerson"] += t["perPerson"]; calc[key]["hard"] += t["hard"]
                calc[key]["wait"] += sum(h.get("wait", 0) for s in c["stops"] for h in s["cond"]["hard"])
                calc[key]["outCourses"] += 1 if t["out"] > 0 else 0
    m_ok = bool(rep) and all(
        abs(round(calc[k]["km"], 1) - rep["agg"][k]["km"]) < 0.05 and calc[k]["min"] == rep["agg"][k]["min"]
        and calc[k]["transit"] == rep["agg"][k]["transit"] and calc[k]["perPerson"] == rep["agg"][k]["perPerson"]
        and calc[k]["hard"] == rep["agg"][k]["hard"] and calc[k]["wait"] == rep["agg"][k]["wait"]
        and calc[k]["outCourses"] == rep["agg"][k]["outCourses"] for k in ("naive", "route"))
    ok(m_ok, "주간 리포트 모든 수치 = course_core 실데이터 재계산과 일치 (지어낸 값 0)")
    ok(rep.get("agg", {}).get("naive", {}).get("outCourses") == 4 and rep.get("agg", {}).get("naive", {}).get("wait") == 420
       and rep.get("agg", {}).get("naive", {}).get("hard") == 2,
       f"주간 리포트 핵심 수치: 권역 밖 포함 4/10 코스 · 영업시간 충돌 2건 · 대기 420분 · 총 이동 {rep.get('agg', {}).get('naive', {}).get('km')}km → 동선 최단 {rep.get('agg', {}).get('route', {}).get('km')}km")
    wr_need = ['id="weekly-report"', '주간 AI 추천 검증 리포트', '4 <small>/ 10 코스</small>', '73.7km · 70,300원', '2건 · 420분 대기',
               '328.4 → 148.2km', '24.6km', 'data/weekly_report.json', '10개 코스 전수 계산표 보기']
    ok(all(x in idx for x in wr_need), f"index.html 주간 리포트 섹션(수치·근거·원문 링크·전수 표) 프리렌더 {sum(x in idx for x in wr_need)}/{len(wr_need)}")
    ok('href="https://www.genrank.com/ko-kr/e/' in idx.split('id="weekly-report"')[1].split('</section>')[0]
       and 'href="https://www.genrank.com/ko-kr/c/' in idx.split('id="weekly-report"')[1].split('</section>')[0],
       "주간 리포트에 GenRank.com 원문 링크(e/·c/) 포함")

    # ── v9.2 ④ 첫 화면 보관함·주간 순위 변동 알림·재점검 .ics ───────────────────
    saved_seg = idx.split('id="saved"')[1].split('</aside>')[0] if 'id="saved"' in idx else ""
    ok('id="saved"' in idx and 'data-act="recheck_ics"' in saved_seg and '주간 순위 변동 알림' in saved_seg
       and '2027-01-03' in saved_seg and 'data-moved="64"' in saved_seg,
       "index.html 히어로 안 ‘내 코스 보관함 & 주간 순위 변동 알림(64/91곳) · 재점검 .ics’ 프리렌더")
    ok(idx.index('id="saved"') < idx.index('id="weekly-report"') < idx.index('id="ctl-root"') and 'id="saved"' in idx[:idx.index('id="weekly-report"')],
       "보관함·주간 변동 알림이 첫 화면(히어로)에 위치")
    ok(all(x in appjs for x in ("recheck_ics", "buildRecheckIcs", "RRULE:FREQ=WEEKLY;COUNT=8", "shelfAlertHtml", "movementInfo")),
       "app.js — 보관함·주간 변동 알림 렌더 + 다음 측정일 재점검 .ics(RRULE 주간 반복)")
    ok("catLinksOf" in appjs and "find-link-cat" in appjs, "app.js — 발견 카드 분야(/c/) 원문 링크 렌더")

    # ── v9.4 AI 코스 파탄 시뮬레이터 ───────────────────────────────────────────
    ok('id="chaos-dock"' in idx and 'id="survival-card"' in idx and 'id="durability"' in idx,
       "index.html — 돌발 변수 도크(#chaos-dock) · 코스 생존율 카드(#survival-card) · 내구성 랭킹(#durability) 프리렌더")
    ok(idx.count('data-act="chaos"') == 5 and all(k in idx for k in ('data-chaos="rain"', 'data-chaos="late60"', 'data-chaos="transit15"', 'data-chaos="wait40"', 'data-chaos="taxi2x"')),
       "index.html — 돌발 변수 토글 칩 5종(비·늦잠·지하철·웨이팅·택시)")
    ok(idx.count('data-act="chaos_preset"') == 3 and 'data-act="chaos_reset"' in idx and '내 코스 파탄 테스트하기' in idx,
       "index.html — 원클릭 프리셋 3종 · 초기화 버튼 · 히어로 주 CTA ‘⚡ 내 코스 파탄 테스트하기’")
    ok('코스 생존율' in idx and '생존율 산식' in idx and '플랜B 자동 적용' in idx and '플랜B 보험 .ics' in idx,
       "index.html — 코스 생존율 게이지 · 산식 공개 · 플랜B 자동 적용 · 플랜B 보험 .ics 버튼")
    ok('id="chaos-insights"' in (ROOT / "insights" / "index.html").read_text(encoding="utf-8"),
       "insights/index.html — 돌발 변수·생존율·플랜B 산식 공개 섹션")
    ok(all(k in appjs for k in ('function evaluateChaos', 'function planB', 'function survivalScore', 'data-act="chaos"', 'plan_b', 'chaos=')),
       "app.js — evaluateChaos·planB·survivalScore·chaos URL(?chaos=) 동기화 코드")
    ok('chaos=' in (ROOT / "scripts" / "build_v9.py").read_text(encoding="utf-8") and 'def evaluate_chaos' in (ROOT / "scripts" / "course_core.py").read_text(encoding="utf-8"),
       "course_core.py·build_v9.py — 같은 산식의 Python 미러(evaluate_chaos·plan_b·worst_day_ranking)")
    # 실데이터 재계산 일치: 정적 생존율·내구성 랭킹
    M2 = cc.Model(cd)
    ai0 = M2.build("seongsu", 1, 2, 100000, "ai", {})
    ids0 = [s["place"]["id"] for s in ai0["stops"]]
    ev0 = cc.evaluate_chaos(M2, "seongsu", 1, 2, 100000, "ai", ids0, {})
    ch_rain = {"rain": True}
    ev_rain = cc.evaluate_chaos(M2, "seongsu", 1, 2, 100000, "ai", ids0, ch_rain)
    pl_rain = cc.plan_b(M2, "seongsu", 1, 2, 100000, "ai", ids0, ch_rain)
    rank = cc.worst_day_ranking(M2)
    naive0 = M2.naive_ai("seongsu", 1, 2, 100000)
    nev0 = cc.evaluate_chaos(M2, "seongsu", 1, 2, 100000, "naive", [s["place"]["id"] for s in naive0["stops"]], {})
    ok(f'width:{ev0["total"]["survival"]}%' in idx and f'width:{nev0["total"]["survival"]}%' in idx
       and f'aria-label="검증 코스 생존율 {ev0["total"]["survival"]}%"' in idx and f'aria-label="AI 1위 그대로 생존율 {nev0["total"]["survival"]}%"' in idx,
       f'index.html — 생존율 게이지 = 실데이터 재계산과 일치 (AI 1위 그대로 {nev0["total"]["survival"]}% · 검증 코스 {ev0["total"]["survival"]}% · 비 {ev_rain["total"]["survival"]}% · 플랜B {pl_rain["eval"]["total"]["survival"]}%)')
    # 연남 늦잠+웨이팅 실측
    yn = M2.build("yeonnam", 1, 2, 100000, "ai", {})
    ch_slp = {"late60": True, "wait40": True}
    ev_slp = cc.evaluate_chaos(M2, "yeonnam", 1, 2, 100000, "ai", [s["place"]["id"] for s in yn["stops"]], ch_slp)
    pl_slp = cc.plan_b(M2, "yeonnam", 1, 2, 100000, "ai", [s["place"]["id"] for s in yn["stops"]], ch_slp)
    ok(str(ev_slp["total"]["survival"]) in idx and str(pl_slp["eval"]["total"]["survival"]) in idx,
       f'index.html — 히어로 실측 수치(연남 늦잠+웨이팅 {ev_slp["total"]["survival"]}% → 플랜B {pl_slp["eval"]["total"]["survival"]}%)')
    ok(f'data-fragile="{rank[0]["area"]} {rank[0]["label"]}"' in idx and f'data-strong="{rank[-1]["area"]} {rank[-1]["label"]}"' in idx
       and len(re.findall(r'<tr><td class="dur-rank">', idx)) == 10,
       f'index.html — 최악의 날 내구성 랭킹 10개 코스 재계산 일치(최악 {rank[0]["area"]} {rank[0]["label"]} {rank[0]["survival"]}% · 1위 {rank[-1]["area"]} {rank[-1]["label"]} {rank[-1]["survival"]}%)')
    ok(rep.get("version") == "v9.4" and "v9.4" in idx and "v9.4" in (ROOT / "index.html").read_text(encoding="utf-8"),
       "버전 표기 v9.4 (footer·weekly_report)")
    ok(all(f"파탄 시뮬레이션" in (ROOT / "course" / a["id"] / "index.html").read_text(encoding="utf-8") for a in cd["areas"]),
       "course/* 5개 권역 페이지 — 파탄 시뮬레이션 요약 섹션")
    css2 = (ROOT / "styles.css").read_text(encoding="utf-8")
    ok(all(x in css2 for x in (".chaos-dock", ".chaos-chip", ".survival", ".surv-meter", ".chaos-pill", ".dur-table", ".pin-rain", ".delay-badge")),
       "styles.css — v9.4 파탄 도크·생존율·도미노 배지·핀·랭킹 스타일")
    css = (ROOT / "styles.css").read_text(encoding="utf-8")
    ok("@media (max-width: 768px)" in css and "@media (max-width: 480px)" in css and ".weekly-report" in css and ".shelf-alert" in css,
       "styles.css — 반응형 @media 768px·480px + 주간 리포트·보관함 알림 스타일")

    # API 키·비밀값 유출 0 — 저장소 전체 텍스트 파일 검사
    leak = []
    secret_re = re.compile(r"grk_[A-Za-z0-9]{8,}")
    skip_dirs = {".git", ".cache", "__pycache__"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in skip_dirs for part in path.parts):
            continue
        if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".pdf", ".ico"):
            continue
        try:
            if secret_re.search(path.read_text(encoding="utf-8", errors="ignore")):
                leak.append(str(path.relative_to(ROOT)))
        except Exception:  # noqa: BLE001
            continue
    ok(not leak, f"저장소 전체 파일 API 키(grk_…) 문자열 없음 ({leak[:3]})")
    ok("secrets.GENRANK_API_KEY" in wsrc and "Bearer " + "grk_" not in wsrc, "워크플로 파일에 키 하드코딩 없음(시크릿 참조만)")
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
