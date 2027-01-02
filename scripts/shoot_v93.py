#!/usr/bin/env python3
"""v9.3 스크린샷 촬영 — 실제 렌더링(Playwright Chromium) 화면을 docs/screenshots/v93-*.png 에 저장.

실행:  LD_LIBRARY_PATH=<sysroot libs> python3 scripts/shoot_v93.py [port]

검증(모두 통과해야 exit 0):
  - 콘솔 오류 0건 (모든 화면)
  - 1440 / 768 / 480 / 375px 가로 스크롤 0px (scrollWidth == viewport)
  - 모바일(375·480·768px) 터치 타깃 최소 44px
  - 이미지·폰트 깨짐 0
  - 1280×900 첫 화면: 주간 리포트 y < 520 · 보관함 y < 900 (E2E 기준과 동일)
"""
from __future__ import annotations

import functools
import http.server
import shutil
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8193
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
  const sel = 'button, a.btn, .chip, .swap-filter, .wr-details summary, .faq summary, .stop-actions a, .find-links a, .wr-links a, .cat-links a, .topnav a, .footer a, .api-doc';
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

        # ── 데스크톱 1440×900 첫 화면 ─────────────────────────────
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        pg = new_page(ctx)
        pg.goto(BASE + "/", wait_until="networkidle")
        pg.wait_for_selector("html[data-ready='1']")
        pg.wait_for_selector("#api-info-banner:not([hidden])")
        pg.wait_for_timeout(450)
        pg.screenshot(path=str(OUT / "v93-desktop.png"))
        br = pg.evaluate(BROKEN_JS)
        check(br["imgs"] == 0, f"데스크톱 이미지 깨짐 0 (broken={br['imgs']}, fonts={br['fonts']})")
        check(pg.evaluate("document.documentElement.scrollWidth") == 1440, "1440px 가로 스크롤 0")

        # ── 주간 AI 추천 검증 리포트 (전수 계산표 펼침) ─────────────
        pg.set_viewport_size({"width": 1440, "height": 1150})
        pg.click(".wr-details summary")
        pg.wait_for_timeout(200)
        pg.evaluate("window.scrollTo(0, document.getElementById('weekly-report').getBoundingClientRect().top + scrollY - 70)")
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(OUT / "v93-report.png"))
        pg.click(".wr-details summary")
        pg.wait_for_timeout(100)

        # ── 타임라인 + SVG 동선 지도 (스티키 요약 아래로 정렬) ─────────
        pg.set_viewport_size({"width": 1440, "height": 1260})
        pg.evaluate("window.scrollTo(0, document.querySelector('.layout').getBoundingClientRect().top + scrollY - 214)")
        pg.wait_for_timeout(250)
        pg.screenshot(path=str(OUT / "v93-timeline.png"))

        # ── 발견 카드 (패널 단위 · 전체 페이지 캡처에서 패널 영역만 잘라 스티키 겹침 없이) ──
        pg.set_viewport_size({"width": 1440, "height": 1150})
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)
        box = pg.evaluate("""() => {
          const r = document.getElementById('findings-wrap').getBoundingClientRect();
          return {x: Math.floor(r.x + scrollX), y: Math.floor(r.y + scrollY), w: Math.ceil(r.width), h: Math.ceil(r.height)};
        }""")
        full_path = OUT / ".tmp_v93_full.png"
        pg.screenshot(path=str(full_path), full_page=True)
        im = Image.open(full_path)
        im.crop((box["x"], box["y"], box["x"] + box["w"], box["y"] + box["h"])).save(OUT / "v93-findings.png")
        im.close()
        full_path.unlink()

        # ── 정류장 교체 패널 ────────────────────────────────────────
        pg.set_viewport_size({"width": 1440, "height": 1050})
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)
        pg.click(".stop[data-slot='cafe1'] button[data-act='swap']")
        pg.wait_for_selector(".swap-panel[data-swap='cafe1']")
        pg.evaluate("window.scrollTo(0, document.querySelector('.stop[data-slot=\"cafe1\"]').getBoundingClientRect().top + scrollY - 300)")
        pg.wait_for_timeout(250)
        pg.screenshot(path=str(OUT / "v93-swap.png"))
        pg.click(".swap-panel[data-swap='cafe1'] button[data-act='close_swap']")
        pg.wait_for_timeout(120)

        # ── 보관함 저장 상태 (첫 화면) ─────────────────────────────
        pg.set_viewport_size({"width": 1440, "height": 900})
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)
        pg.click(".actions button[data-act='save']")
        pg.wait_for_timeout(250)
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(150)
        pg.screenshot(path=str(OUT / "v93-saved.png"))

        # ── 영업조건 충돌 상태 (강릉 점심 → 하남돼지집 16:00 오픈) ──────
        pg.set_viewport_size({"width": 1440, "height": 1150})
        pg.click("button[data-act='area'][data-area='gangneung']")
        pg.wait_for_timeout(200)
        pg.click(".stop[data-slot='food1'] button[data-act='swap']")
        pg.wait_for_selector(".swap-panel[data-swap='food1']")
        pg.click(".swap-panel[data-swap='food1'] button[data-act='pick'][data-place='gangneung-f-hanam']")
        pg.wait_for_timeout(250)
        pg.evaluate("window.scrollTo(0, document.getElementById('ctl-root').getBoundingClientRect().top + scrollY - 70)")
        pg.wait_for_timeout(250)
        pg.screenshot(path=str(OUT / "v93-conflict.png"))
        ctx.close()

        # ── API 오류 상태 (?sim=error) ──────────────────────────────
        ctx_e = b.new_context(viewport={"width": 1440, "height": 900})
        pe = new_page(ctx_e)
        pe.goto(BASE + "/?sim=error", wait_until="domcontentloaded")
        pe.wait_for_selector("html[data-ready='1']")
        pe.wait_for_selector("#error-banner:not([hidden])")
        pe.evaluate("window.scrollTo(0, document.getElementById('api-bar').getBoundingClientRect().top + scrollY - 130)")
        pe.wait_for_timeout(200)
        pe.screenshot(path=str(OUT / "v93-error.png"))
        ctx_e.close()

        # ── 태블릿 768×1024 ────────────────────────────────────────
        ctx_t = b.new_context(viewport={"width": 768, "height": 1024}, is_mobile=True, has_touch=True)
        pt = new_page(ctx_t)
        pt.goto(BASE + "/", wait_until="networkidle")
        pt.wait_for_selector("html[data-ready='1']")
        pt.wait_for_timeout(450)
        pt.screenshot(path=str(OUT / "v93-tablet.png"))
        check(pt.evaluate("document.documentElement.scrollWidth") == 768, "768px 가로 스크롤 0")
        bad_t = pt.evaluate(TOUCH_JS)
        check(not bad_t, f"768px 터치 타깃 44px 이상 (미달 {len(bad_t)}: {bad_t[:4]})")
        ctx_t.close()

        # ── 480px 가로 스크롤·터치 타깃 ──────────────────────────────
        ctx_480 = b.new_context(viewport={"width": 480, "height": 900}, is_mobile=True, has_touch=True)
        p480 = new_page(ctx_480)
        p480.goto(BASE + "/", wait_until="networkidle")
        p480.wait_for_selector("html[data-ready='1']")
        p480.wait_for_timeout(350)
        check(p480.evaluate("document.documentElement.scrollWidth") == 480, "480px 가로 스크롤 0")
        bad_480 = p480.evaluate(TOUCH_JS)
        check(not bad_480, f"480px 터치 타깃 44px 이상 (미달 {len(bad_480)}: {bad_480[:4]})")
        ctx_480.close()

        # ── 모바일 375×812 ─────────────────────────────────────────
        ctxm = b.new_context(viewport={"width": 375, "height": 812}, is_mobile=True, has_touch=True)
        pm = new_page(ctxm)
        pm.goto(BASE + "/", wait_until="networkidle")
        pm.wait_for_selector("html[data-ready='1']")
        pm.wait_for_selector("#api-info-banner:not([hidden])")
        pm.wait_for_timeout(450)
        pm.screenshot(path=str(OUT / "v93-mobile.png"))
        br = pm.evaluate(BROKEN_JS)
        check(br["imgs"] == 0, f"모바일 이미지 깨짐 0 (broken={br['imgs']}, fonts={br['fonts']})")
        check(pm.evaluate("document.documentElement.scrollWidth") == 375, "375px 가로 스크롤 0")
        bad_m = pm.evaluate(TOUCH_JS)
        check(not bad_m, f"375px 터치 타깃 44px 이상 (미달 {len(bad_m)}: {bad_m[:4]})")

        pm.locator("#saved").screenshot(path=str(OUT / "v93-mobile-saved.png"))

        pm.evaluate("window.scrollTo(0, document.getElementById('weekly-report').getBoundingClientRect().top + scrollY - 56)")
        pm.wait_for_timeout(200)
        pm.screenshot(path=str(OUT / "v93-mobile-report.png"))

        pm.evaluate("window.scrollTo(0, document.querySelector('.layout').getBoundingClientRect().top + scrollY - 56)")
        pm.wait_for_timeout(200)
        pm.screenshot(path=str(OUT / "v93-mobile-timeline.png"))

        pm.evaluate("window.scrollTo(0, document.getElementById('map').getBoundingClientRect().top + scrollY - 56)")
        pm.wait_for_timeout(200)
        pm.screenshot(path=str(OUT / "v93-mobile-map.png"))

        # 모바일: 전수 계산표 펼침 (가로 스크롤 없음)
        pm.click(".wr-details summary")
        pm.wait_for_timeout(200)
        pm.evaluate("window.scrollTo(0, document.querySelector('.wr-details').getBoundingClientRect().top + scrollY - 80)")
        pm.wait_for_timeout(200)
        pm.screenshot(path=str(OUT / "v93-mobile-table.png"))
        check(pm.evaluate("document.documentElement.scrollWidth") == 375, "375px 전수 계산표 펼침 가로 스크롤 0")
        pm.click(".wr-details summary")
        pm.wait_for_timeout(100)

        # 모바일: 교체 패널
        pm.evaluate("window.scrollTo(0, 0)")
        pm.wait_for_timeout(100)
        pm.click(".stop[data-slot='cafe1'] button[data-act='swap']")
        pm.wait_for_selector(".swap-panel[data-swap='cafe1']")
        pm.evaluate("window.scrollTo(0, document.querySelector('.stop[data-slot=\"cafe1\"]').getBoundingClientRect().top + scrollY - 70)")
        pm.wait_for_timeout(250)
        pm.screenshot(path=str(OUT / "v93-mobile-swap.png"))
        check(pm.evaluate("document.documentElement.scrollWidth") == 375, "375px 교체 패널 가로 스크롤 0")
        ctxm.close()

        # ── 1280×900 첫 화면 지표 (E2E 기준) ─────────────────────────
        ctx_1280 = b.new_context(viewport={"width": 1280, "height": 900})
        p12 = new_page(ctx_1280)
        p12.goto(BASE + "/", wait_until="networkidle")
        p12.wait_for_selector("html[data-ready='1']")
        p12.wait_for_timeout(300)
        pos = p12.evaluate("""() => {
          const y = s => Math.round(document.querySelector(s).getBoundingClientRect().top + scrollY);
          return {wr: y('#weekly-report'), saved: y('#saved'), ctl: y('#ctl-root'), cta: document.querySelector('.hero-cta .btn-primary').innerText.trim()};
        }""")
        check(pos["wr"] < 520, f"1280×900 주간 리포트 y={pos['wr']} < 520")
        check(pos["saved"] < 900, f"1280×900 보관함 y={pos['saved']} < 900")
        check("내 주말 코스 바로 검증하기" in pos["cta"], f"히어로 주 CTA 문구: {pos['cta']}")
        ctx_1280.close()

        # ── OG 이미지 변형 샘플 복사 ────────────────────────────────
        shutil.copyfile(ROOT / "og-image.png", OUT / "v93-og-image.png")
        shutil.copyfile(ROOT / "og" / "area-seongsu.png", OUT / "v93-og-area-seongsu.png")
        shutil.copyfile(ROOT / "og" / "cat-places-cafes.png", OUT / "v93-og-cat-places-cafes.png")

        b.close()
    check(not errs, f"콘솔 오류 0건 (실제 {len(errs)}: {errs[:3]})")
    print("saved:", sorted(x.name for x in OUT.glob("v93-*.png")))
    if fails:
        print(f"\nFAILED {len(fails)}:")
        for f in fails:
            print(" -", f)
        sys.exit(1)
    print("\nALL PASS")


if __name__ == "__main__":
    main()
