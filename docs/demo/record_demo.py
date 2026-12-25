#!/usr/bin/env python3
"""GenRank 신뢰도 검증기 시연 화면 녹화 (Playwright, 실제 배포 사이트).

- https://leeminkey-ui.github.io/genrank-trust-checker/ 를 헤드리스 Chromium으로 열어
  검색 → 신호등 리포트 → AI 6곳 합의 → 출처 추적(genrank.com 4위) → 실제 질문·답변 → 4주 안정성 → 판단 기준
  순서로 실제 조작하고 화면을 녹화한다.
- 모든 동작은 절대 시각(장면 시작 + 상대 시각)에 맞춰 진행한다(시간 기반 이징).
- 타임라인은 build_timeline.py가 만든 timeline.json(session 초)을 따른다.
- 출력: recording/raw.webm, recording/record_log.json

실행:
  LD_LIBRARY_PATH=/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu \
  TMPDIR=/workspace/.tmp python3 record_demo.py
"""
import asyncio
import json
import os
import shutil
import time

from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
REC_DIR = os.path.join(HERE, "recording")
BASE = "https://leeminkey-ui.github.io/genrank-trust-checker/"

CURSOR_JS = r"""
(() => {
  const init = () => {
    if (document.getElementById('__demo_cursor')) return;
    const c = document.createElement('div');
    c.id = '__demo_cursor';
    c.style.cssText = 'position:fixed;left:0;top:0;width:30px;height:30px;z-index:2147483647;pointer-events:none;will-change:transform;filter:drop-shadow(0 2px 3px rgba(0,0,0,.35));';
    c.innerHTML = '<svg width="30" height="30" viewBox="0 0 24 24"><path d="M4 2 L4 20.2 L9.4 15.3 L12.7 22.2 L15.7 20.8 L12.4 14.1 L19.6 13.9 Z" fill="#1d1812" stroke="#ffffff" stroke-width="1.5" stroke-linejoin="round"/></svg>';
    (document.body || document.documentElement).appendChild(c);
    window.addEventListener('mousemove', (e) => {
      c.style.transform = 'translate(' + e.clientX + 'px,' + e.clientY + 'px)';
    }, true);
    window.addEventListener('mousedown', (e) => {
      const r = document.createElement('div');
      r.style.cssText = 'position:fixed;left:' + e.clientX + 'px;top:' + e.clientY + 'px;width:10px;height:10px;margin:-5px 0 0 -5px;border-radius:50%;background:rgba(200,71,43,.55);z-index:2147483646;pointer-events:none;';
      document.body.appendChild(r);
      r.animate([
        { transform: 'scale(1)', opacity: .85 },
        { transform: 'scale(5.5)', opacity: 0 }
      ], { duration: 420, easing: 'ease-out' }).onfinish = () => r.remove();
    }, true);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
"""


class Clk:
    def __init__(self):
        self.t0 = time.monotonic()

    def now(self):
        return time.monotonic() - self.t0


clk = Clk()
cur = [1620.0, 880.0]
log = {"events": []}


def mark(name):
    t = clk.now()
    log["events"].append({"name": name, "t": round(t, 3)})
    print(f"[{t:8.2f}] {name}", flush=True)
    return t


async def until(t):
    while True:
        d = t - clk.now()
        if d <= 0:
            return
        await asyncio.sleep(min(d, 0.03))


def ease(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


async def move_to_time(page, x, y, t_start, t_end):
    """t_start~t_end 사이에 (x,y)로 커서 이동(시간 기준 이징)."""
    cx, cy = cur
    x = max(2.0, min(1918.0, x))
    y = max(2.0, min(1078.0, y))
    span = max(0.05, t_end - t_start)
    while True:
        p = (clk.now() - t_start) / span
        if p >= 1:
            break
        e = ease(p)
        await page.mouse.move(cx + (x - cx) * e, cy + (y - cy) * e)
        await asyncio.sleep(0.022)
    await page.mouse.move(x, y)
    cur[0], cur[1] = x, y


async def scroll_to_time(page, y, t_start, t_end):
    """t_start~t_end 사이에 y 위치로 부드럽게 스크롤(시간 기준 이징)."""
    maxy = await page.evaluate("Math.max(0, document.documentElement.scrollHeight - window.innerHeight)")
    y = max(0.0, min(float(y), float(maxy)))
    cur_y = await page.evaluate("window.scrollY")
    span = max(0.05, t_end - t_start)
    while True:
        p = (clk.now() - t_start) / span
        if p >= 1:
            break
        e = ease(p)
        await page.evaluate("(v) => window.scrollTo({top: v, left: 0, behavior: 'instant'})", cur_y + (y - cur_y) * e)
        await asyncio.sleep(0.022)
    await page.evaluate("(v) => window.scrollTo({top: v, left: 0, behavior: 'instant'})", y)


async def press(page, hold=0.07):
    await page.mouse.down()
    await asyncio.sleep(hold)
    await page.mouse.up()


async def center(page, selector=None, nth=0, has_text=None, loc=None, dy=0.0):
    if loc is None:
        loc = page.locator(selector)
        if has_text:
            loc = loc.filter(has_text=has_text)
        loc = loc.nth(nth)
    b = await loc.bounding_box()
    if b is None:
        raise RuntimeError(f"no bounding box for {selector} nth={nth} has_text={has_text}")
    return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2 + dy


async def main():
    tl = json.load(open(os.path.join(HERE, "timeline.json"), encoding="utf-8"))
    S = tl["session"]
    if os.path.isdir(REC_DIR):
        shutil.rmtree(REC_DIR)
    os.makedirs(REC_DIR, exist_ok=True)

    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--no-sandbox", "--force-color-profile=srgb"])
        ctx = await b.new_context(
            viewport={"width": 1920, "height": 1080}, device_scale_factor=1, locale="ko-KR",
            record_video_dir=REC_DIR, record_video_size={"width": 1920, "height": 1080},
        )
        await ctx.add_init_script(CURSOR_JS)
        clk.__init__()
        page = await ctx.new_page()
        mark("page_created")
        errors = []
        page.on("console", lambda m: errors.append("console:" + m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append("pageerror:" + str(e)))

        await page.goto(BASE, wait_until="networkidle")
        await page.wait_for_selector("#search-input")
        await page.evaluate("document.fonts.ready.then(() => 1)")
        await page.mouse.move(1620, 880)
        await asyncio.sleep(0.55)
        A1 = clk.now()
        V0 = A1 - 0.2
        log["V0"] = round(V0, 3)
        log["A1"] = round(A1, 3)
        mark("home_ready")

        T = {k: V0 + S[k] for k in ["S1", "S2", "S3", "S4", "S5", "S6", "S7"]}

        # ── S1: 홈 → 검색(chatgpt) → 드롭다운 → 클릭 → 리포트 ──────────
        ix, iy = await center(page, "#search-input")
        await until(T["S1"] + 3.3)
        await move_to_time(page, ix, iy, T["S1"] + 3.3, T["S1"] + 4.3)
        await until(T["S1"] + 4.4)
        await press(page)
        await until(T["S1"] + 4.55)
        await page.keyboard.type("chatgpt", delay=130)
        await asyncio.sleep(0.35)
        await page.wait_for_selector("#search-results .search-item")
        rx, ry = await center(page, "#search-results .search-item", 0)
        await until(T["S1"] + 8.0)
        await move_to_time(page, rx, ry, T["S1"] + 8.0, T["S1"] + 8.6)
        await until(T["S1"] + 13.68)
        mark("click_search_result")
        await press(page)
        await page.wait_for_selector(".signal")
        await page.evaluate("document.fonts.ready.then(() => 1)")
        mark("report_opened")

        # ── S2: 신호등 리포트(요약) ──────────────────────────────────
        x, y = await center(page, ".ring")
        await until(T["S2"] + 1.8)
        await move_to_time(page, x, y, T["S2"] + 1.8, T["S2"] + 2.5)
        await until(T["S2"] + 4.0)
        await scroll_to_time(page, 120, T["S2"] + 4.0, T["S2"] + 4.8)
        x, y = await center(page, ".signals .signal", 1)
        await until(T["S2"] + 6.6)
        await move_to_time(page, x, y, T["S2"] + 6.6, T["S2"] + 7.3)
        x, y = await center(page, ".signals .signal", 2)
        await until(T["S2"] + 9.0)
        await move_to_time(page, x, y, T["S2"] + 9.0, T["S2"] + 9.7)
        await until(T["S2"] + 11.0)
        await scroll_to_time(page, 440, T["S2"] + 11.0, T["S2"] + 11.8)
        x, y = await center(page, ".compare-table")
        await until(T["S2"] + 12.4)
        await move_to_time(page, x, y, T["S2"] + 12.4, T["S2"] + 13.1)
        await until(T["S2"] + 14.0)
        await scroll_to_time(page, 0, T["S2"] + 14.0, T["S2"] + 14.8)
        x, y = await center(page, ".verdict-sentence")
        await until(T["S2"] + 15.8)
        await move_to_time(page, x, y, T["S2"] + 15.8, T["S2"] + 16.5)
        x, y = await center(page, 'a.tab[href$="/consensus"]')
        await until(T["S2"] + 20.1)
        await move_to_time(page, x, y, T["S2"] + 20.1, T["S2"] + 20.6)
        await until(T["S2"] + 20.82)
        mark("click_tab_consensus")
        await press(page)
        await page.wait_for_selector(".model-card")
        await asyncio.sleep(0.12)

        # ── S3: AI 6곳 합의 ─────────────────────────────────────────
        await until(T["S3"] + 0.2)
        await scroll_to_time(page, 740, T["S3"] + 0.2, T["S3"] + 0.95)
        for t0, nth in [(2.0, 0), (4.0, 1), (6.2, 2), (8.2, 4), (10.5, 5)]:
            x, y = await center(page, ".model-card", nth)
            await until(T["S3"] + t0)
            await move_to_time(page, x, y, T["S3"] + t0, T["S3"] + t0 + 0.6)
        await until(T["S3"] + 14.3)
        await scroll_to_time(page, 1290, T["S3"] + 14.3, T["S3"] + 15.1)
        x, y = await center(page, ".heat-table tr.is-current")
        await until(T["S3"] + 15.4)
        await move_to_time(page, x, y, T["S3"] + 15.4, T["S3"] + 16.0)
        await until(T["S3"] + 16.5)
        await scroll_to_time(page, 0, T["S3"] + 16.5, T["S3"] + 17.0)
        x, y = await center(page, 'a.tab[href$="/sources"]')
        await until(T["S3"] + 17.25)
        await move_to_time(page, x, y, T["S3"] + 17.25, T["S3"] + 17.6)
        await until(T["S3"] + 17.82)
        mark("click_tab_sources")
        await press(page)
        await page.wait_for_selector(".domain-row")
        await asyncio.sleep(0.12)

        # ── S4: 출처 추적 (genrank.com 4위 발견) ────────────────────
        await until(T["S4"] + 0.2)
        await scroll_to_time(page, 745, T["S4"] + 0.2, T["S4"] + 1.0)
        for t0, nth in [(2.5, 0), (4.6, 1), (5.9, 2), (7.6, 3)]:
            x, y = await center(page, ".domain-row", nth)
            await until(T["S4"] + t0)
            await move_to_time(page, x, y, T["S4"] + t0, T["S4"] + t0 + 0.6)
        row4 = page.locator(".domain-row").nth(3)
        x, y = await center(page, None, loc=row4.locator("a").first)
        await until(T["S4"] + 14.3)
        await move_to_time(page, x, y, T["S4"] + 14.3, T["S4"] + 14.9)
        await until(T["S4"] + 17.5)
        await scroll_to_time(page, 2450, T["S4"] + 17.5, T["S4"] + 18.4)
        x, y = await center(page, ".callout.tip")
        await until(T["S4"] + 19.3)
        await move_to_time(page, x, y, T["S4"] + 19.3, T["S4"] + 19.9)
        x, y = await center(page, "span.pill", has_text="3,379")
        await until(T["S4"] + 21.2)
        await move_to_time(page, x, y, T["S4"] + 21.2, T["S4"] + 21.8)
        await until(T["S4"] + 23.85)
        await scroll_to_time(page, 0, T["S4"] + 23.85, T["S4"] + 24.4)
        x, y = await center(page, 'a.tab[href$="/answers"]')
        await until(T["S4"] + 24.42)
        await move_to_time(page, x, y, T["S4"] + 24.42, T["S4"] + 24.68)
        await until(T["S4"] + 24.74)
        mark("click_tab_answers")
        await press(page)
        await page.wait_for_selector("article.answer-card")
        await asyncio.sleep(0.12)

        # ── S5: 실제 질문·답변 ──────────────────────────────────────
        await until(T["S5"] + 0.2)
        await scroll_to_time(page, 750, T["S5"] + 0.2, T["S5"] + 0.95)
        x, y = await center(page, ".q-item", 1)
        await until(T["S5"] + 2.5)
        await move_to_time(page, x, y, T["S5"] + 2.5, T["S5"] + 3.1)
        await until(T["S5"] + 4.1)
        await scroll_to_time(page, 1600, T["S5"] + 4.1, T["S5"] + 4.9)
        x, y = await center(page, "article.answer-card", 0)
        await until(T["S5"] + 8.0)
        await move_to_time(page, x, y, T["S5"] + 8.0, T["S5"] + 8.6)
        x, y = await center(page, "article.answer-card", 1)
        await until(T["S5"] + 10.3)
        await move_to_time(page, x, y, T["S5"] + 10.3, T["S5"] + 10.9)
        await until(T["S5"] + 11.8)
        await scroll_to_time(page, 2050, T["S5"] + 11.8, T["S5"] + 12.5)
        claude = page.locator("article.answer-card").nth(2)
        x, y = await center(page, None, loc=claude.locator("button.expand-btn"))
        await until(T["S5"] + 13.0)
        await move_to_time(page, x, y, T["S5"] + 13.0, T["S5"] + 13.55)
        await until(T["S5"] + 13.98)
        mark("click_expand_claude")
        await press(page)
        await asyncio.sleep(0.35)
        x, y = await center(page, None, loc=claude.locator(".excerpt"))
        await until(T["S5"] + 15.0)
        await move_to_time(page, x, y + 120, T["S5"] + 15.0, T["S5"] + 15.6)
        await until(T["S5"] + 16.55)
        g = page.locator("article.answer-card").nth(4)
        gb = await g.bounding_box()
        sy = await page.evaluate("window.scrollY")
        target = gb["y"] + sy - 64 - 16
        await scroll_to_time(page, target, T["S5"] + 16.55, T["S5"] + 17.35)
        x, y = await center(page, "article.answer-card", 4, dy=-150)
        await until(T["S5"] + 18.2)
        await move_to_time(page, x, y, T["S5"] + 18.2, T["S5"] + 18.8)
        await until(T["S5"] + 18.9)
        await scroll_to_time(page, 0, T["S5"] + 18.9, T["S5"] + 19.35)
        x, y = await center(page, 'a.tab[href$="/stability"]')
        await until(T["S5"] + 19.42)
        await move_to_time(page, x, y, T["S5"] + 19.42, T["S5"] + 19.7)
        await until(T["S5"] + 19.78)
        mark("click_tab_stability")
        await press(page)
        await page.wait_for_selector(".chart-card")
        await asyncio.sleep(0.12)

        # ── S6: 4주 안정성 ─────────────────────────────────────────
        await until(T["S6"] + 0.2)
        await scroll_to_time(page, 745, T["S6"] + 0.2, T["S6"] + 0.95)
        x, y = await center(page, ".chart-card")
        await until(T["S6"] + 2.0)
        await move_to_time(page, x, y, T["S6"] + 2.0, T["S6"] + 2.6)
        x, y = await center(page, ".callout.ok")
        await until(T["S6"] + 5.5)
        await move_to_time(page, x, y, T["S6"] + 5.5, T["S6"] + 6.1)
        x, y = await center(page, ".history-table tbody tr", 0)
        await until(T["S6"] + 8.4)
        await move_to_time(page, x, y, T["S6"] + 8.4, T["S6"] + 9.0)
        x, y = await center(page, "a.topbar-link", has_text="판단 기준")
        await until(T["S6"] + 13.5)
        await move_to_time(page, x, y, T["S6"] + 13.5, T["S6"] + 13.95)
        await until(T["S6"] + 14.33)
        mark("click_topbar_how")
        await press(page)
        await page.wait_for_selector(".how-card")
        prev = -1
        for _ in range(30):
            await asyncio.sleep(0.1)
            y_now = await page.evaluate("window.scrollY")
            if abs(y_now - prev) < 1:
                break
            prev = y_now
        mark("how_settled")

        # ── S7: 판단 기준 & 한계 ────────────────────────────────────
        x, y = await center(page, ".how-card", 0)
        await until(T["S7"] + 2.2)
        await move_to_time(page, x, y, T["S7"] + 2.2, T["S7"] + 2.85)
        x, y = await center(page, ".formula")
        await until(T["S7"] + 4.0)
        await move_to_time(page, x, y, T["S7"] + 4.0, T["S7"] + 4.6)
        x, y = await center(page, ".limit-list")
        await until(T["S7"] + 6.0)
        await move_to_time(page, x, y, T["S7"] + 6.0, T["S7"] + 6.65)
        x, y = await center(page, ".footer-seal")
        await until(T["S7"] + 9.0)
        await move_to_time(page, x, y, T["S7"] + 9.0, T["S7"] + 9.65)
        x, y = await center(page, ".topbar .source-seal")
        await until(T["S7"] + 12.5)
        await move_to_time(page, x, y, T["S7"] + 12.5, T["S7"] + 13.15)
        await until(T["S7"] + 17.45)
        mark("session_end")

        log["errors"] = errors
        video_path = await page.video.path()
        await ctx.close()
        await b.close()

    out = os.path.join(REC_DIR, "raw.webm")
    if os.path.exists(out):
        os.remove(out)
    shutil.move(video_path, out)
    log["video"] = out
    log["end_wall"] = round(clk.now(), 3)
    with open(os.path.join(REC_DIR, "record_log.json"), "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)
    print("saved", out, "errors:", errors)


if __name__ == "__main__":
    asyncio.run(main())
