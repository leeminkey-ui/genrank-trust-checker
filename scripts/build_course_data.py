#!/usr/bin/env python3
"""v9 데이터 빌더 — GenRank.com 순위(data/genrank_v9_rankings.json) + 실제 권역별 지점 좌표/영업정보.

결과물
  data/course_data.json  — 앱·정적 빌드 공용 데이터
  data/course_data.js    — 위 JSON을 window.COURSE_DATA 로 감싼 브라우저용 파일

좌표·주소·일부 영업시간: OpenStreetMap contributors (ODbL) — Nominatim/Overpass 2026-12-30 조회 및 공개 안내 확인.
순위·점수·지난주 순위: GenRank.com API v2 (language=ko, 2026-12-27 에디션 · 방법론 7.3).
가격·체류시간·이동 추정: 공개 메뉴 가격대/요금 기준 추정치 (GenRank.com 공식 지표 아님).
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RANK_FILE = ROOT / "data" / "genrank_v9_rankings.json"
OUT_JSON = ROOT / "data" / "course_data.json"
OUT_JS = ROOT / "data" / "course_data.js"

R = json.loads(RANK_FILE.read_text(encoding="utf-8"))
EDITION = R["edition"]          # week_start, previous_week, methodology_version
CATS = R["categories"]

CAT_LABEL = {
    "places-cafes": "카페·베이커리",
    "services-restaurant-brands": "외식 프랜차이즈",
    "places-dining-korean": "한식당",
    "places-dining-western": "양식당",
    "places-dining-japanese": "일식당",
    "places-dining": "식당",
    "places-travel-attractions": "관광 명소",
    "places-travel-beaches": "해변",
    "places-accommodations": "호텔·숙박",
}
CAT_WEIGHT = {  # 슬롯 안에서 서로 다른 카테고리 후보를 비교할 때 쓰는 카테고리 우선순위(같을수록 같은 슬롯)
    "places-cafes": 0, "services-restaurant-brands": 0, "places-dining": 0,
    "places-dining-korean": 0, "places-dining-western": 0, "places-dining-japanese": 0,
    "places-travel-attractions": 0, "places-travel-beaches": 0, "places-accommodations": 0,
}


def rank_info(cat: str, name: str) -> dict:
    c = CATS[cat]
    for r in c["rankings"]:
        if r["name"] == name:
            return {
                "cat": cat, "catLabel": CAT_LABEL[cat], "name": name, "slug": r["slug"],
                "rank": r["rank"], "score": round(r["score"], 1), "prev": r["prev"],
                "total": c["total"],
                "url": f"https://www.genrank.com/ko-kr/c/{cat}",
                "entityUrl": f"https://www.genrank.com/ko-kr/e/{r['slug']}",
            }
    raise SystemExit(f"ranking not found: {cat} / {name}")


H_ALWAYS = {"open": "00:00", "close": "24:00", "break": None, "peak": None, "src": "always",
            "label": "상시 개방", "days": "매일"}
CAFE_PEAK = [["14:00", "16:00"]]
LUNCH_PEAK = [["12:00", "13:30"]]
DINNER_PEAK = [["18:00", "19:30"]]


def H(open_, close, brk=None, peak=None, src="brand", label=None, days="매일"):
    lab = label or (f"{open_}–{close}" if days == "매일" else f"{days} {open_}–{close}")
    return {"open": open_, "close": close, "break": brk, "peak": peak, "src": src, "label": lab, "days": days}


# --- 권역 정의 ---------------------------------------------------------------
AREAS = [
    {
        "id": "seongsu", "name": "서울 성수·서울숲", "short": "성수·서울숲", "city": "서울",
        "center": {"lat": 37.5439, "lng": 127.0520},
        "tagline": "연무장길 카페거리와 서울숲을 도보로 잇는 주말 산책 권역",
        "transit": "뚝섬역·서울숲역 (2·수인분당선)",
    },
    {
        "id": "yeonnam", "name": "서울 연남·홍대", "short": "연남·홍대", "city": "서울",
        "center": {"lat": 37.5600, "lng": 126.9245},
        "tagline": "경의선 숲길을 따라 연남동·홍대·신촌이 이어지는 권역",
        "transit": "홍대입구역·연남동 (2·경의중앙·공항철도)",
    },
    {
        "id": "songdo", "name": "인천 송도", "short": "송도", "city": "인천",
        "center": {"lat": 37.3900, "lng": 126.6420},
        "tagline": "센트럴파크와 컨벤시아·트리플스트리트가 한 블록씩 이어지는 신도시 권역",
        "transit": "인천1호선 센트럴파크역·인천대입구역",
    },
    {
        "id": "haeundae", "name": "부산 해운대", "short": "해운대", "city": "부산",
        "center": {"lat": 35.1595, "lng": 129.1620},
        "tagline": "해수욕장·동백섬·미포 블루라인파크가 해안선을 따라 이어지는 권역",
        "transit": "부산2호선 해운대역 · 해운대해수욕장 도보권",
    },
    {
        "id": "gangneung", "name": "강릉 경포·안목", "short": "강릉", "city": "강원",
        "center": {"lat": 37.7850, "lng": 128.9150},
        "tagline": "경포호·강문·안목해변을 따라 이어지고, 시내(교동)까지 차로 15분",
        "transit": "KTX 강릉역 · 시내버스/택시 15분",
    },
]

# --- 장소 목록 ---------------------------------------------------------------
# (id, area, type, name, brand, gr_cat, gr_name, address, lat, lng, price, price_unit, hours, extra)
def C(pid, area, name, brand, gr, address, lat, lng, price, unit, hours, note=None, extra=None):
    d = {"id": pid, "area": area, "type": "cafe", "name": name, "brand": brand, "grRef": gr, "address": address,
         "lat": lat, "lng": lng, "price": price, "priceUnit": unit, "hours": hours, "src": "osm"}
    if note:
        d["note"] = note
    if extra:
        d.update(extra)
    return d


PLACES = [
    # ======================= 서울 성수·서울숲 =======================
    C("seongsu-c-baekdabang", "seongsu", "빽다방 성수이로", "빽다방", ("places-cafes", "빽다방"),
      "서울 성동구 성수이로 (성수2가3동)", 37.54504, 127.05716, 4000, "1인 아메리카노+디저트",
      H("08:00", "22:00", peak=CAFE_PEAK), "성수 카페거리 도보 6분 · 4위 브랜드"),
    C("seongsu-c-starbucks", "seongsu", "스타벅스 성수이로", "스타벅스", ("places-cafes", "스타벅스"),
      "서울 성동구 성수이로 94", 37.54322, 127.05692, 7000, "1인 아메리카노+디저트",
      H("07:00", "22:00", peak=CAFE_PEAK)),
    C("seongsu-c-ediya", "seongsu", "이디야커피 성수일로", "이디야", ("places-cafes", "이디야"),
      "서울 성동구 성수일로6길 (성수2가3동)", 37.54469, 127.05397, 4500, "1인 아메리카노+디저트",
      H("07:00", "22:00", peak=CAFE_PEAK)),
    C("seongsu-c-touslesjour", "seongsu", "뚜레쥬르 성수이로", "뚜레쥬르", ("places-cafes", "뚜레쥬르"),
      "서울 성동구 성수이로 (성수2가3동)", 37.54510, 127.05718, 5500, "1인 커피+베이커리",
      H("08:00", "22:00", peak=CAFE_PEAK)),
    C("seongsu-c-mgc", "seongsu", "메가엠지씨커피 서울숲역점", "메가엠지씨커피", ("places-cafes", "메가엠지씨커피"),
      "서울 성동구 왕십리로 94-1", 37.54601, 127.04495, 3500, "1인 아메리카노+디저트",
      H("07:00", "22:00", peak=CAFE_PEAK), "서울숲역 1번 출구 · 서울숲 도보 3분"),
    C("seongsu-c-onion", "seongsu", "카페 어니언 성수", "어니언", ("places-cafes", "어니언 안국"),
      "서울 성동구 아차산로9길 8", 37.54471, 127.05823, 9000, "1인 커피+베이커리",
      H("10:00", "22:00", peak=CAFE_PEAK, src="osm", label="주말 10:00–22:00 · 평일 08:00–22:00 (OSM 기준)".replace(" (OSM 기준)", "")),
      "GenRank 46위 '어니언'(안국)과 같은 브랜드의 성수 지점 — 순위는 안국 기준", {"src": "osm"}),

    C("seongsu-f-midoin", "seongsu", "미도인 성수", "미도인 성수", ("places-dining-western", "미도인 성수"),
      "서울 성동구 연무장7가길 (성수2가3동)", 37.54323, 127.05487, 22000, "1인 파스타·식사",
      H("11:30", "21:30", brk=["15:00", "17:00"], peak=LUNCH_PEAK)),
    C("seongsu-f-hanam", "seongsu", "하남돼지집 성수", "하남돼지집", ("places-dining-korean", "하남돼지집"),
      "서울 성동구 아차산로 (성수2가3동)", 37.54546, 127.05365, 18000, "1인 삼겹살+식사",
      H("16:00", "24:00", peak=DINNER_PEAK, label="16:00–24:00 (저녁 영업)")),
    C("seongsu-f-baekchae", "seongsu", "백채김치찌개 서울숲점", "백채김치찌개", ("places-dining-korean", "백채김치찌개"),
      "서울 성동구 상원길 24", 37.54617, 127.04905, 11000, "1인 김치찌개 정식",
      H("09:00", "22:00", peak=LUNCH_PEAK)),
    C("seongsu-f-obongjib", "seongsu", "오봉집 성수점", "오봉집", ("places-dining-korean", "오봉집"),
      "서울 성동구 상원4길 11", 37.54724, 127.04985, 13000, "1인 제육·보쌈",
      H("11:00", "22:00", peak=LUNCH_PEAK)),
    C("seongsu-s-seoulforest", "seongsu", "서울숲", "서울숲", ("places-travel-attractions", "서울숲"),
      "서울 성동구 뚝섬로 (성수1가1동)", 37.54332, 127.03321, 0, "무료",
      H_ALWAYS, "GenRank 관광 명소 2위"),
    C("seongsu-s-cafestreet", "seongsu", "성수동 카페거리", "성수동 카페거리", ("places-travel-attractions", "성수동 카페거리"),
      "서울 성동구 연무장길 일대", 37.54320, 127.05290, 0, "무료",
      H_ALWAYS, "연무장길 33(킨포크 노츠) 앞 좌표 기준"),
    C("seongsu-s-realworld", "seongsu", "리얼월드 성수", "성수동 리얼월드", ("places-travel-attractions", "성수동 리얼월드"),
      "서울 성동구 연무장13길 8", 37.54221, 127.05843, 22000, "1인 체험 입장(추정)",
      H("11:00", "20:00", src="web", label="주말 11:00–20:00 · 평일 09:00–20:00"),
      "복합문화공간(테마파크·카페) · 관광공사 운영시간 기준"),

    # ======================= 서울 연남·홍대 =======================
    C("yeonnam-c-bluebottle", "yeonnam", "블루보틀 연남", "블루보틀", ("places-cafes", "블루보틀"),
      "서울 마포구 성미산로32길 52", 37.56293, 126.92244, 8500, "1인 커피+디저트",
      H("08:00", "21:00", peak=CAFE_PEAK)),
    C("yeonnam-c-compose", "yeonnam", "컴포즈커피 홍대", "컴포즈커피", ("places-cafes", "컴포즈커피"),
      "서울 마포구 동교로 (서교동)", 37.55624, 126.92069, 3000, "1인 아메리카노+디저트",
      H("07:00", "22:00", peak=CAFE_PEAK), "GenRank 카페 1위 브랜드"),
    C("yeonnam-c-tousles", "yeonnam", "투썸플레이스 홍대", "투썸", ("places-cafes", "투썸"),
      "서울 마포구 와우산로21길 (서교동)", 37.55246, 126.92176, 7500, "1인 케이크+커피",
      H("08:00", "22:00", peak=CAFE_PEAK)),
    C("yeonnam-c-mega", "yeonnam", "메가커피 홍대", "메가커피", ("places-cafes", "메가커피"),
      "서울 마포구 잔다리로6길 39", 37.55246, 126.92136, 3500, "1인 아메리카노+디저트",
      H("09:00", "23:00", peak=CAFE_PEAK, src="osm", label="09:00–23:00 (OSM)")),
    C("yeonnam-c-anthracite", "yeonnam", "앤트러사이트 합정", "앤트러사이트 합정점", ("places-cafes", "앤트러사이트 합정점"),
      "서울 마포구 토정로5길 10", 37.54585, 126.91843, 8000, "1인 핸드드립",
      H("09:00", "21:50", peak=CAFE_PEAK, src="web", label="09:00–21:50 (공식)"), "공장을 개조한 로스터리 카페"),
    C("yeonnam-c-starbucks", "yeonnam", "스타벅스 홍대입구", "스타벅스", ("places-cafes", "스타벅스"),
      "서울 마포구 양화로18길 (동교동)", 37.55732, 126.92370, 7000, "1인 아메리카노+디저트",
      H("07:00", "22:00", peak=CAFE_PEAK)),

    C("yeonnam-f-salady", "yeonnam", "샐러디 신촌역점", "샐러디", ("services-restaurant-brands", "샐러디"),
      "서울 서대문구 신촌로 107", 37.55560, 126.93784, 11000, "1인 샐러드+음료",
      H("10:00", "20:00", peak=LUNCH_PEAK)),
    C("yeonnam-f-momstouch", "yeonnam", "맘스터치 홍대", "맘스터치", ("services-restaurant-brands", "맘스터치"),
      "서울 마포구 와우산로 94", 37.54964, 126.92479, 9000, "1인 버거 세트",
      H("10:00", "23:00", peak=LUNCH_PEAK), "GenRank 외식 프랜차이즈 1위"),
    C("yeonnam-f-bbq", "yeonnam", "BBQ치킨 신촌점", "BBQ", ("services-restaurant-brands", "BBQ"),
      "서울 서대문구 연세로7안길 13", 37.55803, 126.93609, 14000, "1인 치킨+음료",
      H("12:00", "24:00", peak=DINNER_PEAK)),
    C("yeonnam-f-kyochon", "yeonnam", "교촌치킨 홍대", "교촌치킨", ("services-restaurant-brands", "교촌치킨"),
      "서울 마포구 와우산로19길 6-15", 37.55190, 126.92291, 13000, "1인 치킨+음료",
      H("12:00", "24:00", peak=DINNER_PEAK)),
    C("yeonnam-f-bhc", "yeonnam", "bhc치킨 홍대", "bhc", ("services-restaurant-brands", "bhc"),
      "서울 마포구 와우산로15길 33", 37.54915, 126.92165, 13000, "1인 치킨+음료",
      H("11:00", "24:00", peak=DINNER_PEAK)),
    C("yeonnam-f-tangkungfu", "yeonnam", "탕화쿵푸마라탕 신촌", "탕화쿵푸마라탕", ("services-restaurant-brands", "탕화쿵푸마라탕"),
      "서울 서대문구 연세로5나길 8", 37.55711, 126.93582, 13000, "1인 마라탕",
      H("10:30", "22:30", peak=LUNCH_PEAK), "GenRank 식당 1위 · 외식 프랜차이즈 5위"),
    C("yeonnam-f-baekchae", "yeonnam", "백채김치찌개 연희동점", "백채김치찌개", ("places-dining-korean", "백채김치찌개"),
      "서울 서대문구 연희로 82", 37.56549, 126.93013, 11000, "1인 김치찌개 정식",
      H("09:00", "22:00", peak=LUNCH_PEAK)),
    C("yeonnam-f-outback", "yeonnam", "아웃백 스테이크하우스 신촌", "아웃백 스테이크하우스", ("places-dining-western", "아웃백 스테이크하우스"),
      "서울 서대문구 연세로12길 33", 37.55910, 126.93877, 28000, "1인 스테이크",
      H("11:00", "22:00", peak=DINNER_PEAK)),
    C("yeonnam-f-ddujjim", "yeonnam", "두찜 신촌", "두찜", ("places-dining-korean", "두찜"),
      "서울 서대문구 연세로11길 16", 37.55903, 126.93589, 12000, "1인 찜닭",
      H("11:00", "22:00", peak=DINNER_PEAK)),

    C("yeonnam-s-gungye", "yeonnam", "경의선 숲길 (연남)", "경의선 숲길", ("places-travel-attractions", "경의선 숲길"),
      "서울 마포구 동교로29길 48 일대", 37.56217, 126.92265, 0, "무료",
      H_ALWAYS, "연트럴파크 구간 좌표 · GenRank 관광 명소 159위"),
    C("yeonnam-s-hangang", "yeonnam", "망원한강공원", "한강 공원", ("places-travel-attractions", "한강 공원"),
      "서울 마포구 마포나루길 (합정동)", 37.55019, 126.90216, 0, "무료",
      H_ALWAYS, "GenRank 104위 '한강 공원'의 망원지구 · 연남에서 2.2km"),
    C("yeonnam-s-botanic", "yeonnam", "서울식물원", "서울식물원", ("places-travel-attractions", "서울식물원"),
      "서울 강서구 양천로 282 (마곡)", 37.57107, 126.83466, 0, "온실 5,000원 · 야외 무료(추정)",
      H("09:30", "17:30", label="온실 09:30–17:30 · 공원 상시", src="brand"), "권역 밖 마곡(8.9km) · GenRank 관광 명소 5위"),

    # ======================= 인천 송도 =======================
    C("songdo-c-forestoutings", "songdo", "포레스트 아웃팅스 송도점", "포레스트 아웃팅스 (인천 송도점)", ("places-cafes", "포레스트 아웃팅스 (인천 송도점)"),
      "인천 연수구 청량로 145", 37.42009, 126.65237, 9500, "1인 브런치+커피",
      H("10:00", "22:00", peak=CAFE_PEAK, src="web", label="10:00–22:00 (공개 안내)"), "식물원 콘셉트 대형 베이커리 카페 · 옥련동"),
    C("songdo-c-starbucks", "songdo", "스타벅스 인천타워대로", "스타벅스", ("places-cafes", "스타벅스"),
      "인천 연수구 인천타워대로 (송도1동)", 37.38456, 126.64122, 7000, "1인 아메리카노+디저트",
      H("07:00", "22:00", peak=CAFE_PEAK)),
    C("songdo-c-tousles", "songdo", "투썸플레이스 송도커낼워크", "투썸", ("places-cafes", "투썸"),
      "인천 연수구 컨벤시아대로130번길 (송도2동)", 37.39384, 126.64268, 7500, "1인 케이크+커피",
      H("08:00", "22:00", peak=CAFE_PEAK)),
    C("songdo-c-compose", "songdo", "컴포즈커피 송도", "컴포즈커피", ("places-cafes", "컴포즈커피"),
      "인천 연수구 하모니로 (송도1동)", 37.37418, 126.63624, 3000, "1인 아메리카노+디저트",
      H("07:00", "22:00", peak=CAFE_PEAK), "GenRank 카페 1위 브랜드"),
    C("songdo-c-baekdabang", "songdo", "빽다방 송도국제대로", "빽다방", ("places-cafes", "빽다방"),
      "인천 연수구 송도국제대로 (송도3동)", 37.38771, 126.66394, 4000, "1인 아메리카노+디저트",
      H("08:00", "22:00", peak=CAFE_PEAK)),
    C("songdo-c-theventi", "songdo", "더벤티 송도", "더벤티", ("places-cafes", "더벤티"),
      "인천 연수구 아트센터대로 203", 37.39521, 126.63151, 4000, "1인 아메리카노+디저트",
      H("08:00", "22:00", peak=CAFE_PEAK)),

    C("songdo-f-sushiro", "songdo", "스시로 송도", "스시로", ("places-dining-japanese", "스시로"),
      "인천 연수구 송도문화로 33-2 (트리플스트리트 B동)", 37.38009, 126.65980, 15000, "1인 초밥",
      H("11:00", "22:00", peak=LUNCH_PEAK), "GenRank 일식당 1위 · 식당 2위"),
    C("songdo-f-ashley", "songdo", "애슐리퀸즈 송도", "애슐리 퀸즈", ("places-dining-western", "애슐리 퀸즈"),
      "인천 연수구 송도문화로 (트리플스트리트)", 37.38005, 126.65829, 25000, "1인 뷔페",
      H("11:00", "21:00", brk=["15:30", "17:00"], peak=LUNCH_PEAK), "GenRank 양식당 1위"),
    C("songdo-f-hanam", "songdo", "하남돼지집 송도", "하남돼지집", ("places-dining-korean", "하남돼지집"),
      "인천 연수구 송도과학로 33-3 (트리플스트리트 C동)", 37.38011, 126.66107, 18000, "1인 삼겹살+식사",
      H("16:00", "24:00", peak=DINNER_PEAK, label="16:00–24:00 (저녁 영업)")),
    C("songdo-f-salady", "songdo", "샐러디 송도", "샐러디", ("services-restaurant-brands", "샐러디"),
      "인천 연수구 아카데미로 119 (인천대 송도캠퍼스)", 37.37284, 126.63168, 11000, "1인 샐러드+음료",
      H("10:00", "20:00", peak=LUNCH_PEAK)),
    C("songdo-f-momstouch", "songdo", "맘스터치 송도", "맘스터치", ("services-restaurant-brands", "맘스터치"),
      "인천 연수구 송도과학로84번길 33-4 (트리플스트리트 D동)", 37.37879, 126.66200, 9000, "1인 버거 세트",
      H("10:00", "23:00", peak=LUNCH_PEAK), "GenRank 외식 프랜차이즈 1위"),
    C("songdo-f-burgerking", "songdo", "버거킹 송도과학로", "버거킹", ("services-restaurant-brands", "버거킹"),
      "인천 연수구 송도과학로 13", 37.38393, 126.66019, 9500, "1인 버거 세트",
      H("07:00", "23:00", peak=LUNCH_PEAK)),
    C("songdo-f-bbq", "songdo", "BBQ치킨 송도", "BBQ", ("services-restaurant-brands", "BBQ"),
      "인천 연수구 송도국제대로 (송도3동)", 37.37655, 126.65224, 14000, "1인 치킨+음료",
      H("12:00", "24:00", peak=DINNER_PEAK)),

    C("songdo-s-centralpark", "songdo", "송도 센트럴파크", "송도 센트럴파크", ("places-travel-attractions", "송도 센트럴파크"),
      "인천 연수구 송도2동 (센트럴로 일대)", 37.39327, 126.63956, 0, "무료",
      H_ALWAYS, "GenRank 관광 명소 77위 · 물길 산책로"),
    C("songdo-s-gaehang", "songdo", "인천 개항장", "인천 개항장", ("places-travel-attractions", "인천 개항장"),
      "인천 제물포구 차이나타운로 일대 (북성동)", 37.47500, 126.61900, 0, "무료",
      H_ALWAYS, "차이나타운 좌표 기준 · 송도에서 10.4km · GenRank 228위"),
    C("songdo-s-eulwangri", "songdo", "인천 을왕리해수욕장", "인천 을왕리해수욕장", ("places-travel-beaches", "인천 을왕리해수욕장"),
      "인천 영종구 용유동 을왕로", 37.44692, 126.37236, 0, "무료",
      H_ALWAYS, "GenRank 해변 9위 · 송도에서 22km(차로 35분)"),

    # ======================= 부산 해운대 =======================
    C("haeundae-c-starbucks", "haeundae", "스타벅스 해운대해변", "스타벅스", ("places-cafes", "스타벅스"),
      "부산 해운대구 해운대해변로 1410-26", 35.16004, 129.16307, 7000, "1인 아메리카노+디저트",
      H("08:00", "22:00", peak=CAFE_PEAK, src="osm", label="08:00–22:00 (OSM)"), "해수욕장 모래사장 앞"),
    C("haeundae-c-compose", "haeundae", "컴포즈커피 해운대", "컴포즈커피", ("places-cafes", "컴포즈커피"),
      "부산 해운대구 좌동순환로 (중동)", 35.16327, 129.17002, 3000, "1인 아메리카노+디저트",
      H("07:00", "22:00", peak=CAFE_PEAK), "GenRank 카페 1위 브랜드 · 미포 방향"),
    C("haeundae-c-tousles", "haeundae", "투썸플레이스 센텀", "투썸", ("places-cafes", "투썸"),
      "부산 해운대구 센텀3로 (우2동)", 35.16662, 129.13412, 7500, "1인 케이크+커피",
      H("08:00", "22:00", peak=CAFE_PEAK), "센텀시티 방향(해운대해수욕장에서 2.9km)"),
    C("haeundae-c-ediya", "haeundae", "이디야커피 좌동순환로", "이디야", ("places-cafes", "이디야"),
      "부산 해운대구 좌동순환로 79", 35.17359, 129.16707, 4500, "1인 아메리카노+디저트",
      H("07:00", "22:00", peak=CAFE_PEAK)),
    C("haeundae-c-touslesjour", "haeundae", "뚜레쥬르 해운대로", "뚜레쥬르", ("places-cafes", "뚜레쥬르"),
      "부산 해운대구 해운대로 (우1동)", 35.16500, 129.16170, 5500, "1인 커피+베이커리",
      H("08:00", "22:00", peak=CAFE_PEAK)),
    C("haeundae-c-paris", "haeundae", "파리바게뜨 좌동순환로", "파리바게뜨", ("places-cafes", "파리바게뜨"),
      "부산 해운대구 좌동순환로 500 (중동)", 35.16539, 129.16902, 5000, "1인 커피+베이커리",
      H("08:00", "22:00", peak=CAFE_PEAK)),

    C("haeundae-f-momstouch", "haeundae", "맘스터치 해운대해변", "맘스터치", ("services-restaurant-brands", "맘스터치"),
      "부산 해운대구 해운대해변로 (중1동)", 35.15985, 129.16154, 9000, "1인 버거 세트",
      H("10:00", "23:00", peak=LUNCH_PEAK), "GenRank 외식 프랜차이즈 1위 · 해수욕장 도보 2분"),
    C("haeundae-f-burgerking", "haeundae", "버거킹 구남로", "버거킹", ("services-restaurant-brands", "버거킹"),
      "부산 해운대구 구남로 (중1동)", 35.16159, 129.16073, 9500, "1인 버거 세트",
      H("07:00", "23:00", peak=LUNCH_PEAK)),
    C("haeundae-f-salady", "haeundae", "샐러디 부산마린시티점", "샐러디", ("services-restaurant-brands", "샐러디"),
      "부산 해운대구 마린시티2로 33, 104동 1층 106호", 35.15691, 129.14606, 11000, "1인 샐러드+음료",
      H("09:30", "19:30", peak=LUNCH_PEAK, src="web", label="매일 09:30–19:30 (공개 안내)"), "마린시티 두산위브더제니스 상가"),
    C("haeundae-f-kyochon", "haeundae", "교촌치킨 해운대역점", "교촌치킨", ("services-restaurant-brands", "교촌치킨"),
      "부산 해운대구 해운대로 604", 35.16244, 129.15728, 13000, "1인 치킨+음료",
      H("12:00", "00:30", peak=DINNER_PEAK, src="web", label="12:00–00:30 (공개 안내)"), "해운대역 도보 3분"),
    C("haeundae-f-mcdonalds", "haeundae", "맥도날드 해운대로", "맥도날드", ("services-restaurant-brands", "맥도날드"),
      "부산 해운대구 해운대로570번길 (우1동)", 35.16012, 129.15964, 8000, "1인 버거 세트",
      H("07:00", "24:00", peak=LUNCH_PEAK)),
    C("haeundae-f-hanam", "haeundae", "하남돼지집 해운대점", "하남돼지집", ("places-dining-korean", "하남돼지집"),
      "부산 해운대구 대천로106번길 8 (좌동)", 35.17432, 129.17416, 18000, "1인 삼겹살+식사",
      H("16:00", "01:00", peak=DINNER_PEAK, src="web", label="16:00–01:00 (저녁 영업)"), "좌동 · 해수욕장에서 1.9km"),

    C("haeundae-s-beach", "haeundae", "해운대해수욕장", "부산 해운대해수욕장", ("places-travel-beaches", "부산 해운대해수욕장"),
      "부산 해운대구 해운대해변로 (우1동)", 35.15870, 129.15900, 0, "무료",
      H_ALWAYS, "GenRank 해변 5위"),
    C("haeundae-s-blueline", "haeundae", "해운대 블루라인파크 (미포)", "블루라인파크", ("places-travel-attractions", "블루라인파크"),
      "부산 해운대구 달맞이길104번길 (미포정거장)", 35.15817, 129.17283, 12000, "1인 해변열차 편도(추정)",
      H("09:30", "19:00", label="09:30–19:00 (운행 시간대 기준)", src="brand"), "미포→청사포→송정 해안열차 · GenRank 66위"),
    C("haeundae-s-thebay101", "haeundae", "더베이101", "더베이101", ("places-travel-attractions", "더베이101"),
      "부산 해운대구 동백로 52 (우1동)", 35.15659, 129.15209, 0, "외부 산책 무료",
      H("10:00", "23:00", label="10:00–23:00 (시설 운영 기준)", src="brand"), "동백섬 입구 · 야경 명소 · GenRank 73위"),
    C("haeundae-s-yonggungsa", "haeundae", "해동 용궁사", "해동 용궁사", ("places-travel-attractions", "해동 용궁사"),
      "부산 기장군 기장읍 용궁길 86", 35.18843, 129.22298, 0, "무료",
      H("04:00", "19:00", label="일출~일몰 (04:00–19:00)", src="brand"), "기장 방향 6.5km · GenRank 147위"),

    # ======================= 강릉 경포·안목 =======================
    C("gangneung-c-starbucks", "gangneung", "스타벅스 강릉강문해변점", "스타벅스", ("places-cafes", "스타벅스"),
      "강원 강릉시 창해로350번길 3 (강문동)", 37.79467, 128.91850, 7000, "1인 아메리카노+디저트",
      H("07:00", "22:00", peak=CAFE_PEAK, src="web", label="07:00–22:00 (공개 안내)"), "강문해변 앞"),
    C("gangneung-c-baekdabang", "gangneung", "빽다방 강문해변", "빽다방", ("places-cafes", "빽다방"),
      "강원 강릉시 창해로350번길 21 (강문동)", 37.79582, 128.91762, 4000, "1인 아메리카노+디저트",
      H("08:00", "22:00", peak=CAFE_PEAK)),
    C("gangneung-c-mega", "gangneung", "메가커피 강릉시외버스터미널점", "메가커피", ("places-cafes", "메가커피"),
      "강원 강릉시 하슬라로 (교1동)", 37.75462, 128.87850, 3500, "1인 아메리카노+디저트",
      H("07:00", "22:00", peak=CAFE_PEAK), "강릉 시내(교동) · 안목에서 6.7km"),
    C("gangneung-c-ediya", "gangneung", "이디야커피 창해로", "이디야", ("places-cafes", "이디야"),
      "강원 강릉시 창해로 (강문동)", 37.79217, 128.92068, 4500, "1인 아메리카노+디저트",
      H("07:00", "22:00", peak=CAFE_PEAK)),
    C("gangneung-c-touslesjour", "gangneung", "뚜레쥬르 강릉", "뚜레쥬르", ("places-cafes", "뚜레쥬르"),
      "강원 강릉시 용지각길20번길 (옥천동)", 37.76133, 128.90703, 5500, "1인 커피+베이커리",
      H("08:00", "22:00", peak=CAFE_PEAK)),

    C("gangneung-f-momstouch", "gangneung", "맘스터치 강릉교동", "맘스터치", ("services-restaurant-brands", "맘스터치"),
      "강원 강릉시 솔올로 79 (교동)", 37.76903, 128.87883, 9000, "1인 버거 세트",
      H("10:00", "23:00", peak=LUNCH_PEAK), "GenRank 외식 프랜차이즈 1위 · 강릉 시내"),
    C("gangneung-f-hanam", "gangneung", "하남돼지집 강릉", "하남돼지집", ("places-dining-korean", "하남돼지집"),
      "강원 강릉시 입암로148번길 (입암동)", 37.75481, 128.91735, 18000, "1인 삼겹살+식사",
      H("16:00", "24:00", peak=DINNER_PEAK, label="16:00–24:00 (저녁 영업)"), "강릉 시내 남쪽(입암동)"),
    C("gangneung-f-bhc", "gangneung", "bhc치킨 강릉교동", "bhc", ("services-restaurant-brands", "bhc"),
      "강원 강릉시 하슬라로232번길 25-9 (교동)", 37.77110, 128.87873, 13000, "1인 치킨+음료",
      H("11:00", "24:00", peak=DINNER_PEAK)),
    C("gangneung-f-kyochon", "gangneung", "교촌치킨 강릉유천점", "교촌치킨", ("services-restaurant-brands", "교촌치킨"),
      "강원 강릉시 선수촌로63번길 (홍제동)", 37.75772, 128.86798, 13000, "1인 치킨+음료",
      H("12:00", "24:00", peak=DINNER_PEAK)),
    C("gangneung-f-bonjuk", "gangneung", "본죽 강릉유천점", "본죽&비빔밥", ("places-dining-korean", "본죽&비빔밥"),
      "강원 강릉시 선수촌로 (홍제동)", 37.75773, 128.86824, 10000, "1인 죽+반찬",
      H("07:00", "21:00", peak=LUNCH_PEAK)),
    C("gangneung-f-hansot", "gangneung", "한솥도시락 강릉", "한솥도시락", ("places-dining-korean", "한솥도시락"),
      "강원 강릉시 경강로 (옥천동)", 37.75989, 128.90370, 7000, "1인 도시락",
      H("10:00", "21:00", peak=LUNCH_PEAK), "GenRank 한식당 1위 · 가성비 기준 최상위"),
    C("gangneung-f-bbq", "gangneung", "BBQ 참숯 바베큐 치킨 강릉교동", "BBQ", ("services-restaurant-brands", "BBQ"),
      "강원 강릉시 하슬라로232번길 22-8 (교1동)", 37.76994, 128.87815, 14000, "1인 치킨+음료",
      H("12:00", "24:00", peak=DINNER_PEAK)),

    C("gangneung-s-gyeongpo", "gangneung", "경포대해수욕장", "강릉 경포대해수욕장", ("places-travel-beaches", "강릉 경포대해수욕장"),
      "강원 강릉시 강문동·저동 해안로 일대", 37.80389, 128.90969, 0, "무료",
      H_ALWAYS, "GenRank 해변 1위"),
    C("gangneung-s-anmok", "gangneung", "안목해변", "안목해변", ("places-travel-beaches", "안목해변"),
      "강원 강릉시 창해로14번길 (송정동)", 37.77270, 128.94778, 0, "무료",
      H_ALWAYS, "안목 커피거리 앞 · GenRank 해변 18위 · 관광 명소 47위"),
    C("gangneung-s-ojukheon", "gangneung", "오죽헌", "오죽헌", ("places-travel-attractions", "오죽헌"),
      "강원 강릉시 율곡로3139번길 24 (지변동)", 37.77856, 128.87778, 3000, "1인 입장료(추정)",
      H("09:00", "17:30", label="09:00–17:30 (동절기 기준)", src="brand"), "GenRank 관광 명소 137위 · 경포호 서쪽"),
    C("gangneung-s-jeongdongjin", "gangneung", "정동진", "정동진", ("places-travel-attractions", "정동진"),
      "강원 강릉시 강동면 정동역길", 37.69183, 129.03251, 0, "무료",
      H_ALWAYS, "GenRank 관광 명소 136위 · 경포에서 12km(차로 20분)"),
]

# 호텔·숙소 (체크인/아웃)
STAYS = [
    ("seongsu-h-walkerhill", "seongsu", "그랜드 워커힐 서울", "그랜드 워커힐 서울", ("places-accommodations", "그랜드 워커힐 서울"),
     "서울 광진구 워커힐로 177 (광장동)", 37.55533, 127.11015, 290000, "15:00", "11:00", "brand", "성수에서 5.2km · 광진구 광장동(한강 건너)"),
    ("seongsu-h-banyan", "seongsu", "반얀트리 클럽 앤 스파 서울", "반얀트리 클럽 앤 스파 서울", ("places-accommodations", "반얀트리 클럽 앤 스파 서울"),
     "서울 중구 장충동2가 (남산 자락)", 37.55068, 127.00131, 470000, "15:00", "12:00", "brand", "성수에서 4.4km · 장충동"),
    ("seongsu-h-sofitel", "seongsu", "소피텔 앰배서더 서울", "소피텔 앰배서더 서울 호텔 & 서비스드 레지던스", ("places-accommodations", "소피텔 앰배서더 서울 호텔 & 서비스드 레지던스"),
     "서울 송파구 잠실로 (신천동)", 37.51378, 127.10622, 340000, "15:00", "11:00", "brand", "성수에서 6.4km · 잠실"),

    ("yeonnam-h-shillastay", "yeonnam", "신라스테이 마포", "신라스테이 마포", ("places-accommodations", "신라스테이 마포"),
     "서울 마포구 마포대로 83 (도화동)", 37.54287, 126.94970, 150000, "15:00", "12:00", "web", "공덕역 권역 · 홍대입구에서 2.6km · 체크인 15:00/아웃 12:00 (공식)"),
    ("yeonnam-h-naru", "yeonnam", "호텔 나루 서울 엠갤러리", "호텔 나루 서울 MGallery", ("places-accommodations", "Hotel Naru Seoul MGallery"),
     "서울 마포구 도화동 (마포대교 남단)", 37.53720, 126.94432, 230000, "15:00", "11:00", "brand", "마포대교 남단 · 홍대입구에서 2.4km"),

    ("songdo-h-sheraton", "songdo", "쉐라톤 그랜드 인천 호텔", "쉐라톤 그랜드 인천 호텔", ("places-accommodations", "쉐라톤 그랜드 인천 호텔"),
     "인천 연수구 컨벤시아대로 153 (송도1동)", 37.39021, 126.64548, 240000, "15:00", "12:00", "brand", "송도 컨벤시아 옆"),
    ("songdo-h-gyeongwonjae", "songdo", "경원재 앰배서더 인천", "경원재 앰배서더 인천", ("places-accommodations", "경원재 앰배서더 인천"),
     "인천 연수구 테크노파크로 200 (송도4동)", 37.39174, 126.63745, 380000, "15:00", "11:00", "brand", "송도 센트럴파크 안 한옥 호텔"),

    ("haeundae-h-paradise", "haeundae", "파라다이스 호텔 부산", "파라다이스 호텔 부산", ("places-accommodations", "파라다이스 호텔 부산"),
     "부산 해운대구 해운대해변로 296", 35.16020, 129.16521, 330000, "15:00", "11:00", "brand", "해운대해수욕장 정면"),
    ("haeundae-h-signiel", "haeundae", "시그니엘 부산", "시그니엘 부산", ("places-accommodations", "시그니엘 부산"),
     "부산 해운대구 달맞이길 30", 35.15980, 129.16961, 490000, "15:00", "11:00", "brand", "LCT · 해운대해수욕장 동쪽 끝"),
    ("haeundae-h-grandjosun", "haeundae", "그랜드 조선 부산", "그랜드 조선 부산", ("places-accommodations", "그랜드 조선 부산"),
     "부산 해운대구 해운대해변로 (중1동)", 35.16015, 129.16305, 300000, "15:00", "11:00", "brand", "해운대해수욕장 앞"),

    ("gangneung-h-stjohns", "gangneung", "강릉 세인트존스 호텔", "강릉 세인트존스 호텔", ("places-accommodations", "강릉 세인트존스 호텔"),
     "강원 강릉시 창해로 307 (강문동)", 37.79129, 128.92098, 280000, "15:00", "11:00", "web", "강문해변 앞 · 주말·성수기 체크인 16:00 / 비수기 15:00 (공개 안내)"),
    ("gangneung-h-seamarq", "gangneung", "씨마크호텔", "씨마크호텔", ("places-accommodations", "씨마크호텔"),
     "강원 강릉시 창해로 (초당동)", 37.79787, 128.91512, 390000, "15:00", "11:00", "brand", "강문해변 북쪽 · 안목까지 차로 8분"),
]

for (pid, area, name, brand, gr, addr, lat, lng, price, cin, cout, src, note) in STAYS:
    h = {"open": cin, "close": cout, "break": None, "peak": None, "src": src,
         "label": f"체크인 {cin} · 체크아웃 {cout}", "days": "매일"}
    PLACES.append({"id": pid, "area": area, "type": "stay", "name": name, "brand": brand, "grRef": gr,
                   "address": addr, "lat": lat, "lng": lng, "price": price,
                   "priceUnit": "1박(2인 1실) 주말 추정", "hours": h, "stay": {"checkin": cin, "checkout": cout},
                   "src": "osm", "note": note})


def build():
    places = []
    TYPE_BY_CODE = {"c": "cafe", "f": "food", "s": "spot", "h": "stay"}
    for p in PLACES:
        cat, gname = p.pop("grRef")
        gr = rank_info(cat, gname)
        p["gr"] = gr
        p["type"] = TYPE_BY_CODE[p["id"].split("-")[1]]
        places.append(p)

    ids = [p["id"] for p in places]
    assert len(ids) == len(set(ids)), "duplicate place id"
    by_id = {p["id"]: p for p in places}
    areas = []
    for a in AREAS:
        ap = [p for p in places if p["area"] == a["id"]]
        pools = {"cafe": [], "food": [], "spot": [], "stay": []}
        for p in ap:
            pools[p["type"]].append(p["id"])
        # 동선 최단/가성비/AI 기준 비교가 가능하도록 최소 후보 수 검증
        assert len(pools["cafe"]) >= 3, (a["id"], "cafe", len(pools["cafe"]))
        assert len(pools["food"]) >= 3, (a["id"], "food", len(pools["food"]))
        assert len(pools["spot"]) >= 2, (a["id"], "spot", len(pools["spot"]))
        assert len(pools["stay"]) >= 2, (a["id"], "stay", len(pools["stay"]))
        aa = dict(a)
        aa["pools"] = pools
        # 권역 내 최상위 브랜드(표시용)
        top = {}
        for t in ("cafe", "food", "spot", "stay"):
            cand = [by_id[i] for i in pools[t]]
            cand.sort(key=lambda x: (x["gr"]["rank"] / x["gr"]["total"]))
            top[t] = cand[0]["id"]
        aa["top"] = top
        areas.append(aa)

    meta = {
        "app": "AI 주말 코스 동선 검증기",
        "fullName": "AI 주말 코스 플래너 — AI 추천 카페·맛집·숙소 동선·예산 검증기",
        "team": "꽃한소담",
        "source": "GenRank.com",
        "source_notice": "출처: GenRank.com",
        "edition_week": EDITION["week_start"],
        "previous_week": EDITION["previous_week"],
        "methodology_version": EDITION["methodology_version"],
        "fetched_at": EDITION.get("fetched_at") or "2026-12-30",
        "fetched_at_kst": EDITION.get("fetched_at_kst"),
        "fetched_via": EDITION.get("fetched_via") or "GenRank.com API v2",
        "next_edition": EDITION.get("next_edition") or "2027-01-03",
        "api_base": "https://www.genrank.com/api/v2",
        "geo_source": "좌표·주소: OpenStreetMap contributors (ODbL) / Nominatim·Overpass 2026-12-30 조회",
        "order_source": f"순위·점수: GenRank.com API v2 (language=ko, {EDITION['week_start']} 에디션 · 방법론 {EDITION['methodology_version']})",
        "hours_note": "영업시간은 지점 확인(OSM·공개 안내) 우선, 나머지는 브랜드 표준값입니다. 방문 전 지도 앱에서 확인하세요.",
        "price_note": "예상 지출은 공개 메뉴·요금 기준 1인 추정치이며 GenRank.com 공식 지표가 아닙니다.",
        "categories": {k: {"name": v["name"], "total": v["total"]} for k, v in CATS.items()},
    }
    data = {"meta": meta, "areas": areas, "places": places}
    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    OUT_JS.write_text("window.COURSE_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"places={len(places)} areas={len(areas)} -> {OUT_JSON.name} ({OUT_JSON.stat().st_size//1024}KB), {OUT_JS.name} ({OUT_JS.stat().st_size//1024}KB)")
    for a in areas:
        print(" ", a["id"], {k: len(v) for k, v in a["pools"].items()},
              "top:", {k: by_id[v]["name"] for k, v in a["top"].items()})


if __name__ == "__main__":
    build()
