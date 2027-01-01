#!/usr/bin/env python3
"""v9.2 스크린샷 촬영 — 실제 렌더링(Playwright Chromium) 화면을 docs/screenshots/v92-*.png 에 저장.

실행:  LD_LIBRARY_PATH=<sysroot libs> python3 scripts/shoot_v92.py [port]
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
OUT = ROOT / "docs" / "screenshots"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8192
BASE = f"http://127.0.0.1:{PORT}"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--no-sandbox"])

        # 1) 데스크톱 첫 화면 (1280×900) — 히어로 + 보관함/주간 변동 알림 + 주간 리포트
        ctx = b.new_context(viewport={"width": 1280, "height": 900})
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERROR: " + str(e)))
        pg.goto(BASE + "/", wait_until="networkidle")
        pg.wait_for_selector("html[data-ready='1']")
        pg.wait_for_selector("#api-info-banner:not([hidden])")
        pg.screenshot(path=str(OUT / "v92-desktop.png"))

        # 2) 데이터 발견 — 주간 AI 추천 검증 리포트(전수 계산표 펼침)
        pg.set_viewport_size({"width": 1280, "height": 1250})
        pg.click(".wr-details summary")
        pg.wait_for_timeout(150)
        pg.evaluate("window.scrollTo(0, document.getElementById('weekly-report').getBoundingClientRect().top + window.scrollY - 70)")
        pg.wait_for_timeout(150)
        pg.screenshot(path=str(OUT / "v92-discovery.png"))

        # 3) 발견 카드(이 서비스가 아니면 알 수 없던 사실) — 인라인 원문 링크
        pg.set_viewport_size({"width": 1280, "height": 1150})
        pg.evaluate("window.scrollTo(0, document.getElementById('findings-wrap').getBoundingClientRect().top + window.scrollY - 70)")
        pg.wait_for_timeout(150)
        pg.screenshot(path=str(OUT / "v92-findings.png"))

        # 4) 보관함에 저장한 뒤 — 내 코스 보관함 + 주간 순위 변동 알림 + 재점검 .ics
        pg.set_viewport_size({"width": 1280, "height": 900})
        pg.evaluate("window.scrollTo(0, 0)")
        pg.click(".actions button[data-act='save']")
        pg.wait_for_timeout(200)
        pg.locator("#saved").screenshot(path=str(OUT / "v92-saved-alert.png"))
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(100)
        pg.screenshot(path=str(OUT / "v92-desktop-saved.png"))

        # 5) API 오류 상태 (?sim=error) — 오류 배너 + 다시 시도 + 캐시 스냅샷 폴백
        ctx_e = b.new_context(viewport={"width": 1280, "height": 900})
        pe = ctx_e.new_page()
        pe.goto(BASE + "/?sim=error", wait_until="domcontentloaded")
        pe.wait_for_selector("html[data-ready='1']")
        pe.wait_for_selector("#error-banner:not([hidden])")
        pe.wait_for_timeout(150)
        pe.screenshot(path=str(OUT / "v92-error-state.png"))
        ctx_e.close()

        # 6) 모바일 375px — 첫 화면 · 주간 리포트
        ctxm = b.new_context(viewport={"width": 375, "height": 812}, is_mobile=True, has_touch=True)
        pm = ctxm.new_page()
        pm.goto(BASE + "/", wait_until="networkidle")
        pm.wait_for_selector("html[data-ready='1']")
        pm.wait_for_selector("#api-info-banner:not([hidden])")
        pm.screenshot(path=str(OUT / "v92-mobile.png"))
        pm.evaluate("window.scrollTo(0, document.getElementById('weekly-report').getBoundingClientRect().top + window.scrollY - 56)")
        pm.wait_for_timeout(150)
        pm.screenshot(path=str(OUT / "v92-mobile-report.png"))
        # 모바일 보관함 + 주간 변동 알림 (요소)
        pm.evaluate("window.scrollTo(0, 0)")
        pm.wait_for_timeout(100)
        pm.locator("#saved").screenshot(path=str(OUT / "v92-mobile-saved.png"))
        ctxm.close()

        # 7) OG 이미지 변형 샘플 복사 (README 삽입용)
        shutil.copyfile(ROOT / "og-image.png", OUT / "v92-og-image.png")
        shutil.copyfile(ROOT / "og" / "area-seongsu.png", OUT / "v92-og-area-seongsu.png")
        shutil.copyfile(ROOT / "og" / "cat-places-cafes.png", OUT / "v92-og-cat-places-cafes.png")

        b.close()
    print("saved:", sorted(x.name for x in OUT.glob("v92-*.png")))
    if errs:
        print("console errors:", errs[:3])
        sys.exit(1)


if __name__ == "__main__":
    main()
