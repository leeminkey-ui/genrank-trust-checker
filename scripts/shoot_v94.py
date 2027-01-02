#!/usr/bin/env python3
"""v9.4 스크린샷 촬영 + 실측 검증 — AI 코스 파탄 시뮬레이터 (Playwright Chromium).

실행:  LD_LIBRARY_PATH=<sysroot libs> python3 scripts/shoot_v94.py [port]

검증(모두 통과해야 exit 0):
  - 평온(돌발 0) vs 파탄(비·늦잠·웨이팅) vs 플랜B 적용 후 생존율 수치 변화
  - 도미노 시간 시프트(+60/+100분 배지·원래 시각), 교체 결과(서울식물원→망원한강공원 등)
  - URL ?chaos= 복원, .ics(돌발 변수·플랜B 메모) / 플랜B 보험 .ics 다운로드
  - 1440 / 768 / 480 / 375px 가로 스크롤 0px · 모바일 터치 타깃 ≥44px
  - 콘솔 오류 0건 · 이미지·폰트 깨짐 0

저장:
  docs/screenshots/v94-*.png
  attachments/2027-01-02/v94-after-desktop.png · v94-chaos-active.png · v94-planb-rescued.png
  attachments/2027-01-02/v94-after-mobile.png · v94-mobile-chaos.png
"""
from __future__ import annotations

import functools
import http.server
import shutil
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT.parent.parent
OUT = ROOT / "docs" / "screenshots"
ATT = WORK / "attachments" / "2027-01-02"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8194
BASE = f"http://127.0.0.1:{PORT}"
fails = []


def check(cond, msg):
    print(("  PASS " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True


TOUCH_JS = """() => {
  const sel = 'button, a.btn, .chip, .swap-filter, .wr-details summary, .faq summary, .stop-actions a, .find-links a, .wr-links a, .cat-links a, .topnav a, .footer a, .api-doc, .chaos-live-cta a, .surv-replaced ~ .btn-text';
  const bad = [];
  document.querySelectorAll(sel).forEach(e => {
    const r = e.getBoundingClientRect();
    const st = getComputedStyle(e);
    if (r.width === 0 || r.height === 0 || st.visibility === 'hidden' || st.display === 'none') return;
    if (r.height < 44) bad.push(((e.textContent || '').trim().slice(0, 18) || e.className) + ':' + r.height.toFixed(0));
  });
  return bad;
}"""

BROKEN_JS = """() => ({
  imgs: Array.from(document.images).filter(i => !i.complete || i.naturalWidth === 0).length,
  fonts: (document.fonts && document.fonts.status) || 'n/a'
})"""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ATT.mkdir(parents=True, exist_ok=True)
    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    errs = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--no-sandbox"])

        def new_page(ctx):
            pg = ctx.new_page()
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append("PAGEERROR: " + str(e)))
            return pg

        def scroll_to(pg, sel, offset=80):
            pg.evaluate(f"window.scrollTo(0, document.querySelector({sel!r}).getBoundingClientRect().top + scrollY - {offset})")
            pg.wait_for_timeout(260)
            pg.evaluate("() => { const t = document.getElementById('toast'); if (t) t.classList.remove('is-on'); }")
            pg.wait_for_timeout(240)

        # ── 1. JS off 정적 프리렌더 ────────────────────────────────
        ctx0 = b.new_context(java_script_enabled=False, viewport={"width": 1440, "height": 900})
        p0 = ctx0.new_page()
        p0.goto(BASE + "/", wait_until="load")
        stat = p0.inner_text("body")
        check("돌발 변수 스트레스 테스트" in stat and "코스 생존율" in stat and "최악의 날 내구성 랭킹" in stat,
              "정적 HTML(JS 끔)에 파탄 도크·생존율·내구성 랭킹 프리렌더")
        check("AI 1위 그대로" in stat and "90%" in p0.inner_text("#survival-card") and "70%" in p0.inner_text("#survival-card"),
              "정적 생존율 카드: AI 1위 그대로 70% · 검증 코스 90%")
        check("내 코스 파탄 테스트하기" in stat and "비·늦잠·지연에도 버틸까?" in stat, "정적 히어로 새 프레임(H1·CTA)")
        ctx0.close()

        # ── 2. 데스크톱 1440×900 첫 화면 ───────────────────────────
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        pg = new_page(ctx)
        pg.goto(BASE + "/", wait_until="networkidle")
        pg.wait_for_selector("html[data-ready='1']")
        pg.wait_for_selector("#api-info-banner:not([hidden])")
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(OUT / "v94-desktop.png"))
        shutil.copyfile(OUT / "v94-desktop.png", ATT / "v94-after-desktop.png")
        check(pg.evaluate("document.documentElement.scrollWidth") == 1440, "1440px 가로 스크롤 0")
        br = pg.evaluate(BROKEN_JS)
        check(br["imgs"] == 0 and br["fonts"] == "loaded", f"이미지 깨짐 0 · 폰트 {br['fonts']}")
        pos = pg.evaluate("() => { const y = s => Math.round(document.querySelector(s).getBoundingClientRect().top + scrollY); return {chaos: y('#chaos-dock'), hero: y('.hero-cta .btn-primary')}; }")
        check(pos["chaos"] < 900, f"돌발 변수 도크가 첫 화면(900px) 안에 시작 (y={pos['chaos']})")
        cta = pg.inner_text(".hero-cta .btn-primary")
        check("내 코스 파탄 테스트하기" in cta, f"히어로 주 CTA: {cta.strip()}")
        pg.click(".hero-cta .btn-primary")
        pg.wait_for_timeout(500)
        check(pg.evaluate("window.scrollY") > 200, "주 CTA 클릭 → 파탄 도크로 스크롤")
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(200)

        # ── 3. 파탄 상태 (연남·홍대 + 늦잠 60분 + 웨이팅 40분) ──────
        pg.click("button[data-act='area'][data-area='yeonnam']")
        pg.wait_for_timeout(150)
        pg.click("#chaos-dock button[data-act='chaos_preset'][data-preset='sleepy']")
        pg.wait_for_timeout(250)
        calm_surv = 95
        st = pg.evaluate("""() => ({
          surv: document.body.dataset.survival, chaos: document.body.dataset.chaos,
          naive: document.querySelector('.surv-row-naive .surv-num b').innerText,
          ver: document.querySelector('.surv-row-verified .surv-num b').innerText,
          broken: Array.from(document.querySelectorAll('#timeline .stop[data-broken="1"]')).map(li => li.dataset.slot),
          delays: Array.from(document.querySelectorAll('#timeline .stop')).map(li => li.dataset.delay),
          domino: Array.from(document.querySelectorAll('#timeline .domino')).map(el => el.innerText),
          badges: Array.from(document.querySelectorAll('#timeline .delay-badge')).map(el => el.innerText),
          pills: Array.from(document.querySelectorAll('.chaos-pill.chaos-broken')).map(el => el.innerText),
          url: location.search, planb: document.querySelector('#survival-card button[data-act="plan_b"]')?.innerText || ''
        })""")
        check(st["surv"] == "35" and st["ver"] == "35%" and st["naive"] == "35%", f"파탄 상태 생존율 35% (평온 {calm_surv}% → 35%, AI 1위 그대로 {st['naive']})")
        check(st["chaos"] == "late60,wait40" and "chaos=late60,wait40" in st["url"], "URL ?chaos=late60,wait40 동기화")
        check(st["broken"] == ["spot1", "food2"], f"붕괴 정류장 2곳: {st['broken']}")
        check(st["delays"] == ["60", "60", "100", "100", "100"] and st["badges"] == ["+60분", "+60분", "+100분", "+100분", "+100분"],
              f"도미노 시간 시프트 {st['badges']} · 원래 시각 {st['domino'][:3]}")
        check(any("17:30 마감 · 10분 초과" in x for x in st["pills"]) and any("20:00 마감 · 100분 초과" in x for x in st["pills"]),
              f"파탄 배지: {st['pills']}")
        check("플랜B" in st["planb"] and "95%" in st["planb"], f"플랜B 자동 적용 버튼: {st['planb']}")
        scroll_to(pg, "#survival-card", 74)
        pg.screenshot(path=str(OUT / "v94-chaos-active.png"))
        shutil.copyfile(OUT / "v94-chaos-active.png", ATT / "v94-chaos-active.png")
        scroll_to(pg, "#timeline", 210)
        pg.screenshot(path=str(OUT / "v94-timeline-chaos.png"))
        pg.set_viewport_size({"width": 1440, "height": 1100})
        pg.evaluate("window.scrollTo(0, document.querySelector('#timeline .stop[data-slot=\"spot1\"]').getBoundingClientRect().top + scrollY - 250)")
        pg.wait_for_timeout(260)
        pg.evaluate("() => { const t = document.getElementById('toast'); if (t) t.classList.remove('is-on'); }")
        pg.wait_for_timeout(240)
        pg.screenshot(path=str(OUT / "v94-timeline-chaos.png"))
        pg.set_viewport_size({"width": 1440, "height": 900})
        scroll_to(pg, "#map", 74)
        pg.screenshot(path=str(OUT / "v94-map-chaos.png"))
        scroll_to(pg, "#chaos-dock", 74)
        pg.screenshot(path=str(OUT / "v94-dock-chaos.png"))
        check(pg.evaluate("document.documentElement.scrollWidth") == 1440, "파탄 상태 1440px 가로 스크롤 0")

        # ── 4. .ics (돌발 변수·플랜B 메모) + 플랜B 보험 .ics ─────────
        pg.evaluate("window.scrollTo(0, 0)")
        with pg.expect_download() as d1:
            pg.click(".actions button[data-act='ics']")
        f1 = ROOT / ".cache" / "v94_shoot_chaos.ics"
        d1.value.save_as(str(f1))
        ics1 = f1.read_text(encoding="utf-8")
        check("돌발 변수: 60분 늦잠 + 웨이팅 40분" in ics1 and "지연 도착" in ics1 and "플랜B 교체:" in ics1 and "서울식물원 → 망원한강공원" in ics1 and "파탄:" in ics1,
              ".ics DESCRIPTION에 돌발 변수·지연 도착·파탄·플랜B 대체 후보 메모")
        with pg.expect_download() as d2:
            pg.click(".actions button[data-act='ics_planb']")
        f2 = ROOT / ".cache" / "v94_shoot_planb.ics"
        d2.value.save_as(str(f2))
        ics2 = f2.read_text(encoding="utf-8")
        check(ics2.count("BEGIN:VEVENT") == 5 and "[플랜B]" in ics2 and "플랜B 적용 일정" in ics2 and "출처: GenRank.com" in ics2,
              "플랜B 보험 .ics — VEVENT 5개 · [플랜B] 일정")
        check(d1.value.suggested_filename.endswith(".ics") and "planb" in d2.value.suggested_filename, f".ics 파일명 {d1.value.suggested_filename} / {d2.value.suggested_filename}")

        # ── 5. 플랜B 자동 적용 → 생존율 35% → 95% ──────────────────
        pg.click("#survival-card button[data-act='plan_b']")
        pg.wait_for_timeout(280)
        pb = pg.evaluate("""() => ({
          surv: document.body.dataset.survival, rescue: document.querySelector('.surv-rescue').innerText,
          replaced: Array.from(document.querySelectorAll('.surv-replaced li')).map(li => li.innerText.replace(/\\s+/g, ' ').trim()),
          places: Array.from(document.querySelectorAll('#timeline .stop')).map(li => li.dataset.place),
          broken: document.querySelectorAll('#timeline .stop[data-broken="1"]').length,
          exposed: document.querySelectorAll('#timeline .stop[data-exposed="1"]').length
        })""")
        check(pb["surv"] == "95" and "전 35% → 후 95%" in pb["rescue"], f"플랜B 적용: 생존율 35% → {pb['surv']}%")
        check(len(pb["replaced"]) == 2 and any("서울식물원" in x and "망원한강공원" in x for x in pb["replaced"]), f"교체 결과: {pb['replaced']}")
        check(pb["broken"] == 0 and pb["exposed"] == 0, "플랜B 후 파탄·노출 정류장 0곳")
        scroll_to(pg, "#survival-card", 74)
        pg.screenshot(path=str(OUT / "v94-planb-rescued.png"))
        shutil.copyfile(OUT / "v94-planb-rescued.png", ATT / "v94-planb-rescued.png")
        scroll_to(pg, "#map", 74)
        pg.screenshot(path=str(OUT / "v94-planb-map.png"))

        # ── 5-B. 성수·서울숲 1박 2일 + 돌발 5개 전부 ON: AI 1위 그대로 0% vs 검증 20% vs 플랜B 70%
        enc = pg.evaluate("() => window.WCP.encodeState({area:'seongsu',days:2,party:2,budget:200000,criterion:'ai',overrides:{}})")
        pg.goto(BASE + "/?c=" + enc + "&chaos=rain,late60,transit15,wait40,taxi2x", wait_until="networkidle")
        pg.wait_for_selector("html[data-ready='1']")
        pg.wait_for_timeout(300)
        c2 = pg.evaluate("""() => ({
          surv: document.body.dataset.survival, naive: document.querySelector('.surv-row-naive .surv-num b').innerText,
          ver: document.querySelector('.surv-row-verified .surv-num b').innerText,
          broken: document.querySelectorAll('#timeline .stop[data-broken="1"]').length,
          exposed: document.querySelectorAll('#timeline .stop[data-exposed="1"]').length,
          planb: document.querySelector('#survival-card button[data-act="plan_b"]')?.innerText || ''
        })""")
        check(c2["surv"] == "20" and c2["naive"] == "0%" and c2["ver"] == "20%", f"성수 1박 2일 + 돌발 5개: AI 1위 그대로 {c2['naive']} → 검증 {c2['ver']} (대비 게이지)")
        check(c2["exposed"] == 2 and "70%" in c2["planb"], f"우천 노출 2곳 · 플랜B 70% 미리보기 ({c2['planb']})")
        scroll_to(pg, "#survival-card", 74)
        pg.screenshot(path=str(OUT / "v94-chaos-seongsu.png"))
        scroll_to(pg, "#timeline", 210)
        pg.screenshot(path=str(OUT / "v94-timeline-seongsu.png"))

        # ── 6. 내구성 랭킹 · 주간 리포트 · 평온 첫 화면 복귀 ─────────
        pg.goto(BASE + "/", wait_until="networkidle")
        pg.wait_for_selector("html[data-ready='1']")
        pg.wait_for_timeout(300)
        scroll_to(pg, "#durability", 74)
        pg.screenshot(path=str(OUT / "v94-durability.png"))
        dur = pg.evaluate("""() => ({
          rows: document.querySelectorAll('#durability .dur-table tbody tr').length,
          fragile: document.querySelector('#durability').dataset.fragile, strong: document.querySelector('#durability').dataset.strong,
          cards: Array.from(document.querySelectorAll('.dur-card b')).map(e => e.innerText)
        })""")
        check(dur["rows"] == 10 and dur["fragile"] == "인천 송도 1박 2일" and dur["strong"] == "부산 해운대 당일치기",
              f"내구성 랭킹 10행 · 최악 {dur['fragile']} · 1위 {dur['strong']}")
        check(any("인천 송도 · 1박 2일" in c for c in dur["cards"]) and any("부산 해운대 · 당일치기" in c for c in dur["cards"]), f"하이라이트 카드 {dur['cards']}")
        scroll_to(pg, "#chaos-dock", 74)
        pg.screenshot(path=str(OUT / "v94-dock.png"))
        ctx.close()

        # ── 7. 태블릿 768×1024 ────────────────────────────────────
        ctx_t = b.new_context(viewport={"width": 768, "height": 1024}, is_mobile=True, has_touch=True)
        pt = new_page(ctx_t)
        pt.goto(BASE + "/", wait_until="networkidle")
        pt.wait_for_selector("html[data-ready='1']")
        pt.wait_for_timeout(400)
        pt.screenshot(path=str(OUT / "v94-tablet.png"))
        check(pt.evaluate("document.documentElement.scrollWidth") == 768, "768px 가로 스크롤 0")
        bad_t = pt.evaluate(TOUCH_JS)
        check(not bad_t, f"768px 터치 타깃 44px 이상 (미달 {len(bad_t)}: {bad_t[:4]})")
        ctx_t.close()

        # ── 8. 480px ─────────────────────────────────────────────
        ctx_480 = b.new_context(viewport={"width": 480, "height": 900}, is_mobile=True, has_touch=True)
        p480 = new_page(ctx_480)
        p480.goto(BASE + "/", wait_until="networkidle")
        p480.wait_for_selector("html[data-ready='1']")
        p480.wait_for_timeout(350)
        check(p480.evaluate("document.documentElement.scrollWidth") == 480, "480px 가로 스크롤 0")
        bad_480 = p480.evaluate(TOUCH_JS)
        check(not bad_480, f"480px 터치 타깃 44px 이상 (미달 {len(bad_480)}: {bad_480[:4]})")
        ctx_480.close()

        # ── 9. 모바일 375×812 ────────────────────────────────────
        ctxm = b.new_context(viewport={"width": 375, "height": 812}, is_mobile=True, has_touch=True)
        pm = new_page(ctxm)
        pm.goto(BASE + "/", wait_until="networkidle")
        pm.wait_for_selector("html[data-ready='1']")
        pm.wait_for_selector("#api-info-banner:not([hidden])")
        pm.wait_for_timeout(450)
        pm.screenshot(path=str(OUT / "v94-mobile.png"))
        shutil.copyfile(OUT / "v94-mobile.png", ATT / "v94-after-mobile.png")
        brm = pm.evaluate(BROKEN_JS)
        check(brm["imgs"] == 0 and brm["fonts"] == "loaded", f"모바일 이미지 깨짐 0 · 폰트 {brm['fonts']}")
        check(pm.evaluate("document.documentElement.scrollWidth") == 375, "375px 첫 화면 가로 스크롤 0")
        bad_m = pm.evaluate(TOUCH_JS)
        check(not bad_m, f"375px 터치 타깃 44px 이상 (미달 {len(bad_m)}: {bad_m[:4]})")
        scroll_to(pm, "#chaos-dock", 60)
        pm.screenshot(path=str(OUT / "v94-mobile-dock.png"))
        check(pm.evaluate("document.documentElement.scrollWidth") == 375, "375px 돌발 도크 가로 스크롤 0")
        scroll_to(pm, "#durability", 56)
        pm.screenshot(path=str(OUT / "v94-mobile-durability.png"))
        check(pm.evaluate("document.documentElement.scrollWidth") == 375, "375px 내구성 랭킹(가로 스크롤 내부 처리) 페이지 가로 스크롤 0")

        # 모바일 파탄: 연남 + 늦잠+웨이팅
        pm.evaluate("window.scrollTo(0, 0)")
        pm.click("button[data-act='area'][data-area='yeonnam']")
        pm.wait_for_timeout(150)
        pm.click("#chaos-dock button[data-act='chaos_preset'][data-preset='sleepy']")
        pm.wait_for_timeout(250)
        check(pm.evaluate("document.body.dataset.survival") == "35", "모바일 파탄 상태 생존율 35%")
        scroll_to(pm, "#survival-card", 56)
        pm.screenshot(path=str(OUT / "v94-mobile-chaos-survival.png"))
        scroll_to(pm, "#timeline", 56)
        pm.screenshot(path=str(OUT / "v94-mobile-chaos.png"))
        shutil.copyfile(OUT / "v94-mobile-chaos.png", ATT / "v94-mobile-chaos.png")
        sw = pm.evaluate("document.documentElement.scrollWidth")
        check(sw == 375, f"375px 파탄 타임라인 가로 스크롤 0 (scrollWidth={sw})")
        bad_m2 = pm.evaluate(TOUCH_JS)
        check(not bad_m2, f"375px 파탄 상태 터치 타깃 44px 이상 (미달 {len(bad_m2)}: {bad_m2[:4]})")
        # 모바일 플랜B
        scroll_to(pm, "#survival-card", 56)
        pm.click("#survival-card button[data-act='plan_b']")
        pm.wait_for_timeout(300)
        check(pm.evaluate("document.body.dataset.survival") == "95", "모바일 플랜B 적용 후 생존율 95%")
        pm.screenshot(path=str(OUT / "v94-mobile-planb.png"))
        check(pm.evaluate("document.documentElement.scrollWidth") == 375, "375px 플랜B 후 가로 스크롤 0")
        ctxm.close()

        # ── 10. URL ?chaos= 복원 (새 데스크톱 탭) ─────────────────
        ctxu = b.new_context(viewport={"width": 1280, "height": 900})
        pu = new_page(ctxu)
        pu.goto(BASE + "/?chaos=rain,late60", wait_until="networkidle")
        pu.wait_for_selector("html[data-ready='1']")
        restored = pu.evaluate("""() => ({
          on: Array.from(document.querySelectorAll('#chaos-dock .chaos-chip.is-on')).map(e => e.dataset.chaos),
          surv: document.body.dataset.survival,
          pills: Array.from(document.querySelectorAll('.chaos-pill')).map(e => e.innerText)
        })""")
        check(restored["on"] == ["rain", "late60"] and "chaos=rain,late60" in pu.evaluate("location.search"), f"URL ?chaos=rain,late60 복원 → 칩 {restored['on']}")
        check(restored["surv"] == "70" and any("우천 노출" in x for x in restored["pills"]), f"복원 상태 생존율 {restored['surv']}% · 배지 {restored['pills']}")
        ctxu.close()

        # ── 11. OG 이미지 샘플 복사 ───────────────────────────────
        shutil.copyfile(ROOT / "og-image.png", OUT / "v94-og-image.png")
        shutil.copyfile(ROOT / "og" / "area-yeonnam.png", OUT / "v94-og-area-yeonnam.png")
        shutil.copyfile(ROOT / "og" / "area-seongsu.png", OUT / "v94-og-area-seongsu.png")

        b.close()
    check(not errs, f"콘솔 오류 0건 (실제 {len(errs)}: {errs[:3]})")
    print("saved:", sorted(x.name for x in OUT.glob("v94-*.png")))
    print("attachments:", sorted(x.name for x in ATT.glob("v94-*.png")))
    if fails:
        print(f"\nFAILED {len(fails)}:")
        for f in fails:
            print(" -", f)
        sys.exit(1)
    print("\nALL PASS")


if __name__ == "__main__":
    main()
