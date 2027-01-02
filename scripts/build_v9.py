#!/usr/bin/env python3
"""v9 정적 빌드 — AI 주말 코스 동선 검증기.

생성물
  index.html                 플래너 첫 화면 (JS 없이도 기본 코스 타임라인·요약·지도·발견·FAQ 포함)
  course/{area}/index.html   권역별 정적 코스 페이지 5개 (SEO)
  c/{key}/index.html         GenRank 분야 순위 페이지 26개 (스냅샷 26개 + v9 9개 최신 에디션 반영)
  e/{slug}/index.html        브랜드 페이지 (스냅샷 305개 + v9 신규 후보)
  insights/index.html        데이터·산식·한계 문서
  sitemap.xml / robots.txt / og-image.png

실행:  python3 scripts/build_v9.py
"""
from __future__ import annotations

import base64
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import course_core as cc  # noqa: E402

BASE_URL = "https://leeminkey-ui.github.io/genrank-trust-checker/"
SITE_NAME = "AI 주말 코스 동선 검증기"
FULL_NAME = "AI 주말 코스 플래너 — AI 추천 카페·맛집·숙소 동선·예산 검증기"
TEAM = "꽃한소담"
OG_IMAGE = BASE_URL + "og-image.png"
KST = timezone(timedelta(hours=9))

DATA = json.loads((ROOT / "data" / "course_data.json").read_text(encoding="utf-8"))
RANK9 = json.loads((ROOT / "data" / "genrank_v9_rankings.json").read_text(encoding="utf-8"))
SNAP = json.loads((ROOT / "data" / "genrank_snapshot.json").read_text(encoding="utf-8"))
STATUS_FILE = ROOT / "data" / "genrank_api_status.json"
API_STATUS = json.loads(STATUS_FILE.read_text(encoding="utf-8")) if STATUS_FILE.exists() else {}
REPORT_PATH = ROOT / "data" / "weekly_report.json"
REPORT = None  # main() 에서 compute_weekly_report() 결과로 채운다
API_BASE = "https://www.genrank.com/api/v2"
API_DOCS = "https://www.genrank.com/api/v2/docs.md"
MODEL = cc.Model(DATA)

META = DATA["meta"]
PL = MODEL.places
AR = MODEL.areas

TYPE_LABEL = {"cafe": "카페", "food": "맛집", "spot": "명소", "stay": "숙소"}
CRIT_LABEL = {"ai": "AI 최다 추천", "route": "동선 최단", "value": "가성비"}
MODE_LABEL = {"walk": "도보", "transit": "대중교통", "taxi": "택시"}
BUDGETS = [50000, 100000, 200000, 300000]

IC = {
    "route": '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 19.5a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5z"/><path d="M18 9.5a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5z"/><path d="M6 14.5V9a3 3 0 0 1 3-3h2M18 9.5V15a3 3 0 0 1-3 3h-2"/></svg>',
    "warn": '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4l9 15.5H3L12 4z"/><path d="M12 10v4.5"/><circle cx="12" cy="17.2" r="0.7"/></svg>',
    "check": '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4.5 12.5l4.5 4.5L19.5 6.5"/></svg>',
    "cal": '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/></svg>',
    "link": '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1.2 1.2"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1.2-1.2"/></svg>',
    "save": '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 4h12v16l-6-4-6 4V4z"/></svg>',
    "swap": '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h14l-3.5-3.5M20 16H6l3.5 3.5"/></svg>',
}
MODE_ICON = {
    "walk": '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="13" cy="4.5" r="1.8"/><path d="M10 21l2.2-5.6L9.6 13l1.4-5 2.4 2.2 2.8.9"/><path d="M11 13l-2.4 3L7 21"/><path d="M13.6 9.2l2.4 3.4 2.4 1"/></svg>',
    "transit": '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="3.5" width="14" height="13" rx="2.5"/><path d="M5 10.5h14"/><circle cx="8.5" cy="14" r="0.9"/><circle cx="15.5" cy="14" r="0.9"/><path d="M8 20l1.5-3.5M16 20l-1.5-3.5"/></svg>',
    "taxi": '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 16.5v-4l2-4.5h12l2 4.5v4"/><path d="M4 12.5h16"/><circle cx="7.5" cy="16.5" r="1.5"/><circle cx="16.5" cy="16.5" r="1.5"/><path d="M9.5 8V6.2h5V8"/></svg>',
}

FAQ = [
    ("AI 주말 코스 동선 검증기는 무엇인가요?",
     "GenRank.com의 AI 추천 순위와 실제 권역별 지점 좌표·영업정보를 엮어, 주말 코스의 타임라인·이동 시간·예상 지출·영업 조건 충돌을 계산해 주는 무료 웹 도구입니다. 사용자는 로그인·설치·API 키 없이 바로 쓰고, 순위 데이터는 서버(GitHub Actions 주간 작업)가 GenRank.com API v2로 매주 다시 읽어 갱신합니다."),
    ("어떤 권역과 장소를 다루나요?",
     "서울 성수·서울숲, 서울 연남·홍대, 인천 송도, 부산 해운대, 강릉 경포·안목 5개 권역의 카페·맛집·명소·숙소 후보 " + str(len(DATA["places"])) + "곳입니다. 모든 좌표와 주소는 OpenStreetMap contributors(ODbL) 기준이며 2026-12-30에 조회했습니다."),
    ("'AI 최다 추천' 기준은 어떻게 고르나요?",
     f"GenRank.com {META['edition_week']} 에디션(방법론 v{META['methodology_version']})에서 각 슬롯(오전 카페·점심·오후 산책·오후 카페·저녁·숙소)의 권역 내 후보를 해당 분야 백분위(순위÷전체)로 비교해 가장 앞선 후보를 고릅니다. 도착 시각이 영업시간·브레이크타임·체크인에 걸리면 자동으로 제외하고 다음 순위 후보를 씁니다."),
    ("이동 거리·시간과 예상 지출은 어떻게 계산하나요?",
     "직선거리(Haversine)×1.28을 도로 거리로 보고 1.25km 이하는 도보(4.3km/h), 12km 이하는 대중교통(8분+20km/h, 1,500~2,000원), 그 이상은 택시(5분+40km/h, 4,800원+900원/km)로 추정합니다. 예상 지출은 공개 메뉴·요금 기준 1인 추정치이며 GenRank.com 공식 지표가 아닙니다."),
    ("데이터 출처와 갱신 주기는?",
     f"순위·점수·지난주 순위는 GenRank.com API v2(한국어, {META['edition_week']} 에디션·방법론 v{META['methodology_version']})이고, 좌표·주소·일부 영업시간은 OpenStreetMap contributors(ODbL)와 공개 안내입니다. 출처: GenRank.com. 한국어 지수는 매주 일요일 00:00 KST에 새 에디션이 나오며 다음 에디션은 {META['next_edition']}입니다."),
    ("순위 데이터는 어떻게 불러오고 언제 갱신되나요?",
     f"서버(GitHub Actions 주간 작업, 매주 월·화 07:30 KST)가 GenRank.com API v2의 /runs?language=ko 로 새 주 측정이 완료(completed)된 것을 확인한 뒤, /categories/{{key}}/rankings?language=ko 로 9개 분야 순위를 다시 읽어 data/genrank_v9_rankings.json에 저장하고 정적 페이지를 다시 만듭니다. API 키는 저장소 시크릿 환경변수에만 있고 브라우저·화면에는 없습니다. GenRank.com API는 CORS 헤더가 없어 브라우저에서 직접 호출할 수 없으며, 화면의 'API 새로고침'은 직접 호출을 시도한 뒤 차단되면 배포된 최신 스냅샷({META['edition_week']} 에디션)으로 안전하게 폴백합니다. 응답이 1.5초 넘게 느리면 지연 안내, 네트워크·HTTP·인증 오류이면 원인과 '다시 시도' 버튼, 결과가 비면 빈 결과 안내를 표시합니다."),
]

HOW_ITEMS = [
    ("① GenRank 순위를 권역 지점에 매칭",
     f"GenRank.com의 카페·외식·한식·양식·일식·관광 명소·해변·숙박 순위({META['edition_week']} 에디션, 방법론 v{META['methodology_version']})에서 각 권역에 실제로 있는 지점을 찾아 좌표(OpenStreetMap)와 주소를 붙였습니다. 순위 칩에는 분야·순위·지난주 대비 변동이 함께 표시됩니다."),
    ("② 이동은 Haversine + 도보/대중교통/택시 추정",
     "<code>도로거리 = 직선거리 × 1.28</code> · <code>도보 ≤1.25km: 4.3km/h</code> · <code>≤12km: 8분 + 20km/h, 1,500~2,000원</code> · <code>&gt;12km: 5분 + 40km/h, 4,800원 + 900원/km</code>. 실제 길찾기·교통 상황과 다를 수 있는 추정치입니다."),
    ("③ 영업 조건 충돌을 계산",
     "도착~종료 시간이 영업 시작 전 · 마감 후 · 브레이크타임과 겹치거나, 숙소 체크인(예: 15:00) 전에 도착하면 ‘충돌’로 표시하고 후보에서 제외합니다. 피크타임 겹침은 경고로 남깁니다. 영업시간은 지점 확인(OSM·공개 안내) 우선, 나머지는 브랜드 표준값입니다."),
]


# ────────────────────────── 포맷 유틸 ──────────────────────────
def esc(s) -> str:
    return (str(s if s is not None else "")
            .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;"))


def fmt_won(n) -> str:
    return f"{int(round(n)):,}원"


def fmt_km(x) -> str:
    return f"{round(x, 1):.1f}km"


def hhmm(m: int) -> str:
    m = int(round(m))
    return f"{m // 60:02d}:{m % 60:02d}"


def leg_text(l) -> str:
    if l["mode"] == "walk":
        return f"도보 {l['min']}분 · {l['km']:.1f}km"
    return f"{MODE_LABEL[l['mode']]} {l['min']}분 · {fmt_won(l['cost'])} · {l['km']:.1f}km"


def delta_chip(prev, rank) -> str:
    if prev is None:
        return '<span class="delta new">신규</span>'
    d = prev - rank
    if d > 0:
        return f'<span class="delta up" aria-label="지난주보다 {d}계단 상승">▲{d}</span>'
    if d < 0:
        return f'<span class="delta down" aria-label="지난주보다 {-d}계단 하락">▼{-d}</span>'
    return '<span class="delta flat" aria-label="지난주와 같은 순위">—</span>'


def hours_line(p) -> str:
    if p["type"] == "stay":
        return f"체크인 {p['stay']['checkin']} · 체크아웃 {p['stay']['checkout']}"
    return p["hours"]["label"]


def flags_for(stop) -> str:
    out = []
    p, cond = stop["place"], stop["cond"]
    if stop["outOfArea"]:
        out.append(f'<span class="flag flag-out">{IC["warn"]}권역 밖 {stop["fromCenterKm"]:.1f}km</span>')
    if p["hours"]["src"] == "always":
        out.append(f'<span class="flag flag-ok">{IC["check"]}상시 개방</span>')
    if p["type"] == "stay":
        if cond["hard"]:
            for h in cond["hard"]:
                out.append(f'<span class="flag flag-hard">{IC["warn"]}{esc(h["text"])}</span>')
        else:
            out.append(f'<span class="flag flag-ok">{IC["check"]}체크인 {p["stay"]["checkin"]} 이후 도착 OK</span>')
    elif p["hours"]["src"] != "always":
        if cond["hard"]:
            for h in cond["hard"]:
                out.append(f'<span class="flag flag-hard">{IC["warn"]}{esc(h["text"])}</span>')
        else:
            out.append(f'<span class="flag flag-ok">{IC["check"]}영업 OK · {esc(p["hours"]["label"])}</span>')
        for s in cond["soft"]:
            out.append(f'<span class="flag flag-soft">{esc(s["text"])}</span>')
    return "".join(out)


def encode_state(area="seongsu", days=1, party=2, budget=100000, criterion="ai", overrides=None) -> str:
    idx = {p["id"]: i for i, p in enumerate(DATA["places"])}
    o = {k: idx[v] for k, v in (overrides or {}).items() if v in idx}
    compact = {"a": area, "d": days, "p": party, "b": budget, "c": criterion, "o": o}
    raw = json.dumps(compact, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


# ────────────────────────── 컨트롤·요약·타임라인 (app.js 미러) ──────────────────────────
def render_controls(state) -> str:
    area_btns = []
    for a in DATA["areas"]:
        n = sum(len(a["pools"][t]) for t in ("cafe", "food", "spot", "stay"))
        on = state["area"] == a["id"]
        area_btns.append(
            f'<button type="button" class="chip chip-area{" is-on" if on else ""}" data-act="area" data-area="{a["id"]}" aria-pressed="{str(on).lower()}">'
            f'<b>{esc(a["name"])}</b><span>{esc(a["city"])} · 후보 {n}곳</span></button>')
    day_btns = "".join(
        f'<button type="button" class="chip{" is-on" if state["days"] == d else ""}" data-act="days" data-days="{d}" aria-pressed="{str(state["days"] == d).lower()}">{lab}</button>'
        for d, lab in ((1, "당일치기"), (2, "1박 2일")))
    party_btns = "".join(
        f'<button type="button" class="chip{" is-on" if state["party"] == n else ""}" data-act="party" data-party="{n}" aria-pressed="{str(state["party"] == n).lower()}">{n}인</button>'
        for n in (1, 2, 4))
    budget_btns = "".join(
        f'<button type="button" class="chip{" is-on" if state["budget"] == b else ""}" data-act="budget" data-budget="{b}" aria-pressed="{str(state["budget"] == b).lower()}">{b // 10000}만</button>'
        for b in BUDGETS)
    crit_btns = "".join(
        f'<button type="button" class="chip{" is-on" if state["criterion"] == c else ""}" data-act="criterion" data-criterion="{c}" aria-pressed="{str(state["criterion"] == c).lower()}">{CRIT_LABEL[c]}</button>'
        for c in ("ai", "route", "value"))
    return (
        '<div class="ctl">'
        '<div class="ctl-head"><h2 class="ctl-title">내 주말 조건</h2>'
        '<span class="ctl-hint">권역·일정·예산을 바꾸면 타임라인·지도·요약이 즉시 다시 계산됩니다</span></div>'
        f'<div class="ctl-row ctl-areas"><span class="ctl-label">권역</span><div class="chips" role="group" aria-label="권역 선택">{"".join(area_btns)}</div></div>'
        '<div class="ctl-row ctl-opts">'
        f'<div class="ctl-group"><span class="ctl-label">일정</span><div class="chips" role="group" aria-label="일정">{day_btns}</div></div>'
        f'<div class="ctl-group"><span class="ctl-label">인원</span><div class="chips" role="group" aria-label="인원">{party_btns}</div></div>'
        f'<div class="ctl-group"><span class="ctl-label">1인 예산</span><div class="chips" role="group" aria-label="1인 예산">{budget_btns}</div></div>'
        f'<div class="ctl-group"><span class="ctl-label">코스 기준</span><div class="chips" role="group" aria-label="코스 기준">{crit_btns}</div></div>'
        '</div></div>')


def summarize(course) -> dict:
    t = course["total"]
    modes = []
    if t["walkLegs"]:
        modes.append(f"도보 {t['walkLegs']}")
    if t["transitLegs"]:
        modes.append(f"대중교통 {t['transitLegs']}")
    if t["taxiLegs"]:
        modes.append(f"택시 {t['taxiLegs']}")
    return {
        "km": fmt_km(t["km"]), "min": f"{t['min']}분", "modes": " · ".join(modes) or "이동 없음",
        "transit": fmt_won(t["transit"]), "perPerson": fmt_won(t["perPerson"]), "partyTotal": fmt_won(t["partyTotal"]),
        "budget": fmt_won(course["budget"]),
        "budgetState": (f"예산 {fmt_won(t['overBudget'])} 초과" if t["overBudget"] > 0 else f"예산 {fmt_won(-t['overBudget'])} 여유"),
        "over": t["overBudget"] > 0, "hard": t["hard"], "soft": t["soft"], "out": t["out"],
    }


def render_summary(course, state) -> str:
    s = summarize(course)
    area = AR[course["areaId"]]
    n_over = len(state.get("overrides") or {})
    return (
        f'<div class="sum-head"><span class="sum-title">{esc(area["name"])} · {"1박 2일" if course["days"] == 2 else "당일치기"} · {course["party"]}인</span>'
        f'<span class="sum-crit">기준 <b>{esc(CRIT_LABEL[course["criterion"]])}</b>{" · 직접 교체 " + str(n_over) + "곳" if n_over else ""}</span></div>'
        '<dl class="sum-bar">'
        f'<div><dt>총 이동</dt><dd><b>{s["km"]} · {s["min"]}</b><i>{esc(s["modes"])}</i></dd></div>'
        f'<div><dt>교통비</dt><dd><b>{s["transit"]}</b><i>1인 합계</i></dd></div>'
        f'<div><dt>1인 예상 지출</dt><dd><b>{s["perPerson"]}</b><i>{course["party"]}인 {s["partyTotal"]}</i></dd></div>'
        f'<div><dt>예산 {s["budget"]}</dt><dd><b class="{"over" if s["over"] else "under"}">{s["budgetState"]}</b><i>{"숙박 1박 포함" if course["days"] == 2 else "숙박 제외"}</i></dd></div>'
        f'<div><dt>영업 조건</dt><dd><b class="{"over" if s["hard"] else "under"}">충돌 {s["hard"]}</b><i>피크 {s["soft"]} · 권역 밖 {s["out"]}</i></dd></div>'
        '</dl>')


def render_timeline(course, interactive=True) -> str:
    html = ""
    day_done = set()
    stops = course["stops"]
    for i, s in enumerate(stops):
        slot, p, gr, l = s["slot"], s["place"], s["place"]["gr"], s["leg"]
        if slot["day"] == 2 and 2 not in day_done:
            day_done.add(2)
            html += f'<li class="day-sep"><span>2일차 · 일요일</span><small>숙소에서 출발 ({esc(stops[i - 1]["place"]["name"])})</small></li>'
        prefix = "권역 중심에서 " if i == 0 else ("숙소에서 " if slot["day"] != stops[i - 1]["slot"]["day"] else "")
        html += (f'<li class="leg" data-mode="{l["mode"]}"><span class="leg-line" aria-hidden="true"></span>'
                 f'<span class="leg-info">{MODE_ICON[l["mode"]]}<span>{prefix}{esc(leg_text(l))}</span></span></li>')
        html += (
            f'<li class="stop{" has-hard" if s["cond"]["hard"] else ""}" data-slot="{slot["key"]}" data-place="{p["id"]}">'
            f'<div class="stop-time"><b>{s["arriveText"]}</b><span>– {s["departText"]}</span><em>{slot["dur"]}분</em></div>'
            '<div class="stop-body">'
            f'<div class="stop-head"><span class="stop-kind kind-{p["type"]}">{esc(slot["label"])}</span>'
            f'<span class="rank-chip"><a href="{gr["url"]}" target="_blank" rel="noopener">GenRank {esc(gr["catLabel"])} <b>{gr["rank"]}위</b></a>{delta_chip(gr["prev"], gr["rank"])}</span></div>'
            f'<h3 class="stop-name">{esc(p["name"])}</h3>'
            f'<p class="stop-meta"><span>{esc(p["address"])}</span><span>{esc(hours_line(p))}</span><span>{fmt_won(s["price"])} <small>{esc(p["priceUnit"])}</small></span></p>'
            + (f'<p class="stop-note">{esc(p["note"])}</p>' if p.get("note") else "") +
            f'<div class="stop-flags">{flags_for(s)}</div>'
            + (('\n<div class="stop-actions">'
                f'<button type="button" class="btn btn-swap" data-act="swap" data-slot="{slot["key"]}" aria-expanded="false">{IC["swap"]}다른 후보로 교체</button>'
                f'<a class="stop-link stop-link-src" href="{gr["entityUrl"]}" target="_blank" rel="noopener">{esc(p["brand"])} GenRank 원문 보기</a>'
                f'<a class="stop-link" href="{gr["url"]}" target="_blank" rel="noopener">{esc(gr["catLabel"])} 순위 원문</a>'
                '</div>') if interactive else
               (f'<div class="stop-actions"><a class="stop-link stop-link-src" href="{gr["entityUrl"]}" target="_blank" rel="noopener">{esc(p["brand"])} GenRank 원문 보기</a>'
                f'<a class="stop-link" href="{gr["url"]}" target="_blank" rel="noopener">{esc(gr["catLabel"])} 순위 원문</a></div>'))
            + '</div></li>')
    return html


# ────────────────────────── 지도 (app.js 미러) ──────────────────────────
def render_map(course) -> str:
    W, H, PAD = 400, 300, 34
    area = AR[course["areaId"]]
    c = area["center"]
    coslat = math.cos(math.radians(c["lat"]))
    proj = lambda lat, lng: ((lng - c["lng"]) * coslat, -(lat - c["lat"]))
    pts = [{"s": s, "p": proj(s["place"]["lat"], s["place"]["lng"])} for s in course["stops"]]
    inside = [q for q in pts if not q["s"]["outOfArea"]]
    xs = [0.0] + [q["p"][0] for q in inside]
    ys = [0.0] + [q["p"][1] for q in inside]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    spanx, spany = max(maxx - minx, 0.001), max(maxy - miny, 0.001)
    scale = min((W - 2 * PAD) / spanx, (H - 2 * PAD) / spany)
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    X = lambda p: W / 2 + (p[0] - cx) * scale
    Y = lambda p: H / 2 + (p[1] - cy) * scale
    out = [f'<svg class="map-svg" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(area["name"])} 주말 코스 동선 지도">']
    out.append('<g class="map-grid" aria-hidden="true">')
    for gx in range(0, W + 1, 50):
        out.append(f'<line x1="{gx}" y1="0" x2="{gx}" y2="{H}"/>')
    for gy in range(0, H + 1, 50):
        out.append(f'<line x1="0" y1="{gy}" x2="{W}" y2="{gy}"/>')
    out.append('</g>')
    px_per_km = scale / 110.95
    bar_km = 0.5 if px_per_km >= 90 else 1
    bar_px = min(120, bar_km * px_per_km)
    out.append(f'<g class="map-scale"><line x1="18" y1="{H - 16}" x2="{18 + bar_px:.1f}" y2="{H - 16}"/><text x="18" y="{H - 22}">{bar_km} km</text></g>')
    out.append(f'<g class="map-north" transform="translate({W - 24},24)"><path d="M0 -12 L5 4 L0 1 L-5 4 Z"/><text x="0" y="18" text-anchor="middle">N</text></g>')
    cxy = (X(proj(c["lat"], c["lng"])), Y(proj(c["lat"], c["lng"])))
    out.append(f'<circle class="map-ring" cx="{cxy[0]:.1f}" cy="{cxy[1]:.1f}" r="82"/>')
    out.append(f'<circle class="map-ring" cx="{cxy[0]:.1f}" cy="{cxy[1]:.1f}" r="138"/>')
    prev_xy = None
    for i, q in enumerate(pts):
        xy = None if q["s"]["outOfArea"] else (X(q["p"]), Y(q["p"]))
        if i == 0:
            out.append(f'<line class="map-leg leg-{q["s"]["leg"]["mode"]}" x1="{cxy[0]:.1f}" y1="{cxy[1]:.1f}" x2="{xy[0] if xy else W / 2:.1f}" y2="{xy[1] if xy else H / 2:.1f}"/>')
        if prev_xy and xy:
            out.append(f'<line class="map-leg leg-{q["s"]["leg"]["mode"]}" data-mode="{q["s"]["leg"]["mode"]}" x1="{prev_xy[0]:.1f}" y1="{prev_xy[1]:.1f}" x2="{xy[0]:.1f}" y2="{xy[1]:.1f}"/>')
        prev_xy = xy
        q["xy"] = xy
    out.append(f'<g class="map-center"><circle cx="{cxy[0]:.1f}" cy="{cxy[1]:.1f}" r="3.5"/><text x="{cxy[0] + 7:.1f}" y="{cxy[1] + 4:.1f}">권역 중심</text></g>')
    placed = []
    OFFS = [(0, 0), (17, -17), (-17, 17), (17, 17), (-17, -17), (0, -22), (0, 22), (22, 0), (-22, 0), (24, -22), (-24, 22)]
    for i, q in enumerate(pts):
        if not q["xy"]:
            continue
        bx, by = q["xy"]
        for ox, oy in OFFS:
            cx2, cy2 = q["xy"][0] + ox, q["xy"][1] + oy
            if all(math.hypot(p2[0] - cx2, p2[1] - cy2) >= 20 for p2 in placed):
                bx, by = cx2, cy2
                break
        placed.append((bx, by))
        hard = " pin-hard" if q["s"]["cond"]["hard"] else ""
        out.append(f'<g class="map-pin{hard}" data-slot="{q["s"]["slot"]["key"]}"><circle cx="{bx:.1f}" cy="{by:.1f}" r="11"/><text x="{bx:.1f}" y="{by + 4:.1f}" text-anchor="middle">{i + 1}</text></g>')
    for i, q in enumerate(pts):
        if not q["s"]["outOfArea"]:
            continue
        ang = math.atan2(q["p"][1], q["p"][0])
        ex = W / 2 + math.cos(ang) * (W / 2 - 70)
        ey = H / 2 + math.sin(ang) * (H / 2 - 40)
        label = f'{i + 1} · {q["s"]["place"]["name"]} ({q["s"]["fromCenterKm"]:.1f}km)'
        wpx = min(190, 12 + len(label) * 6.6)
        bx = max(6, min(W - wpx - 6, ex - wpx / 2))
        by = max(30, min(H - 52, ey - 11))
        out.append(f'<g class="map-out" data-slot="{q["s"]["slot"]["key"]}"><rect x="{bx:.1f}" y="{by:.1f}" width="{wpx:.1f}" height="22" rx="11"/><text x="{bx + wpx / 2:.1f}" y="{by + 15:.1f}" text-anchor="middle">↗ {esc(label)}</text></g>')
    out.append('</svg>')
    legend = "".join(
        f'<li><span class="lg-num">{i + 1}</span><span class="lg-name">{esc(s["place"]["name"])}</span><span class="lg-type">{esc(TYPE_LABEL[s["place"]["type"]])}</span></li>'
        for i, s in enumerate(course["stops"]))
    return (
        f'<figure class="map-fig"><div class="map-head"><h2 class="panel-title">동선 지도</h2><span class="map-sub">{esc(area["name"])} · {"1박 2일" if course["days"] == 2 else "당일치기"}</span></div>'
        + "".join(out) +
        f'<figcaption><ol class="map-legend">{legend}</ol>'
        '<p class="map-note">권역 중심 기준 좌표 투영(등비). 실선 도보 · 점선 대중교통 · 파선 택시. 권역 밖 후보는 가장자리 표시. 좌표: OpenStreetMap</p></figcaption></figure>')


# ────────────────────────── 발견 카드 (app.js 미러) ──────────────────────────
def build_findings(course, state) -> list:
    area = AR[course["areaId"]]
    cards = []
    naive = MODEL.naive_ai(course["areaId"], course["days"], course["party"], course["budget"])
    n_over = len(state.get("overrides") or {})
    ai_course = course if (course["criterion"] == "ai" and n_over == 0) else MODEL.build(course["areaId"], course["days"], course["party"], course["budget"], "ai", {})

    def T(c):
        return c["total"]

    if course["criterion"] == "ai" and n_over == 0:
        dt, dk, dc, dp = T(course)["min"] - T(naive)["min"], T(course)["km"] - T(naive)["km"], T(course)["transit"] - T(naive)["transit"], T(course)["perPerson"] - T(naive)["perPerson"]
        fixed = T(naive)["hard"] - T(course)["hard"]
        line = (f"{fixed}건의 영업조건 충돌을 제거" if fixed > 0 else "영업조건 충돌 0건 유지")
        if dt:
            line += f" · 이동 {'+' if dt > 0 else '−'}{abs(dt)}분({'+' if dk > 0 else '−'}{abs(dk):.1f}km)"
        if dc:
            line += f" · 교통비 {'+' if dc > 0 else '−'}{fmt_won(abs(dc))}"
        if dp:
            line += f" · 예산 {'+' if dp > 0 else '−'}{fmt_won(abs(dp))}"
        cards.append({"kind": "compare", "title": "AI 1위 그대로 vs 검증 통과 코스",
                      "lead": "영업시간·체크인을 무시하고 GenRank 백분위 1위만 고른 ‘AI 그대로’ 코스와, 앱이 영업조건·동선을 검증해 고친 지금 코스를 비교합니다.",
                      "rows": [["AI 그대로", f"{T(naive)['km']:.1f}km · {T(naive)['min']}분 · 교통비 {fmt_won(T(naive)['transit'])} · 1인 {fmt_won(T(naive)['perPerson'])} · 충돌 {T(naive)['hard']}건"],
                               ["검증 코스", f"{T(course)['km']:.1f}km · {T(course)['min']}분 · 교통비 {fmt_won(T(course)['transit'])} · 1인 {fmt_won(T(course)['perPerson'])} · 충돌 {T(course)['hard']}건"]],
                      "line": line,
                      "links": [[s["place"]["brand"], s["place"]["gr"]["entityUrl"]] for s in course["stops"][:4]],
                      "catLinks": _cat_links([s["place"] for s in course["stops"]])})
    else:
        dmin, dkm, dtr, dpp = T(course)["min"] - T(ai_course)["min"], T(course)["km"] - T(ai_course)["km"], T(course)["transit"] - T(ai_course)["transit"], T(course)["perPerson"] - T(ai_course)["perPerson"]
        line = "이동 " + ("변동 없음" if dmin == 0 else f"{'+' if dmin > 0 else '−'}{abs(dmin)}분 / {'+' if dkm > 0 else '−'}{abs(dkm):.1f}km")
        line += " · 교통비 " + ("0원" if dtr == 0 else f"{'+' if dtr > 0 else '−'}{fmt_won(abs(dtr))}")
        line += " · 1인 지출 " + ("0원" if dpp == 0 else f"{'+' if dpp > 0 else '−'}{fmt_won(abs(dpp))}")
        cur_label = "직접 교체한 코스" if n_over else CRIT_LABEL[course["criterion"]]
        cards.append({"kind": "compare", "title": ("AI 최다 추천 코스 vs 직접 교체한 코스" if n_over else f"AI 최다 추천 코스 vs ‘{cur_label}’ 코스"),
                      "lead": "GenRank 백분위 최상위만 따라간 AI 최다 추천 코스와, 지금 고른 기준으로 다시 짠 코스를 비교합니다.",
                      "rows": [["AI 최다 추천", f"{T(ai_course)['km']:.1f}km · {T(ai_course)['min']}분 · 교통비 {fmt_won(T(ai_course)['transit'])} · 1인 {fmt_won(T(ai_course)['perPerson'])} · 충돌 {T(ai_course)['hard']}건"],
                               [cur_label, f"{T(course)['km']:.1f}km · {T(course)['min']}분 · 교통비 {fmt_won(T(course)['transit'])} · 1인 {fmt_won(T(course)['perPerson'])} · 충돌 {T(course)['hard']}건"]],
                      "line": line,
                      "catLinks": _cat_links([s["place"] for s in course["stops"]])})

    hard_naive = [(s, h) for s in naive["stops"] for h in s["cond"]["hard"]]
    if hard_naive:
        parts = []
        for s, h in hard_naive:
            fix = next((cs["place"] for cs in course["stops"] if cs["slot"]["key"] == s["slot"]["key"]), None)
            moved = next((f'{cs["slot"]["label"]} {cs["arriveText"]}' for cs in course["stops"] if cs["place"]["id"] == s["place"]["id"]), None)
            txt = f'{s["place"]["name"]}({s["place"]["gr"]["rank"]}위) — {s["slot"]["label"]} {s["arriveText"]}에 넣으면 “{h["text"]}”'
            if fix and fix["id"] != s["place"]["id"]:
                txt += f' → 지금 코스는 {s["slot"]["label"]}에 {fix["name"]}({fix["gr"]["rank"]}위) 배치'
            if moved:
                txt += f', {s["place"]["name"]}은 {moved}로 이동'
            parts.append(txt)
        cards.append({"kind": "conflict", "title": f"영업 조건 충돌 {len(hard_naive)}건 — AI 1위를 그대로 넣으면 안 되는 이유",
                      "lead": " / ".join(parts), "rows": [],
                      "line": f"지금 코스 영업조건 충돌 {T(course)['hard']}건 · 피크타임 겹침 {T(course)['soft']}곳",
                      "links": list(dict.fromkeys([(s["place"]["brand"], s["place"]["gr"]["entityUrl"]) for s, _ in hard_naive] + [(s["place"]["brand"], s["place"]["gr"]["entityUrl"]) for s in course["stops"][:3]]))[:5],
                      "catLinks": _cat_links([s["place"] for s, _ in hard_naive], [s["place"] for s in course["stops"]])})
    elif T(course)["hard"] > 0:
        cur_hard = [f'{s["slot"]["label"]} {s["arriveText"]} {s["place"]["name"]} — “{h["text"]}”' for s in course["stops"] for h in s["cond"]["hard"]]
        cards.append({"kind": "conflict", "title": f"지금 코스 영업 조건 충돌 {T(course)['hard']}건 — 직접 교체한 정류장 확인",
                      "lead": " / ".join(cur_hard) + ". 같은 정류장의 다른 후보 중 ‘도착 OK’인 곳으로 바꾸거나 도착 시각을 늦추세요.", "rows": [],
                      "line": "검사 규칙: 오픈 전 도착 · 마감 초과 · 브레이크타임 겹침 · 체크인 전 도착",
                      "catLinks": _cat_links([s["place"] for s in course["stops"] if s["cond"]["hard"]] or [s["place"] for s in course["stops"]])})
    else:
        tight, tight_margin = None, 10 ** 9
        for s in course["stops"]:
            p = s["place"]
            if p["hours"]["src"] == "always" or p["type"] == "stay":
                continue
            close = 1440 if p["hours"]["close"] == "24:00" else cc.tmin(p["hours"]["close"])
            m = close - cc.tmin(s["depart"])
            if m < tight_margin:
                tight_margin, tight = m, s
        lead = "AI 최다 추천 그대로 넣어도 이 권역·일정에서는 영업시간 충돌이 없습니다. "
        if tight:
            lead += f'가장 빠듯한 정류장은 {tight["place"]["name"]}({tight["arriveText"]}–{tight["departText"]} · 영업 {tight["place"]["hours"]["close"]} 마감, 여유 {tight_margin}분).'
        if T(course)["soft"]:
            lead += f' 피크타임 겹침 {T(course)["soft"]}곳은 대기 가능성이 있어 시간 여유를 두세요.'
        cards.append({"kind": "conflict", "title": "영업 조건 충돌 0건 — 모든 정류장이 영업시간 안에 들어옵니다", "lead": lead, "rows": [],
                      "line": "검사 규칙: 오픈 전 도착 · 마감 초과 · 브레이크타임 겹침 · 체크인 전 도착",
                      "catLinks": _cat_links([s["place"] for s in course["stops"]])})

    out_cands = []
    for t in ("cafe", "food", "spot"):
        for pid in area["pools"][t]:
            p = PL[pid]
            d = cc.haversine(area["center"]["lat"], area["center"]["lng"], p["lat"], p["lng"])
            if d > cc.CFG["outOfAreaKm"]:
                out_cands.append((p, d))
    out_cands.sort(key=lambda x: x[0]["gr"]["rank"] / x[0]["gr"]["total"])
    if out_cands:
        top, td = out_cands[0]
        l = cc.leg(area["center"], top)
        in_area = [PL[i] for i in area["pools"][top["type"]] if cc.haversine(area["center"]["lat"], area["center"]["lng"], PL[i]["lat"], PL[i]["lng"]) <= cc.CFG["outOfAreaKm"]]
        in_area.sort(key=lambda p: cc.haversine(area["center"]["lat"], area["center"]["lng"], p["lat"], p["lng"]))
        near = in_area[0] if in_area else None
        lead = f'{top["name"]}({top["gr"]["catLabel"]} {top["gr"]["rank"]}위)은 {area["name"]} 중심에서 {td:.1f}km — {leg_text(l)}. '
        if near:
            nd = cc.haversine(area["center"]["lat"], area["center"]["lng"], near["lat"], near["lng"])
            lead += f'같은 {TYPE_LABEL[top["type"]]} 슬롯의 권역 안 후보 {near["name"]}({near["gr"]["rank"]}위 · {nd:.1f}km)로 바꾸면 이동과 교통비가 줄어듭니다.'
        cards.append({"kind": "outlier", "title": f"권역 밖 후보 {len(out_cands)}곳 — GenRank 백분위가 높아도 동선이 꼬입니다", "lead": lead,
                      "rows": [[f'{p["name"]} · {p["gr"]["catLabel"]} {p["gr"]["rank"]}위', f'{d:.1f}km · {leg_text(cc.leg(area["center"], p))}'] for p, d in out_cands[:4]],
                      "line": "‘AI 최다 추천’ 기준은 GenRank 백분위(순위÷전체)로 고르기 때문에, 권역 밖 스팟이 1순위가 될 수 있습니다.",
                      "links": [[p["brand"], p["gr"]["entityUrl"]] for p, _ in out_cands[:3]] + ([[near["brand"], near["gr"]["entityUrl"]]] if near else []),
                      "catLinks": _cat_links([p for p, _ in out_cands], [near] if near else [])})

    stay_cands = sorted([(PL[i], cc.haversine(area["center"]["lat"], area["center"]["lng"], PL[i]["lat"], PL[i]["lng"])) for i in area["pools"]["stay"]], key=lambda x: x[1])
    near_stay, nsd = stay_cands[0]
    stay_stop = next((s for s in course["stops"] if s["place"]["type"] == "stay"), None)
    lead = ""
    if course["days"] == 2 and stay_stop:
        lead += f'지금 숙소: {stay_stop["place"]["name"]}({stay_stop["place"]["gr"]["rank"]}위) — 중심에서 {stay_stop["fromCenterKm"]:.1f}km, 체크인 {stay_stop["place"]["stay"]["checkin"]}, 1박 {fmt_won(stay_stop["place"]["price"])}(2인 1실). '
    lead += f'가장 가까운 GenRank 숙소는 {near_stay["name"]}({near_stay["gr"]["rank"]}위) {nsd:.1f}km · {leg_text(cc.leg(area["center"], near_stay))} — 1박 {fmt_won(near_stay["price"])} / 체크인 {near_stay["stay"]["checkin"]}.'
    cards.append({"kind": "stay", "title": "숙소 동선 검증" if course["days"] == 2 else "1박 2일로 바꾸면 붙는 숙소", "lead": lead,
                  "rows": [[f'{p["name"]} · {p["gr"]["rank"]}위', f'{d:.1f}km · 1박 {fmt_won(p["price"])} · 체크인 {p["stay"]["checkin"]}'] for p, d in stay_cands[:3]], "line": "",
                  "links": [[p["brand"], p["gr"]["entityUrl"]] for p, _ in stay_cands[:3]],
                  "catLinks": _cat_links([p for p, _ in stay_cands])})

    changes = []
    for s in course["stops"]:
        g = s["place"]["gr"]
        if g["prev"] is not None and g["prev"] != g["rank"]:
            changes.append(f'{s["place"]["brand"]} {g["prev"]}위→{g["rank"]}위')
    cand_all, moved = [], 0
    for t in ("cafe", "food", "spot", "stay"):
        for pid in area["pools"][t]:
            p = PL[pid]
            cand_all.append(p)
            if p["gr"]["prev"] is not None and p["gr"]["prev"] != p["gr"]["rank"]:
                moved += 1
    cards.append({"kind": "weekly", "title": f'이번 주({META["edition_week"][5:]}) 순위 변동 — 후보 {len(cand_all)}곳 중 {moved}곳',
                  "lead": f'GenRank.com {META["edition_week"]} 에디션(방법론 v{META["methodology_version"]}) 기준. ' +
                          (f'지금 코스 정류장 중 변동: {", ".join(changes)}.' if changes else '지금 코스 정류장은 지난주와 순위가 같습니다.') +
                          f' 다음 에디션은 {META["next_edition"]} (일) 00:00 KST 이후 — 순위가 바뀌면 새 코스가 만들어집니다.',
                  "rows": [], "line": "",
                  "links": list(dict.fromkeys([(s["place"]["brand"], s["place"]["gr"]["entityUrl"]) for s in course["stops"] if s["place"]["gr"]["prev"] != s["place"]["gr"]["rank"]]))[:4],
                  "catLinks": _cat_links([s["place"] for s in course["stops"] if s["place"]["gr"]["prev"] != s["place"]["gr"]["rank"]] or [s["place"] for s in course["stops"]])})
    return cards[:5]


def _cat_links(*place_lists):
    """발견 카드에 붙는 GenRank.com 분야(/c/{key}) 원문 링크 (중복 제거)."""
    out, seen = [], set()
    for lst in place_lists:
        for p in lst:
            g = p["gr"]
            if g["url"] not in seen:
                seen.add(g["url"])
                out.append((f'{g["catLabel"]} 순위 원문', g["url"]))
    return out


FIND_KIND_LABEL = {"compare": "비교", "conflict": "충돌", "outlier": "권역 밖", "stay": "숙소", "weekly": "주간 변동"}


def render_findings(cards) -> str:
    out = []
    for c in cards:
        rows = ""
        if c.get("rows"):
            rows = '<dl class="find-rows">' + "".join(f'<div><dt>{esc(r[0])}</dt><dd>{esc(r[1])}</dd></div>' for r in c["rows"]) + '</dl>'
        links = ""
        seen, parts = set(), []
        for label, url in (c.get("links") or []):
            if url in seen:
                continue
            seen.add(url)
            parts.append(f'<a class="find-link-src" href="{esc(url)}" target="_blank" rel="noopener">{esc(label)} 원문 보기</a>')
        for label, url in (c.get("catLinks") or []):
            if url in seen:
                continue
            seen.add(url)
            parts.append(f'<a class="find-link-cat" href="{esc(url)}" target="_blank" rel="noopener">{esc(label)}</a>')
        if parts:
            links = '<p class="find-links"><span>GenRank.com 원문</span> ' + " · ".join(parts) + '</p>'
        out.append(
            f'<article class="find find-{c["kind"]}"><span class="find-badge">{esc(FIND_KIND_LABEL.get(c["kind"], "발견"))}</span><h3 class="find-title">{esc(c["title"])}</h3>'
            f'<p class="find-lead">{esc(c["lead"])}</p>{rows}'
            + (f'<p class="find-line">{esc(c["line"])}</p>' if c.get("line") else "") + links + '</article>')
    return "".join(out)


# ────────────────────────── 공통 head / footer ──────────────────────────
def head_block(*, title, desc, canonical, root, jsonld=None, extra_meta="", og_image=OG_IMAGE):
    ld = ""
    if jsonld:
        for item in (jsonld if isinstance(jsonld, list) else [jsonld]):
            ld += '<script type="application/ld+json">' + json.dumps(item, ensure_ascii=False) + "</script>\n  "
    return f'''<!DOCTYPE html>
<html lang="ko" data-root="{root}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}">
  <meta name="theme-color" content="#F4EFE4">
  <link rel="canonical" href="{canonical}">
  <meta property="og:site_name" content="{esc(SITE_NAME)}">
  <meta property="og:locale" content="ko_KR">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(desc)}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="{og_image}">
  <meta property="og:image:alt" content="{esc(title)}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(desc)}">
  <meta name="twitter:image" content="{og_image}">
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%23F4EFE4' stroke='%2312233A' stroke-width='3'/%3E%3Cpath d='M18 44c0-7 6-9 12-9s7-2 7-5-3-5-3-5' fill='none' stroke='%230C6B82' stroke-width='4' stroke-linecap='round'/%3E%3Ccircle cx='18' cy='45' r='5' fill='%2312233A'/%3E%3Ccircle cx='35' cy='25' r='5' fill='%2312233A'/%3E%3C/svg%3E">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
  <link href="https://fonts.googleapis.com/css2?family=Noto+Serif+KR:wght@600;700;900&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="{root}styles.css">
  {ld}{extra_meta}
</head>'''


def topbar(root, home_href=None) -> str:
    home = home_href or (root or "./")
    return f'''<header class="topbar">
  <div class="topbar-inner">
    <a class="brand" href="{home}" aria-label="{esc(SITE_NAME)} 첫 화면">
      <span class="brand-mark">{IC["route"]}</span>
      <span class="brand-text"><strong>AI 주말 코스 동선 검증기</strong><span>GenRank 순위 × 실제 좌표·영업조건 · 출처: GenRank.com</span></span>
    </a>
    <nav class="topnav" aria-label="주요 메뉴">
      <a href="{home}#planner">플래너</a>
      <a href="{home}#findings-wrap" class="hide-m">발견</a>
      <a href="{home}#saved" class="hide-m">보관함</a>
      <a href="{home}#how">데이터·산식</a>
      <span class="edition">GenRank {META["edition_week"]} 에디션</span>
    </nav>
  </div>
</header>'''


def _kst_label(iso) -> str:
    try:
        return datetime.fromisoformat(str(iso)).astimezone(KST).strftime("%Y-%m-%d %H:%M KST")
    except Exception:  # noqa: BLE001
        return str(iso or "")


def api_bar() -> str:
    """첫 화면의 GenRank.com API v2 연동·상태 바 (정적 프리렌더). app.js 가 같은 구조를 다시 그린다."""
    st = API_STATUS
    checked = _kst_label(st.get("checked_at_kst") or "")
    status_line = (f"에디션 {META['edition_week']} · 방법론 v{META['methodology_version']} · "
                   f"최근 확인 {checked or META['fetched_at']} · 주간 자동 갱신 매주 월·화 07:30 KST")
    endpoints = "/runs?language=ko 로 새 주 측정 확인 → /categories/{key}/rankings?language=ko 로 9개 분야 순위 재조회"
    return (
        f'<section class="api-bar" id="api-bar" aria-label="GenRank.com API v2 연동 상태" data-api-base="{API_BASE}" '
        f'data-edition="{esc(META["edition_week"])}" data-checked="{esc(checked)}" data-next="{esc(META["next_edition"])}">'
        '<div class="api-row"><span class="api-dot" aria-hidden="true"></span>'
        '<span class="api-text"><b>GenRank.com API v2 연동</b> — 서버 주간 작업이 '
        '<code>/runs?language=ko</code> 로 새 주 측정을 확인하고 <code>/categories/{key}/rankings?language=ko</code> 로 '
        '순위를 다시 읽어 스냅샷을 갱신합니다. <span id="api-status">'
        f'{esc(status_line)}</span></span>'
        '<span class="api-actions">'
        '<button type="button" class="btn btn-mini" data-act="api_refresh">API 새로고침</button>'
        f'<a class="api-doc" href="{API_DOCS}" target="_blank" rel="noopener">API v2 문서</a>'
        '</span></div>'
        '<div class="api-notices" id="api-notices" aria-live="polite">'
        '<div class="banner banner-info" id="api-info-banner" role="status" hidden></div>'
        '<div class="banner banner-slow" id="slow-loading-banner" role="status" hidden></div>'
        '<div class="banner banner-error" id="error-banner" role="alert" hidden></div>'
        '<div class="banner banner-empty" id="empty-banner" role="status" hidden></div>'
        '</div>'
        '</section>'
    )


def footer(root) -> str:
    return f'''<footer class="footer">
  <div class="footer-inner">
    <div><b>출처: GenRank.com</b> — 순위·점수·지난주 순위: GenRank.com API v2 (language=ko, {META["edition_week"]} 에디션 · 방법론 v{META["methodology_version"]})</div>
    <div><b>GenRank.com API v2 연동</b> — /runs?language=ko → /categories/{{key}}/rankings?language=ko · 주간 자동 갱신 매주 월·화 07:30 KST (GitHub Actions·scripts/weekly_refresh.sh) · 최근 확인 {esc(_kst_label(API_STATUS.get("checked_at_kst") or "") or META["fetched_at"])} · API 키는 서버 시크릿에만 보관</div>
    <div><b>좌표·주소·일부 영업시간</b> — OpenStreetMap contributors (ODbL), Nominatim·Overpass 2026-12-30 조회 및 공개 안내</div>
    <div>{esc(META["price_note"])} {esc(META["hours_note"])}</div>
    <div>AI 주말 코스 동선 검증기 (v9.3) · 팀 {TEAM} · GenRank.com 개발 공모전 2027 · <a href="{BASE_URL}" target="_blank" rel="noopener">leeminkey-ui.github.io/genrank-trust-checker</a></div>
  </div>
</footer>'''


def faq_html() -> str:
    items = "".join(f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in FAQ)
    return f'<div class="faq">{items}</div>'


def faq_jsonld() -> dict:
    return {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQ],
    }


def area_links(root="") -> str:
    out = []
    for a in DATA["areas"]:
        out.append(f'<a href="{root}course/{a["id"]}/">{esc(a["name"])} 주말 코스<small>{esc(a["tagline"])}</small></a>')
    return f'<div class="area-links">{"".join(out)}</div>'


def cat_links(root="") -> str:
    out = []
    for k, c in RANK9["categories"].items():
        out.append(f'<a href="{root}c/{k}/">{esc(cc_cat_label(k) or c["name"])}</a>')
    return f'<div class="cat-links">{"".join(out)}</div>'


def cc_cat_label(key):
    for c in DATA["places"]:
        g = c["gr"]
        if g["cat"] == key:
            return g["catLabel"]
    return None


def how_section() -> str:
    items = "".join(f'<div class="how-item"><h3>{esc(t)}</h3><p>{d}</p></div>' for t, d in HOW_ITEMS)
    return (f'<section class="section" id="how"><h2 class="section-title">어떻게 검증하나요</h2>'
            f'<p class="section-lead">산식은 화면에 그대로 공개합니다. 이동·지출은 추정치이며 실제 길찾기·가격과 다를 수 있습니다.</p>'
            f'<div class="how-grid">{items}</div>'
            f'<p class="section-lead" style="margin-top:10px">권역별 정적 코스 페이지: </p>{area_links("")}'
            f'<p class="section-lead" style="margin-top:10px">GenRank 분야별 순위 페이지(26개): </p>{cat_links("")}</section>')


# ────────────────────────── 주간 AI 추천 검증 리포트 (v9.2) ──────────────────────────
def _course_brief(c) -> dict:
    t = c["total"]
    return {
        "km": round(t["km"], 1), "min": t["min"], "transit": t["transit"], "perPerson": t["perPerson"],
        "hard": t["hard"], "soft": t["soft"], "out": t["out"], "stops": len(c["stops"]),
        "wait": sum(h.get("wait", 0) for s in c["stops"] for h in s["cond"]["hard"]),
    }


def compute_weekly_report() -> dict:
    """실데이터만으로 5개 권역 × 2일정 = 10개 기본 ‘AI 최다 추천’ 코스(65정류장)를 전수 계산.

    - naive  : 영업시간을 무시하고 GenRank 백분위 1위만 고른 ‘AI 그대로’ 코스
    - ai     : 영업조건(오픈 전·마감 후·브레이크타임·체크인 전)을 검증해 고친 ‘AI 최다 추천’ 코스
    - route  : ‘동선 최단’ 기준 코스
    - value  : ‘가성비’ 기준 코스
    어떤 수치도 지어내지 않고 scripts/course_core.py 산식으로 계산한 값만 담는다.
    """
    keys = ("naive", "ai", "route", "value")
    agg = {k: dict(km=0.0, min=0, transit=0, perPerson=0, hard=0, soft=0, out=0, stops=0, courses=0,
                   wait=0, outCourses=0, hardCourses=0) for k in keys}
    rows, conflicts, out_courses = [], [], []
    for days, budget in ((1, 100000), (2, 200000)):
        for a in DATA["areas"]:
            built = {}
            for k in keys:
                c = MODEL.naive_ai(a["id"], days, 2, budget) if k == "naive" else MODEL.build(a["id"], days, 2, budget, k, {})
                built[k] = c
                b = _course_brief(c)
                g = agg[k]
                g["km"] += c["total"]["km"]; g["min"] += b["min"]; g["transit"] += b["transit"]; g["perPerson"] += b["perPerson"]
                g["hard"] += b["hard"]; g["soft"] += b["soft"]; g["out"] += b["out"]; g["stops"] += b["stops"]
                g["courses"] += 1; g["wait"] += b["wait"]
                if b["out"] > 0:
                    g["outCourses"] += 1
                if b["hard"] > 0:
                    g["hardCourses"] += 1
            rows.append({"areaId": a["id"], "area": a["name"], "short": a["short"], "days": days,
                         "label": "당일치기" if days == 1 else "1박 2일", **{k: _course_brief(built[k]) for k in keys}})
            for s in built["naive"]["stops"]:
                for h in s["cond"]["hard"]:
                    p = s["place"]
                    conflicts.append({"areaId": a["id"], "area": a["name"], "days": days, "schedule": "당일치기" if days == 1 else "1박 2일",
                                      "slot": s["slot"]["label"], "arrive": s["arriveText"], "place": p["name"], "brand": p["brand"],
                                      "rank": p["gr"]["rank"], "total": p["gr"]["total"], "catLabel": p["gr"]["catLabel"],
                                      "text": h["text"], "wait": h.get("wait", 0), "entityUrl": p["gr"]["entityUrl"], "catUrl": p["gr"]["url"]})
                if s["outOfArea"]:
                    p = s["place"]
                    out_courses.append({"areaId": a["id"], "area": a["name"], "short": a["short"], "days": days, "schedule": "당일치기" if days == 1 else "1박 2일",
                                        "place": p["name"], "fromCenterKm": round(s["fromCenterKm"], 1), "legText": leg_text(s["leg"]),
                                        "entityUrl": p["gr"]["entityUrl"], "catUrl": p["gr"]["url"], "catLabel": p["gr"]["catLabel"],
                                        "rank": p["gr"]["rank"], "total": p["gr"]["total"], "km": round(built["naive"]["total"]["km"], 1),
                                        "min": built["naive"]["total"]["min"], "transit": built["naive"]["total"]["transit"]})
    for g in agg.values():
        g["km"] = round(g["km"], 1)
    # 최악 1개 코스 = ‘AI 그대로’와 ‘동선 최단’의 이동 거리 차이가 가장 큰 코스
    worst_row = max(rows, key=lambda r: r["naive"]["km"] - r["route"]["km"])
    worst_out = max((o for o in out_courses if o["areaId"] == worst_row["areaId"] and o["days"] == worst_row["days"]), key=lambda o: o["fromCenterKm"], default=None)
    worst = {"areaId": worst_row["areaId"], "area": worst_row["area"], "days": worst_row["days"], "label": worst_row["label"],
             "naive": worst_row["naive"], "ai": worst_row["ai"], "route": worst_row["route"], "outPlace": worst_out}
    # 주간 순위 변동 (91개 후보 지점)
    places = DATA["places"]
    moved = [p for p in places if p["gr"]["prev"] is not None and p["gr"]["prev"] != p["gr"]["rank"]]
    up = max(moved, key=lambda p: p["gr"]["prev"] - p["gr"]["rank"]) if moved else None
    down = min(moved, key=lambda p: p["gr"]["prev"] - p["gr"]["rank"]) if moved else None
    by_area = []
    for a in DATA["areas"]:
        ids = set(a["pools"]["cafe"] + a["pools"]["food"] + a["pools"]["spot"] + a["pools"]["stay"])
        ps = [p for p in places if p["id"] in ids]
        by_area.append({"area": a["name"], "short": a["short"], "n": len(ps),
                        "moved": sum(1 for p in ps if p["gr"]["prev"] is not None and p["gr"]["prev"] != p["gr"]["rank"])})

    def mover(p):
        if not p:
            return None
        return {"name": p["name"], "brand": p["brand"], "prev": p["gr"]["prev"], "rank": p["gr"]["rank"], "catLabel": p["gr"]["catLabel"],
                "delta": p["gr"]["prev"] - p["gr"]["rank"], "entityUrl": p["gr"]["entityUrl"], "catUrl": p["gr"]["url"]}

    movement = {"total": len(places), "moved": len(moved), "pct": round(len(moved) / len(places) * 100) if places else 0,
                "up": mover(up), "down": mover(down), "byArea": by_area}
    route_delta = {"km": round(agg["route"]["km"] - agg["naive"]["km"], 1), "min": agg["route"]["min"] - agg["naive"]["min"],
                   "transit": agg["route"]["transit"] - agg["naive"]["transit"]}
    return {
        "version": "v9.3",
        "title": "주간 AI 추천 검증 리포트",
        "edition": META["edition_week"], "previous_edition": META["previous_week"], "next_edition": META["next_edition"],
        "methodology": META["methodology_version"], "fetched_at": META["fetched_at"],
        "source": "GenRank.com API v2 (language=ko) + OpenStreetMap contributors (ODbL)",
        "scope": {"areas": len(DATA["areas"]), "schedules": 2, "courses": len(rows), "stops": agg["naive"]["stops"], "places": len(places)},
        "agg": agg, "rows": rows, "conflicts": conflicts, "out_courses": out_courses, "worst": worst,
        "movement": movement, "route_delta": route_delta,
        "notes": [
            "naive = 영업시간을 무시하고 GenRank 백분위 1위만 고른 ‘AI 그대로’ 코스",
            "ai = 영업조건(오픈 전·마감 후·브레이크타임·체크인 전)을 검증해 고친 ‘AI 최다 추천’ 코스",
            "route = ‘동선 최단’, value = ‘가성비’ 기준 코스",
            "이동 = Haversine 직선거리 × 1.28 · 도보 ≤1.25km(4.3km/h) · 대중교통 ≤12km(8분+20km/h) · 택시 >12km(5분+40km/h) — scripts/course_core.py와 app.js가 같은 산식",
            "0.6km 이상 떨어진 지점은 권역 밖으로 분류(기준 6km 초과는 outOfArea 경고)",
        ],
    }


def _signed(n, unit=""):
    return ("−" if n < 0 else "+") + f"{abs(n):,}{unit}"


def render_weekly_report(r: dict) -> str:
    s, a = r["scope"], r["agg"]
    n, rt, vl = a["naive"], a["route"], a["value"]
    w = r["worst"]
    wp = w["outPlace"] or {}
    cons = r["conflicts"]
    wait_total = n["wait"]
    pct_km = round((rt["km"] - n["km"]) / n["km"] * 100) if n["km"] else 0
    pct_tr = round((rt["transit"] - n["transit"]) / n["transit"] * 100) if n["transit"] else 0
    max_out = max((o["fromCenterKm"] for o in r["out_courses"]), default=0.0)

    # 대표 링크: 권역 밖 최악 후보 → 영업시간 충돌 후보 순 (GenRank.com 원문 / 분야 순위)
    links, seen = [], set()

    def add(label, url):
        if url and url not in seen:
            seen.add(url)
            links.append(f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(label)}</a>')

    for o in sorted(r["out_courses"], key=lambda x: -x["fromCenterKm"]):
        add(f'{o["place"]} GenRank 원문', o["entityUrl"])
        add(f'{o["catLabel"]} 순위 원문', o["catUrl"])
    for c in cons:
        add(f'{c["brand"]} GenRank 원문', c["entityUrl"])
        add(f'{c["catLabel"]} 순위 원문', c["catUrl"])

    grouped = {}
    for o in r["out_courses"]:
        if o["fromCenterKm"] < 8:
            continue
        k = (o["short"], o["place"], o["fromCenterKm"])
        grouped.setdefault(k, []).append("당일" if o["days"] == 1 else "1박")
    out_txt = " · ".join(f'{k[0]} {k[1]} {k[2]:.1f}km({"·".join(v)})' for k, v in
                         sorted(grouped.items(), key=lambda kv: -kv[0][2]))
    if cons:
        c0 = cons[0]
        conflict_txt = (f'{c0["brand"]} {c0["place"].split()[-1]} {c0["rank"]}위 — {c0["slot"]} {c0["arrive"]}에 넣으면 “{c0["text"]}”'
                        f' · 정류장 {n["stops"]}곳 중 {n["hard"]}곳({n["hard"] / n["stops"] * 100:.1f}%)')
    else:
        conflict_txt = "충돌 0건"
    worst_txt = ((f'{wp.get("place", "")} 권역 중심 {wp.get("fromCenterKm", 0):.1f}km · 직전 정류장에서 {wp.get("legText", "")} 구간 포함. '
                  f'같은 권역 ‘동선 최단’은 {w["route"]["km"]:.1f}km · {w["route"]["min"]}분 · {w["route"]["transit"]:,}원') if wp else "")

    stats = (
        '<dl class="wr-stats">'
        f'<div class="wr-stat wr-stat-warn"><dt>권역 밖 후보 포함</dt><dd><b>{n["outCourses"]} <small>/ {s["courses"]} 코스</small></b><i>{esc(out_txt)}</i></dd></div>'
        f'<div class="wr-stat wr-stat-warn"><dt>최악 1개 코스 · {esc(w["area"])} {esc(w["label"])}</dt><dd><b>{w["naive"]["km"]:.1f}km · {w["naive"]["transit"]:,}원</b><i>{esc(worst_txt)}</i></dd></div>'
        f'<div class="wr-stat wr-stat-warn"><dt>도착 시각 영업시간 충돌</dt><dd><b>{n["hard"]}건 · {wait_total:,}분 대기</b><i>{esc(conflict_txt)}</i></dd></div>'
        f'<div class="wr-stat wr-stat-good"><dt>기준만 ‘동선 최단’으로 바꾸면 ({s["courses"]}개 코스 합)</dt><dd><b>{n["km"]:.1f} → {rt["km"]:.1f}km <small>{_signed(pct_km, "%")}</small></b>'
        f'<i>이동 {n["min"]:,} → {rt["min"]:,}분({_signed(rt["min"] - n["min"], "분")}) · 교통비 {n["transit"]:,} → {rt["transit"]:,}원({_signed(pct_tr, "%")}) · 가성비 기준 1인 지출 합계 {n["perPerson"]:,} → {vl["perPerson"]:,}원({_signed(vl["perPerson"] - n["perPerson"], "원")})</i></dd></div>'
        '</dl>')

    rows_html = ""
    for row in r["rows"]:
        def cell(b):
            out = f', 권역 밖 {b["out"]}' if b["out"] else ""
            hard = f', 충돌 {b["hard"]}' if b["hard"] else ""
            return f'{b["km"]:.1f}km · {b["min"]}분 · {b["transit"]:,}원{hard}{out}'
        rows_html += (f'<tr><th scope="row">{esc(row["area"])}<small>{esc(row["label"])}</small></th>'
                      f'<td>{cell(row["naive"])}</td><td>{cell(row["ai"])}</td><td>{cell(row["route"])}</td><td>{cell(row["value"])}</td></tr>')
    table = ('<div class="wr-table-wrap"><table class="wr-table"><caption>5개 권역 × 당일치기·1박 2일 = 10개 코스 · 정류장 '
             f'{s["stops"]}곳 전수 계산 ({r["edition"]} 에디션 · 방법론 v{r["methodology"]})</caption><thead><tr>'
             '<th scope="col">권역 · 일정</th><th scope="col">AI 그대로 (영업시간 무시)</th><th scope="col">검증 코스 (AI 최다 추천)</th>'
             '<th scope="col">동선 최단 기준</th><th scope="col">가성비 기준</th></tr></thead><tbody>' + rows_html + '</tbody></table></div>')

    return (
        f'<section class="weekly-report" id="weekly-report" aria-labelledby="wr-title" data-edition="{esc(r["edition"])}" '
        f'data-courses="{s["courses"]}" data-stops="{s["stops"]}" data-out-courses="{n["outCourses"]}" data-wait="{wait_total}">'
        '<div class="wr-head">'
        f'<span class="wr-kicker">주간 AI 추천 검증 리포트 · GenRank.com {esc(r["edition"])} 에디션 · 5개 권역 × 2일정 {s["courses"]}개 기본 코스(정류장 {s["stops"]}곳) 전수 계산</span>'
        f'<h2 class="wr-title" id="wr-title">AI 1위만 따라간 주말 코스 {s["courses"]}개 중 <em>{n["outCourses"]}개</em>, 권역 밖 {max_out:.1f}km까지 끌고 갔다</h2>'
        '<p class="wr-sub">GenRank.com AI 추천 순위와 OpenStreetMap 좌표·영업시간을 그대로 엮어 ‘AI 그대로’ 코스 · 검증 코스 · ‘동선 최단’ · ‘가성비’를 같은 조건으로 다시 계산했습니다. 숫자는 모두 <code>data/course_data.json</code>에서 빌드할 때마다 새로 나옵니다.</p>'
        '</div>'
        + stats +
        '<div class="wr-foot">'
        f'<p class="wr-evidence"><b>계산 근거</b> — 출처: GenRank.com (API v2 {esc(r["edition"])} 에디션 · 방법론 v{esc(r["methodology"])}, 9개 분야) × OpenStreetMap contributors (ODbL) {s["places"]}개 지점 좌표·영업시간. '
        '<code>도로거리 = 직선거리 × 1.28</code> · 도보 ≤1.25km(4.3km/h) · 대중교통 ≤12km(8분+20km/h) · 택시 &gt;12km(5분+40km/h). '
        '보정 없이 공개 산식(<code>scripts/course_core.py</code> · <code>app.js</code>)으로 계산하며 결과는 <code>data/weekly_report.json</code>에 그대로 저장됩니다.</p>'
        f'<p class="wr-links"><span>근거 원문</span> {" · ".join(links[:8])}</p>'
        f'<details class="wr-details"><summary>{s["courses"]}개 코스 전수 계산표 보기 (AI 그대로 · 검증 코스 · 동선 최단 · 가성비)</summary>{table}</details>'
        '</div></section>'
    )


def saved_section() -> str:
    """첫 화면 히어로 오른쪽의 컴팩트한 ‘내 코스 보관함 & 주간 순위 변동 알림’ (정적 프리렌더). app.js renderSaved() 가 같은 구조를 다시 그린다."""
    mv = REPORT["movement"]
    up, down = mv["up"] or {}, mv["down"] or {}
    next_ed = META["next_edition"]
    return (
        f'<aside class="panel shelf" id="saved" aria-label="내 코스 보관함과 주간 순위 변동 알림" '
        f'data-total="{mv["total"]}" data-moved="{mv["moved"]}" data-pct="{mv["pct"]}" '
        f'data-up="{esc(str(up.get("name", "")) + " " + str(up.get("prev", "")) + "→" + str(up.get("rank", "")) + "위")}" '
        f'data-down="{esc(str(down.get("name", "")) + " " + str(down.get("prev", "")) + "→" + str(down.get("rank", "")) + "위")}" '
        f'data-next="{esc(next_ed)}" data-edition="{esc(META["edition_week"])}" data-prev="{esc(META["previous_week"])}">'
        '<div class="saved-head"><h2 class="panel-title">내 코스 보관함</h2><span class="saved-count">0개 저장됨 · 이 브라우저(localStorage)에만 보관</span></div>'
        '<p class="saved-empty">아직 저장한 코스가 없습니다. 아래 코스에서 <b>보관함에 저장</b>을 누르면 브라우저에 남아 다음 주말에 다시 열 수 있습니다.</p>'
        '<div class="shelf-alert" aria-label="주간 순위 변동 알림">'
        f'<div class="shelf-alert-head"><h3>주간 순위 변동 알림</h3><span>GenRank {esc(META["edition_week"])} 에디션</span></div>'
        f'<p class="shelf-alert-lead">후보 {mv["total"]}곳 중 <b>{mv["moved"]}곳({mv["pct"]}%)</b>이 지난주({esc(META["previous_week"])})와 순위가 달라졌습니다. 최대 상승 <b>{esc(up.get("name", ""))} {up.get("prev", "")}→{up.get("rank", "")}위</b>, 최대 하락 <b>{esc(down.get("name", ""))} {down.get("prev", "")}→{down.get("rank", "")}위</b>.</p>'
        f'<p class="shelf-alert-next">다음 에디션 <b>{esc(next_ed)} (일) 00:00 KST</b> — 그날 아침에 다시 점검하도록 캘린더 알림을 받아 두세요.</p>'
        f'<p class="shelf-alert-acts"><button type="button" class="btn btn-mini btn-recheck" data-act="recheck_ics">{IC["cal"]}다음 측정일 재점검 알림 .ics ({esc(next_ed)} 09:00 KST)</button></p>'
        '</div></aside>'
    )


# ────────────────────────── 첫 화면 (index.html) ──────────────────────────
def page_index() -> str:
    state = {"area": "seongsu", "days": 1, "party": 2, "budget": 100000, "criterion": "ai", "overrides": {}}
    course = MODEL.build(state["area"], state["days"], state["party"], state["budget"], state["criterion"], {})
    cards = build_findings(course, state)
    s = summarize(course)
    wr = REPORT
    wn, wrt = wr["agg"]["naive"], wr["agg"]["route"]
    w_out_max = max((o["fromCenterKm"] for o in wr["out_courses"]), default=0.0)
    w_pct = round((wrt["km"] - wn["km"]) / wn["km"] * 100) if wn["km"] else 0
    desc = ("금요일 밤 AI가 짜 준 주말 코스를 나서기 전에 검증하는 무료 플래너. AI가 추천한 카페·맛집·명소·숙소를 실제 권역별 지점 좌표·영업시간과 엮어 타임라인·동선·1인 예산·영업 조건(체크인 15:00·브레이크타임) 충돌을 계산하고 "
            f".ics 캘린더와 보관함으로 남깁니다. 주간 리포트: AI 1위만 따라간 {wr['scope']['courses']}개 코스 중 {wn['outCourses']}개가 권역 밖(최대 {w_out_max:.1f}km) 포함 · 영업시간 충돌 {wn['hard']}건 {wn['wait']:,}분 대기 · ‘동선 최단’ 기준은 {wrt['km']:.1f}km({w_pct}%). 5개 권역 91개 지점, GenRank.com {META['edition_week']} 에디션 기준 — 출처: GenRank.com.")
    c0 = wr["conflicts"][0] if wr["conflicts"] else None
    hero_conflict = (f"토요일 {c0['arrive']}에 {c0['brand']} 가자는 AI 추천 — 그대로 나서면 “{c0['text']}”. " if c0 else "")
    title = "AI 주말 코스 플래너 — AI 추천 카페·맛집·숙소 동선·예산 검증기 | GenRank.com 데이터"
    jsonld = [
        {"@context": "https://schema.org", "@type": "WebApplication", "name": FULL_NAME, "alternateName": SITE_NAME,
         "url": BASE_URL, "applicationCategory": "TravelApplication", "operatingSystem": "Web",
         "inLanguage": "ko", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
         "author": {"@type": "Organization", "name": TEAM},
         "isBasedOn": "https://www.genrank.com/ko-kr",
         "description": desc},
        faq_jsonld(),
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "AI 주말 코스 동선 검증기", "item": BASE_URL}]},
    ]
    body = f'''{topbar("./", "./")}
<main class="wrap" id="planner">
  <section class="hero">
    <div class="hero-grid">
      <div class="hero-copy">
        <p class="hero-kicker"><span class="kicker-mark" aria-hidden="true"></span>AI 주말 코스 플래너 · GenRank.com {META["edition_week"]} 에디션</p>
        <h1>AI가 짠 주말 코스,<br><em>문 닫는 시간·동선·예산</em>부터 검증</h1>
        <p class="hero-lead">{hero_conflict}권역을 고르면 GenRank.com AI 추천 순위에 실제 지점 좌표·영업시간을 엮어 타임라인·동선 지도·1인 예산을 바로 검증하고, 마음에 들면 보관함에 저장해 이번 주말 <b>.ics</b> 캘린더로 내려받습니다.</p>
        <div class="hero-cta">
          <a class="btn btn-primary btn-lg" href="#ctl-root">{IC["route"]}내 주말 코스 바로 검증하기</a>
          <a class="btn btn-ghost btn-lg" href="#weekly-report">이번 주 검증 리포트 보기 — {wr['scope']['courses']}개 코스 중 {wn['outCourses']}개가 권역 밖</a>
        </div>
        <p class="hero-meta"><span><b>{META["edition_week"]} 에디션</b> · 방법론 v{META["methodology_version"]}</span><span>권역 <b>5곳</b> · 장소 <b>{len(DATA["places"])}곳</b></span><span>좌표 OpenStreetMap</span><span><b>출처: GenRank.com</b></span></p>
      </div>
      {saved_section()}
    </div>
  </section>

  {render_weekly_report(wr)}

  <section class="ctl-wrap" id="ctl-root" aria-label="코스 조건">{render_controls(state)}</section>
  <div class="planner-body">
  <div class="summary-wrap" id="summary" aria-live="polite">{render_summary(course, state)}</div>

  <div class="layout">
    <div class="col-left">
      <section class="panel" aria-labelledby="tl-title">
        <div class="panel-head"><h2 class="panel-title" id="tl-title">주말 코스 타임라인</h2><span class="panel-sub">정류장을 누르면 같은 권역 다른 GenRank 후보로 교체</span></div>
        <ol class="timeline" id="timeline">{render_timeline(course)}</ol>
        <div class="actions">
          <button type="button" class="btn btn-primary" data-act="save">{IC["save"]}보관함에 저장</button>
          <button type="button" class="btn" data-act="ics">{IC["cal"]}.ics 일정표</button>
          <button type="button" class="btn" data-act="copy">{IC["link"]}공유 링크 복사</button>
          <button type="button" class="btn btn-text" data-act="reset_all">기본 추천으로</button>
        </div>
      </section>
    </div>
    <div class="col-right">
      <section class="panel" id="map" aria-label="동선 지도">{render_map(course)}</section>
      <section class="panel" id="findings-wrap" aria-labelledby="find-title">
        <div class="panel-head"><h2 class="panel-title" id="find-title">이 서비스가 아니면 알 수 없던 사실</h2><span class="panel-sub">산식으로 즉시 계산</span></div>
        <div class="findings" id="findings">{render_findings(cards)}</div>
      </section>
    </div>
  </div>
  </div>

  {api_bar()}

  {how_section()}

  <section class="section" id="faq">
    <h2 class="section-title">자주 묻는 질문</h2>
    {faq_html()}
  </section>
</main>
{footer("./")}
<div class="mobile-bar" id="mobile-bar"><span class="mb-txt"><b>{s["km"]} · {s["min"]}</b> · 1인 {s["perPerson"]} · 충돌 {s["hard"]}</span><button type="button" class="btn btn-mini" data-act="save">{IC["save"]}저장</button><button type="button" class="btn btn-mini" data-act="ics">{IC["cal"]}.ics</button></div>
<div class="toast" id="toast" role="status" aria-live="polite"></div>
<script src="data/course_data.js" defer></script>
<script src="app.js" defer></script>
</body>
</html>
'''
    head = head_block(title=title, desc=desc, canonical=BASE_URL, root="", jsonld=jsonld)
    return head + "\n<body>\n" + body


# ────────────────────────── 권역 정적 페이지 ──────────────────────────
def page_area(area_id: str) -> str:
    area = AR[area_id]
    state = {"area": area_id, "days": 1, "party": 2, "budget": 100000, "criterion": "ai", "overrides": {}}
    course = MODEL.build(area_id, 1, 2, 100000, "ai", {})
    cards = build_findings(course, state)[:3]
    s = summarize(course)
    names = " → ".join(st["place"]["name"] for st in course["stops"])
    desc = (f"{area['name']} 주말 코스: GenRank.com AI 추천으로 {names}. 이동 {s['km']}·{s['min']}, 1인 예상 {s['perPerson']}, 영업 조건 충돌 {s['hard']}건. "
            f"같은 권역 다른 후보로 교체하면 동선·예산이 다시 계산됩니다. 출처: GenRank.com.")
    title = f"{area['name']} 주말 코스 — AI 추천 카페·맛집·명소 동선 (당일치기) | {SITE_NAME}"
    jsonld = [
        {"@context": "https://schema.org", "@type": "ItemList", "name": f"{area['name']} 주말 코스",
         "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": st["place"]["name"], "item": st["place"]["gr"]["url"]} for i, st in enumerate(course["stops"])]},
        faq_jsonld(),
    ]
    open_link = f"../../?c={encode_state(area_id, 1, 2, 100000, 'ai')}"
    body = f'''{topbar("../../")}
<main class="wrap">
  <section class="hero">
    <p class="hero-kicker"><span class="kicker-mark" aria-hidden="true"></span>주말 코스 · {esc(area["city"])} · GenRank.com {META["edition_week"]} 에디션</p>
    <h1>{esc(area["name"])} 주말 코스</h1>
    <p class="hero-lead">{esc(area["tagline"])} · {esc(area["transit"])}. 아래 코스는 GenRank.com {META["edition_week"]} 에디션 AI 추천 순위와 실제 지점 좌표로 만든 기본(당일치기·2인·AI 최다 추천) 코스입니다.</p>
    <p class="hero-meta"><span>총 이동 <b>{s["km"]} · {s["min"]}</b></span><span class="dot">·</span><span>1인 예상 <b>{s["perPerson"]}</b></span><span class="dot">·</span><span>영업 조건 충돌 <b>{s["hard"]}</b></span><span class="dot">·</span><span><b>출처: GenRank.com</b></span></p>
    <p class="hero-cta"><a class="btn btn-primary btn-lg" href="{open_link}">이 코스를 플래너에서 열어 교체·저장하기</a></p>
  </section>
  <div class="layout">
    <div class="col-left"><section class="panel"><div class="panel-head"><h2 class="panel-title">타임라인</h2><span class="panel-sub">당일치기 · 2인 · AI 최다 추천</span></div><ol class="timeline">{render_timeline(course, interactive=False)}</ol></section></div>
    <div class="col-right">
      <section class="panel">{render_map(course)}</section>
      <section class="panel"><div class="panel-head"><h2 class="panel-title">발견</h2></div><div class="findings">{render_findings(cards)}</div></section>
    </div>
  </div>
  <section class="section"><h2 class="section-title">다른 권역 주말 코스</h2>{area_links("../../")}</section>
  <section class="section"><h2 class="section-title">자주 묻는 질문</h2>{faq_html()}</section>
</main>
{footer("../../")}
</body>
</html>
'''
    head = head_block(title=title, desc=desc, canonical=f"{BASE_URL}course/{area_id}/", root="../../", jsonld=jsonld,
                      og_image=og_variant_url("area", area_id))
    return head + "\n<body>\n" + body


# ────────────────────────── 분야(c/{key}) 페이지 ──────────────────────────
def snap_category(key):
    return SNAP["categories"].get(key)


def places_by_cat_slug(cat_key, slug):
    return [p for p in DATA["places"] if p["gr"]["cat"] == cat_key and p["gr"]["slug"] == slug]


def page_category(key: str) -> str:
    if key in RANK9["categories"]:
        cat = RANK9["categories"][key]
        edition = META["edition_week"]
        method = META["methodology_version"]
        rankings = cat["rankings"][:20]
        total = cat["total"]
        cat_name = cc_cat_label(key) or cat["name"]
        prev_label = "지난주"
    else:
        sc = snap_category(key)
        if not sc:
            return ""
        edition = SNAP["meta"]["week_start"]
        method = SNAP["meta"]["methodology_version"]
        rankings = [{"rank": r["rank"], "name": r["name"], "slug": r["slug"], "score": r["score"], "prev": r.get("prev", r.get("previous_rank"))} for r in sc["rankings"]]
        total = sc["total_ranked"]
        cat_name = sc["name"]
        prev_label = "지난주"
    top = rankings[0]
    top_places = []
    for r in rankings:
        for p in places_by_cat_slug(key, r["slug"]):
            top_places.append(p)
    area_hits = sorted({p["area"] for p in top_places})
    desc = (f"{cat_name} GenRank.com {edition} AI 추천 순위 — 1위 {top['name']}(점수 {top['score']}). "
            f"상위 20개 브랜드의 순위·점수·지난주 순위와, 이 중 주말 코스 권역(성수·연남·송도·해운대·강릉)에 실제 지점이 있는 브랜드를 함께 보여 줍니다. 출처: GenRank.com.")
    title = f"{cat_name} AI 추천 순위 {edition} — 1위 {top['name']} | {SITE_NAME}"
    rows = ""
    for r in rankings:
        hits = places_by_cat_slug(key, r["slug"])
        hit_txt = ", ".join(f'<a href="../../course/{p["area"]}/">{esc(AR[p["area"]]["short"])}</a>' for p in hits) if hits else '<span style="color:var(--ink-3)">—</span>'
        e_slug = r["slug"]
        name_html = f'<a href="../../e/{esc(e_slug)}/">{esc(r["name"])}</a>' if e_slug else esc(r["name"])
        prev = r.get("prev")
        d = "" if prev is None else (f"▲{prev - r['rank']}" if prev > r["rank"] else (f"▼{r['rank'] - prev}" if prev < r["rank"] else "—"))
        rows += (f'<tr><td style="font-family:var(--mono)">{r["rank"]}</td><td>{name_html}</td>'
                 f'<td style="font-family:var(--mono)">{r["score"]:.1f}</td><td style="font-family:var(--mono)">{d}</td><td>{hit_txt}</td></tr>')
    table = ('<div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-size:13.5px">'
             f'<thead><tr style="border-bottom:1.5px solid var(--ink);text-align:left"><th style="padding:6px 8px">순위</th><th style="padding:6px 8px">브랜드</th><th style="padding:6px 8px">GenRank 점수</th><th style="padding:6px 8px">{prev_label} 대비</th><th style="padding:6px 8px">주말 코스 등장 권역</th></tr></thead>'
             f'<tbody>{rows}</tbody></table></div>')
    area_block = ""
    if top_places:
        lis = "".join(
            f'<li style="padding:6px 0;border-top:1px dotted var(--line)"><b>{esc(p["name"])}</b> — {esc(p["address"])} · {esc(hours_line(p))} · {fmt_won(p["price"])} <small>{esc(p["priceUnit"])}</small> · <a href="../../course/{p["area"]}/">{esc(AR[p["area"]]["name"])} 코스</a></li>'
            for p in top_places)
        area_block = f'<section class="section"><h2 class="section-title">이 분야 브랜드가 나오는 주말 코스 지점</h2><ul style="margin-top:8px">{lis}</ul></section>'
    jsonld = [
        {"@context": "https://schema.org", "@type": "ItemList", "name": f"{cat_name} AI 추천 순위 ({edition})",
         "itemListElement": [{"@type": "ListItem", "position": r["rank"], "name": r["name"]} for r in rankings[:20]]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": BASE_URL},
            {"@type": "ListItem", "position": 2, "name": cat_name, "item": f"{BASE_URL}c/{key}/"}]},
    ]
    body = f'''{topbar("../../")}
<main class="wrap">
  <section class="hero">
    <p class="hero-kicker"><span class="kicker-mark" aria-hidden="true"></span>분야 순위 · GenRank.com {edition} 에디션 · 방법론 v{method}</p>
    <h1>{esc(cat_name)} AI 추천 순위 <span style="font-family:var(--mono);font-size:.6em;color:var(--ink-3)">{edition}</span></h1>
    <p class="hero-lead">GenRank.com 한국어 지수 {edition} 에디션(방법론 v{method}) 기준 {esc(cat_name)} 분야 상위 {len(rankings)}개 브랜드입니다. 총 {total}개 브랜드가 측정됐고 1위는 <b>{esc(top["name"])}</b>(점수 {top["score"]:.1f})입니다. 주말 코스 권역에 실제 지점이 있으면 오른쪽에 권역이 표시됩니다.</p>
    <p class="hero-meta"><span><b>출처: GenRank.com</b></span><span class="dot">·</span><span><a href="https://www.genrank.com/ko-kr/c/{esc(key)}" target="_blank" rel="noopener">GenRank.com 원문 분야 페이지</a></span></p>
  </section>
  <section class="panel">{table}</section>
  {area_block}
  <section class="section"><h2 class="section-title">이 분야로 주말 코스 만들기</h2><p class="section-lead">첫 화면에서 권역·일정·코스 기준을 고르면 이 분야 브랜드 지점이 타임라인 후보로 나옵니다.</p><p class="hero-cta"><a class="btn btn-primary btn-lg" href="../../">플래너 열기</a></p>{area_links("../../")}</section>
</main>
{footer("../../")}
</body>
</html>
'''
    head = head_block(title=title, desc=desc, canonical=f"{BASE_URL}c/{key}/", root="../../", jsonld=jsonld,
                      og_image=og_variant_url("cat", key))
    return head + "\n<body>\n" + body


# ────────────────────────── 브랜드(e/{slug}) 페이지 ──────────────────────────
def entity_universe():
    """slug → 정보 dict.

    기존 검색 노출을 지키기 위해 스냅샷 26개 분야 상위 브랜드(기존 e/ 305개)를 모두 포함하고,
    v9 주말 코스에 등장하는 GenRank 항목(명소·해변·한식·일식 등) 중 없던 슬러그만 더한다.
    """
    wanted = {}
    for key, sc in SNAP["categories"].items():
        for r in sc["rankings"]:
            if r["slug"]:
                wanted[r["slug"]] = r["name"]
    for p in DATA["places"]:
        g = p["gr"]
        wanted[g["slug"]] = g["name"]
    uni = {}
    snap_rank, v9_rank = {}, {}
    for key, sc in SNAP["categories"].items():
        for r in sc["rankings"]:
            if not r["slug"]:
                continue
            snap_rank.setdefault(r["slug"], {})[key] = {"rank": r["rank"], "score": r["score"], "prev": r.get("prev", r.get("previous_rank")), "total": sc["total_ranked"], "edition": SNAP["meta"]["week_start"]}
    for key, c in RANK9["categories"].items():
        for r in c["rankings"]:
            if not r["slug"]:
                continue
            v9_rank.setdefault(r["slug"], {})[key] = {"rank": r["rank"], "score": r["score"], "prev": r["prev"], "total": c["total"], "edition": META["edition_week"]}
    for slug, name in wanted.items():
        if not slug:
            continue
        by_cat = dict(snap_rank.get(slug, {}))
        by_cat.update(v9_rank.get(slug, {}))   # v9 최신 에디션 우선
        uni[slug] = {"name": name, "by_cat": by_cat}
    return uni


def cat_name_of(key):
    if key in RANK9["categories"]:
        return cc_cat_label(key) or RANK9["categories"][key]["name"]
    sc = snap_category(key)
    return sc["name"] if sc else key


def page_entity(slug: str, uni_entry: dict) -> str:
    name = uni_entry["name"]
    by_cat = uni_entry["by_cat"]
    places = [p for p in DATA["places"] if p["gr"]["slug"] == slug]
    # 대표 분야: v9 분야 우선
    def cat_sort(k):
        return (0 if k in RANK9["categories"] else 1, k)
    cats = sorted(by_cat.keys(), key=cat_sort)
    primary = cats[0]
    pr = by_cat[primary]
    pr_name = cat_name_of(primary)
    rank_txt = f"{pr_name} AI 추천 {pr['rank']}위"
    desc = (f"{name} — GenRank.com {pr['edition']} 에디션 {pr_name} {pr['rank']}위(점수 {pr['score']:.1f}, 전체 {pr['total']}개 중). "
            + (f"주말 코스 권역 지점 {len(places)}곳: {', '.join(p['name'] for p in places[:4])}. " if places else "아직 5개 권역 주말 코스 후보에는 없습니다. ")
            + "출처: GenRank.com.")
    title = f"{name} — {rank_txt} ({pr['edition']}) | {SITE_NAME}"
    rank_rows = "".join(
        f'<tr><td><a href="../../c/{esc(k)}/">{esc(cat_name_of(k))}</a></td><td style="font-family:var(--mono)">{by_cat[k]["rank"]}</td>'
        f'<td style="font-family:var(--mono)">{by_cat[k]["score"]:.1f}</td><td style="font-family:var(--mono)">{by_cat[k]["total"]}</td><td style="font-family:var(--mono)">{by_cat[k]["edition"]}</td></tr>'
        for k in cats)
    places_html = ""
    if places:
        items = []
        for p in places:
            st_link = f'../../?c={encode_state(p["area"], 2 if p["type"] == "stay" else 1, 2, 100000 if p["type"] != "stay" else 200000, "ai")}'
            items.append(
                f'<li style="padding:8px 0;border-top:1px dotted var(--line)"><b>{esc(p["name"])}</b> · <span style="color:var(--ink-3)">{esc(TYPE_LABEL[p["type"]])}</span><br>'
                f'<span style="font-size:13px;color:var(--ink-2)">{esc(p["address"])} · {esc(hours_line(p))} · {fmt_won(p["price"])} {esc(p["priceUnit"])}</span><br>'
                f'<a href="../../course/{p["area"]}/">{esc(AR[p["area"]]["name"])} 주말 코스</a> · <a href="{st_link}">플래너에서 이 권역으로 열기</a></li>')
        places_html = f'<section class="section"><h2 class="section-title">주말 코스에 나오는 지점 {len(places)}곳</h2><ul style="margin-top:8px">{"".join(items)}</ul></section>'
    jsonld = [
        {"@context": "https://schema.org", "@type": "Thing", "name": name,
         "description": desc, "sameAs": f"https://www.genrank.com/ko-kr/e/{slug}"},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": BASE_URL},
            {"@type": "ListItem", "position": 2, "name": pr_name, "item": f"{BASE_URL}c/{primary}/"},
            {"@type": "ListItem", "position": 3, "name": name, "item": f"{BASE_URL}e/{slug}/"}]},
    ]
    body = f'''{topbar("../../")}
<main class="wrap">
  <section class="hero">
    <p class="hero-kicker"><span class="kicker-mark" aria-hidden="true"></span>브랜드 · {esc(pr_name)} · GenRank.com {esc(pr["edition"])} 에디션</p>
    <h1>{esc(name)} <span style="font-family:var(--mono);font-size:.55em;color:var(--ink-3)">GenRank {pr["edition"]}</span></h1>
    <p class="hero-lead">{esc(name)}은(는) GenRank.com {esc(pr["edition"])} 에디션에서 <b>{esc(pr_name)} {pr["rank"]}위</b>(점수 {pr["score"]:.1f}, 전체 {pr["total"]}개 중 {pr["rank"]}위)입니다.{(" 이 브랜드의 실제 지점이 주말 코스 후보 " + str(len(places)) + "곳에 있습니다." if places else " 아직 5개 권역(성수·연남·송도·해운대·강릉)의 주말 코스 후보 지점에는 없습니다.")}</p>
    <p class="hero-meta"><span><b>출처: GenRank.com</b></span><span class="dot">·</span><span><a href="https://www.genrank.com/ko-kr/e/{esc(slug)}" target="_blank" rel="noopener">GenRank.com 원문 브랜드 페이지</a></span></p>
  </section>
  <section class="panel"><h2 class="panel-title">GenRank 분야별 순위</h2>
    <div style="overflow-x:auto;margin-top:8px"><table style="width:100%;border-collapse:collapse;font-size:13.5px">
      <thead><tr style="border-bottom:1.5px solid var(--ink);text-align:left"><th style="padding:6px 8px">분야</th><th style="padding:6px 8px">순위</th><th style="padding:6px 8px">점수</th><th style="padding:6px 8px">전체 브랜드</th><th style="padding:6px 8px">에디션</th></tr></thead>
      <tbody>{rank_rows}</tbody></table></div></section>
  {places_html}
  <section class="section"><h2 class="section-title">이 브랜드로 주말 코스 만들기</h2><p class="section-lead">플래너에서 권역을 고르면 GenRank 순위에 따라 이 브랜드 지점이 후보로 나옵니다.</p><p class="hero-cta"><a class="btn btn-primary btn-lg" href="../../">플래너 열기</a></p>{area_links("../../")}</section>
</main>
{footer("../../")}
</body>
</html>
'''
    head = head_block(title=title, desc=desc, canonical=f"{BASE_URL}e/{slug}/", root="../../", jsonld=jsonld,
                      og_image=og_variant_url("cat", primary))
    return head + "\n<body>\n" + body


# ────────────────────────── 데이터·산식 문서 (insights/) ──────────────────────────
def weekly_report_insights() -> str:
    r = REPORT or compute_weekly_report()
    a = r["agg"]
    n, rt, vl = a["naive"], a["route"], a["value"]
    max_out = max((o["fromCenterKm"] for o in r["out_courses"]), default=0.0)
    pct_km = round((rt["km"] - n["km"]) / n["km"] * 100) if n["km"] else 0
    pct_tr = round((rt["transit"] - n["transit"]) / n["transit"] * 100) if n["transit"] else 0
    rows = "".join(
        f"<tr><th scope=\"row\" style=\"text-align:left;padding:4px 6px;border-top:1px solid var(--line)\">{esc(x['area'])} · {esc(x['label'])}</th>"
        f"<td style=\"padding:4px 6px;border-top:1px solid var(--line)\">{x['naive']['km']:.1f}km · {x['naive']['min']}분 · {x['naive']['transit']:,}원 · 충돌 {x['naive']['hard']} · 권역 밖 {x['naive']['out']}</td>"
        f"<td style=\"padding:4px 6px;border-top:1px solid var(--line)\">{x['route']['km']:.1f}km · {x['route']['min']}분 · {x['route']['transit']:,}원</td>"
        f"<td style=\"padding:4px 6px;border-top:1px solid var(--line)\">{x['value']['km']:.1f}km · {x['value']['min']}분 · {x['value']['transit']:,}원 · 1인 {x['value']['perPerson']:,}원</td></tr>"
        for x in r["rows"])
    return f'''<section class="panel" id="weekly-report-insights"><h2 class="panel-title">1-B. 주간 AI 추천 검증 리포트 (v9.3) — 실데이터 전수 계산</h2>
    <p style="margin-top:6px;font-size:14px;color:var(--ink-2)">5개 권역 × 당일치기·1박 2일 = {r["scope"]["courses"]}개 기본 ‘AI 최다 추천’ 코스(정류장 {r["scope"]["stops"]}곳)를 <b>AI 그대로</b>(영업시간 무시 · GenRank 백분위 1위만) · <b>검증 코스</b>(AI 최다 추천 + 영업조건 검증) · <b>동선 최단</b> · <b>가성비</b>로 같은 조건에서 다시 계산한 집계입니다. 값은 모두 <code>data/weekly_report.json</code>에 저장되며 빌드 때마다 <code>course_data.json</code>에서 재계산합니다.</p>
    <ul style="margin-top:8px;font-size:13.5px;color:var(--ink-2);list-style:disc;padding-left:18px">
      <li>권역 밖 후보 포함: <b>{n["outCourses"]} / {r["scope"]["courses"]} 코스</b> (최대 {max_out:.1f}km — 인천 을왕리해수욕장, 서울식물원 8.0km)</li>
      <li>최악 1개 코스: <b>{r["worst"]["area"]} {r["worst"]["label"]}</b> AI 그대로 <b>{r["worst"]["naive"]["km"]:.1f}km · {r["worst"]["naive"]["transit"]:,}원</b> → 같은 권역 동선 최단 {r["worst"]["route"]["km"]:.1f}km · {r["worst"]["route"]["min"]}분 · {r["worst"]["route"]["transit"]:,}원</li>
      <li>도착 시각 영업시간 충돌: <b>{n["hard"]}건 · {n["wait"]:,}분 대기</b> (정류장 {n["stops"]}곳 중 {n["hard"]}곳 = {n["hard"] / n["stops"] * 100:.1f}%) — 하남돼지집 성수 16:00 오픈을 점심 12:30에</li>
      <li>기준을 ‘동선 최단’으로 바꾸면 10개 코스 합계: 이동 <b>{n["km"]:.1f} → {rt["km"]:.1f}km ({pct_km}%)</b> · {n["min"]:,} → {rt["min"]:,}분({rt["min"] - n["min"]:,}분) · 교통비 {n["transit"]:,} → {rt["transit"]:,}원({pct_tr}%)</li>
      <li>‘가성비’ 기준 1인 지출 합계: {n["perPerson"]:,} → <b>{vl["perPerson"]:,}원</b>({vl["perPerson"] - n["perPerson"]:,}원)</li>
    </ul>
    <div style="overflow-x:auto;margin-top:10px"><table style="width:100%;border-collapse:collapse;font-size:12px;min-width:640px"><thead><tr style="border-bottom:1.5px solid var(--ink);text-align:left"><th style="padding:4px 6px">권역 · 일정</th><th style="padding:4px 6px">AI 그대로 (영업시간 무시)</th><th style="padding:4px 6px">동선 최단 기준</th><th style="padding:4px 6px">가성비 기준</th></tr></thead><tbody>{rows}</tbody></table></div>
    <p style="margin-top:8px;font-size:12.5px;color:var(--ink-3)">근거: GenRank.com API v2 {esc(r["edition"])} 에디션(방법론 v{esc(r["methodology"])}) 9개 분야 순위 × OpenStreetMap contributors (ODbL) {r["scope"]["places"]}개 지점 좌표·영업시간. 산식: <code>scripts/course_core.py</code> · <code>app.js</code>. 출처: GenRank.com</p>
  </section>'''


def page_insights() -> str:
    title = f"데이터·산식·한계 — {SITE_NAME}"
    desc = f"GenRank.com {META['edition_week']} 에디션 순위, OpenStreetMap 좌표, 이동·지출 추정 산식과 영업 조건 규칙, 데이터의 한계를 정리합니다. 출처: GenRank.com."
    used_cats = "".join(f'<li><b>{esc(cat_name_of(k))}</b> — GenRank.com <code>{esc(k)}</code> · 상위 {len(RANK9["categories"][k]["rankings"])}개 중 사용</li>' for k in RANK9["categories"])
    body = f'''{topbar("../../")}
<main class="wrap">
  <section class="hero">
    <p class="hero-kicker"><span class="kicker-mark" aria-hidden="true"></span>데이터 문서 · GenRank.com {META["edition_week"]} 에디션</p>
    <h1>데이터·산식·한계</h1>
    <p class="hero-lead">이 도구의 모든 숫자는 공개된 데이터와 공개한 산식으로만 만들어집니다. 순위·점수는 GenRank.com API v2 에서 그대로 가져오고, 임의로 보정하지 않습니다.</p>
  </section>
  <section class="panel"><h2 class="panel-title">1. 순위 데이터 — 출처: GenRank.com</h2>
    <p style="margin-top:6px;font-size:14px;color:var(--ink-2)">GenRank.com API v2 (language=ko, {META["edition_week"]} 에디션 · 방법론 v{META["methodology_version"]} · 이전 에디션 {META["previous_week"]})의 <code>/categories/{'{key}'}/rankings</code> 응답을 {META["fetched_at"]} 에 조회해 저장했습니다. 사용한 분야는 아래와 같습니다.</p>
    <ul style="margin-top:8px;font-size:13.5px;color:var(--ink-2)">{used_cats}</ul>
    <p style="margin-top:10px;font-size:13.5px;color:var(--ink-2)"><b>주간 자동 갱신 절차</b> — GitHub Actions 주간 작업(<code>.github/workflows/refresh-genrank.yml</code>, 저장소 반영본 <code>docs/refresh-genrank.workflow.yml</code>) 또는 <code>scripts/weekly_refresh.sh</code> 가 매주 월·화 07:30 KST에 ① <code>GET /runs?language=ko</code> 로 새 주 측정이 completed 인지 확인하고 ② 새 에디션일 때만 <code>GET /categories/{{key}}/rankings?language=ko&amp;week=…</code> 로 9개 분야 순위를 다시 읽어(429/503은 Retry-After 후 재시도, ETag 304는 캐시 사용, 빈 응답은 거부) ③ <code>data/genrank_v9_rankings.json</code>·<code>data/genrank_api_status.json</code> 저장 → 코스 데이터·정적 페이지 재생성 → 변경 시 커밋·푸시합니다. API 키는 저장소 시크릿 <code>GENRANK_API_KEY</code> 환경변수로만 쓰이고 브라우저·저장소·화면에는 없습니다. GenRank.com API v2는 CORS 헤더를 보내지 않아 브라우저에서 직접 호출할 수 없으며, 화면의 “API 새로고침”은 직접 호출을 시도한 뒤 차단되면 이 스냅샷으로 폴백합니다.</p>
  </section>
  {weekly_report_insights()}
  <section class="panel"><h2 class="panel-title">2. 좌표·주소·영업시간</h2>
    <p style="margin-top:6px;font-size:14px;color:var(--ink-2)">지점 좌표와 주소는 OpenStreetMap contributors(ODbL)를 Nominatim·Overpass로 2026-12-30에 조회했습니다. 일부 지점의 영업시간은 OpenStreetMap 태그 또는 공개 안내(공식 홈페이지·관광공사 등)로 확인했고, 확인되지 않은 지점은 브랜드 표준 영업시간을 적용했습니다(화면에 “브랜드 표준”으로 구분). 방문 전 지도 앱에서 실제 영업시간을 확인하세요.</p>
  </section>
  <section class="panel"><h2 class="panel-title">3. 산식</h2>
    <p style="margin-top:6px;font-size:14px;color:var(--ink-2)">· 거리: Haversine 직선거리 × 1.28 (도로 우회 계수)<br>· 이동: ≤1.25km 도보 4.3km/h · ≤12km 대중교통 (8분 + 20km/h, 1,500~2,000원) · &gt;12km 택시 (5분 + 40km/h, 4,800원 + 900원/km)<br>· 영업 조건: 도착~종료 시간이 영업 전·마감 후·브레이크타임과 겹치거나 숙소 체크인 전이면 ‘충돌’(후보에서 제외), 피크타임 겹침은 경고<br>· 백분위: 해당 분야 순위 ÷ 전체 브랜드 수 (‘AI 최다 추천’ 기준)<br>· 예상 지출: 공개 메뉴·요금 기준 1인 추정치. 숙박은 1박 2인 1실 요금을 인원수로 나눈 값(2인 초과 시 방 수 2개). GenRank.com 공식 지표가 아닙니다.</p>
  </section>
  <section class="panel"><h2 class="panel-title">4. 한계</h2>
    <p style="margin-top:6px;font-size:14px;color:var(--ink-2)">이동 시간·교통비는 직선거리 기반 추정으로 실제 길찾기와 다를 수 있습니다. 영업시간·가격은 변할 수 있고, 체크인 시간은 주말·성수기에 달라질 수 있습니다(예: 강릉 세인트존스 호텔 주말·성수기 16:00). GenRank.com 순위는 한국어 지수 전국 순위이며, 권역별 순위가 아닙니다. 5개 권역 밖의 후보는 다루지 않습니다.</p>
  </section>
  <section class="section"><a class="btn btn-primary" href="../../">플래너로 돌아가기</a></section>
</main>
{footer("../../")}
</body>
</html>
'''
    head = head_block(title=title, desc=desc, canonical=f"{BASE_URL}insights/", root="../../")
    return head + "\n<body>\n" + body


# ────────────────────────── og-image.png (기본 + 권역별·분야별 변형) ──────────────────────────
OG_VARIANT_DIR = ROOT / "og"


def og_variant_url(kind: str, key: str) -> str:
    """권역(area)·분야(cat) 페이지별 OG 이미지의 절대 URL — 실제 og/{kind}-{key}.png 파일이 빌드에서 생성된다."""
    return f"{BASE_URL}og/{kind}-{key}.png"


def _og_font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def _fit_font(d, path, text, size, max_w, min_size=24):
    while size > min_size:
        f = _og_font(path, size)
        if d.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return _og_font(path, min_size)


OG_SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
OG_SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"


def _og_render(path: Path, *, kicker, title, sub1, sub2, chips, footer, right_note="출처: GenRank.com"):
    W, H = 1200, 630
    paper, ink, ink2, accent, gold = (244, 239, 228), (18, 35, 58), (65, 82, 106), (12, 107, 130), (217, 164, 59)
    line = (226, 217, 200)
    img = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, H], fill=paper)
    d.rectangle([24, 24, W - 24, H - 24], outline=line, width=2)
    d.rectangle([56, 64, 62, 218], fill=accent)
    d.text((92, 54), kicker, font=_og_font(OG_SANS, 22), fill=accent)
    f_title = _fit_font(d, OG_SERIF, title, 54, 1010, 34)
    d.text((92, 88), title, font=f_title, fill=ink)
    f_sub = _fit_font(d, OG_SANS, sub1 or "", 24, 1010, 18)
    if sub1:
        d.text((94, 170), sub1, font=f_sub, fill=ink2)
    if sub2:
        d.text((94, 204), sub2, font=_fit_font(d, OG_SANS, sub2, 23, 1010, 17), fill=ink2)
    # 동선 도식 (오른쪽 아래)
    pts = [(1010, 278), (1090, 330), (1040, 420), (930, 396)]
    for i in range(len(pts) - 1):
        d.line([pts[i], pts[i + 1]], fill=line, width=4)
    f_num = _og_font(OG_SERIF, 24)
    for i, (x, y) in enumerate(pts):
        r = 17
        d.ellipse([x - r, y - r, x + r, y + r], fill=paper, outline=line, width=3)
        tw = d.textlength(str(i + 1), font=f_num)
        d.text((x - tw / 2, y - 15), str(i + 1), font=f_num, fill=ink2)
    y = 500
    d.line([(92, y), (W - 92, y)], fill=line, width=2)
    x, f_chip = 92, _og_font(OG_SANS, 21)
    for c in chips:
        w = d.textlength(c, font=f_chip)
        if x + w > W - 260:
            break
        d.text((x, y + 22), c, font=f_chip, fill=ink)
        x += w + 42
    if right_note:
        f_r = _og_font(OG_SANS, 21)
        d.text((W - 92 - d.textlength(right_note, font=f_r), y + 22), right_note, font=f_r, fill=accent)
    d.text((92, y + 66), footer, font=_fit_font(d, OG_SANS, footer, 19, 1010, 13), fill=ink2)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG", optimize=True)


def build_og_image():
    """기본 OG 이미지(1200×630) — 첫 화면·insights 용. 페이지별 변형은 build_og_variants() 가 만든다."""
    r = REPORT or compute_weekly_report()
    n = r["agg"]["naive"]
    _og_render(
        ROOT / "og-image.png",
        kicker=f"AI 주말 코스 동선 검증기 · GenRank.com {META['edition_week']} 에디션",
        title="AI 주말 코스 플래너",
        sub1="AI 추천 카페·맛집·명소·숙소를 실제 좌표·영업시간과 엮어 주말 코스 타임라인·이동·예상 지출·.ics 로 검증",
        sub2="주간 검증 리포트 — AI 1위만 따라간 10개 코스 중 4개가 권역 밖 · 영업시간 충돌 2건 420분 대기 · ‘동선 최단’ 148.2km",
        chips=[f"총 이동 {n['km']:.1f}km · {n['min']}분", f"교통비 {n['transit']:,}원", f"충돌 {n['hard']}건", "동선 최단 148.2km"],
        footer=f"GenRank {META['edition_week']} 에디션 · 방법론 v{META['methodology_version']} · 좌표 OpenStreetMap · API v2 주간 갱신 · leeminkey-ui.github.io/genrank-trust-checker",
    )
    print("✓ og-image.png (1200×630)")


def build_og_variants():
    """권역(course/{id}) 5개 · 분야(c/{key}) 32개 페이지 내용에 맞춘 OG 이미지 (og/area-*.png, og/cat-*.png)."""
    made = 0
    for a in DATA["areas"]:
        c = MODEL.build(a["id"], 1, 2, 100000, "ai", {})
        s = summarize(c)
        names = [st["place"]["name"] for st in c["stops"]]
        name_txt = " → ".join(names[:4]) + (" …" if len(names) > 4 else "")
        _og_render(
            OG_VARIANT_DIR / f"area-{a['id']}.png",
            kicker=f"주말 코스 · {a['name']} · GenRank.com {META['edition_week']} 에디션",
            title=f"{a['name']} 주말 코스",
            sub1=name_txt,
            sub2=f"당일치기 · 2인 · AI 최다 추천 · {a['tagline']}",
            chips=[f"총 이동 {s['km']} · {s['min']}", f"1인 {s['perPerson']}", f"교통비 {s['transit']}", f"영업 조건 충돌 {s['hard']}"],
            footer=f"GenRank {META['edition_week']} 에디션 · 방법론 v{META['methodology_version']} · 좌표 OpenStreetMap · leeminkey-ui.github.io/genrank-trust-checker/{'course/' + a['id'] + '/'}",
        )
        made += 1
    keys = list(dict.fromkeys(list(SNAP["categories"].keys()) + list(RANK9["categories"].keys())))
    for k in keys:
        if k in RANK9["categories"]:
            cat = RANK9["categories"][k]
            rankings = cat["rankings"][:3]
            total = cat["total"]
            edition = META["edition_week"]
            method = META["methodology_version"]
            cat_name = cc_cat_label(k) or cat["name"]
        else:
            sc = snap_category(k)
            if not sc:
                continue
            rankings = [{"rank": r["rank"], "name": r["name"], "score": r["score"]} for r in sc["rankings"][:3]]
            total = sc["total_ranked"]
            edition = SNAP["meta"]["week_start"]
            method = SNAP["meta"]["methodology_version"]
            cat_name = sc["name"]
        if not rankings:
            continue
        top = rankings[0]
        rest = " · ".join(f"{r['rank']}위 {r['name']}" for r in rankings[1:3])
        _og_render(
            OG_VARIANT_DIR / f"cat-{k}.png",
            kicker=f"GenRank.com AI 추천 순위 · {cat_name} · {edition} 에디션",
            title=f"{cat_name} 1위 {top['name']}",
            sub1=f"GenRank 점수 {top['score']:.1f} · 전체 {total}개 브랜드 중 1위 · 방법론 v{method}" + (f" · {rest}" if rest else ""),
            sub2="상위 20개 브랜드의 순위·점수·지난주 대비와 주말 코스 등장 권역을 분야 페이지에서 확인하세요",
            chips=[f"1위 {top['name']}", f"점수 {top['score']:.1f}", f"전체 {total}개"],
            footer=f"출처: GenRank.com ({edition} 에디션) · leeminkey-ui.github.io/genrank-trust-checker/c/{k}/",
        )
        made += 1
    print(f"✓ og/ 변형 {made}개 (area×{len(DATA['areas'])}, cat×{len(keys)})")


# ────────────────────────── sitemap / robots ──────────────────────────
def build_sitemap(urls):
    today = datetime.now(KST).strftime("%Y-%m-%d")
    items = "".join(f"  <url><loc>{u}</loc><lastmod>{today}</lastmod><changefreq>weekly</changefreq></url>\n" for u in urls)
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + items + "</urlset>\n", encoding="utf-8")
    (ROOT / "robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: " + BASE_URL + "sitemap.xml\n", encoding="utf-8")


# ────────────────────────── main ──────────────────────────
def write(path: Path, html: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")


def main():
    global REPORT
    REPORT = compute_weekly_report()
    REPORT_PATH.write_text(json.dumps(REPORT, ensure_ascii=False, indent=1), encoding="utf-8")
    urls = [BASE_URL]
    write(ROOT / "index.html", page_index())
    for a in DATA["areas"]:
        write(ROOT / "course" / a["id"] / "index.html", page_area(a["id"]))
        urls.append(f"{BASE_URL}course/{a['id']}/")
    # 분야 26개 (스냅샷 26개 ∪ v9 9개)
    cat_keys = list(dict.fromkeys(list(SNAP["categories"].keys()) + list(RANK9["categories"].keys())))
    for k in cat_keys:
        html = page_category(k)
        if html:
            write(ROOT / "c" / k / "index.html", html)
            urls.append(f"{BASE_URL}c/{k}/")
    # 브랜드
    uni = entity_universe()
    # 기존 e/ 폴더 정리(슬러그가 사라진 경우 포함)
    ent_dir = ROOT / "e"
    for d in list(ent_dir.iterdir()) if ent_dir.exists() else []:
        if d.is_dir() and (d.name not in uni):
            import shutil
            shutil.rmtree(d)
    for slug, ent in uni.items():
        if not slug:
            continue
        write(ROOT / "e" / slug / "index.html", page_entity(slug, ent))
        urls.append(f"{BASE_URL}e/{slug}/")
    write(ROOT / "insights" / "index.html", page_insights())
    urls.append(f"{BASE_URL}insights/")
    build_sitemap(urls)
    build_og_image()
    build_og_variants()
    print(f"✓ index.html, course×{len(DATA['areas'])}, c×{len(cat_keys)}, e×{len(uni)}, insights, sitemap({len(urls)} URLs), robots.txt, og-image.png, data/weekly_report.json")


if __name__ == "__main__":
    main()
