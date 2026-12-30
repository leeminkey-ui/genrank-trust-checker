#!/usr/bin/env python3
"""v9 코스 계산 코어 (Python). app.js 의 같은 이름 함수들과 1:1로 맞춘다.

- 거리: Haversine 직선거리 × 1.28(도로 우회 계수)
- 이동수단: ≤1.25km 도보(4.3km/h) · ≤12km 대중교통(8분+20km/h, 1,500~2,000원) · >12km 택시(5분+40km/h, 4,800원+900원/km)
- 영업조건: 도착~종료 시간이 영업시간·브레이크타임·체크인 안에 들어오는지 검사
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone

ROOT = None
CFG = {
    "walkMax": 1.25,
    "roadFactor": 1.28,
    "walkSpeed": 4.3,
    "transitFixed": 8,
    "transitSpeed": 20,
    "transitFareShort": 1500,
    "transitFareLong": 2000,
    "transitLongKm": 6.0,
    "taxiFixed": 5,
    "taxiSpeed": 40,
    "taxiBase": 4800,
    "taxiBaseKm": 1.6,
    "taxiPerKm": 900,
    "outOfAreaKm": 6.0,
    "centerNearKm": 3.0,
}

SLOTS = {
    1: [
        {"key": "cafe1", "type": "cafe", "label": "오전 카페", "earliest": "10:30", "dur": 60, "day": 1},
        {"key": "food1", "type": "food", "label": "점심", "earliest": "12:30", "dur": 80, "day": 1},
        {"key": "spot1", "type": "spot", "label": "오후 산책", "earliest": "14:30", "dur": 90, "day": 1},
        {"key": "cafe2", "type": "cafe", "label": "오후 카페", "earliest": "16:30", "dur": 50, "day": 1},
        {"key": "food2", "type": "food", "label": "저녁", "earliest": "18:00", "dur": 80, "day": 1},
    ],
    2: [
        {"key": "cafe1", "type": "cafe", "label": "1일차 · 오전 카페", "earliest": "10:30", "dur": 60, "day": 1},
        {"key": "food1", "type": "food", "label": "1일차 · 점심", "earliest": "12:30", "dur": 80, "day": 1},
        {"key": "spot1", "type": "spot", "label": "1일차 · 오후 산책", "earliest": "14:30", "dur": 90, "day": 1},
        {"key": "stay", "type": "stay", "label": "1일차 · 숙소 체크인", "earliest": "16:30", "dur": 30, "day": 1},
        {"key": "food2", "type": "food", "label": "1일차 · 저녁", "earliest": "18:30", "dur": 80, "day": 1},
        {"key": "cafe2", "type": "cafe", "label": "2일차 · 오전 카페", "earliest": "09:30", "dur": 60, "day": 2},
        {"key": "spot2", "type": "spot", "label": "2일차 · 오전 산책", "earliest": "11:00", "dur": 60, "day": 2},
        {"key": "food3", "type": "food", "label": "2일차 · 점심", "earliest": "12:30", "dur": 80, "day": 2},
    ],
}

TYPE_LABEL = {"cafe": "카페", "food": "맛집", "spot": "명소", "stay": "숙소"}
CRITERIA = [("ai", "AI 최다 추천"), ("route", "동선 최단"), ("value", "가성비")]
BUDGETS = [50000, 100000, 200000, 300000]
PARTIES = [1, 2, 4]


# ---------- 시간 유틸 ----------
def tmin(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def hhmm(mins: int) -> str:
    mins = int(mins)
    if mins >= 24 * 60:
        return f"{mins // 60:02d}:{mins % 60:02d}"
    return f"{mins // 60:02d}:{mins % 60:02d}"


# ---------- 거리 ----------
def haversine(lat1, lng1, lat2, lng2) -> float:
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def round100(x: float) -> int:
    return int(round(x / 100.0) * 100)


def leg(a, b) -> dict:
    """a, b: {'lat','lng'} → 이동 구간 정보."""
    d = haversine(a["lat"], a["lng"], b["lat"], b["lng"])
    km = round(d * CFG["roadFactor"], 2)
    if d <= CFG["walkMax"]:
        mins = max(1, math.ceil(km / CFG["walkSpeed"] * 60))
        return {"mode": "walk", "km": km, "min": mins, "cost": 0, "d": round(d, 2)}
    if d <= 12:
        mins = math.ceil(CFG["transitFixed"] + km / CFG["transitSpeed"] * 60)
        cost = CFG["transitFareShort"] if d <= CFG["transitLongKm"] else CFG["transitFareLong"]
        return {"mode": "transit", "km": km, "min": mins, "cost": cost, "d": round(d, 2)}
    mins = math.ceil(CFG["taxiFixed"] + km / CFG["taxiSpeed"] * 60)
    cost = round100(CFG["taxiBase"] + max(0.0, km - CFG["taxiBaseKm"]) * CFG["taxiPerKm"])
    return {"mode": "taxi", "km": km, "min": mins, "cost": cost, "d": round(d, 2)}


MODE_LABEL = {"walk": "도보", "transit": "대중교통", "taxi": "택시"}


def leg_text(l: dict) -> str:
    if l["mode"] == "walk":
        return f"도보 {l['min']}분 · {l['km']:.1f}km"
    return f"{MODE_LABEL[l['mode']]} {l['min']}분 · {l['cost']:,}원 · {l['km']:.1f}km"


# ---------- 영업 조건 ----------
def overlap(a0, a1, b0, b1) -> bool:
    return a0 < b1 and a1 > b0


def check_cond(place: dict, arrive: int, dur: int) -> dict:
    """영업 조건 검사 → {ok, hard:[], soft:[]}"""
    h = place["hours"]
    hard, soft = [], []
    if h.get("src") == "always":
        return {"ok": True, "hard": hard, "soft": soft}
    close = tmin(h["close"]) if h["close"] != "24:00" else 24 * 60
    open_ = tmin(h["open"])
    end = arrive + dur
    if place["type"] == "stay":
        cin = tmin(place["stay"]["checkin"])
        if arrive < cin:
            hard.append({"code": "checkin", "wait": cin - arrive,
                         "text": f"체크인 {place['stay']['checkin']} 이전 도착 · {cin - arrive}분 대기"})
        return {"ok": not hard, "hard": hard, "soft": soft}
    if arrive < open_:
        hard.append({"code": "open", "wait": open_ - arrive,
                     "text": f"{h['open']} 오픈 전 도착 · {open_ - arrive}분 대기"})
    elif end > close:
        hard.append({"code": "close", "wait": 0,
                     "text": f"{h['close']} 마감 · {end - close}분 초과"})
    elif h.get("break"):
        b0, b1 = tmin(h["break"][0]), tmin(h["break"][1])
        if overlap(arrive, end, b0, b1):
            hard.append({"code": "break", "wait": b1 - arrive,
                         "text": f"브레이크타임 {h['break'][0]}–{h['break'][1]}에 걸림 · {b1 - arrive}분 대기"})
    if h.get("peak"):
        for p0, p1 in h["peak"]:
            if overlap(arrive, end, tmin(p0), tmin(p1)):
                soft.append({"code": "peak", "text": f"피크타임 {p0}–{p1} 겹침"})
    return {"ok": not hard, "hard": hard, "soft": soft}


# ---------- 코스 계산 ----------
class Model:
    def __init__(self, data: dict):
        self.data = data
        self.places = {p["id"]: p for p in data["places"]}
        self.areas = {a["id"]: a for a in data["areas"]}
        self.meta = data["meta"]

    def ai_pct(self, p):
        return p["gr"]["rank"] / p["gr"]["total"]

    def stay_per_person(self, place, party):
        rooms = math.ceil(party / 2)
        return place["price"] * rooms / party

    def slot_price(self, place, party):
        if place["type"] == "stay":
            return self.stay_per_person(place, party)
        return place["price"]

    def build(self, area_id, days, party, budget, criterion, overrides=None) -> dict:
        overrides = overrides or {}
        area = self.areas[area_id]
        center = area["center"]
        slots = SLOTS[days]
        used = set()
        chosen = []
        prev = None
        prev_depart = None
        cur_day = None
        for slot in slots:
            new_day = slot["day"] != cur_day
            cur_day = slot["day"]
            pool = [self.places[i] for i in area["pools"][slot["type"]] if i not in used]
            # 도착 예정 시각과 조건
            feas, info = [], {}
            for c in pool:
                l = leg(prev if prev else center, c)
                window = tmin(slot["earliest"])
                if prev is None or new_day:
                    est = window
                else:
                    est = max(window, prev_depart + l["min"])
                cond = check_cond(c, est, slot["dur"])
                info[c["id"]] = {"leg": l, "est": est, "cond": cond}
                if cond["ok"]:
                    feas.append(c)
            if slot["key"] in overrides and overrides[slot["key"]] in [c["id"] for c in pool]:
                pick = next(c for c in pool if c["id"] == overrides[slot["key"]])
            else:
                cands = feas if feas else pool
                if criterion == "ai":
                    cands = sorted(cands, key=lambda c: (self.ai_pct(c), info[c["id"]]["leg"]["min"]))
                elif criterion == "route":
                    cands = sorted(cands, key=lambda c: (info[c["id"]]["leg"]["min"], info[c["id"]]["leg"]["km"], self.ai_pct(c)))
                elif criterion == "value":
                    cands = sorted(cands, key=lambda c: (self.slot_price(c, party) + info[c["id"]]["leg"]["cost"], self.ai_pct(c)))
                pick = cands[0]
            used.add(pick["id"])
            chosen.append((slot, pick))
            prev = pick
            prev_depart = info[pick["id"]]["est"] + slot["dur"]
        return self.evaluate(area_id, days, party, budget, criterion, [p["id"] for _, p in chosen])

    def evaluate(self, area_id, days, party, budget, criterion, stop_ids) -> dict:
        area = self.areas[area_id]
        center = area["center"]
        slots = SLOTS[days]
        prev = None
        prev_depart = None
        cur_day = None
        stops = []
        total_km = 0.0
        total_min = 0
        total_transit = 0
        total_price = 0.0
        hard_n = 0
        soft_n = 0
        out_n = 0
        walk_legs = transit_legs = taxi_legs = 0
        for slot, pid in zip(slots, stop_ids):
            new_day = slot["day"] != cur_day
            cur_day = slot["day"]
            p = self.places[pid]
            l = leg(prev if prev else center, p)
            window = tmin(slot["earliest"])
            if prev is None or new_day:
                arrive = window
            else:
                arrive = max(window, prev_depart + l["min"])
            depart = arrive + slot["dur"]
            cond = check_cond(p, arrive, slot["dur"])
            price = self.slot_price(p, party)
            total_km += l["km"]
            total_min += l["min"]
            total_transit += l["cost"]
            total_price += price
            hard_n += len(cond["hard"])
            soft_n += len(cond["soft"])
            if l["mode"] == "walk":
                walk_legs += 1
            elif l["mode"] == "transit":
                transit_legs += 1
            else:
                taxi_legs += 1
            dist_center = haversine(center["lat"], center["lng"], p["lat"], p["lng"])
            if dist_center > CFG["outOfAreaKm"]:
                out_n += 1
            stops.append({
                "slot": slot, "place": p, "leg": l,
                "arrive": hhmm(arrive), "depart": hhmm(depart),
                "arriveText": hhmm(arrive), "departText": hhmm(depart),
                "waitMin": max(0, arrive - window),
                "cond": cond, "price": price,
                "fromCenterKm": round(dist_center, 2),
                "outOfArea": dist_center > CFG["outOfAreaKm"],
                "isFirst": prev is None,
            })
            prev = p
            prev_depart = depart
        per_person = int(round(total_price))
        return {
            "areaId": area_id, "days": days, "party": party, "budget": budget, "criterion": criterion,
            "stops": stops,
            "total": {
                "km": round(total_km, 2), "min": total_min, "transit": total_transit,
                "perPerson": per_person, "partyTotal": per_person * party,
                "overBudget": per_person - budget,
                "hard": hard_n, "soft": soft_n, "out": out_n,
                "walkLegs": walk_legs, "transitLegs": transit_legs, "taxiLegs": taxi_legs,
            },
        }

    def naive_ai(self, area_id, days, party, budget):
        """영업조건·거리 무시하고 GenRank 백분위 최상위만 고른 'AI 그대로' 코스."""
        area = self.areas[area_id]
        slots = SLOTS[days]
        used, ids = set(), []
        for slot in slots:
            pool = [self.places[i] for i in area["pools"][slot["type"]] if i not in used]
            pool.sort(key=lambda c: self.ai_pct(c))
            ids.append(pool[0]["id"])
            used.add(pool[0]["id"])
        return self.evaluate(area_id, days, party, budget, "naive", ids)


def load_model(path) -> Model:
    return Model(json.loads(open(path, encoding="utf-8").read()))
