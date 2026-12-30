"""v9 브라우저 E2E 검증 (repo 판): 주말 코스 플래너 (desktop 1280 / mobile 375).
- JS off 정적 렌더 vs JS 렌더 요약 숫자 일치
- 지역/일정/인원/예산/기준 변경 시 요약·타임라인·지도 갱신
- 정류장 교체 시 이동·예산·충돌 재계산
- .ics 다운로드 내용 검증, 공유 링크 라운드트립
- localStorage 보관함, 콘솔 오류 0
- 375px 가로 스크롤 없음
"""
import functools
import http.server
import json
import re
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8181
BASE = f"http://127.0.0.1:{PORT}"
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u2300-\u23FF]")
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


CLIP_STUB = ("window.__copied = []; try { Object.defineProperty(navigator, 'clipboard', { value: { "
             "writeText: async (t) => { window.__copied.push(t); } }, configurable: true }); } catch (e) {}")


def new_ctx(browser, js=True, viewport=None, mobile=False):
    ctx = browser.new_context(java_script_enabled=js, viewport=viewport or {"width": 1280, "height": 900},
                              accept_downloads=True, is_mobile=mobile, has_touch=mobile)
    if js:
        ctx.add_init_script(CLIP_STUB)
    return ctx


def open_page(ctx):
    page = ctx.new_page()
    errs = []
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("PAGEERROR: " + str(e)))
    return page, errs


def summary_numbers(page):
    return page.evaluate("""() => {
        const q = s => document.querySelector(s)?.innerText.trim() || '';
        return {
          title: q('.sum-title'), crit: q('.sum-crit'),
          cells: Array.from(document.querySelectorAll('.sum-bar > div')).map(d => d.innerText.replace(/\\s+/g,' ').trim()),
          stops: Array.from(document.querySelectorAll('#timeline .stop')).map(li => ({
            slot: li.dataset.slot, place: li.dataset.place,
            time: li.querySelector('.stop-time b')?.innerText, end: li.querySelector('.stop-time span')?.innerText,
            name: li.querySelector('.stop-name')?.innerText,
            flags: Array.from(li.querySelectorAll('.stop-flags .flag')).map(f => f.innerText.trim())
          })),
          findCount: document.querySelectorAll('#findings .find').length,
          outCount: document.querySelectorAll('.map-out').length,
          pins: document.querySelectorAll('.map-pin').length,
          legs: Array.from(document.querySelectorAll('#timeline .leg-info')).map(x => x.innerText.trim())
        };
    }""")


def main():
    srv = Server(("127.0.0.1", PORT), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--no-sandbox"])

        # 1. JS off 정적 렌더
        ctx0 = new_ctx(b, js=False)
        pg0, _ = open_page(ctx0)
        pg0.goto(BASE + "/", wait_until="load")
        st0 = summary_numbers(pg0)
        print("static summary:", st0["title"], st0["cells"][:2])
        check(len(st0["stops"]) == 5, f"정적 HTML에 기본 코스 5개 정류장 (실제 {len(st0['stops'])})")
        check("빽다방" in st0["stops"][0]["name"], "정적 첫 정류장 = 빽다방 성수이로 (AI 4위)")
        check(st0["pins"] >= 5 and st0["outCount"] == 0, f"정적 지도 핀 {st0['pins']} · 권역 밖 {st0['outCount']}")
        check(st0["findCount"] >= 4, f"정적 발견 카드 {st0['findCount']}개")
        txt = pg0.inner_text("body")
        check("출처: GenRank.com" in txt, "정적 HTML에 '출처: GenRank.com' 표기")
        check(not EMOJI.search(pg0.content()), "이모지 0개 (정적)")
        faq = pg0.locator("script[type='application/ld+json']").count()
        check(faq >= 2, f"JSON-LD 블록 {faq}개")

        # 2. JS on 데스크톱
        ctx = new_ctx(b, js=True, viewport={"width": 1280, "height": 900})
        page, errs = open_page(ctx)
        page.goto(BASE + "/", wait_until="networkidle")
        page.wait_for_selector("html[data-ready='1']")
        st1 = summary_numbers(page)
        check(st0["cells"] == st1["cells"], "정적 렌더 요약 = JS 렌더 요약")
        check([s["place"] for s in st0["stops"]] == [s["place"] for s in st1["stops"]], "정적/JS 타임라인 정류장 동일")
        check([s["name"] for s in st0["stops"]] == [s["name"] for s in st1["stops"]], "정적/JS 정류장 이름 동일")
        check([s["time"] for s in st0["stops"]] == [s["time"] for s in st1["stops"]], "정적/JS 도착 시각 동일")
        check(not errs, f"데스크톱 콘솔 오류 0건 (실제 {errs[:2]})")
        page.screenshot(path=str(ROOT / ".cache" / "v9_desktop_top.png"))
        page.screenshot(path=str(ROOT / ".cache" / "v9_desktop_full.png"), full_page=True)

        # 3. 지역 변경 → 연남·홍대 AI: 서울식물원(권역 밖) 감지
        page.click("button[data-act='area'][data-area='yeonnam']")
        page.wait_for_timeout(150)
        st2 = summary_numbers(page)
        check(any("서울식물원" in s["name"] for s in st2["stops"]), "연남 AI 코스에 서울식물원 포함")
        check(any("권역 밖" in f for s in st2["stops"] for f in s["flags"]), "권역 밖 경고 플래그 표시")
        check(st2["outCount"] == 1, f"지도 권역 밖 칩 {st2['outCount']}개")
        txt2 = page.inner_text("#findings")
        check("권역 밖" in txt2 and "8.0km" in txt2, "발견 카드에 권역 밖 후보 8.0km 언급")

        # 4. 코스 기준 변경 → 동선 최단: 이동 시간 감소
        page.click("button[data-act='area'][data-area='seongsu']")
        page.click("button[data-act='criterion'][data-criterion='route']")
        page.wait_for_timeout(120)
        st_route = summary_numbers(page)
        check(st_route["crit"].find("동선 최단") >= 0, "기준 칩 '동선 최단' 반영")
        check("26분" in st_route["cells"][0], f"성수 동선 최단 = 1.6km · 26분 ({st_route['cells'][0]})")
        check(any("이디야커피" in s["name"] for s in st_route["stops"]), "동선 최단 첫 정류장 이디야커피")
        # 가성비
        page.click("button[data-act='criterion'][data-criterion='value']")
        page.wait_for_timeout(120)
        st_val = summary_numbers(page)
        check("31,500원" in st_val["cells"][2], f"성수 가성비 1인 31,500원 ({st_val['cells'][2]})")

        # 5. 1박 2일 → 8개 정류장 + 숙소
        page.click("button[data-act='criterion'][data-criterion='ai']")
        page.click("button[data-act='days'][data-days='2']")
        page.wait_for_timeout(150)
        st_d2 = summary_numbers(page)
        check(len(st_d2["stops"]) == 8, f"1박 2일 정류장 8개 (실제 {len(st_d2['stops'])})")
        check(any(s["slot"] == "stay" for s in st_d2["stops"]), "1박 2일 코스에 숙소 정류장")
        check(page.locator(".day-sep").count() == 1, "2일차 구분선 표시")
        page.screenshot(path=str(ROOT / ".cache" / "v9_desktop_2day.png"), full_page=True)

        # 6. 정류장 교체 → 거리·예산·충돌 재계산 (성수 당일치기로 복귀 후 첫 카페 교체)
        page.click("button[data-act='days'][data-days='1']")
        page.wait_for_timeout(100)
        before = summary_numbers(page)
        page.click(".stop[data-slot='cafe1'] button[data-act='swap']")
        page.wait_for_selector(".swap-panel[data-swap='cafe1']")
        cands = page.locator(".swap-panel[data-swap='cafe1'] .cand").count()
        check(cands >= 5, f"교체 후보 {cands}곳 표시")
        page.click(".swap-panel[data-swap='cafe1'] .cand button[data-act='pick'][data-place='seongsu-c-onion']")
        page.wait_for_timeout(150)
        after = summary_numbers(page)
        check(after["stops"][0]["place"] == "seongsu-c-onion", "첫 정류장이 카페 어니언 성수로 교체됨")
        check(after["cells"] != before["cells"], "교체 후 요약(이동·예산) 재계산")
        # 예산: 어니언 9,000(+5,000) · 오후 카페가 뚜레쥬르→빽다방(-1,500)으로 자동 재선택 → 42,000원
        check("42,000원" in after["cells"][2], f"교체 후 1인 예상 42,000원 ({after['cells'][2]})")
        check("빽다방" in after["stops"][3]["name"], "교체 후 남은 슬롯이 남은 후보(빽다방 4위)로 자동 재선택")
        check(page.evaluate("location.search").startswith("?c="), "교체 시 공유 URL 자동 갱신")

        # 7. .ics 다운로드 (성수 · 교체 코스)
        with page.expect_download() as dl:
            page.click("button[data-act='ics']")
        d = dl.value
        ics_path = str(ROOT / ".cache" / "v9_download.ics")
        d.save_as(ics_path)
        ics = Path(ics_path).read_text(encoding="utf-8")
        check(ics.startswith("BEGIN:VCALENDAR") and "END:VCALENDAR" in ics, "ics VCALENDAR 구조")
        check(ics.count("BEGIN:VEVENT") == 5, f"ics VEVENT 5개 (실제 {ics.count('BEGIN:VEVENT')})")
        check("DTSTART;TZID=Asia/Seoul:20270102T103000" in ics, "ics 이번 주 토요일(2027-01-02) 10:30 시작")
        check("카페 어니언 성수" in ics and "출처: GenRank.com" in ics, "ics에 장소명·출처 표기")
        check("BEGIN:VALARM" in ics, "ics 알림(VALARM) 포함")
        check(d.suggested_filename.endswith(".ics"), f"ics 파일명 {d.suggested_filename}")

        # 8. 공유 링크 복사 → 새 탭에서 열면 같은 코스
        page.click("button[data-act='copy']")
        page.wait_for_timeout(120)
        copied = page.evaluate("window.__copied[0]")
        check("?c=" in copied, "공유 링크 클립보드 복사")
        p2, errs2 = open_page(ctx)
        p2.goto(copied, wait_until="networkidle")
        p2.wait_for_selector("html[data-ready='1']")
        st_shared = summary_numbers(p2)
        check([s["place"] for s in st_shared["stops"]] == [s["place"] for s in after["stops"]], "공유 링크로 같은 코스 재현")
        p2.close()

        # 9. 영업 조건 충돌: 강릉 점심 후보 하남돼지집(16:00 오픈) → '오픈 전 도착' 경고·충돌 1
        page.click("button[data-act='area'][data-area='gangneung']")
        page.wait_for_timeout(150)
        page.click(".stop[data-slot='food1'] button[data-act='swap']")
        page.wait_for_selector(".swap-panel[data-swap='food1']")
        cand_text = page.inner_text(".swap-panel[data-swap='food1']")
        check("오픈 전 도착" in cand_text, "점심 후보 목록에 하남돼지집 '오픈 전 도착' 경고 표시")
        page.click(".swap-panel[data-swap='food1'] button[data-act='pick'][data-place='gangneung-f-hanam']")
        page.wait_for_timeout(150)
        st_hard = summary_numbers(page)
        check(any("오픈 전 도착" in f for f in st_hard["stops"][1]["flags"]), "충돌 정류장에 경고 플래그 + has-hard")
        check(page.locator(".stop.has-hard").count() >= 1, ".stop.has-hard 적용")
        check("충돌 1" in st_hard["cells"][4], f"요약 '충돌 1' ({st_hard['cells'][4]})")
        page.screenshot(path=str(ROOT / ".cache" / "v9_desktop_conflict.png"), full_page=True)

        # 10. 보관함 저장(localStorage) → 새로고침 후 유지
        page.click("button[data-act='save']")
        page.wait_for_timeout(150)
        saved_txt = page.inner_text("#saved")
        check("1개 저장됨" in saved_txt, "보관함 1개 저장 표시")
        page.reload(wait_until="networkidle")
        page.wait_for_selector("html[data-ready='1']")
        check("1개 저장됨" in page.inner_text("#saved"), "새로고침 후 보관함 유지 (localStorage)")
        page.click("button[data-act='open_saved']")
        page.wait_for_timeout(120)
        check("강릉" in page.inner_text(".sum-title"), "보관함 코스 열기")
        page.click("button[data-act='del_saved']")
        page.wait_for_timeout(100)
        check("0개 저장됨" in page.inner_text("#saved"), "보관함 삭제")

        # 11. 모든 권역 × 일정 × 기준에서 오류 없이 렌더 (JS 내부 검증)
        combo = page.evaluate("""() => {
          const out = [];
          const areas = window.COURSE_DATA.areas.map(a=>a.id);
          for (const a of areas) for (const d of [1,2]) for (const c of ['ai','route','value']) {
            const cr = window.WCP.build(a, d, 2, d===2?200000:100000, c, {});
            out.push({a,d,c,hard:cr.total.hard, stops:cr.stops.length, km:cr.total.km, pp:cr.total.perPerson, f:window.WCP.findings(cr).length});
          }
          return out;
        }""")
        check(len(combo) == 30 and all(x["stops"] == (5 if x["d"] == 1 else 8) for x in combo), f"5권역×2일정×3기준 = 30조합 전부 정상 정류장 수")
        check(all(x["f"] >= 4 for x in combo), "모든 조합에서 발견 카드 4개 이상")
        hard_in_default = [x for x in combo if x["hard"] > 0]
        print("  combo hard>0:", hard_in_default[:3])

        # 12. 375px 모바일
        ctxm = new_ctx(b, js=True, viewport={"width": 375, "height": 812}, mobile=True)
        pm, errsm = open_page(ctxm)
        pm.goto(BASE + "/", wait_until="networkidle")
        pm.wait_for_selector("html[data-ready='1']")
        sw = pm.evaluate("document.documentElement.scrollWidth")
        check(sw <= 375, f"375px 가로 스크롤 없음 (scrollWidth={sw})")
        check(pm.locator("#mobile-bar").is_visible(), "모바일 하단 요약 바 표시")
        check(not errsm, f"모바일 콘솔 오류 0건 ({errsm[:2]})")
        pm.screenshot(path=str(ROOT / ".cache" / "v9_mobile_top.png"))
        pm.screenshot(path=str(ROOT / ".cache" / "v9_mobile_full.png"), full_page=True)
        # 모바일 교체 패널
        pm.click(".stop[data-slot='cafe1'] button[data-act='swap']")
        pm.wait_for_selector(".swap-panel[data-swap='cafe1']")
        sw2 = pm.evaluate("document.documentElement.scrollWidth")
        check(sw2 <= 375, f"모바일 교체 패널 후에도 가로 스크롤 없음 ({sw2})")
        pm.screenshot(path=str(ROOT / ".cache" / "v9_mobile_swap.png"), full_page=True)
        pm.click("button[data-act='area'][data-area='haeundae']")
        pm.wait_for_timeout(150)
        check("해운대" in pm.inner_text(".sum-title"), "모바일에서 권역 변경 동작")
        pm.screenshot(path=str(ROOT / ".cache" / "v9_mobile_haeundae.png"), full_page=True)

        # 13. 정적 서브페이지
        for path in ["/course/seongsu/", "/course/haeundae/", "/c/places-cafes/", "/e/빽다방/", "/e/서울숲/", "/insights/", "/sitemap.xml", "/robots.txt"]:
            p3, e3 = open_page(ctx)
            resp = p3.goto(BASE + path, wait_until="load")
            code = resp.status if resp else 0
            ok = code == 200 and not e3
            if path == "/sitemap.xml":
                ok = ok and "<urlset" in p3.content()
            check(ok, f"정적 페이지 {path} → HTTP {code}, 콘솔 오류 {len(e3)}")
            p3.close()
        # 권역 페이지: 플래너 링크가 ?c= 로 열림
        p4, _ = open_page(ctx)
        p4.goto(BASE + "/course/gangneung/", wait_until="load")
        href = p4.get_attribute("a.btn-primary", "href")
        check(href.startswith("../../?c="), f"권역 페이지 → 플래너 링크 {href[:24]}…")
        p4.goto(BASE + href.replace("../../", "/"), wait_until="networkidle")
        p4.wait_for_selector("html[data-ready='1']")
        check("강릉" in p4.inner_text(".sum-title"), "권역 페이지 링크로 플래너 열면 강릉 코스 로드")
        p4.close()

        b.close()
    print()
    if fails:
        print(f"FAILED {len(fails)}:")
        for f in fails:
            print(" -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
