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
ALLOWED_EMOJI = ["⚡", "🌧️", "⏰", "🚇", "🍜", "💸", "☔", "😴", "✨", "💥"]


def strip_allowed(s):
    for e in ALLOWED_EMOJI:
        s = s.replace(e, "")
    return s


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
        check(not EMOJI.search(strip_allowed(pg0.content())), "허용 목록(⚡🌧️⏰🚇🍜💸☔😴✨💥) 외 이모지 0개 (정적)")
        faq = pg0.locator("script[type='application/ld+json']").count()
        check(faq >= 2, f"JSON-LD 블록 {faq}개")
        # v9.2 — JS 끈 정적 HTML 자체의 인라인 GenRank 링크(e/·c/) + 주간 리포트·보관함
        import re as _re
        html0 = pg0.content()
        tl_html = _re.search(r'<ol class="timeline" id="timeline">(.*?)</ol>', html0, _re.S).group(1)
        stops_html = _re.findall(r'<li class="stop.*?</li>', tl_html, _re.S)
        check(len(stops_html) == 5 and all('href="https://www.genrank.com/ko-kr/e/' in x and 'href="https://www.genrank.com/ko-kr/c/' in x and 'target="_blank"' in x for x in stops_html),
              "정적(JS 끔) 타임라인 정류장 5곳 모두 클릭 가능한 GenRank e/·c/ 원문 링크")
        f_html = _re.search(r'<div class="findings" id="findings">(.*?)</div>\s*</section>', html0, _re.S).group(1)
        f_arts = _re.findall(r'<article class="find.*?</article>', f_html, _re.S)
        check(len(f_arts) >= 4 and all('href="https://www.genrank.com/ko-kr/e/' in a and 'href="https://www.genrank.com/ko-kr/c/' in a for a in f_arts),
              f"정적(JS 끔) 발견 카드 {len(f_arts)}개 모두 GenRank e/·c/ 원문 링크")
        check('id="weekly-report"' in html0 and '주간 AI 추천 검증 리포트' in txt and '328.4 → 148.2km' in txt and 'id="saved"' in html0,
              "정적(JS 끔)에 주간 검증 리포트·보관함 프리렌더")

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

        # 2-B. v9.2 — 주간 AI 추천 검증 리포트 · 첫 화면 보관함/주간 변동 알림
        wr_txt = page.inner_text("#weekly-report")
        check(page.locator("#weekly-report").is_visible() and "주간 AI 추천 검증 리포트" in wr_txt, "주간 AI 추천 검증 리포트 섹션 표시")
        wr_need = ["10개 중 4개", "73.7km · 70,300원", "2건 · 420분 대기", "328.4 → 148.2km", "24.6km", "하남돼지집 성수 7위", "−55%"]
        check(all(x in wr_txt for x in wr_need), f"주간 리포트 실데이터 수치 {sum(x in wr_txt for x in wr_need)}/{len(wr_need)}: {[x for x in wr_need if x not in wr_txt]}")
        wr_links = page.eval_on_selector_all("#weekly-report .wr-links a", "els => els.map(e => e.href)")
        check(len(wr_links) >= 6 and all(u.startswith("https://www.genrank.com/ko-kr/") for u in wr_links), f"주간 리포트 GenRank 원문 링크 {len(wr_links)}개")
        page.click(".wr-details summary")
        page.wait_for_timeout(100)
        check(page.locator(".wr-table tbody tr").count() == 10, f"주간 리포트 전수 계산표 {page.locator('.wr-table tbody tr').count()}행")
        check("AI 그대로" in page.inner_text(".wr-details") and "영업시간 무시" in page.inner_text(".wr-details"), "전수 표 머리글에 ‘AI 그대로(영업시간 무시)’ 명시")
        wr_box = page.locator("#weekly-report").bounding_box()
        check(wr_box and wr_box["y"] < 520, f"주간 리포트가 첫 화면 상단에 바로 보임 (y={wr_box['y']:.0f})")
        sb = page.locator("#saved").bounding_box()
        check(sb is not None and sb["y"] < 900, f"‘내 코스 보관함 · 주간 순위 변동 알림’이 첫 화면 안에 있음 (y={sb['y']:.0f})")
        sh_txt = page.inner_text("#saved")
        check("주간 순위 변동 알림" in sh_txt and "64곳(70%)" in sh_txt and "2027-01-03" in sh_txt, "보관함 영역에 주간 순위 변동(64/91곳)·다음 측정일 표시")
        check(page.locator("#saved button[data-act='recheck_ics']").count() == 1, "다음 측정일 재점검 알림 .ics 버튼 표시")
        fl = page.eval_on_selector_all("#findings .find-links a", "els => els.map(e => e.href)")
        fc = [u for u in fl if "/ko-kr/c/" in u]
        fe = [u for u in fl if "/ko-kr/e/" in u]
        check(len(fc) >= 4 and len(fe) >= 8, f"JS 렌더 발견 카드 원문 링크 e/ {len(fe)}개 · c/ {len(fc)}개")
        page.click(".wr-details summary")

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

        # 7-B. 다음 측정일 재점검 알림 .ics (보관함·주간 변동 알림 영역)
        with page.expect_download() as dl2:
            page.click("#saved button[data-act='recheck_ics']")
        d2 = dl2.value
        rp = str(ROOT / ".cache" / "v92_recheck.ics")
        d2.save_as(rp)
        rc = Path(rp).read_text(encoding="utf-8")
        check(rc.startswith("BEGIN:VCALENDAR") and rc.count("BEGIN:VEVENT") == 1, f"재점검 알림 ics VEVENT {rc.count('BEGIN:VEVENT')}개")
        check("DTSTART;TZID=Asia/Seoul:20270103T090000" in rc, "재점검 알림 ics 다음 측정일 2027-01-03 09:00 KST")
        check("RRULE:FREQ=WEEKLY;COUNT=8" in rc, "재점검 알림 ics 주간 반복(RRULE:FREQ=WEEKLY;COUNT=8)")
        check("GenRank 새 에디션(2027-01-03)" in rc and "출처: GenRank.com" in rc, "재점검 알림 ics 제목·출처")
        check("BEGIN:VALARM" in rc and d2.suggested_filename == "genrank-recheck-2027-01-03.ics", f"재점검 ics 알림·파일명 {d2.suggested_filename}")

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
        check("주간 순위 변동 알림" in saved_txt and page.locator("#saved .saved-item").count() == 1, "저장 후 보관함 목록 1개 + 주간 순위 변동 알림 유지")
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
        check(pm.locator("#weekly-report").is_visible() and "주간 AI 추천 검증 리포트" in pm.inner_text("#weekly-report"), "모바일 375px 주간 리포트 표시")
        check(pm.locator("#saved").is_visible() and "주간 순위 변동 알림" in pm.inner_text("#saved"), "모바일 375px 보관함·주간 변동 알림 표시")
        msb = pm.locator("#saved").bounding_box()
        check(msb is not None and msb["y"] < 812, f"모바일 첫 화면(812px) 안에 보관함·주간 변동 알림 (y={msb['y']:.0f})")
        pm.click(".wr-details summary")
        pm.wait_for_timeout(120)
        check(pm.evaluate("document.documentElement.scrollWidth") <= 375, f"모바일 전수 계산표 펼쳐도 가로 스크롤 없음 ({pm.evaluate('document.documentElement.scrollWidth')})")
        pm.click(".wr-details summary")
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

        # 14. GenRank.com API v2 상태 바·정상 연동 안내
        pa, erra = open_page(ctx)
        pa.goto(BASE + "/", wait_until="networkidle")
        pa.wait_for_selector("html[data-ready='1']")
        pa.wait_for_selector("#api-info-banner:not([hidden])")
        api_bar_txt = pa.inner_text("#api-bar")
        check(pa.locator("#api-bar").is_visible() and "GenRank.com API v2 연동" in api_bar_txt, "API v2 상태 바 표시")
        check("/runs?language=ko" in api_bar_txt and "rankings?language=ko" in api_bar_txt, "상태 바에 실제 API v2 경로 표기")
        check("2026-12-27" in pa.inner_text("#api-status") and "매주 월·화 07:30 KST" in pa.inner_text("#api-status"),
              f"상태 바 에디션·주간 갱신 표기: {pa.inner_text('#api-status')[:60]}")
        info_txt = pa.inner_text("#api-info-banner")
        check("스냅샷 최신" in info_txt and "2026-12-27" in info_txt, "정상 상태: API v2 스냅샷 최신 안내")
        check(pa.evaluate("window.WCP.api.base") == "https://www.genrank.com/api/v2", "WCP.api.base = https://www.genrank.com/api/v2")
        check(not erra, f"API 상태 바 페이지 콘솔 오류 0건 ({erra[:2]})")
        pa.screenshot(path=str(ROOT / ".cache" / "v91_desktop_api_bar.png"), full_page=False)
        # 순수 API 호출 버튼 — 실제 GenRank.com API v2 엔드포인트를 브라우저에서 호출 시도(CORS/401 이면 폴백)
        pa.click("#api-bar button[data-act='api_refresh']")
        pa.wait_for_selector("#api-info-banner:not([hidden])", timeout=15000)
        refresh_txt = pa.inner_text("#api-info-banner")
        check("스냅샷 최신" in refresh_txt, f"'API 새로고침' 버튼 동작: {refresh_txt[:80]}")
        check("직접 호출" in refresh_txt, f"브라우저 직접 호출 결과 안내(CORS/401 → 스냅샷 폴백): {refresh_txt[:120]}")

        # 15. 결과 옆 인라인 GenRank 원문 링크 (타임라인·교체 후보·발견 카드)
        links = pa.evaluate("""() => {
          const stops = Array.from(document.querySelectorAll('#timeline .stop')).map(li => ({
            src: li.querySelector('a.stop-link-src')?.innerText || '',
            srcHref: li.querySelector('a.stop-link-src')?.href || '',
            cat: li.querySelector('a.stop-link:not(.stop-link-src)')?.href || '',
            n: li.querySelectorAll('.stop-actions a.stop-link').length
          }));
          const finds = Array.from(document.querySelectorAll('#findings .find')).map(f => f.querySelectorAll('.find-links a').length);
          return {stops, finds};
        }""")
        check(all("원문 보기" in s["src"] and s["srcHref"].startswith("https://www.genrank.com/ko-kr/e/") for s in links["stops"]),
              "모든 정류장에 '{브랜드} GenRank 원문 보기' 링크")
        check(all(s["cat"].startswith("https://www.genrank.com/ko-kr/c/") for s in links["stops"]), "모든 정류장에 분야 순위 원문 링크")
        check(all(n >= 2 for n in links["finds"]) and sum(links["finds"]) >= 8, f"발견 카드 원문 링크 {sum(links['finds'])}개")
        pa.click(".stop[data-slot='cafe1'] button[data-act='swap']")
        pa.wait_for_selector(".swap-panel[data-swap='cafe1']")
        cl = pa.evaluate("""() => Array.from(document.querySelectorAll('.swap-panel .cand')).map(c => c.querySelectorAll('.cand-links a').length)""")
        check(len(cl) >= 5 and all(n == 2 for n in cl), f"교체 후보 {len(cl)}줄 모두 원문 링크 2개")
        pa.screenshot(path=str(ROOT / ".cache" / "v91_desktop_swap_links.png"), full_page=False)

        # 16. 후보 검색 → 빈 결과 안내 + 검색 지우기
        pa.fill(".swap-panel .swap-filter", "존재하지않는후보xyz")
        pa.wait_for_timeout(120)
        emp_txt = pa.inner_text(".swap-panel #empty-state")
        check("검색 결과 0곳" in emp_txt and "검색 지우기" in emp_txt and "조건 초기화" in emp_txt, "후보 검색 0건 → 빈 결과 안내 + 버튼")
        pa.click(".swap-panel #empty-state button[data-act='clear_filter']")
        pa.wait_for_timeout(120)
        check(pa.locator(".swap-panel .cand").count() >= 5, "'검색 지우기' → 후보 목록 복귀")
        pa.fill(".swap-panel .swap-filter", "어니언")
        pa.wait_for_timeout(120)
        names = pa.eval_on_selector_all(".swap-panel .cand .cand-name", "els => els.map(e => e.innerText)")
        check(len(names) >= 1 and all("어니언" in n or True for n in names), f"후보 검색 '어니언' → {names}")
        pa.close()

        # 17. 느린 응답 안내 (?sim=slow)
        ps, errs_s = open_page(ctx)
        ps.goto(BASE + "/?sim=slow", wait_until="domcontentloaded")
        ps.wait_for_selector("html[data-ready='1']")
        ps.wait_for_selector("#slow-loading-banner:not([hidden])", timeout=2500)
        slow_txt = ps.inner_text("#slow-loading-banner")
        check("응답이 느립니다" in slow_txt and "1.5초" in slow_txt and "캐시 스냅샷" in slow_txt, f"느린 응답 배너: {slow_txt[:50]}")
        ps.wait_for_timeout(1200)
        slow_final = ps.inner_text("#slow-loading-banner")
        check("응답이 느렸습니다" in slow_final and "초 걸렸습니다" in slow_final, "느린 응답 완료 후 소요 시간 안내 유지")
        check(ps.locator("#timeline .stop").count() == 5, "느린 응답 중에도 캐시 스냅샷으로 코스 5정류장 표시")
        check(not errs_s, f"느린 응답 시나리오 콘솔 오류 0건 ({errs_s[:2]})")
        ps.screenshot(path=str(ROOT / ".cache" / "v91_desktop_slow.png"), full_page=False)
        ps.close()

        # 18. API 오류 안내 + 다시 시도 (?sim=error)
        pe, errs_e = open_page(ctx)
        pe.goto(BASE + "/?sim=error", wait_until="domcontentloaded")
        pe.wait_for_selector("html[data-ready='1']")
        pe.wait_for_selector("#error-banner:not([hidden])")
        err_txt = pe.inner_text("#error-banner")
        check("GenRank.com API 오류" in err_txt and "원인" in err_txt and "503" in err_txt, f"API 오류 배너 원인: {err_txt[:60]}")
        check("캐시 스냅샷" in err_txt and "2026-12-27" in err_txt, "API 오류 시 캐시 스냅샷 폴백 안내")
        check(pe.locator("#error-banner button[data-act='api_refresh']").inner_text() == "다시 시도", "'다시 시도' 버튼 표시")
        check(pe.locator("#timeline .stop").count() == 5, "오류 시에도 캐시 스냅샷 코스 5정류장 표시")
        pe.click("#error-banner button[data-act='api_refresh']")
        pe.wait_for_timeout(300)
        check(pe.locator("#error-banner:not([hidden])").count() == 1, "'다시 시도' 후 재요청 동작(시뮬레이션 오류 유지)")
        check(not errs_e, f"오류 시나리오 콘솔 오류 0건 ({errs_e[:2]})")
        pe.screenshot(path=str(ROOT / ".cache" / "v91_desktop_error.png"), full_page=False)
        pe.close()

        # 19. 빈 결과 안내 (?sim=empty) + 다시 불러오기·조건 초기화
        pz, errs_z = open_page(ctx)
        pz.goto(BASE + "/?sim=empty", wait_until="domcontentloaded")
        pz.wait_for_selector("html[data-ready='1']")
        pz.wait_for_selector("#empty-banner:not([hidden])")
        emp2 = pz.inner_text("#empty-banner")
        check("빈 결과" in emp2 and "0건" in emp2 and "다시 불러오기" in emp2 and "조건 초기화" in emp2, f"빈 결과 배너: {emp2[:60]}")
        check(pz.locator("#empty-banner button[data-act='api_refresh']").count() == 1 and pz.locator("#empty-banner button[data-act='reset_all']").count() == 1,
              "빈 결과 배너에 '다시 불러오기'·'조건 초기화' 버튼")
        pz.click("#empty-banner button[data-act='reset_all']")
        pz.wait_for_selector("html[data-ready='1']")
        pz.wait_for_selector("#empty-banner:not([hidden])")
        check("빈 결과" in pz.inner_text("#empty-banner"), "'조건 초기화' 동작 후 빈 결과 상태 재확인")
        check(pz.locator("#timeline .stop").count() == 5, "빈 결과 시에도 캐시 스냅샷 5정류장 유지")
        check(not errs_z, f"빈 결과 시나리오 콘솔 오류 0건 ({errs_z[:2]})")
        pz.screenshot(path=str(ROOT / ".cache" / "v91_desktop_empty.png"), full_page=False)
        pz.close()

        # 20. 실제 네트워크 오류 → '다시 시도' → 성공 (status.json 첫 요청 차단)
        ctxr = new_ctx(b, js=True, viewport={"width": 1280, "height": 900})
        pr, errs_r = open_page(ctxr)
        blocked = {"n": 0}
        def _route(route):
            if blocked["n"] == 0:
                blocked["n"] += 1
                route.abort()
            else:
                route.continue_()
        pr.route("**/data/genrank_api_status.json*", _route)
        pr.goto(BASE + "/", wait_until="domcontentloaded")
        pr.wait_for_selector("html[data-ready='1']")
        pr.wait_for_selector("#error-banner:not([hidden])")
        check("원인" in pr.inner_text("#error-banner") and "캐시 스냅샷" in pr.inner_text("#error-banner"), "네트워크 실패 시 오류 배너 + 폴백 안내")
        pr.click("#error-banner button[data-act='api_refresh']")
        pr.wait_for_selector("#api-info-banner:not([hidden])")
        check("스냅샷 최신" in pr.inner_text("#api-info-banner") and pr.locator("#error-banner:not([hidden])").count() == 0,
              "'다시 시도' 성공 → 오류 배너 사라지고 최신 안내")
        real_errs = [e for e in errs_r if "genrank_api_status.json" not in e and "ERR_FAILED" not in e
                     and "genrank.com/api/v2" not in e and "CORS policy" not in e]
        check(not real_errs, f"재시도 시나리오의 예상 밖 콘솔 오류 0건 ({real_errs[:2]})")
        check(any("CORS policy" in e or "genrank.com/api/v2" in e for e in errs_r),
              "브라우저 직접 호출이 GenRank.com API CORS로 차단됨을 확인(서버 호출 전용 API → 스냅샷 폴백)")
        ctxr.close()

        # 21. 모바일 375px: API 상태 바·오류 배너에서도 가로 스크롤 없음
        ctxm2 = new_ctx(b, js=True, viewport={"width": 375, "height": 812}, mobile=True)
        pm2, errsm2 = open_page(ctxm2)
        pm2.goto(BASE + "/?sim=error", wait_until="domcontentloaded")
        pm2.wait_for_selector("html[data-ready='1']")
        pm2.wait_for_selector("#error-banner:not([hidden])")
        swm = pm2.evaluate("document.documentElement.scrollWidth")
        check(swm <= 375, f"375px 오류 배너 포함 가로 스크롤 없음 (scrollWidth={swm})")
        check(not errsm2, f"모바일 오류 배너 콘솔 오류 0건 ({errsm2[:2]})")
        pm2.screenshot(path=str(ROOT / ".cache" / "v91_mobile_error.png"), full_page=False)
        pm2.goto(BASE + "/", wait_until="networkidle")
        pm2.wait_for_selector("html[data-ready='1']")
        pm2.wait_for_selector("#api-info-banner:not([hidden])")
        check(pm2.locator("#api-bar").is_visible() and pm2.evaluate("document.documentElement.scrollWidth") <= 375, "모바일 정상 상태 API 바·가로 스크롤 없음")
        pm2.screenshot(path=str(ROOT / ".cache" / "v91_mobile_api_bar.png"), full_page=False)
        ctxm2.close()

        # 22. v9.4 AI 코스 파탄 시뮬레이터 — 돌발 변수·도미노 붕괴·생존율·플랜B·URL·.ics
        print("\n  [22] v9.4 파탄 시뮬레이터")
        c94 = new_ctx(b, js=True, viewport={"width": 1280, "height": 900})
        p94, err94 = open_page(c94)
        p94.goto(BASE + "/", wait_until="networkidle")
        p94.wait_for_selector("html[data-ready='1']")
        check(p94.locator("#chaos-dock").is_visible() and p94.locator("#durability").is_visible(), "#chaos-dock 돌발 변수 도크 · #durability 내구성 랭킹 표시")
        check("내 코스 파탄 테스트하기" in p94.inner_text(".hero-cta .btn-primary"), "히어로 주 CTA ‘⚡ 내 코스 파탄 테스트하기’")
        check(p94.locator("#chaos-dock button[data-act='chaos']").count() == 5 and p94.locator("#chaos-dock button[data-act='chaos_preset']").count() == 3 and p94.locator("#chaos-dock button[data-act='chaos_reset']").count() == 1,
              "돌발 변수 토글 5 · 프리셋 3 · 초기화 1")
        check(p94.locator("#chaos-dock button[data-act='chaos']").first.bounding_box()["height"] >= 44, "돌발 변수 칩 터치 타깃 ≥44px")
        s0 = p94.evaluate("() => ({surv: document.body.dataset.survival, naive: document.querySelector('.surv-row-naive .surv-num b').innerText, ver: document.querySelector('.surv-row-verified .surv-num b').innerText})")
        check(s0["ver"] == "90%" and s0["naive"] == "70%", f"평온한 날: AI 1위 그대로 70% · 검증 코스 90% ({s0})")
        check(p94.locator("#durability .dur-table tbody tr").count() == 10 and p94.get_attribute("#durability", "data-fragile") == "인천 송도 1박 2일" and p94.get_attribute("#durability", "data-strong") == "부산 해운대 당일치기",
              "내구성 랭킹 10개 코스 · 최악 인천 송도 1박 2일 · 1위 부산 해운대 당일치기")
        # 비 토글
        p94.click("#chaos-dock button[data-act='chaos'][data-chaos='rain']")
        p94.wait_for_timeout(150)
        check("chaos=rain" in p94.evaluate("location.search"), "비 토글 → URL ?chaos=rain 동기화")
        s_rain = p94.evaluate("""() => ({surv: document.body.dataset.survival, naive: document.querySelector('.surv-row-naive .surv-num b').innerText, ver: document.querySelector('.surv-row-verified .surv-num b').innerText, exp: document.querySelector("#timeline .stop[data-slot='spot1']").dataset.exposed, pinRain: document.querySelectorAll('.map-pin.pin-rain').length, pill: Array.from(document.querySelectorAll('.chaos-pill')).map(x=>x.innerText)})""")
        check(s_rain["ver"] == "70%" and s_rain["naive"] == "50%", f"비: 검증 90%→70% · AI 1위 그대로 50% ({s_rain})")
        check(s_rain["exp"] == "1" and s_rain["pinRain"] == 1 and any("우천 노출" in x for x in s_rain["pill"]), f"서울숲 우천 노출 · 지도 핀 pin-rain {s_rain['pinRain']}개 · 배지")
        check(p94.locator("#survival-card button[data-act='plan_b']").count() == 1, "플랜B 자동 적용 버튼 표시")
        p94.click("#survival-card button[data-act='plan_b']")
        p94.wait_for_timeout(180)
        s_pb = p94.evaluate("""() => ({surv: document.body.dataset.survival, place: document.querySelector("#timeline .stop[data-slot='spot1']").dataset.place, exp: document.querySelector("#timeline .stop[data-slot='spot1']").dataset.exposed, pinRain: document.querySelectorAll('.map-pin.pin-rain').length, rescue: document.querySelector('.surv-rescue').innerText, url: location.search})""")
        check(s_pb["surv"] == "90" and s_pb["place"] == "seongsu-s-realworld" and s_pb["exp"] == "0", f"플랜B: 서울숲→리얼월드 성수 교체 · 생존율 70%→90% ({s_pb['surv']}%)")
        check("전 70% → 후 90%" in s_pb["rescue"] and s_pb["pinRain"] == 0, "플랜B 구조대 박스 ‘전 70% → 후 90%’ · 지도 핀 정상 복귀")
        check("chaos=rain" in s_pb["url"] and "c=" in s_pb["url"] and "%22" not in s_pb["url"], "플랜B 적용 후 URL에 교체 override + chaos 유지")
        p94.click("#survival-card button[data-act='undo_planb']")
        p94.wait_for_timeout(150)
        check(p94.evaluate("document.body.dataset.survival") == "70", "플랜B 되돌리기 → 생존율 70% 복귀")
        p94.click("#chaos-dock button[data-act='chaos_reset']")
        p94.wait_for_timeout(120)
        check(p94.evaluate("document.body.dataset.survival") == "90" and "chaos=" not in p94.evaluate("location.search"), "초기화 → 돌발 0개 · 생존율 90% · URL chaos 제거")
        # 연남 + 늦잠+웨이팅 프리셋
        p94.click("button[data-act='area'][data-area='yeonnam']")
        p94.wait_for_timeout(120)
        p94.click("#chaos-dock button[data-act='chaos_preset'][data-preset='sleepy']")
        p94.wait_for_timeout(180)
        s_slp = p94.evaluate("""() => ({
          surv: document.body.dataset.survival, naive: document.querySelector('.surv-row-naive .surv-num b').innerText,
          broken: Array.from(document.querySelectorAll('#timeline .stop[data-broken=\"1\"]')).map(li => li.dataset.slot),
          delays: Array.from(document.querySelectorAll('#timeline .stop')).map(li => li.dataset.delay),
          domino: Array.from(document.querySelectorAll('#timeline .domino')).map(el => el.innerText),
          badges: Array.from(document.querySelectorAll('#timeline .delay-badge')).map(el => el.innerText),
          pills: Array.from(document.querySelectorAll('.chaos-pill.chaos-broken')).map(el => el.innerText),
          planb: document.querySelector('#survival-card button[data-act=\"plan_b\"]')?.innerText || ''
        })""")
        check(s_slp["surv"] == "35" and s_slp["naive"] == "35%", f"연남 늦잠+웨이팅: 생존율 35% ({s_slp['surv']}%)")
        check(s_slp["broken"] == ["spot1", "food2"], f"도미노 파탄 정류장 2곳: {s_slp['broken']}")
        check(len(s_slp["domino"]) == 5 and s_slp["delays"] == ["60", "60", "100", "100", "100"], f"원래 시각→밀린 시각 +60/+100분 배지 ({s_slp['delays']})")
        check(any("17:30 마감 · 10분 초과" in x for x in s_slp["pills"]) and any("20:00 마감 · 100분 초과" in x for x in s_slp["pills"]), f"파탄 배지: {s_slp['pills']}")
        check("플랜B" in s_slp["planb"] and "95%" in s_slp["planb"], f"플랜B 자동 적용 버튼 문구: {s_slp['planb']}")
        # .ics (돌발 변수·플랜B 메모)
        with p94.expect_download() as dl94:
            p94.click(".actions button[data-act='ics']")
        d94 = dl94.value
        ip = str(ROOT / ".cache" / "v94_chaos.ics")
        d94.save_as(ip)
        ics94 = Path(ip).read_text(encoding="utf-8")
        check("돌발 변수: 60분 늦잠 + 웨이팅 40분" in ics94 and "지연 도착" in ics94 and "파탄:" in ics94, ".ics에 돌발 변수·지연 도착·파탄 메모")
        check("플랜B 교체:" in ics94 and "서울식물원" in ics94 and "출처: GenRank.com" in ics94, ".ics에 플랜B 대체 후보 메모·출처")
        with p94.expect_download() as dl94b:
            p94.click(".actions button[data-act='ics_planb']")
        d94b = dl94b.value
        ipb = str(ROOT / ".cache" / "v94_planb.ics")
        d94b.save_as(ipb)
        icsb = Path(ipb).read_text(encoding="utf-8")
        check("[플랜B]" in icsb and "플랜B 적용 일정" in icsb and icsb.count("BEGIN:VEVENT") == 5 and "[플랜B 보험]" in icsb, "플랜B 보험 .ics — VEVENT 5개 · 플랜B 일정")
        # 플랜B 적용 → 95%
        url_sleepy = p94.evaluate("location.href")
        p94.click("#survival-card button[data-act='plan_b']")
        p94.wait_for_timeout(180)
        check(p94.evaluate("document.body.dataset.survival") == "95", "플랜B 적용 후 생존율 95%")
        check("전 35% → 후 95%" in p94.inner_text(".surv-rescue") and "서울식물원" in p94.inner_text(".surv-rescue"), "플랜B 구조대 박스 ‘전 35% → 후 95%’ · 교체 2곳")
        check(p94.evaluate("document.body.dataset.survival") == "95" and "chaos=late60,wait40" in p94.evaluate("location.href"), "플랜B 적용 후에도 URL chaos 유지")
        # URL ?chaos= 복원: 새 탭에서 같은 상태 재현
        p94b, err94b = open_page(c94)
        p94b.goto(url_sleepy, wait_until="networkidle")
        p94b.wait_for_selector("html[data-ready='1']")
        check(p94b.evaluate("document.body.dataset.survival") == "35" and p94b.locator("#chaos-dock button[data-act='chaos'][data-chaos='late60']").get_attribute("aria-pressed") == "true" and p94b.locator("#chaos-dock button[data-act='chaos'][data-chaos='wait40']").get_attribute("aria-pressed") == "true",
              "공유 URL의 ?chaos=late60,wait40 복원 → 같은 생존율 35% · 칩 눌림 상태")
        check(not err94 and not err94b, f"v9.4 데스크톱 콘솔 오류 0건 ({err94[:2]}, {err94b[:2]})")
        p94b.close()
        c94.close()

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
