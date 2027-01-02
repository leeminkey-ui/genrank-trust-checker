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


# ---------- v9.4 돌발 변수 스트레스 테스트 (파탄 시뮬레이터) ----------
# 다섯 가지 돌발 변수를 켜면 ‘원래 계획한 도착 시각’에 누적 지연을 얹어 뒤 정류장을 도미노처럼 밀어낸다.
#   rain     : 야외 정류장(공원·해변·야외 명소) 노출 + 도보 시간 ×1.25 + 도보 한계 1.25→0.75km · 대중교통→택시 전환 12→8km
#   late60   : 1일차 출발 시각 +60분 (첫 정류장부터 하루 전체가 60분 밀림)
#   transit15: 대중교통 구간마다 +15분
#   wait40   : 맛집(food) 정류장 체류 +40분 대기, 이후 정류장으로 40분 누적
#   taxi2x   : 택시 구간 요금 ×2.0 (심야·우천 할증)
# 생존율 = 100 − 30×영업조건 충돌 − 20×우천 야외 노출 − 15×예산 초과 − 10×총 이동 180분 이상 − 5×피크타임 위험(최대 6곳)
#   · 예산 초과 = 1인 예상 지출 + 1인 교통비 > 1인 예산
#   · 피크타임 위험 = 원래 계획 시각 또는 지연 시각이 피크타임과 겹치는 정류장 (지연으로 경고가 사라지지 않게 합집합)
CHAOS_KEYS = ["rain", "late60", "transit15", "wait40", "taxi2x"]
CHAOS_LABEL = {"rain": "갑작스러운 비", "late60": "60분 늦잠", "transit15": "지하철 15분 지연", "wait40": "웨이팅 40분", "taxi2x": "택시비 2배"}
CHAOS_PRESETS = [
    {"key": "monsoon", "label": "장마+지연의 날", "emoji": "☔", "chaos": ["rain", "transit15", "taxi2x"]},
    {"key": "sleepy", "label": "늦잠+웨이팅 최악", "emoji": "😴", "chaos": ["late60", "wait40"]},
    {"key": "calm", "label": "맑고 여유로운 날", "emoji": "✨", "chaos": []},
]
OUTDOOR_EXCLUDE = {"seongsu-s-realworld"}  # 관광 명소 중 실내 시설(복합문화공간)


def is_outdoor(p: dict) -> bool:
    return p["type"] == "spot" and p["id"] not in OUTDOOR_EXCLUDE


def chaos_from_str(s) -> dict:
    on = set((s or "").split(","))
    return {k: True for k in CHAOS_KEYS if k in on}


def chaos_to_str(chaos: dict) -> str:
    return ",".join(k for k in CHAOS_KEYS if chaos.get(k))


def _leg_chaos(a, b, chaos: dict) -> dict:
    base = leg(a, b)
    mode, mins, cost = base["mode"], base["min"], base["cost"]
    d, km = base["d"], base["km"]
    if chaos.get("rain"):
        if base["mode"] == "walk":
            mins = max(1, math.ceil(base["min"] * 1.25))
        if base["mode"] == "walk" and d > 0.75:
            mode = "transit"
            mins = math.ceil(CFG["transitFixed"] + km / CFG["transitSpeed"] * 60)
            cost = CFG["transitFareShort"] if d <= CFG["transitLongKm"] else CFG["transitFareLong"]
        if base["mode"] == "transit" and d > 8.0:
            mode = "taxi"
            mins = math.ceil(CFG["taxiFixed"] + km / CFG["taxiSpeed"] * 60)
            cost = round100(CFG["taxiBase"] + max(0.0, km - CFG["taxiBaseKm"]) * CFG["taxiPerKm"])
    if chaos.get("transit15") and mode == "transit":
        mins += 15
    if chaos.get("taxi2x") and mode == "taxi":
        cost *= 2
    return {"mode": mode, "km": km, "min": mins, "cost": cost, "d": d, "baseMode": base["mode"], "baseMin": base["min"], "baseCost": base["cost"]}


def _peak_risk(base_cond: dict, chaos_cond: dict) -> bool:
    return bool(base_cond["soft"] or any(x.get("code") == "peak" for x in chaos_cond["soft"]))


def evaluate_chaos(model: "Model", area_id, days, party, budget, criterion, stop_ids, chaos: dict) -> dict:
    """돌발 변수를 적용한 코스 평가. base(평온한 날) 대비 도착 시각·추가비·붕괴를 함께 담는다."""
    chaos = chaos or {}
    area = model.areas[area_id]
    center = area["center"]
    slots = SLOTS[days]
    prev = None
    prev_depart_base = None
    cur_day = None
    shift = 0
    stops = []
    tot = {"km": 0.0, "min": 0, "transit": 0, "perPerson": 0.0, "hard": 0, "soft": 0, "exposed": 0,
           "broken": 0, "peakRisk": 0, "extraCost": 0, "baseTransit": 0, "baseMin": 0,
           "out": 0, "walkLegs": 0, "transitLegs": 0, "taxiLegs": 0}
    for slot, pid in zip(slots, stop_ids):
        new_day = slot["day"] != cur_day
        cur_day = slot["day"]
        if new_day:
            shift = 0
            if chaos.get("late60") and slot["day"] == 1:
                shift += 60
        p = model.places[pid]
        prev_p = prev if prev else center
        lbase = leg(prev_p, p)
        l = _leg_chaos(prev_p, p, chaos)
        window = tmin(slot["earliest"])
        base_arrive = window if (prev is None or new_day) else max(window, prev_depart_base + lbase["min"])
        arrive = base_arrive + shift
        shift += max(0, l["min"] - lbase["min"])
        extra_dur = 40 if (chaos.get("wait40") and p["type"] == "food") else 0
        if extra_dur:
            shift += extra_dur
        dur = slot["dur"] + extra_dur
        depart = arrive + dur
        base_cond = check_cond(p, base_arrive, slot["dur"])
        cond = check_cond(p, arrive, dur)
        if extra_dur:
            cond["soft"] = list(cond["soft"]) + [{"code": "wait", "text": "웨이팅 40분 반영 · 체류 " + str(dur) + "분"}]
        price = model.slot_price(p, party)
        exposed = bool(chaos.get("rain") and is_outdoor(p))
        broken = bool(cond["hard"])
        peak_risk = _peak_risk(base_cond, cond)
        tot["km"] += l["km"]; tot["min"] += l["min"]; tot["transit"] += l["cost"]; tot["perPerson"] += price
        tot["baseTransit"] += lbase["cost"]; tot["baseMin"] += lbase["min"]
        tot["hard"] += len(cond["hard"]); tot["soft"] += len(cond["soft"])
        tot["exposed"] += 1 if exposed else 0
        tot["broken"] += 1 if broken else 0
        tot["peakRisk"] += 1 if peak_risk else 0
        if l["mode"] == "walk":
            tot["walkLegs"] += 1
        elif l["mode"] == "transit":
            tot["transitLegs"] += 1
        else:
            tot["taxiLegs"] += 1
        dist_c = haversine(center["lat"], center["lng"], p["lat"], p["lng"])
        if dist_c > CFG["outOfAreaKm"]:
            tot["out"] += 1
        stops.append({
            "slot": slot, "place": p, "leg": l,
            "arrive": arrive, "depart": depart, "arriveText": hhmm(arrive), "departText": hhmm(depart),
            "baseArrive": base_arrive, "baseDepart": base_arrive + slot["dur"],
            "delay": arrive - base_arrive, "shift": shift, "dur": dur, "extraDur": extra_dur,
            "cond": cond, "baseCond": base_cond, "peakRisk": peak_risk,
            "price": price, "exposed": exposed, "broken": broken,
            "fromCenterKm": round(haversine(center["lat"], center["lng"], p["lat"], p["lng"]), 2),
            "outOfArea": haversine(center["lat"], center["lng"], p["lat"], p["lng"]) > CFG["outOfAreaKm"],
            "isFirst": prev is None,
            "modeChanged": l["mode"] != lbase["mode"],
        })
        prev = p
        prev_depart_base = base_arrive + slot["dur"]
    per_person = int(round(tot["perPerson"]))
    tot["km"] = round(tot["km"], 2)
    tot["transit"] = int(tot["transit"])
    tot["baseTransit"] = int(tot["baseTransit"])
    tot["extraCost"] = tot["transit"] - tot["baseTransit"]
    tot["perPerson"] = per_person
    tot["partyTotal"] = per_person * party
    tot["totalSpend"] = per_person + tot["transit"]
    tot["overBudget"] = tot["perPerson"] - budget
    tot["overBudgetWithTransit"] = tot["totalSpend"] - budget
    tot["longMove"] = tot["min"] >= 180
    tot["delay"] = max((s["delay"] for s in stops), default=0)
    tot["survival"] = survival_score(tot)
    return {"areaId": area_id, "days": days, "party": party, "budget": budget, "criterion": criterion,
            "stops": stops, "total": tot, "chaos": {k: True for k in CHAOS_KEYS if chaos.get(k)}}


def survival_score(tot: dict) -> int:
    score = (100 - 30 * tot["hard"] - 20 * tot["exposed"]
             - (15 if tot["overBudgetWithTransit"] > 0 else 0)
             - (10 if tot["longMove"] else 0)
             - 5 * min(6, tot["peakRisk"]))
    return max(0, min(100, score))


def plan_b(model: "Model", area_id, days, party, budget, criterion, stop_ids, chaos: dict) -> dict:
    """플랜B 자동 적용 — 붕괴(영업조건 충돌)·우천 노출 정류장을 같은 권역의 실내·영업 가능 후보로 교체."""
    chaos = chaos or {}
    area = model.areas[area_id]
    cur = list(stop_ids)
    ev = evaluate_chaos(model, area_id, days, party, budget, criterion, cur, chaos)
    replaced = []
    for _ in range(len(SLOTS[days])):
        changed = False
        for i, s in enumerate(ev["stops"]):
            if not (s["broken"] or s["exposed"]):
                continue
            slot = s["slot"]
            used = {pid for j, pid in enumerate(cur) if j != i}
            groups = [[slot["type"]]]
            if slot["type"] == "spot":
                groups.append(["cafe", "food"])
            best = None
            for group in groups:
                for pt in group:
                    for pid in area["pools"][pt]:
                        if pid in used or pid == cur[i]:
                            continue
                        cand = list(cur)
                        cand[i] = pid
                        ce = evaluate_chaos(model, area_id, days, party, budget, criterion, cand, chaos)
                        cs = ce["stops"][i]
                        if cs["broken"] or cs["exposed"]:
                            continue
                        key = (ce["total"]["survival"], -model.ai_pct(model.places[pid]), -ce["total"]["min"])
                        if best is None or key > best[0]:
                            best = (key, pid, ce)
                if best:
                    break
            if best:
                old = cur[i]
                cur[i] = best[1]
                ev = best[2]
                replaced.append({"slot": slot["key"], "label": slot["label"], "from": old, "to": best[1],
                                 "fromName": model.places[old]["name"], "toName": model.places[best[1]]["name"]})
                changed = True
        if not changed:
            break
    return {"ids": cur, "eval": ev, "replaced": replaced}


def worst_day_ranking(model: "Model", party=2) -> list:
    """5개 권역 × 2일정 10개 ‘AI 최다 추천’ 코스의 최악의 날(돌발 변수 5개 전부) 내구성 순위."""
    chaos = {k: True for k in CHAOS_KEYS}
    rows = []
    for days, budget in ((1, 100000), (2, 200000)):
        for a in model.data["areas"]:
            base = model.build(a["id"], days, party, budget, "ai", {})
            ids = [s["place"]["id"] for s in base["stops"]]
            ev = evaluate_chaos(model, a["id"], days, party, budget, "ai", ids, chaos)
            pb = plan_b(model, a["id"], days, party, budget, "ai", ids, chaos)
            calm = evaluate_chaos(model, a["id"], days, party, budget, "ai", ids, {})
            rows.append({"areaId": a["id"], "area": a["name"], "short": a["short"], "days": days,
                         "label": "당일치기" if days == 1 else "1박 2일",
                         "calm": calm["total"]["survival"], "survival": ev["total"]["survival"],
                         "hard": ev["total"]["hard"], "exposed": ev["total"]["exposed"],
                         "delay": ev["total"]["delay"], "extraCost": ev["total"]["extraCost"],
                         "planB": pb["eval"]["total"]["survival"], "replaced": len(pb["replaced"]),
                         "ids": ids, "worstStop": next(({"slot": s["slot"]["key"], "name": s["place"]["name"],
                                                         "arrive": s["arriveText"], "hard": [h["text"] for h in s["cond"]["hard"]],
                                                         "exposed": s["exposed"]} for s in ev["stops"] if s["broken"] or s["exposed"]), None)})
    rows.sort(key=lambda r: (r["survival"], r["planB"], r["area"], r["days"]))
    for i, r in enumerate(rows):
        r["rank"] = i + 1
    return rows


def load_model(path) -> Model:
    return Model(json.loads(open(path, encoding="utf-8").read()))
