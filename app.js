/* AI 코스 파탄 시뮬레이터 — 꽃한소담 (v9.4)
 * GenRank.com 순위(2026-12-27 에디션) + OpenStreetMap 좌표를 엮어
 * 주말 코스 타임라인·이동·예상 지출·영업 조건 충돌을 계산한다.
 * scripts/course_core.py 와 같은 산식(거리·이동·영업조건)을 쓴다.
 */
(function () {
  'use strict';

  var D = window.COURSE_DATA;
  if (!D) return;

  // ─────────────────────────── GenRank.com API v2 연동 설정 ───────────────────────────
  // GenRank.com API v2 문서(published at https://www.genrank.com/api/v2/docs.md):
  //   - 모든 경로에 Authorization: Bearer <key> 필요
  //   - CORS 헤더를 보내지 않아 브라우저가 직접 호출할 수 없고, 키를 페이지에 넣으면 공개된다 → 서버 호출 전용
  //   - 한국어 지수는 매주 일요일 00:00 KST 에디션. /runs?language=ko 로 completed 확인 후
  //     /categories/{key}/rankings?language=ko 를 다시 읽는다.
  // 그래서 키는 GitHub Actions 시크릿(서버)에만 두고, 이 파일은 (1) 브라우저에서 실제 API 엔드포인트
  // 호출을 시도해 보고(CORS·401 이면 즉시 폴백) (2) 서버 주간 작업이 갱신한 같은 출처 스냅샷을 캐시 없이
  // 다시 읽어 새 에디션 여부를 확인하며, 느린 응답(1.5초+)·오류·빈 결과를 화면에 알리고 다시 시도를 제공한다.
  var GENRANK_API_BASE = 'https://www.genrank.com/api/v2';
  var GENRANK_API_DOCS = 'https://www.genrank.com/api/v2/docs.md';
  var API_TIMEOUT_MS = 8000;
  var API_SLOW_MS = 1500;
  var API_STATUS_URL = 'data/genrank_api_status.json';

  // ─────────────────────────── 설정 (course_core.py 와 동일) ───────────────────────────
  var CFG = {
    walkMax: 1.25, roadFactor: 1.28, walkSpeed: 4.3,
    transitFixed: 8, transitSpeed: 20, transitFareShort: 1500, transitFareLong: 2000, transitLongKm: 6.0,
    taxiFixed: 5, taxiSpeed: 40, taxiBase: 4800, taxiBaseKm: 1.6, taxiPerKm: 900,
    outOfAreaKm: 6.0
  };

  var SLOTS = {
    1: [
      { key: 'cafe1', type: 'cafe', label: '오전 카페', earliest: '10:30', dur: 60, day: 1 },
      { key: 'food1', type: 'food', label: '점심', earliest: '12:30', dur: 80, day: 1 },
      { key: 'spot1', type: 'spot', label: '오후 산책', earliest: '14:30', dur: 90, day: 1 },
      { key: 'cafe2', type: 'cafe', label: '오후 카페', earliest: '16:30', dur: 50, day: 1 },
      { key: 'food2', type: 'food', label: '저녁', earliest: '18:00', dur: 80, day: 1 }
    ],
    2: [
      { key: 'cafe1', type: 'cafe', label: '1일차 · 오전 카페', earliest: '10:30', dur: 60, day: 1 },
      { key: 'food1', type: 'food', label: '1일차 · 점심', earliest: '12:30', dur: 80, day: 1 },
      { key: 'spot1', type: 'spot', label: '1일차 · 오후 산책', earliest: '14:30', dur: 90, day: 1 },
      { key: 'stay', type: 'stay', label: '1일차 · 숙소 체크인', earliest: '16:30', dur: 30, day: 1 },
      { key: 'food2', type: 'food', label: '1일차 · 저녁', earliest: '18:30', dur: 80, day: 1 },
      { key: 'cafe2', type: 'cafe', label: '2일차 · 오전 카페', earliest: '09:30', dur: 60, day: 2 },
      { key: 'spot2', type: 'spot', label: '2일차 · 오전 산책', earliest: '11:00', dur: 60, day: 2 },
      { key: 'food3', type: 'food', label: '2일차 · 점심', earliest: '12:30', dur: 80, day: 2 }
    ]
  };

  var TYPE_LABEL = { cafe: '카페', food: '맛집', spot: '명소', stay: '숙소' };
  var CRITERIA = [['ai', 'AI 최다 추천'], ['route', '동선 최단'], ['value', '가성비']];
  var BUDGETS = [50000, 100000, 200000, 300000];
  var PARTIES = [1, 2, 4];
  var CRIT_LABEL = { ai: 'AI 최다 추천', route: '동선 최단', value: '가성비' };
  var MODE_LABEL = { walk: '도보', transit: '대중교통', taxi: '택시' };
  var MODE_ICON = {
    walk: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="13" cy="4.5" r="1.8"/><path d="M10 21l2.2-5.6L9.6 13l1.4-5 2.4 2.2 2.8.9"/><path d="M11 13l-2.4 3L7 21"/><path d="M13.6 9.2l2.4 3.4 2.4 1"/></svg>',
    transit: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="3.5" width="14" height="13" rx="2.5"/><path d="M5 10.5h14"/><circle cx="8.5" cy="14" r="0.9"/><circle cx="15.5" cy="14" r="0.9"/><path d="M8 20l1.5-3.5M16 20l-1.5-3.5"/></svg>',
    taxi: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 16.5v-4l2-4.5h12l2 4.5v4"/><path d="M4 12.5h16"/><circle cx="7.5" cy="16.5" r="1.5"/><circle cx="16.5" cy="16.5" r="1.5"/><path d="M9.5 8V6.2h5V8"/></svg>'
  };
  var ICON = {
    route: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 19.5a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5z"/><path d="M18 9.5a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5z"/><path d="M6 14.5V9a3 3 0 0 1 3-3h2M18 9.5V15a3 3 0 0 1-3 3h-2"/></svg>',
    warn: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4l9 15.5H3L12 4z"/><path d="M12 10v4.5"/><circle cx="12" cy="17.2" r="0.7"/></svg>',
    check: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4.5 12.5l4.5 4.5L19.5 6.5"/></svg>',
    cal: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/></svg>',
    link: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1.2 1.2"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1.2-1.2"/></svg>',
    save: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 4h12v16l-6-4-6 4V4z"/></svg>',
    swap: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h14l-3.5-3.5M20 16H6l3.5 3.5"/></svg>'
  };

  // ─────────────────────────── 유틸 ───────────────────────────
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function tmin(h) { var a = h.split(':'); return parseInt(a[0], 10) * 60 + parseInt(a[1], 10); }
  function hhmm(m) { m = Math.round(m); var h = Math.floor(m / 60), mi = m % 60; return (h < 10 ? '0' : '') + h + ':' + (mi < 10 ? '0' : '') + mi; }
  function fmtWon(n) { return Math.round(n).toLocaleString('en-US') + '원'; }
  function fmtKm(x) { return (Math.round(x * 10) / 10).toFixed(1) + 'km'; }
  function rad(d) { return d * Math.PI / 180; }
  function haversine(a, b) {
    var R = 6371, p1 = rad(a.lat), p2 = rad(b.lat), dp = rad(b.lat - a.lat), dl = rad(b.lng - a.lng);
    var x = Math.sin(dp / 2) * Math.sin(dp / 2) + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) * Math.sin(dl / 2);
    return 2 * R * Math.asin(Math.sqrt(x));
  }
  function round100(x) { return Math.round(x / 100) * 100; }
  function leg(a, b) {
    var d = haversine(a, b), km = Math.round(d * CFG.roadFactor * 100) / 100;
    if (d <= CFG.walkMax) {
      return { mode: 'walk', km: km, min: Math.max(1, Math.ceil(km / CFG.walkSpeed * 60)), cost: 0, d: Math.round(d * 100) / 100 };
    }
    if (d <= 12) {
      return { mode: 'transit', km: km, min: Math.ceil(CFG.transitFixed + km / CFG.transitSpeed * 60), cost: d <= CFG.transitLongKm ? CFG.transitFareShort : CFG.transitFareLong, d: Math.round(d * 100) / 100 };
    }
    return { mode: 'taxi', km: km, min: Math.ceil(CFG.taxiFixed + km / CFG.taxiSpeed * 60), cost: round100(CFG.taxiBase + Math.max(0, km - CFG.taxiBaseKm) * CFG.taxiPerKm), d: Math.round(d * 100) / 100 };
  }
  function legText(l) {
    if (l.mode === 'walk') return '도보 ' + l.min + '분 · ' + l.km.toFixed(1) + 'km';
    return MODE_LABEL[l.mode] + ' ' + l.min + '분 · ' + fmtWon(l.cost) + ' · ' + l.km.toFixed(1) + 'km';
  }
  function overlap(a0, a1, b0, b1) { return a0 < b1 && a1 > b0; }

  function checkCond(place, arrive, dur) {
    var h = place.hours, hard = [], soft = [];
    if (h.src === 'always') return { ok: true, hard: hard, soft: soft };
    var close = h.close === '24:00' ? 24 * 60 : tmin(h.close), open = tmin(h.open), end = arrive + dur;
    if (place.type === 'stay') {
      var cin = tmin(place.stay.checkin);
      if (arrive < cin) hard.push({ code: 'checkin', wait: cin - arrive, text: '체크인 ' + place.stay.checkin + ' 이전 도착 · ' + (cin - arrive) + '분 대기' });
      return { ok: !hard.length, hard: hard, soft: soft };
    }
    if (arrive < open) {
      hard.push({ code: 'open', wait: open - arrive, text: h.open + ' 오픈 전 도착 · ' + (open - arrive) + '분 대기' });
    } else if (end > close) {
      hard.push({ code: 'close', wait: 0, text: h.close + ' 마감 · ' + (end - close) + '분 초과' });
    } else if (h.break) {
      var b0 = tmin(h.break[0]), b1 = tmin(h.break[1]);
      if (overlap(arrive, end, b0, b1)) hard.push({ code: 'break', wait: b1 - arrive, text: '브레이크타임 ' + h.break[0] + '–' + h.break[1] + '에 걸림 · ' + (b1 - arrive) + '분 대기' });
    }
    if (h.peak) {
      for (var i = 0; i < h.peak.length; i++) {
        var p0 = h.peak[i][0], p1 = h.peak[i][1];
        if (overlap(arrive, end, tmin(p0), tmin(p1))) soft.push({ code: 'peak', text: '피크타임 ' + p0 + '–' + p1 + ' 겹침' });
      }
    }
    return { ok: !hard.length, hard: hard, soft: soft };
  }

  // ─────────────────────────── 모델 ───────────────────────────
  var PL = {}, AR = {};
  D.places.forEach(function (p) { PL[p.id] = p; });
  D.areas.forEach(function (a) { AR[a.id] = a; });

  function aiPct(p) { return p.gr.rank / p.gr.total; }
  function slotPrice(p, party) {
    if (p.type === 'stay') { var rooms = Math.ceil(party / 2); return p.price * rooms / party; }
    return p.price;
  }

  function build(areaId, days, party, budget, criterion, overrides) {
    overrides = overrides || {};
    var area = AR[areaId], center = area.center, slots = SLOTS[days];
    var used = {}, chosen = [], prev = null, prevDepart = null, curDay = null;
    for (var i = 0; i < slots.length; i++) {
      var slot = slots[i], newDay = slot.day !== curDay;
      curDay = slot.day;
      var pool = area.pools[slot.type].filter(function (id) { return !used[id]; }).map(function (id) { return PL[id]; });
      var feas = [], info = {};
      for (var j = 0; j < pool.length; j++) {
        var c = pool[j], l = leg(prev || center, c), win = tmin(slot.earliest);
        var est = (prev === null || newDay) ? win : Math.max(win, prevDepart + l.min);
        var cond = checkCond(c, est, slot.dur);
        info[c.id] = { leg: l, est: est, cond: cond };
        if (cond.ok) feas.push(c);
      }
      var pick = null;
      if (overrides[slot.key] && pool.some(function (c) { return c.id === overrides[slot.key]; })) {
        pick = PL[overrides[slot.key]];
      } else {
        var cands = (feas.length ? feas : pool).slice();
        if (criterion === 'ai') {
          cands.sort(function (a, b) { return aiPct(a) - aiPct(b) || info[a.id].leg.min - info[b.id].leg.min; });
        } else if (criterion === 'route') {
          cands.sort(function (a, b) { return info[a.id].leg.min - info[b.id].leg.min || info[a.id].leg.km - info[b.id].leg.km || aiPct(a) - aiPct(b); });
        } else {
          cands.sort(function (a, b) { return (slotPrice(a, party) + info[a.id].leg.cost) - (slotPrice(b, party) + info[b.id].leg.cost) || aiPct(a) - aiPct(b); });
        }
        pick = cands[0];
      }
      used[pick.id] = true;
      chosen.push(pick.id);
      prev = pick;
      prevDepart = info[pick.id].est + slot.dur;
    }
    return evaluate(areaId, days, party, budget, criterion, chosen);
  }

  function evaluate(areaId, days, party, budget, criterion, stopIds) {
    var area = AR[areaId], center = area.center, slots = SLOTS[days];
    var prev = null, prevDepart = null, curDay = null, stops = [];
    var total = { km: 0, min: 0, transit: 0, perPerson: 0, partyTotal: 0, overBudget: 0, hard: 0, soft: 0, out: 0, walkLegs: 0, transitLegs: 0, taxiLegs: 0 };
    for (var i = 0; i < slots.length; i++) {
      var slot = slots[i], newDay = slot.day !== curDay;
      curDay = slot.day;
      var p = PL[stopIds[i]], l = leg(prev || center, p), win = tmin(slot.earliest);
      var arrive = (prev === null || newDay) ? win : Math.max(win, prevDepart + l.min);
      var depart = arrive + slot.dur;
      var cond = checkCond(p, arrive, slot.dur);
      var price = slotPrice(p, party);
      var dc = haversine(center, p);
      total.km += l.km; total.min += l.min; total.transit += l.cost; total.perPerson += price;
      total.hard += cond.hard.length; total.soft += cond.soft.length;
      if (l.mode === 'walk') total.walkLegs++; else if (l.mode === 'transit') total.transitLegs++; else total.taxiLegs++;
      var out = dc > CFG.outOfAreaKm;
      if (out) total.out++;
      stops.push({
        slot: slot, place: p, leg: l, arrive: arrive, depart: depart,
        arriveText: hhmm(arrive), departText: hhmm(depart),
        cond: cond, price: price, fromCenterKm: Math.round(dc * 100) / 100, outOfArea: out, isFirst: prev === null
      });
      prev = p; prevDepart = depart;
    }
    total.km = Math.round(total.km * 100) / 100;
    total.perPerson = Math.round(total.perPerson);
    total.partyTotal = total.perPerson * party;
    total.overBudget = total.perPerson - budget;
    return { areaId: areaId, days: days, party: party, budget: budget, criterion: criterion, stops: stops, total: total };
  }

  function naiveAi(areaId, days, party, budget) {
    var area = AR[areaId], slots = SLOTS[days], used = {}, ids = [];
    for (var i = 0; i < slots.length; i++) {
      var pool = area.pools[slots[i].type].filter(function (id) { return !used[id]; }).map(function (id) { return PL[id]; });
      pool.sort(function (a, b) { return aiPct(a) - aiPct(b); });
      ids.push(pool[0].id); used[pool[0].id] = true;
    }
    return evaluate(areaId, days, party, budget, 'naive', ids);
  }

  // ─────────────────────────── v9.4 돌발 변수 스트레스 테스트 (course_core.py 미러) ───────────────────────────
  // rain     : 야외 정류장 노출 + 도보 시간 ×1.25 + 도보 한계 1.25→0.75km · 대중교통→택시 전환 12→8km
  // late60   : 1일차 출발 +60분 (첫 정류장부터 하루 전체가 60분 밀림)
  // transit15: 대중교통 구간 +15분
  // wait40   : 맛집(food) 체류 +40분, 이후 정류장 40분 누적
  // taxi2x   : 택시 구간 요금 ×2.0
  // 생존율 = 100 − 30×영업충돌 − 20×우천 야외 노출 − 15×예산 초과 − 10×총 이동 180분 이상 − 5×피크타임 위험(최대 6곳)
  var CHAOS_KEYS = ['rain', 'late60', 'transit15', 'wait40', 'taxi2x'];
  var CHAOS_META = {
    rain: { label: '갑작스러운 비', emoji: '🌧️', desc: '야외 정류장 노출 · 도보 ×1.25 · 실내 대체 후보' },
    late60: { label: '60분 늦잠', emoji: '⏰', desc: '1일차 출발 +60분, 뒤 정류장 도미노' },
    transit15: { label: '지하철 15분 지연', emoji: '🚇', desc: '대중교통 구간마다 +15분' },
    wait40: { label: '웨이팅 40분', emoji: '🍜', desc: '맛집 체류 +40분, 다음 정류장 연쇄 밀림' },
    taxi2x: { label: '택시비 2배 (심야·우천 할증)', emoji: '💸', desc: '택시 구간 요금 ×2.0 → 예산 판정' }
  };
  var CHAOS_PRESETS = [
    { key: 'monsoon', label: '장마+지연의 날', emoji: '☔', chaos: ['rain', 'transit15', 'taxi2x'] },
    { key: 'sleepy', label: '늦잠+웨이팅 최악', emoji: '😴', chaos: ['late60', 'wait40'] },
    { key: 'calm', label: '맑고 여유로운 날', emoji: '✨', chaos: [] }
  ];

  function chaosToStr(ch) {
    return CHAOS_KEYS.filter(function (k) { return ch && ch[k]; }).join(',');
  }
  function chaosFromStr(str) {
    var on = String(str || '').split(','), out = {};
    CHAOS_KEYS.forEach(function (k) { if (on.indexOf(k) >= 0) out[k] = true; });
    return out;
  }
  function isOutdoor(p) { return p.type === 'spot' && p.id !== 'seongsu-s-realworld'; }

  function legChaos(a, b, chaos) {
    var base = leg(a, b);
    var mode = base.mode, mins = base.min, cost = base.cost, d = base.d, km = base.km;
    if (chaos.rain) {
      if (base.mode === 'walk') mins = Math.max(1, Math.ceil(base.min * 1.25));
      if (base.mode === 'walk' && d > 0.75) {
        mode = 'transit';
        mins = Math.ceil(CFG.transitFixed + km / CFG.transitSpeed * 60);
        cost = d <= CFG.transitLongKm ? CFG.transitFareShort : CFG.transitFareLong;
      }
      if (base.mode === 'transit' && d > 8.0) {
        mode = 'taxi';
        mins = Math.ceil(CFG.taxiFixed + km / CFG.taxiSpeed * 60);
        cost = round100(CFG.taxiBase + Math.max(0, km - CFG.taxiBaseKm) * CFG.taxiPerKm);
      }
    }
    if (chaos.transit15 && mode === 'transit') mins += 15;
    if (chaos.taxi2x && mode === 'taxi') cost *= 2;
    return { mode: mode, km: km, min: mins, cost: cost, d: d, baseMode: base.mode, baseMin: base.min, baseCost: base.cost };
  }

  function survivalScore(t) {
    var s = 100 - 30 * t.hard - 20 * t.exposed
      - (t.overBudgetWithTransit > 0 ? 15 : 0)
      - (t.longMove ? 10 : 0)
      - 5 * Math.min(6, t.peakRisk);
    return Math.max(0, Math.min(100, s));
  }

  function evaluateChaos(areaId, days, party, budget, criterion, stopIds, chaos) {
    chaos = chaos || {};
    var area = AR[areaId], center = area.center, slots = SLOTS[days];
    var prev = null, prevDepartBase = null, curDay = null, shift = 0, stops = [];
    var tot = { km: 0, min: 0, transit: 0, perPerson: 0, hard: 0, soft: 0, exposed: 0, broken: 0, peakRisk: 0,
      extraCost: 0, baseTransit: 0, baseMin: 0, out: 0, walkLegs: 0, transitLegs: 0, taxiLegs: 0 };
    for (var i = 0; i < slots.length; i++) {
      var slot = slots[i], newDay = slot.day !== curDay; curDay = slot.day;
      if (newDay) {
        shift = 0;
        if (chaos.late60 && slot.day === 1) shift += 60;
      }
      var p = PL[stopIds[i]], prevP = prev || center;
      var lbase = leg(prevP, p), l = legChaos(prevP, p, chaos);
      var win = tmin(slot.earliest);
      var baseArrive = (prev === null || newDay) ? win : Math.max(win, prevDepartBase + lbase.min);
      var arrive = baseArrive + shift;
      shift += Math.max(0, l.min - lbase.min);
      var extraDur = (chaos.wait40 && p.type === 'food') ? 40 : 0;
      if (extraDur) shift += extraDur;
      var dur = slot.dur + extraDur, depart = arrive + dur;
      var baseCond = checkCond(p, baseArrive, slot.dur);
      var cond = checkCond(p, arrive, dur);
      if (extraDur) cond.soft = cond.soft.concat([{ code: 'wait', text: '웨이팅 40분 반영 · 체류 ' + dur + '분' }]);
      var price = slotPrice(p, party);
      var exposed = !!(chaos.rain && isOutdoor(p)), broken = cond.hard.length > 0;
      var chaosPeak = cond.soft.some(function (x) { return x.code === 'peak'; });
      var peakRisk = baseCond.soft.length > 0 || chaosPeak;
      var dc = haversine(center, p), out = dc > CFG.outOfAreaKm;
      tot.km += l.km; tot.min += l.min; tot.transit += l.cost; tot.perPerson += price;
      tot.baseTransit += lbase.cost; tot.baseMin += lbase.min;
      tot.hard += cond.hard.length; tot.soft += cond.soft.length;
      if (exposed) tot.exposed++;
      if (broken) tot.broken++;
      if (peakRisk) tot.peakRisk++;
      if (out) tot.out++;
      if (l.mode === 'walk') tot.walkLegs++; else if (l.mode === 'transit') tot.transitLegs++; else tot.taxiLegs++;
      stops.push({
        slot: slot, place: p, leg: l, arrive: arrive, depart: depart, arriveText: hhmm(arrive), departText: hhmm(depart),
        baseArrive: baseArrive, baseDepart: baseArrive + slot.dur, delay: arrive - baseArrive, shift: shift,
        dur: dur, extraDur: extraDur, cond: cond, baseCond: baseCond, peakRisk: peakRisk, price: price,
        exposed: exposed, broken: broken, fromCenterKm: Math.round(dc * 100) / 100, outOfArea: out,
        isFirst: prev === null, modeChanged: l.mode !== lbase.mode
      });
      prev = p; prevDepartBase = baseArrive + slot.dur;
    }
    tot.km = Math.round(tot.km * 100) / 100;
    tot.transit = Math.round(tot.transit); tot.baseTransit = Math.round(tot.baseTransit);
    tot.perPerson = Math.round(tot.perPerson);
    tot.partyTotal = tot.perPerson * party;
    tot.extraCost = tot.transit - tot.baseTransit;
    tot.totalSpend = tot.perPerson + tot.transit;
    tot.overBudget = tot.perPerson - budget;
    tot.overBudgetWithTransit = tot.totalSpend - budget;
    tot.longMove = tot.min >= 180;
    tot.modes = (tot.walkLegs ? '도보 ' + tot.walkLegs : '') + (tot.transitLegs ? (tot.walkLegs ? ' · ' : '') + '대중교통 ' + tot.transitLegs : '') + (tot.taxiLegs ? ((tot.walkLegs || tot.transitLegs) ? ' · ' : '') + '택시 ' + tot.taxiLegs : '');
    var maxDelay = 0;
    stops.forEach(function (s) { if (s.delay > maxDelay) maxDelay = s.delay; });
    tot.delay = maxDelay;
    tot.survival = survivalScore(tot);
    return { areaId: areaId, days: days, party: party, budget: budget, criterion: criterion, stops: stops, total: tot, chaos: chaos };
  }

  function planB(areaId, days, party, budget, criterion, stopIds, chaos) {
    chaos = chaos || {};
    var area = AR[areaId], cur = stopIds.slice();
    var ev = evaluateChaos(areaId, days, party, budget, criterion, cur, chaos);
    var replaced = [];
    var slots = SLOTS[days];
    for (var pass = 0; pass < slots.length; pass++) {
      var changed = false;
      for (var i = 0; i < ev.stops.length; i++) {
        var s = ev.stops[i];
        if (!(s.broken || s.exposed)) continue;
        var slot = s.slot, used = {};
        cur.forEach(function (pid, j) { if (j !== i) used[pid] = true; });
        var groups = [[slot.type]];
        if (slot.type === 'spot') groups.push(['cafe', 'food']);
        var best = null;
        for (var g = 0; g < groups.length && !best; g++) {
          for (var gi = 0; gi < groups[g].length; gi++) {
            var pool = area.pools[groups[g][gi]];
            for (var pi = 0; pi < pool.length; pi++) {
              var pid = pool[pi];
              if (used[pid] || pid === cur[i]) continue;
              var cand = cur.slice(); cand[i] = pid;
              var ce = evaluateChaos(areaId, days, party, budget, criterion, cand, chaos);
              var cs = ce.stops[i];
              if (cs.broken || cs.exposed) continue;
              var key = [ce.total.survival, -aiPct(PL[pid]), -ce.total.min];
              if (!best || key[0] > best.key[0] || (key[0] === best.key[0] && (key[1] > best.key[1] || (key[1] === best.key[1] && key[2] > best.key[2])))) {
                best = { key: key, pid: pid, ev: ce };
              }
            }
          }
        }
        if (best) {
          var old = cur[i];
          cur[i] = best.pid; ev = best.ev;
          replaced.push({ slot: slot.key, label: slot.label, from: old, to: best.pid, fromName: PL[old].name, toName: PL[best.pid].name });
          changed = true;
        }
      }
      if (!changed) break;
    }
    return { ids: cur, eval: ev, replaced: replaced };
  }
  function worstDayRanking() {
    var chaos = {}; CHAOS_KEYS.forEach(function (k) { chaos[k] = true; });
    var rows = [];
    [[1, 100000], [2, 200000]].forEach(function (db) {
      D.areas.forEach(function (a) {
        var base = build(a.id, db[0], 2, db[1], 'ai', {});
        var ids = base.stops.map(function (s) { return s.place.id; });
        var ev = evaluateChaos(a.id, db[0], 2, db[1], 'ai', ids, chaos);
        var pb = planB(a.id, db[0], 2, db[1], 'ai', ids, chaos);
        var calm = evaluateChaos(a.id, db[0], 2, db[1], 'ai', ids, {});
        rows.push({ areaId: a.id, area: a.name, short: a.short, days: db[0], label: db[0] === 1 ? '당일치기' : '1박 2일',
          calm: calm.total.survival, survival: ev.total.survival, hard: ev.total.hard, exposed: ev.total.exposed,
          delay: ev.total.delay, extraCost: ev.total.extraCost, planB: pb.eval.total.survival, replaced: pb.replaced.length });
      });
    });
    rows.sort(function (x, y) { return x.survival - y.survival || x.planB - y.planB || (x.area < y.area ? -1 : 1) || x.days - y.days; });
    rows.forEach(function (r, i) { r.rank = i + 1; });
    return rows;
  }

  // ─────────────────────────── 상태 ───────────────────────────
  var DEFAULT_STATE = { area: 'seongsu', days: 1, party: 2, budget: 100000, criterion: 'ai', overrides: {} };
  var state = { area: DEFAULT_STATE.area, days: DEFAULT_STATE.days, party: DEFAULT_STATE.party, budget: DEFAULT_STATE.budget, criterion: DEFAULT_STATE.criterion, overrides: {} };
  var chaos = {};            // 켜진 돌발 변수 {rain:true,...}
  var planBApplied = null;   // 플랜B 적용 직후 {before, after, replaced, prevOverrides, chaosStr}
  var openSwap = null;      // 열려 있는 교체 목록의 slot key
  var lastCourse = null;
  var swapQuery = '';       // 교체 패널 후보 검색어
  var apiState = { busy: false, sim: null, liveOk: null, liveNote: null, last: null };

  function encodeState(st) {
    var idx = {}; D.places.forEach(function (p, i) { idx[p.id] = i; });
    var o = {};
    Object.keys(st.overrides || {}).forEach(function (k) { o[k] = idx[st.overrides[k]]; });
    var compact = { a: st.area, d: st.days, p: st.party, b: st.budget, c: st.criterion, o: o };
    var json = JSON.stringify(compact);
    var b64 = btoa(unescape(encodeURIComponent(json)));
    return b64.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function decodeState(str) {
    try {
      var b64 = str.replace(/-/g, '+').replace(/_/g, '/');
      while (b64.length % 4) b64 += '=';
      var compact = JSON.parse(decodeURIComponent(escape(atob(b64))));
      if (!AR[compact.a] || (compact.d !== 1 && compact.d !== 2)) return null;
      var st = { area: compact.a, days: compact.d, party: PARTIES.indexOf(compact.p) >= 0 ? compact.p : 2, budget: BUDGETS.indexOf(compact.b) >= 0 ? compact.b : 100000, criterion: CRIT_LABEL[compact.c] ? compact.c : 'ai', overrides: {} };
      Object.keys(compact.o || {}).forEach(function (k) { var p = D.places[compact.o[k]]; if (p) st.overrides[k] = p.id; });
      return st;
    } catch (e) { return null; }
  }
  function urlFor(st) {
    var base = location.origin + location.pathname;
    var u = '?c=' + encodeState(st);
    var cs = chaosToStr(chaos);
    if (cs) u += '&chaos=' + cs;
    return base + u;
  }
  function currentQuery() {
    var u = '?c=' + encodeState(state);
    var cs = chaosToStr(chaos);
    if (cs) u += '&chaos=' + cs;
    return u;
  }
  function syncUrl() {
    if (history.replaceState) history.replaceState(null, '', location.pathname + currentQuery());
  }

  // ─────────────────────────── 저장소 ───────────────────────────
  var LS_SAVED = 'wcp.v1.saved', LS_LAST = 'wcp.v1.last';
  function readSaved() { try { return JSON.parse(localStorage.getItem(LS_SAVED) || '[]'); } catch (e) { return []; } }
  function writeSaved(arr) { try { localStorage.setItem(LS_SAVED, JSON.stringify(arr)); } catch (e) {} }
  function readLast() { try { return JSON.parse(localStorage.getItem(LS_LAST) || 'null'); } catch (e) { return null; } }
  function writeLast(st) { try { localStorage.setItem(LS_LAST, JSON.stringify({ state: st, at: Date.now() })); } catch (e) {} }

  // ─────────────────────────── HTML 조각 ───────────────────────────
  function deltaChip(prev, rank) {
    if (prev == null) return '<span class="delta new">신규</span>';
    var d = prev - rank;
    if (d > 0) return '<span class="delta up" aria-label="지난주보다 ' + d + '계단 상승">▲' + d + '</span>';
    if (d < 0) return '<span class="delta down" aria-label="지난주보다 ' + (-d) + '계단 하락">▼' + (-d) + '</span>';
    return '<span class="delta flat" aria-label="지난주와 같은 순위">—</span>';
  }

  function hoursLine(p) {
    if (p.type === 'stay') return '체크인 ' + p.stay.checkin + ' · 체크아웃 ' + p.stay.checkout;
    return p.hours.label;
  }

  function flagsFor(stop) {
    var out = [], p = stop.place, cond = stop.cond;
    if (stop.outOfArea) out.push('<span class="flag flag-out">' + ICON.warn + '권역 밖 ' + stop.fromCenterKm.toFixed(1) + 'km</span>');
    if (p.hours.src === 'always') out.push('<span class="flag flag-ok">' + ICON.check + '상시 개방</span>');
    if (p.type === 'stay') {
      if (cond.hard.length) cond.hard.forEach(function (h) { out.push('<span class="flag flag-hard">' + ICON.warn + esc(h.text) + '</span>'); });
      else out.push('<span class="flag flag-ok">' + ICON.check + '체크인 ' + p.stay.checkin + ' 이후 도착 OK</span>');
    } else if (p.hours.src !== 'always') {
      if (cond.hard.length) cond.hard.forEach(function (h) { out.push('<span class="flag flag-hard">' + ICON.warn + esc(h.text) + '</span>'); });
      else out.push('<span class="flag flag-ok">' + ICON.check + '영업 OK · ' + esc(p.hours.label) + '</span>');
      cond.soft.forEach(function (s) { out.push('<span class="flag flag-soft">' + esc(s.text) + '</span>'); });
    }
    return out.join('');
  }

  function renderSlotCandidates(course, idx) {
    var stop = course.stops[idx], slot = stop.slot, area = AR[course.areaId];
    var usedElse = {};
    course.stops.forEach(function (s, i) { if (i !== idx) usedElse[s.place.id] = true; });
    var prevPlace = idx === 0 ? area.center : course.stops[idx - 1].place;
    var prevDepart = idx === 0 ? null : course.stops[idx - 1].depart;
    var prevDay = idx === 0 ? null : course.stops[idx - 1].slot.day;
    var newDay = slot.day !== prevDay;
    var poolAll = area.pools[slot.type].filter(function (id) { return !usedElse[id]; }).map(function (id) { return PL[id]; });
    var q = (swapQuery || '').trim().toLowerCase();
    var pool = q ? poolAll.filter(function (c) {
      return (c.name + ' ' + c.brand + ' ' + c.address + ' ' + c.gr.catLabel + ' ' + TYPE_LABEL[c.type]).toLowerCase().indexOf(q) >= 0;
    }) : poolAll;
    var rows = pool.map(function (c) {
      var l = leg(prevPlace, c), win = tmin(slot.earliest);
      var arrive = (idx === 0 || newDay) ? win : Math.max(win, prevDepart + l.min);
      var cond = checkCond(c, arrive, slot.dur);
      var price = slotPrice(c, course.party);
      var cur = c.id === stop.place.id;
      var diff = price - stop.price;
      var badges = [];
      if (cond.hard.length) cond.hard.forEach(function (h) { badges.push('<span class="flag flag-hard">' + ICON.warn + esc(h.text) + '</span>'); });
      else badges.push('<span class="flag flag-ok">' + ICON.check + esc(hhmm(arrive)) + ' 도착 OK</span>');
      if (c.type === 'stay') badges.push('<span class="flag flag-soft">1박 ' + fmtWon(c.price) + ' (2인 1실)</span>');
      var deltaTxt = cur ? '<span class="cand-cur">현재 정류장</span>' :
        '<span class="cand-delta ' + (diff > 0 ? 'up' : diff < 0 ? 'down' : 'flat') + '">' + (diff === 0 ? '예산 변동 없음' : (diff > 0 ? '+' : '−') + fmtWon(Math.abs(diff)) + ' (1인)') + '</span>';
      return '<li class="cand' + (cur ? ' is-cur' : '') + '">' +
        '<div class="cand-main">' +
          '<div class="cand-top"><b class="cand-name">' + esc(c.name) + '</b>' +
            '<span class="cand-rank">GenRank ' + esc(c.gr.catLabel) + ' <b>' + c.gr.rank + '위</b></span>' + deltaChip(c.gr.prev, c.gr.rank) + '</div>' +
          '<div class="cand-meta">' + esc(c.address) + ' · ' + esc(hoursLine(c)) + '</div>' +
          '<div class="cand-leg">' + MODE_ICON[l.mode] + '<span>' + esc(legText(l)) + '</span></div>' +
          '<div class="cand-flags">' + badges.join('') + '</div>' +
          '<div class="cand-links"><a class="stop-link stop-link-src" href="' + c.gr.entityUrl + '" target="_blank" rel="noopener">' + esc(c.brand) + ' GenRank 원문 보기</a>' +
            '<a class="stop-link" href="' + c.gr.url + '" target="_blank" rel="noopener">' + esc(c.gr.catLabel) + ' 순위 원문</a></div>' +
        '</div>' +
        '<div class="cand-side">' + deltaTxt +
          (cur ? '' : '<button type="button" class="btn btn-swap" data-act="pick" data-slot="' + slot.key + '" data-place="' + c.id + '">이 정류장으로</button>') +
        '</div>' +
      '</li>';
    }).join('');
    if (!rows) {
      rows = '<li class="cand-empty" id="empty-state" role="status">' +
        '<b>검색 결과 0곳</b><span>“' + esc(q) + '”에 맞는 후보가 없습니다. 다른 이름으로 찾거나 검색어를 지워 보세요.</span>' +
        '<span class="cand-empty-acts"><button type="button" class="btn btn-mini" data-act="clear_filter">검색 지우기</button>' +
        '<button type="button" class="btn btn-mini" data-act="reset_all">조건 초기화</button></span></li>';
    }
    return '<div class="swap-panel" data-swap="' + slot.key + '">' +
      '<div class="swap-head"><b>' + esc(slot.label) + ' 후보 ' + (q ? pool.length + ' / ' + poolAll.length : poolAll.length) + '곳</b>' +
      '<span>GenRank 순위·이동 거리·도착 시각의 영업조건을 함께 표시합니다.</span>' +
      (state.overrides[slot.key] ? '<button type="button" class="btn btn-text" data-act="reset_slot" data-slot="' + slot.key + '">기본 추천으로 되돌리기</button>' : '') +
      '<button type="button" class="btn btn-text" data-act="close_swap" aria-label="후보 닫기">닫기</button></div>' +
      '<div class="swap-filter-row"><label class="swap-filter-wrap"><span class="sr-only">후보 검색</span>' +
      '<input type="search" class="swap-filter" data-act="filter" data-slot="' + slot.key + '" value="' + esc(swapQuery || '') + '" placeholder="후보 검색 (이름·주소·분야)" aria-label="' + esc(slot.label) + ' 후보 검색" autocomplete="off">' +
      '</label>' + (q ? '<button type="button" class="btn btn-text" data-act="clear_filter">검색 지우기</button>' : '') + '</div>' +
      '<ul class="cand-list">' + rows + '</ul>' +
    '</div>';
  }

  function stopChaosPills(s) {
    var out = '';
    if (s.broken) s.cond.hard.forEach(function (h) { out += '<span class="chaos-pill chaos-broken">💥 파탄: ' + esc(h.text) + '</span>'; });
    if (s.exposed) out += '<span class="chaos-pill chaos-rain">🌧️ 우천 노출 — 실내 교체 권장</span>';
    return out ? '<div class="stop-chaos">' + out + '</div>' : '';
  }

  function renderTimeline(course, ev) {
    var stops = (ev && ev.stops) ? ev.stops : course.stops;
    var html = '', dayDone = {};
    for (var i = 0; i < stops.length; i++) {
      var s = stops[i];
      if (s.slot.day === 2 && !dayDone[2]) {
        dayDone[2] = true;
        html += '<li class="day-sep"><span>2일차 · 일요일</span><small>숙소에서 출발 (' + esc(stops[i - 1].place.name) + ')</small></li>';
      }
      // 이동 구간
      var legExtra = '';
      if (ev && s.leg.baseMin != null) {
        var dmin = s.leg.min - s.leg.baseMin, dcost = s.leg.cost - s.leg.baseCost, lparts = [];
        if (dmin) lparts.push((dmin > 0 ? '+' : '−') + Math.abs(dmin) + '분');
        if (dcost) lparts.push((dcost > 0 ? '+' : '−') + fmtWon(Math.abs(dcost)));
        if (lparts.length) legExtra = '<em class="leg-extra">' + esc(lparts.join(' · ')) + '</em>';
      }
      html += '<li class="leg" data-mode="' + s.leg.mode + '">' +
        '<span class="leg-line" aria-hidden="true"></span>' +
        '<span class="leg-info">' + MODE_ICON[s.leg.mode] + '<span>' + (i === 0 ? '권역 중심에서 ' : (s.slot.day !== stops[i - 1].slot.day ? '숙소에서 ' : '')) + esc(legText(s.leg)) + '</span>' + legExtra + '</span>' +
      '</li>';
      var p = s.place, gr = p.gr;
      var open = openSwap === s.slot.key;
      var domino = '';
      if (s.delay > 0) domino = '<i class="domino">원래 ' + hhmm(s.baseArrive) + '</i><span class="delay-badge">+' + s.delay + '분</span>';
      html += '<li class="stop' + (s.cond.hard.length ? ' has-hard' : '') + (s.exposed ? ' is-exposed' : '') + (open ? ' is-open' : '') + '" data-slot="' + s.slot.key + '" data-place="' + p.id + '" data-broken="' + (s.broken ? '1' : '0') + '" data-exposed="' + (s.exposed ? '1' : '0') + '" data-delay="' + (s.delay || 0) + '">' +
        '<div class="stop-time"><b>' + s.arriveText + '</b><span>– ' + s.departText + '</span><em>' + (s.dur || s.slot.dur) + '분</em>' + domino + '</div>' +
        '<div class="stop-body">' +
          '<div class="stop-head">' +
            '<span class="stop-kind kind-' + p.type + '">' + esc(s.slot.label) + '</span>' +
            '<span class="rank-chip"><a href="' + gr.url + '" target="_blank" rel="noopener">GenRank ' + esc(gr.catLabel) + ' <b>' + gr.rank + '위</b></a>' + deltaChip(gr.prev, gr.rank) + '</span>' +
          '</div>' +
          stopChaosPills(s) +
          '<h3 class="stop-name">' + esc(p.name) + '</h3>' +
          '<p class="stop-meta"><span>' + esc(p.address) + '</span><span>' + esc(hoursLine(p)) + '</span><span>' + fmtWon(s.price) + ' <small>' + esc(p.priceUnit) + '</small></span></p>' +
          (p.note ? '<p class="stop-note">' + esc(p.note) + '</p>' : '') +
          '<div class="stop-flags">' + flagsFor(s) + '</div>' +
          '<div class="stop-actions">' +
            '<button type="button" class="btn btn-swap" data-act="swap" data-slot="' + s.slot.key + '" aria-expanded="' + (open ? 'true' : 'false') + '">' + ICON.swap + '다른 후보로 교체</button>' +
            '<a class="stop-link stop-link-src" href="' + gr.entityUrl + '" target="_blank" rel="noopener">' + esc(p.brand) + ' GenRank 원문 보기</a>' +
            '<a class="stop-link" href="' + gr.url + '" target="_blank" rel="noopener">' + esc(gr.catLabel) + ' 순위 원문</a>' +
          '</div>' +
          (open ? renderSlotCandidates(course, i) : '') +
        '</div>' +
      '</li>';
    }
    if (ev) {
      html += '<li class="timeline-legend" aria-hidden="true"><span><i class="dot dot-ink"></i>정상</span><span><i class="dot dot-red"></i>💥 파탄(영업조건 충돌)</span><span><i class="dot dot-rain"></i>🌧️ 우천 야외 노출</span><span><i class="badge-sample">+55분</i>도미노 지연</span></li>';
    }
    return html;
  }

  function summarize(course, ev) {
    var t = (ev && ev.total) ? ev.total : course.total;
    var modes = [];
    if (t.walkLegs) modes.push('도보 ' + t.walkLegs);
    if (t.transitLegs) modes.push('대중교통 ' + t.transitLegs);
    if (t.taxiLegs) modes.push('택시 ' + t.taxiLegs);
    return {
      km: fmtKm(t.km), min: t.min + '분', modes: modes.join(' · ') || '이동 없음',
      transit: fmtWon(t.transit), perPerson: fmtWon(t.perPerson), partyTotal: fmtWon(t.partyTotal),
      budget: fmtWon(course.budget),
      budgetState: t.overBudget > 0 ? ('예산 ' + fmtWon(t.overBudget) + ' 초과') : ('예산 ' + fmtWon(-t.overBudget) + ' 여유'),
      over: t.overBudget > 0,
      hard: t.hard, soft: t.soft, out: t.out
    };
  }

  function renderSummary(course, ev) {
    var s = summarize(course, ev);
    var area = AR[course.areaId];
    return '<div class="sum-head"><span class="sum-title">' + esc(area.name) + ' · ' + (course.days === 2 ? '1박 2일' : '당일치기') + ' · ' + course.party + '인</span>' +
      '<span class="sum-crit">기준 <b>' + esc(CRIT_LABEL[course.criterion]) + '</b>' + (Object.keys(state.overrides).length ? ' · 직접 교체 ' + Object.keys(state.overrides).length + '곳' : '') + '</span></div>' +
      '<dl class="sum-bar">' +
        '<div><dt>총 이동</dt><dd><b>' + s.km + ' · ' + s.min + '</b><i>' + s.modes + '</i></dd></div>' +
        '<div><dt>교통비</dt><dd><b>' + s.transit + '</b><i>1인 합계</i></dd></div>' +
        '<div><dt>1인 예상 지출</dt><dd><b>' + s.perPerson + '</b><i>' + course.party + '인 ' + s.partyTotal + '</i></dd></div>' +
        '<div><dt>예산 ' + s.budget + '</dt><dd><b class="' + (s.over ? 'over' : 'under') + '">' + s.budgetState + '</b><i>' + (course.days === 2 ? '숙박 1박 포함' : '숙박 제외') + '</i></dd></div>' +
        '<div><dt>영업 조건</dt><dd><b class="' + (s.hard ? 'over' : 'under') + '">충돌 ' + s.hard + '</b><i>피크 ' + s.soft + ' · 권역 밖 ' + s.out + '</i></dd></div>' +
      '</dl>';
  }

  // ─────────────────────────── 돌발 변수 도크·생존율 카드 (v9.4) ───────────────────────────
  function chaosOn() { return CHAOS_KEYS.some(function (k) { return !!chaos[k]; }); }
  function chaosLabels() {
    return CHAOS_KEYS.filter(function (k) { return chaos[k]; }).map(function (k) { return CHAOS_META[k].emoji + ' ' + CHAOS_META[k].label; });
  }
  function renderChaosDock(course, ev, naiveEv) {
    var area = AR[course.areaId];
    var cs = chaosToStr(chaos);
    var chips = CHAOS_KEYS.map(function (k) {
      var m = CHAOS_META[k], on = !!chaos[k];
      return '<button type="button" class="chip chaos-chip' + (on ? ' is-on' : '') + '" data-act="chaos" data-chaos="' + k + '" aria-pressed="' + on + '">' +
        '<span class="chaos-emoji" aria-hidden="true">' + m.emoji + '</span>' +
        '<span class="chaos-chip-txt"><b>' + esc(m.label) + '</b><small>' + esc(m.desc) + '</small></span></button>';
    }).join('');
    var presets = CHAOS_PRESETS.map(function (p) {
      var on = chaosToStr(p.chaos.reduce(function (o, k) { o[k] = true; return o; }, {})) === cs;
      return '<button type="button" class="chip chaos-preset' + (on ? ' is-on' : '') + '" data-act="chaos_preset" data-preset="' + p.key + '" aria-pressed="' + on + '"><span aria-hidden="true">' + p.emoji + '</span> ' + esc(p.label) + '</button>';
    }).join('');
    var t = ev.total;
    return '<div class="chaos-top">' +
        '<div class="chaos-intro">' +
          '<p class="chaos-kicker">돌발 변수 스트레스 테스트</p>' +
          '<h2 class="chaos-title" id="chaos-title">AI 코스를 일부러 망가뜨려 보세요</h2>' +
          '<p class="chaos-sub">칩을 누르면 <b>' + esc(area.name) + ' · ' + (course.days === 2 ? '1박 2일' : '당일치기') + ' · ' + esc(CRIT_LABEL[course.criterion]) + '</b> 코스가 즉시 다시 계산됩니다. 여러 개를 동시에 켤 수 있습니다.</p>' +
        '</div>' +
        '<div class="chaos-live" aria-live="polite">' +
          '<div class="chaos-live-row"><span class="chaos-live-lab">AI 1위 그대로</span><b class="chaos-live-num is-low">' + naiveEv.total.survival + '%</b>' +
          '<span class="chaos-live-sep" aria-hidden="true">→</span><span class="chaos-live-lab">검증 코스</span><b class="chaos-live-num' + (t.survival < 50 ? ' is-low' : ' is-ok') + '">' + t.survival + '%</b></div>' +
          '<p class="chaos-live-stats">붕괴 <b>' + t.broken + '건</b> · 지연 <b>+' + t.delay + '분</b> · 추가비 <b>+' + fmtWon(t.extraCost) + '</b> · 야외 노출 <b>' + t.exposed + '곳</b></p>' +
          '<p class="chaos-live-cta"><a href="#survival-card">↓ 도미노 타임라인 보기</a> · <a href="#durability">10개 코스 내구성 랭킹</a></p>' +
        '</div>' +
      '</div>' +
      '<div class="chaos-chips" role="group" aria-label="돌발 변수 선택">' + chips +
        '<button type="button" class="chip chaos-reset" data-act="chaos_reset">초기화</button></div>' +
      '<div class="chaos-presets" role="group" aria-label="원클릭 프리셋"><span class="chaos-label">원클릭 프리셋</span>' + presets + '</div>';
  }

  function renderSurvival(course, ev, naiveEv, plan) {
    var t = ev.total, nt = naiveEv.total, area = AR[course.areaId];
    var labels = chaosLabels();
    var scenario = labels.length ? labels.join(' + ') : '돌발 변수 없음 · 평온한 날';
    var applied = planBApplied && planBApplied.chaosStr === chaosToStr(chaos) && planBApplied.area === course.areaId && planBApplied.days === course.days;
    var planSurv = plan.eval.total.survival;
    var delta = planSurv - t.survival;
    var replacedHtml = '';
    if (applied) {
      replacedHtml = '<ul class="surv-replaced">' + planBApplied.replaced.map(function (r) {
        return '<li><span>' + esc(r.label) + '</span> ' + esc(r.fromName) + ' → <b>' + esc(r.toName) + '</b></li>';
      }).join('') + '</ul>';
    }
    var rescue = '';
    if (applied) {
      rescue = '<div class="surv-rescue is-applied">' +
        '<p class="surv-rescue-line">플랜B 적용 완료 — <b>전 ' + planBApplied.before + '% → 후 ' + planBApplied.after + '%</b> <span class="surv-delta">+' + (planBApplied.after - planBApplied.before) + '%p</span></p>' +
        replacedHtml +
        '<button type="button" class="btn btn-text" data-act="undo_planb">플랜B 되돌리기</button></div>';
    } else if (plan.replaced.length) {
      rescue = '<div class="surv-rescue">' +
        '<p class="surv-rescue-line">플랜B 자동 적용 시 <b>' + planSurv + '%</b> <span class="surv-delta">+' + delta + '%p</span> · 교체 ' + plan.replaced.length + '곳</p>' +
        '<button type="button" class="btn btn-primary btn-planb" data-act="plan_b">플랜B 자동 적용 — ' + plan.replaced.length + '곳 교체해 ' + planSurv + '%로 살리기</button></div>';
    } else {
      rescue = '<div class="surv-rescue is-clear"><p class="surv-rescue-line">플랜B 불필요 — 지금 무너진 정류장이 없습니다.</p></div>';
    }
    return '<div class="surv-head">' +
        '<div class="surv-head-l"><h2 class="panel-title" id="surv-title">코스 생존율</h2>' +
        '<p class="surv-scenario">' + esc(scenario) + '</p></div>' +
        '<p class="surv-stats">붕괴 <b>' + t.broken + '건</b> · 지연 <b>+' + t.delay + '분</b> · 추가비 <b>+' + fmtWon(t.extraCost) + '</b> · 야외 노출 <b>' + t.exposed + '곳</b></p>' +
      '</div>' +
      '<div class="surv-bars">' +
        '<div class="surv-row surv-row-naive"><div class="surv-name"><b>AI 1위 그대로</b><span>영업시간 무시 · GenRank 백분위 1위</span></div>' +
          '<div class="surv-meter" role="img" aria-label="AI 1위 그대로 생존율 ' + nt.survival + '%"><span class="surv-fill" style="width:' + nt.survival + '%"></span></div>' +
          '<div class="surv-num"><b>' + nt.survival + '%</b><small>충돌 ' + nt.hard + '건 · 노출 ' + nt.exposed + '곳</small></div></div>' +
        '<div class="surv-row surv-row-verified"><div class="surv-name"><b>검증 코스 (지금)</b><span>' + esc(CRIT_LABEL[course.criterion]) + ' · ' + esc(area.short) + ' ' + (course.days === 2 ? '1박 2일' : '당일치기') + '</span></div>' +
          '<div class="surv-meter" role="img" aria-label="검증 코스 생존율 ' + t.survival + '%"><span class="surv-fill" style="width:' + t.survival + '%"></span></div>' +
          '<div class="surv-num"><b>' + t.survival + '%</b><small>충돌 ' + t.hard + '건 · 노출 ' + t.exposed + '곳</small></div></div>' +
      '</div>' + rescue +
      '<p class="surv-formula"><b>생존율 산식</b> — 기본 100점에서 영업조건 충돌 −30점/건 · 우천 야외 노출 −20점/곳 · 예산 초과 −15점 · 총 이동 180분 이상 −10점 · 피크타임 위험 −5점/곳(최대 6곳). 예산 초과 = 1인 예상 지출 + 1인 교통비 &gt; 1인 예산. ‘AI 1위 그대로’ 기준선은 영업시간을 무시하고 GenRank 백분위 1위만 고른 코스입니다.</p>';
  }

  // ─────────────────────────── 지도 SVG ───────────────────────────
  function renderMap(course, ev) {
    var W = 400, H = 300, PAD = 34;
    var stops = (ev && ev.stops) ? ev.stops : course.stops;
    var area = AR[course.areaId], c = area.center;
    var cosLat = Math.cos(rad(c.lat));
    function proj(lat, lng) { return { x: (lng - c.lng) * cosLat, y: -(lat - c.lat) }; }
    var pts = stops.map(function (s) { return { s: s, p: proj(s.place.lat, s.place.lng) }; });
    var inside = pts.filter(function (q) { return !q.s.outOfArea; });
    var xs = [0], ys = [0];
    inside.forEach(function (q) { xs.push(q.p.x); ys.push(q.p.y); });
    var minX = Math.min.apply(null, xs), maxX = Math.max.apply(null, xs), minY = Math.min.apply(null, ys), maxY = Math.max.apply(null, ys);
    var spanX = Math.max(maxX - minX, 0.001), spanY = Math.max(maxY - minY, 0.001);
    // 같은 비율 유지(km 등비)
    var scale = Math.min((W - 2 * PAD) / spanX, (H - 2 * PAD) / spanY);
    var cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
    function X(p) { return W / 2 + (p.x - cx) * scale; }
    function Y(p) { return H / 2 + (p.y - cy) * scale; }

    var svg = '<svg class="map-svg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(area.name) + ' 주말 코스 동선 지도">';
    // 배경 격자 (1km 간격)
    var kmPx = scale * 1; // 1km(위도 1도=111km 기준 아님) → 아래에서 도 단위 보정
    svg += '<g class="map-grid" aria-hidden="true">';
    for (var gx = 0; gx <= W; gx += 50) svg += '<line x1="' + gx + '" y1="0" x2="' + gx + '" y2="' + H + '"/>';
    for (var gy = 0; gy <= H; gy += 50) svg += '<line x1="0" y1="' + gy + '" x2="' + W + '" y2="' + gy + '"/>';
    svg += '</g>';
    // 축척 막대 (도 단위 → km)
    // proj 좌표 단위: 경도 1도(cos 보정) = 111.32 km, 위도 1도 = 110.57 km. 평균 110.95 km/deg.
    var pxPerKm = scale / 110.95;
    var barKm = pxPerKm * 1 >= 90 ? 0.5 : 1;
    var barPx = Math.min(120, barKm * pxPerKm);
    svg += '<g class="map-scale"><line x1="18" y1="' + (H - 16) + '" x2="' + (18 + barPx) + '" y2="' + (H - 16) + '"/><text x="18" y="' + (H - 22) + '">' + barKm + ' km</text></g>';
    // 북쪽 화살표
    svg += '<g class="map-north" transform="translate(' + (W - 24) + ',24)"><path d="M0 -12 L5 4 L0 1 L-5 4 Z"/><text x="0" y="18" text-anchor="middle">N</text></g>';
    // 권역 중심 반경 링(장식용, 동선 뒤)
    var cxy = { x: X(proj(c.lat, c.lng)), y: Y(proj(c.lat, c.lng)) };
    svg += '<circle class="map-ring" cx="' + cxy.x.toFixed(1) + '" cy="' + cxy.y.toFixed(1) + '" r="82"/>';
    svg += '<circle class="map-ring" cx="' + cxy.x.toFixed(1) + '" cy="' + cxy.y.toFixed(1) + '" r="138"/>';
    // 동선
    var prevPt = null;
    pts.forEach(function (q, i) {
      var xy = q.s.outOfArea ? null : { x: X(q.p), y: Y(q.p) };
      if (i === 0) {
        // 중심 → 첫 정류장
        svg += '<line class="map-leg leg-' + q.s.leg.mode + '" x1="' + X(proj(c.lat, c.lng)) + '" y1="' + Y(proj(c.lat, c.lng)) + '" x2="' + (xy ? xy.x : W / 2) + '" y2="' + (xy ? xy.y : H / 2) + '"/>';
      }
      if (prevPt && xy) {
        svg += '<line class="map-leg leg-' + q.s.leg.mode + '" data-mode="' + q.s.leg.mode + '" x1="' + prevPt.x + '" y1="' + prevPt.y + '" x2="' + xy.x + '" y2="' + xy.y + '"/>';
      }
      prevPt = xy; q.xy = xy;
    });
    // 중심 표시
    svg += '<g class="map-center"><circle cx="' + cxy.x + '" cy="' + cxy.y + '" r="3.5"/><text x="' + (cxy.x + 7) + '" y="' + (cxy.y + 4) + '">권역 중심</text></g>';
    // 정류장 마커 (겹치면 살짝 밀어서 배치)
    var placed = [];
    var OFFS = [[0, 0], [17, -17], [-17, 17], [17, 17], [-17, -17], [0, -22], [0, 22], [22, 0], [-22, 0], [24, -22], [-24, 22]];
    pts.forEach(function (q, i) {
      if (!q.xy) return;
      var best = [q.xy.x, q.xy.y];
      for (var k = 0; k < OFFS.length; k++) {
        var cx2 = q.xy.x + OFFS[k][0], cy2 = q.xy.y + OFFS[k][1];
        var clash = placed.some(function (p2) { return Math.hypot(p2[0] - cx2, p2[1] - cy2) < 20; });
        if (!clash) { best = [cx2, cy2]; break; }
      }
      q.dx = best[0]; q.dy = best[1];
      placed.push(best);
      var n = i + 1, hard = q.s.cond.hard.length > 0, exposed = !!q.s.exposed;
      svg += '<g class="map-pin' + (hard ? ' pin-hard' : '') + (exposed ? ' pin-rain' : '') + '" data-slot="' + q.s.slot.key + '" data-state="' + (hard ? 'broken' : exposed ? 'rain' : 'ok') + '">' +
        '<circle cx="' + best[0].toFixed(1) + '" cy="' + best[1].toFixed(1) + '" r="11"/>' +
        '<text x="' + best[0].toFixed(1) + '" y="' + (best[1] + 4).toFixed(1) + '" text-anchor="middle">' + n + '</text></g>';
    });
    // 권역 밖 정류장 → 가장자리 칩
    var edgeIdx = 0;
    pts.forEach(function (q, i) {
      if (!q.s.outOfArea) return;
      var ang = Math.atan2(q.p.y, q.p.x); // 화면 좌표계(y 아래로)
      var ex = W / 2 + Math.cos(ang) * (W / 2 - 70), ey = H / 2 + Math.sin(ang) * (H / 2 - 40);
      var label = (i + 1) + ' · ' + q.s.place.name + ' (' + q.s.fromCenterKm.toFixed(1) + 'km)';
      var wpx = Math.min(190, 12 + label.length * 6.6);
      var bx = Math.max(6, Math.min(W - wpx - 6, ex - wpx / 2)), by = Math.max(30, Math.min(H - 52, ey - 11));
      svg += '<g class="map-out" data-slot="' + q.s.slot.key + '"><rect x="' + bx + '" y="' + by + '" width="' + wpx + '" height="22" rx="11"/>' +
        '<text x="' + (bx + wpx / 2) + '" y="' + (by + 15) + '" text-anchor="middle">↗ ' + esc(label) + '</text></g>';
      edgeIdx++;
    });
    svg += '</svg>';

    var legend = stops.map(function (s, i) {
      return '<li' + (s.cond.hard.length ? ' class="lg-broken"' : (s.exposed ? ' class="lg-exposed"' : '')) + '><span class="lg-num">' + (i + 1) + '</span><span class="lg-name">' + esc(s.place.name) + '</span><span class="lg-type">' + esc(TYPE_LABEL[s.place.type]) + '</span></li>';
    }).join('');
    return '<figure class="map-fig">' +
      '<div class="map-head"><h2 class="panel-title">동선 지도</h2><span class="map-sub">' + esc(area.name) + ' · ' + (course.days === 2 ? '1박 2일' : '당일치기') + '</span></div>' +
      svg +
      '<figcaption><ol class="map-legend">' + legend + '</ol>' +
      '<p class="map-note">권역 중심 기준 좌표 투영(등비). 실선 도보 · 점선 대중교통 · 파선 택시. 권역 밖 후보는 가장자리 표시. 좌표: OpenStreetMap</p></figcaption>' +
    '</figure>';
  }

  // ─────────────────────────── 발견 카드 ───────────────────────────
  function catLinksOf(places) {
    var out = [], seen = {};
    (places || []).forEach(function (p) {
      if (!p || !p.gr || !p.gr.url || seen[p.gr.url]) return;
      seen[p.gr.url] = true;
      out.push([p.gr.catLabel + ' 순위 원문', p.gr.url]);
    });
    return out;
  }
  function findings(course) {
    var area = AR[course.areaId], cards = [];
    var cur = course, naive = naiveAi(course.areaId, course.days, course.party, course.budget);
    var aiCourse = course.criterion === 'ai' && !Object.keys(state.overrides).length ? course : build(course.areaId, course.days, course.party, course.budget, 'ai', {});

    // 1) 비교 카드
    if (course.criterion === 'ai' && !Object.keys(state.overrides).length) {
      var dt = cur.total.min - naive.total.min, dk = cur.total.km - naive.total.km, dc = cur.total.transit - naive.total.transit, dp = cur.total.perPerson - naive.total.perPerson;
      var fixed = naive.total.hard - cur.total.hard;
      cards.push({
        kind: 'compare', title: 'AI 1위 그대로 vs 검증 통과 코스',
        lead: '영업시간·체크인을 무시하고 GenRank 백분위 1위만 고른 ‘AI 그대로’ 코스와, 앱이 영업조건·동선을 검증해 고친 지금 코스를 비교합니다.',
        rows: [
          ['AI 그대로', naive.total.km.toFixed(1) + 'km · ' + naive.total.min + '분 · 교통비 ' + fmtWon(naive.total.transit) + ' · 1인 ' + fmtWon(naive.total.perPerson) + ' · 충돌 ' + naive.total.hard + '건'],
          ['검증 코스', cur.total.km.toFixed(1) + 'km · ' + cur.total.min + '분 · 교통비 ' + fmtWon(cur.total.transit) + ' · 1인 ' + fmtWon(cur.total.perPerson) + ' · 충돌 ' + cur.total.hard + '건']
        ],
        line: (fixed > 0 ? fixed + '건의 영업조건 충돌을 제거' : '영업조건 충돌 0건 유지') +
          (dt !== 0 ? ' · 이동 ' + (dt > 0 ? '+' : '−') + Math.abs(dt) + '분(' + (dk > 0 ? '+' : '−') + Math.abs(dk).toFixed(1) + 'km)' : '') +
          (dc !== 0 ? ' · 교통비 ' + (dc > 0 ? '+' : '−') + fmtWon(Math.abs(dc)) : '') +
          (dp !== 0 ? ' · 예산 ' + (dp > 0 ? '+' : '−') + fmtWon(Math.abs(dp)) : ''),
        links: cur.stops.slice(0, 4).map(function (s) { return [s.place.brand, s.place.gr.entityUrl]; }),
        catLinks: catLinksOf(cur.stops.map(function (s) { return s.place; }))
      });
    } else {
      var ai = aiCourse;
      var dmin = cur.total.min - ai.total.min, dkm = cur.total.km - ai.total.km, dtr = cur.total.transit - ai.total.transit, dpp = cur.total.perPerson - ai.total.perPerson;
      var curLabel = Object.keys(state.overrides || {}).length ? '직접 교체한 코스' : CRIT_LABEL[course.criterion];
      cards.push({
        kind: 'compare', title: (Object.keys(state.overrides || {}).length ? 'AI 최다 추천 코스 vs 직접 교체한 코스' : 'AI 최다 추천 코스 vs ‘' + curLabel + '’ 코스'),
        lead: 'GenRank 백분위 최상위만 따라간 AI 최다 추천 코스와, 지금 고른 기준으로 다시 짠 코스를 비교합니다.',
        rows: [
          ['AI 최다 추천', ai.total.km.toFixed(1) + 'km · ' + ai.total.min + '분 · 교통비 ' + fmtWon(ai.total.transit) + ' · 1인 ' + fmtWon(ai.total.perPerson) + ' · 충돌 ' + ai.total.hard + '건'],
          [curLabel, cur.total.km.toFixed(1) + 'km · ' + cur.total.min + '분 · 교통비 ' + fmtWon(cur.total.transit) + ' · 1인 ' + fmtWon(cur.total.perPerson) + ' · 충돌 ' + cur.total.hard + '건']
        ],
        line: '이동 ' + (dmin === 0 ? '변동 없음' : (dmin > 0 ? '+' : '−') + Math.abs(dmin) + '분 / ' + (dkm > 0 ? '+' : '−') + Math.abs(dkm).toFixed(1) + 'km') +
          ' · 교통비 ' + (dtr === 0 ? '0원' : (dtr > 0 ? '+' : '−') + fmtWon(Math.abs(dtr))) +
          ' · 1인 지출 ' + (dpp === 0 ? '0원' : (dpp > 0 ? '+' : '−') + fmtWon(Math.abs(dpp))),
        links: cur.stops.slice(0, 4).map(function (s) { return [s.place.brand, s.place.gr.entityUrl]; }),
        catLinks: catLinksOf(cur.stops.map(function (s) { return s.place; }))
      });
    }

    // 2) 영업조건 충돌 카드
    var hardNaive = [];
    naive.stops.forEach(function (s) {
      s.cond.hard.forEach(function (h) { hardNaive.push({ s: s, h: h }); });
    });
    if (hardNaive.length) {
      var parts = hardNaive.map(function (x) {
        var fixedWith = null;
        cur.stops.forEach(function (cs) { if (cs.slot.key === x.s.slot.key) fixedWith = cs.place; });
        var movedTo = null;
        if (fixedWith && fixedWith.id !== x.s.place.id) {
          cur.stops.forEach(function (cs) { if (cs.place.id === x.s.place.id) movedTo = cs.slot.label + ' ' + cs.arriveText; });
        }
        return x.s.place.name + '(' + x.s.place.gr.rank + '위) — ' + x.s.slot.label + ' ' + x.s.arriveText + '에 넣으면 “' + x.h.text + '”' +
          (fixedWith && fixedWith.id !== x.s.place.id ? ' → 지금 코스는 ' + x.s.slot.label + '에 ' + fixedWith.name + '(' + fixedWith.gr.rank + '위) 배치' : '') +
          (movedTo ? ', ' + x.s.place.name + '은 ' + movedTo + '로 이동' : '');
      });
      cards.push({ kind: 'conflict', title: '영업 조건 충돌 ' + hardNaive.length + '건 — AI 1위를 그대로 넣으면 안 되는 이유', lead: parts.join(' / '), rows: [], line: '지금 코스 영업조건 충돌 ' + cur.total.hard + '건 · 피크타임 겹침 ' + cur.total.soft + '곳',
        links: hardNaive.map(function (x) { return [x.s.place.brand, x.s.place.gr.entityUrl]; }).concat(cur.stops.slice(0, 3).map(function (s) { return [s.place.brand, s.place.gr.entityUrl]; })),
        catLinks: catLinksOf(hardNaive.map(function (x) { return x.s.place; }).concat(cur.stops.map(function (s) { return s.place; }))) });
    } else if (cur.total.hard > 0) {
      var curHard = [];
      cur.stops.forEach(function (s) { s.cond.hard.forEach(function (h) { curHard.push(s.slot.label + ' ' + s.arriveText + ' ' + s.place.name + ' — “' + h.text + '”'); }); });
      cards.push({
        kind: 'conflict', title: '지금 코스 영업 조건 충돌 ' + cur.total.hard + '건 — 직접 교체한 정류장 확인',
        lead: curHard.join(' / ') + '. 같은 정류장의 다른 후보 중 ‘도착 OK’인 곳으로 바꾸거나 도착 시각을 늦추세요.',
        rows: [], line: '검사 규칙: 오픈 전 도착 · 마감 초과 · 브레이크타임 겹침 · 체크인 전 도착',
        links: cur.stops.filter(function (s) { return s.cond.hard.length; }).map(function (s) { return [s.place.brand, s.place.gr.entityUrl]; }),
        catLinks: catLinksOf((cur.stops.some(function (s) { return s.cond.hard.length; }) ? cur.stops.filter(function (s) { return s.cond.hard.length; }) : cur.stops).map(function (s) { return s.place; }))
      });
    } else {
      var tight = null, tightMargin = 1e9;
      cur.stops.forEach(function (s) {
        var p = s.place; if (p.hours.src === 'always' || p.type === 'stay') return;
        var close = p.hours.close === '24:00' ? 1440 : tmin(p.hours.close);
        var m = close - s.depart;
        if (m < tightMargin) { tightMargin = m; tight = s; }
      });
      cards.push({
        kind: 'conflict', title: '영업 조건 충돌 0건 — 모든 정류장이 영업시간 안에 들어옵니다',
        lead: (hardNaive.length ? '' : 'AI 최다 추천 그대로 넣어도 이 권역·일정에서는 영업시간 충돌이 없습니다. ') +
          (tight ? '가장 빠듯한 정류장은 ' + tight.place.name + '(' + tight.arriveText + '–' + tight.departText + ' · 영업 ' + tight.place.hours.close + ' 마감, 여유 ' + tightMargin + '분).' : '') +
          (cur.total.soft ? ' 피크타임 겹침 ' + cur.total.soft + '곳은 대기 가능성이 있어 시간 여유를 두세요.' : ''),
        rows: [], line: '검사 규칙: 오픈 전 도착 · 마감 초과 · 브레이크타임 겹침 · 체크인 전 도착',
        links: cur.stops.slice(0, 3).map(function (s) { return [s.place.brand, s.place.gr.entityUrl]; }),
        catLinks: catLinksOf(cur.stops.map(function (s) { return s.place; }))
      });
    }

    // 3) 권역 밖 후보 카드
    var outCands = [];
    area.pools.cafe.concat(area.pools.food, area.pools.spot).forEach(function (id) {
      var p = PL[id], d = haversine(area.center, p);
      if (d > CFG.outOfAreaKm) outCands.push({ p: p, d: d });
    });
    outCands.sort(function (a, b) { return aiPct(a.p) - aiPct(b.p); });
    if (outCands.length) {
      var top = outCands[0], l = leg(area.center, top.p);
      var inArea = area.pools[top.p.type].map(function (id) { return PL[id]; }).filter(function (p) { return haversine(area.center, p) <= CFG.outOfAreaKm; });
      inArea.sort(function (a, b) { return haversine(area.center, a) - haversine(area.center, b); });
      var near = inArea[0];
      cards.push({
        kind: 'outlier', title: '권역 밖 후보 ' + outCands.length + '곳 — GenRank 백분위가 높아도 동선이 꼬입니다',
        lead: top.p.name + '(' + top.p.gr.catLabel + ' ' + top.p.gr.rank + '위)은 ' + area.name + ' 중심에서 ' + top.d.toFixed(1) + 'km — ' +
          legText(l) + '. 같은 ' + TYPE_LABEL[top.p.type] + ' 슬롯의 권역 안 후보 ' + (near ? near.name + '(' + near.gr.rank + '위 · ' + haversine(area.center, near).toFixed(1) + 'km)' : '-') + '로 바꾸면 이동과 교통비가 줄어듭니다.',
        rows: outCands.slice(0, 4).map(function (x) { var ll = leg(area.center, x.p); return [x.p.name + ' · ' + x.p.gr.catLabel + ' ' + x.p.gr.rank + '위', x.d.toFixed(1) + 'km · ' + legText(ll)]; }),
        line: '‘AI 최다 추천’ 기준은 GenRank 백분위(순위÷전체)로 고르기 때문에, 권역 밖 스팟이 1순위가 될 수 있습니다.',
        links: outCands.slice(0, 3).map(function (x) { return [x.p.brand, x.p.gr.entityUrl]; }).concat(near ? [[near.brand, near.gr.entityUrl]] : []),
        catLinks: catLinksOf(outCands.map(function (x) { return x.p; }).concat(near ? [near] : []))
      });
    }

    // 4) 숙소 카드
    var stayCands = area.pools.stay.map(function (id) { return { p: PL[id], d: haversine(area.center, PL[id]) }; }).sort(function (a, b) { return a.d - b.d; });
    var nearStay = stayCands[0];
    var stayStop = null; cur.stops.forEach(function (s) { if (s.place.type === 'stay') stayStop = s; });
    var stayLine = (course.days === 2 && stayStop ? '지금 숙소: ' + stayStop.place.name + '(' + stayStop.place.gr.rank + '위) — 중심에서 ' + stayStop.fromCenterKm.toFixed(1) + 'km, 체크인 ' + stayStop.place.stay.checkin + ', 1박 ' + fmtWon(stayStop.place.price) + '(2인 1실). ' : '') +
      '가장 가까운 GenRank 숙소는 ' + nearStay.p.name + '(' + nearStay.p.gr.rank + '위) ' + nearStay.d.toFixed(1) + 'km · ' + legText(leg(area.center, nearStay.p)) + ' — 1박 ' + fmtWon(nearStay.p.price) + ' / 체크인 ' + nearStay.p.stay.checkin + '.';
    cards.push({ kind: 'stay', title: course.days === 2 ? '숙소 동선 검증' : '1박 2일로 바꾸면 붙는 숙소', lead: stayLine, rows: stayCands.slice(0, 3).map(function (x) { return [x.p.name + ' · ' + x.p.gr.rank + '위', x.d.toFixed(1) + 'km · 1박 ' + fmtWon(x.p.price) + ' · 체크인 ' + x.p.stay.checkin]; }), line: '',
      links: stayCands.slice(0, 3).map(function (x) { return [x.p.brand, x.p.gr.entityUrl]; }),
      catLinks: catLinksOf(stayCands.map(function (x) { return x.p; })) });

    // 5) 이번 주 순위 변동 카드
    var changes = [];
    cur.stops.forEach(function (s) { if (s.place.gr.prev != null && s.place.gr.prev !== s.place.gr.rank) changes.push(s.place.brand + ' ' + s.place.gr.prev + '위→' + s.place.gr.rank + '위'); });
    var candAll = [], moved = 0;
    ['cafe', 'food', 'spot', 'stay'].forEach(function (t) { area.pools[t].forEach(function (id) { var p = PL[id]; candAll.push(p); if (p.gr.prev != null && p.gr.prev !== p.gr.rank) moved++; }); });
    cards.push({
      kind: 'weekly', title: '이번 주(' + D.meta.edition_week.slice(5) + ') 순위 변동 — 후보 ' + candAll.length + '곳 중 ' + moved + '곳',
      lead: 'GenRank.com ' + D.meta.edition_week + ' 에디션(방법론 v' + D.meta.methodology_version + ') 기준. ' +
        (changes.length ? '지금 코스 정류장 중 변동: ' + changes.join(', ') + '.' : '지금 코스 정류장은 지난주와 순위가 같습니다.') +
        ' 다음 에디션은 ' + D.meta.next_edition + ' (일) 00:00 KST 이후 — 순위가 바뀌면 새 코스가 만들어집니다.',
      rows: [], line: '',
      links: cur.stops.filter(function (s) { return s.place.gr.prev != null && s.place.gr.prev !== s.place.gr.rank; }).slice(0, 4).map(function (s) { return [s.place.brand, s.place.gr.entityUrl]; }),
      catLinks: catLinksOf((cur.stops.some(function (s) { return s.place.gr.prev != null && s.place.gr.prev !== s.place.gr.rank; }) ? cur.stops.filter(function (s) { return s.place.gr.prev != null && s.place.gr.prev !== s.place.gr.rank; }) : cur.stops).map(function (s) { return s.place; }))
    });

    return cards.slice(0, 5);
  }

  var FIND_KIND_LABEL = { compare: '비교', conflict: '충돌', outlier: '권역 밖', stay: '숙소', weekly: '주간 변동' };
  function renderFindings(course) {
    var cards = findings(course);
    return cards.map(function (c) {
      var rows = (c.rows && c.rows.length) ? '<dl class="find-rows">' + c.rows.map(function (r) { return '<div><dt>' + esc(r[0]) + '</dt><dd>' + esc(r[1]) + '</dd></div>'; }).join('') + '</dl>' : '';
      var links = '';
      var seen = {}, parts = [];
      (c.links || []).forEach(function (lk) {
        if (seen[lk[1]]) return;
        seen[lk[1]] = true;
        parts.push('<a class="find-link-src" href="' + esc(lk[1]) + '" target="_blank" rel="noopener">' + esc(lk[0]) + ' 원문 보기</a>');
      });
      (c.catLinks || []).forEach(function (lk) {
        if (seen[lk[1]]) return;
        seen[lk[1]] = true;
        parts.push('<a class="find-link-cat" href="' + esc(lk[1]) + '" target="_blank" rel="noopener">' + esc(lk[0]) + '</a>');
      });
      if (parts.length) links = '<p class="find-links"><span>GenRank.com 원문</span> ' + parts.join(' · ') + '</p>';
      return '<article class="find find-' + c.kind + '">' +
        '<span class="find-badge">' + esc(FIND_KIND_LABEL[c.kind] || '발견') + '</span>' +
        '<h3 class="find-title">' + esc(c.title) + '</h3>' +
        '<p class="find-lead">' + esc(c.lead) + '</p>' + rows +
        (c.line ? '<p class="find-line">' + esc(c.line) + '</p>' : '') + links +
      '</article>';
    }).join('');
  }

  // ─────────────────────────── 컨트롤 ───────────────────────────
  function renderControls() {
    var areaBtns = D.areas.map(function (a) {
      var n = a.pools.cafe.length + a.pools.food.length + a.pools.spot.length + a.pools.stay.length;
      return '<button type="button" class="chip chip-area' + (state.area === a.id ? ' is-on' : '') + '" data-act="area" data-area="' + a.id + '" aria-pressed="' + (state.area === a.id) + '">' +
        '<b>' + esc(a.name) + '</b><span>' + esc(a.city) + ' · 후보 ' + n + '곳</span></button>';
    }).join('');
    var dayBtns = [[1, '당일치기'], [2, '1박 2일']].map(function (x) {
      return '<button type="button" class="chip' + (state.days === x[0] ? ' is-on' : '') + '" data-act="days" data-days="' + x[0] + '" aria-pressed="' + (state.days === x[0]) + '">' + x[1] + '</button>';
    }).join('');
    var partyBtns = PARTIES.map(function (n) {
      return '<button type="button" class="chip' + (state.party === n ? ' is-on' : '') + '" data-act="party" data-party="' + n + '" aria-pressed="' + (state.party === n) + '">' + n + '인</button>';
    }).join('');
    var budgetBtns = BUDGETS.map(function (b) {
      return '<button type="button" class="chip' + (state.budget === b ? ' is-on' : '') + '" data-act="budget" data-budget="' + b + '" aria-pressed="' + (state.budget === b) + '">' + (b / 10000) + '만</button>';
    }).join('');
    var critBtns = CRITERIA.map(function (c) {
      return '<button type="button" class="chip' + (state.criterion === c[0] ? ' is-on' : '') + '" data-act="criterion" data-criterion="' + c[0] + '" aria-pressed="' + (state.criterion === c[0]) + '">' + c[1] + '</button>';
    }).join('');
    return '<div class="ctl">' +
      '<div class="ctl-head"><h2 class="ctl-title">내 주말 조건</h2>' +
      '<span class="ctl-hint">권역·일정·예산을 바꾸면 타임라인·지도·요약이 즉시 다시 계산됩니다</span></div>' +
      '<div class="ctl-row ctl-areas"><span class="ctl-label">권역</span><div class="chips" role="group" aria-label="권역 선택">' + areaBtns + '</div></div>' +
      '<div class="ctl-row ctl-opts">' +
        '<div class="ctl-group"><span class="ctl-label">일정</span><div class="chips" role="group" aria-label="일정">' + dayBtns + '</div></div>' +
        '<div class="ctl-group"><span class="ctl-label">인원</span><div class="chips" role="group" aria-label="인원">' + partyBtns + '</div></div>' +
        '<div class="ctl-group"><span class="ctl-label">1인 예산</span><div class="chips" role="group" aria-label="1인 예산">' + budgetBtns + '</div></div>' +
        '<div class="ctl-group"><span class="ctl-label">코스 기준</span><div class="chips" role="group" aria-label="코스 기준">' + critBtns + '</div></div>' +
      '</div>' +
    '</div>';
  }

  // ─────────────────────────── 보관함 ───────────────────────────
  function autoName(st, course) {
    var a = AR[st.area];
    return a.short + ' · ' + (st.days === 2 ? '1박 2일' : '당일치기') + ' · ' + CRIT_LABEL[st.criterion];
  }
  function movementInfo() {
    var el = document.getElementById('saved');
    function g(k, d) { return (el && el.getAttribute('data-' + k)) || d || ''; }
    return {
      total: g('total', ''), moved: g('moved', ''), pct: g('pct', ''),
      up: g('up', ''), down: g('down', ''),
      next: g('next', D.meta.next_edition), edition: g('edition', D.meta.edition_week), prev: g('prev', D.meta.previous_week)
    };
  }
  function shelfAlertHtml() {
    var m = movementInfo();
    return '<div class="shelf-alert" aria-label="주간 순위 변동 알림">' +
      '<div class="shelf-alert-head"><h3>주간 순위 변동 알림</h3><span>GenRank ' + esc(m.edition) + ' 에디션</span></div>' +
      '<p class="shelf-alert-lead">후보 ' + esc(m.total) + '곳 중 <b>' + esc(m.moved) + '곳(' + esc(m.pct) + '%)</b>이 지난주(' + esc(m.prev) + ')와 순위가 달라졌습니다. 최대 상승 <b>' + esc(m.up) + '</b>, 최대 하락 <b>' + esc(m.down) + '</b>.</p>' +
      '<p class="shelf-alert-next">다음 에디션 <b>' + esc(m.next) + ' (일) 00:00 KST</b> — 그날 아침에 다시 점검하도록 캘린더 알림을 받아 두세요.</p>' +
      '<p class="shelf-alert-acts"><button type="button" class="btn btn-mini btn-recheck" data-act="recheck_ics">' + ICON.cal + '다음 측정일 재점검 알림 .ics (' + esc(m.next) + ' 09:00 KST)</button></p>' +
    '</div>';
  }
  function renderSaved() {
    var saved = readSaved();
    var last = readLast();
    var html = '<div class="saved-head"><h2 class="panel-title">내 코스 보관함</h2><span class="saved-count">' + saved.length + '개 저장됨 · 이 브라우저(localStorage)에만 보관</span></div>';
    if (last && last.state && JSON.stringify(last.state) !== JSON.stringify(state)) {
      html += '<div class="saved-last"><span>지난번 보던 코스: <b>' + esc(autoName(last.state, null)) + '</b></span><button type="button" class="btn btn-text" data-act="restore_last">이어서 보기</button></div>';
    }
    if (!saved.length) {
      html += '<p class="saved-empty">아직 저장한 코스가 없습니다. 아래 코스에서 <b>보관함에 저장</b>을 누르면 브라우저에 남아 다음 주말에 다시 열 수 있습니다.</p>';
    } else {
      html += '<ul class="saved-list">' + saved.map(function (x) {
        var st = x.state, c = build(st.area, st.days, st.party, st.budget, st.criterion, st.overrides);
        var s = summarize(c);
        var stale = x.edition && x.edition !== D.meta.edition_week;
        return '<li class="saved-item' + (stale ? ' is-stale' : '') + '" data-id="' + x.id + '">' +
          '<div class="saved-main"><b>' + esc(x.name) + '</b>' +
            '<span class="saved-meta">' + s.km + ' · ' + s.min + ' · 1인 ' + s.perPerson + ' · 충돌 ' + s.hard + ' · ' + esc(x.savedAt) + ' 저장' + (x.edition ? ' · GenRank ' + x.edition + ' 기준' : '') + '</span>' +
            (stale ? '<span class="flag flag-soft">새 에디션(' + D.meta.edition_week + ') 반영 — 순위가 바뀐 정류장이 있을 수 있습니다</span>' : '') +
          '</div>' +
          '<div class="saved-acts"><button type="button" class="btn btn-swap" data-act="open_saved" data-id="' + x.id + '">열기</button>' +
          '<button type="button" class="btn btn-text" data-act="del_saved" data-id="' + x.id + '">삭제</button></div>' +
        '</li>';
      }).join('') + '</ul>';
    }
    return html + shelfAlertHtml();
  }

  // ─────────────────────────── 전체 렌더 ───────────────────────────
  function render() {
    var c = null;
    try { c = build(state.area, state.days, state.party, state.budget, state.criterion, state.overrides); } catch (e) { c = null; }
    if (!c || !c.stops || !c.stops.length) {
      var tl0 = document.getElementById('timeline');
      if (tl0) tl0.innerHTML = '<li class="course-empty" id="empty-state" role="status"><b>이 권역·조건에 맞는 코스가 없습니다</b>' +
        '<span>후보가 0곳입니다. 조건을 초기화하거나 다른 권역을 골라 주세요.</span>' +
        '<button type="button" class="btn btn-mini" data-act="reset_all">조건 초기화</button></li>';
      return;
    }
    course = c;
    lastCourse = course;
    var ids = course.stops.map(function (s) { return s.place.id; });
    var ev = evaluateChaos(state.area, state.days, state.party, state.budget, state.criterion, ids, chaos);
    var naiveC = naiveAi(state.area, state.days, state.party, state.budget);
    var nids = naiveC.stops.map(function (s) { return s.place.id; });
    var naiveEv = evaluateChaos(state.area, state.days, state.party, state.budget, 'naive', nids, chaos);
    var plan = planB(state.area, state.days, state.party, state.budget, state.criterion, ids, chaos);
    lastEval = ev; lastNaiveEv = naiveEv; lastPlan = plan;
    if (planBApplied && (planBApplied.chaosStr !== chaosToStr(chaos) || planBApplied.area !== state.area || planBApplied.days !== state.days)) planBApplied = null;
    var controls = document.getElementById('ctl-root');
    if (controls) controls.innerHTML = renderControls();
    var cd = document.getElementById('chaos-dock');
    if (cd) cd.innerHTML = renderChaosDock(course, ev, naiveEv);
    var surv = document.getElementById('survival-card');
    if (surv) surv.innerHTML = renderSurvival(course, ev, naiveEv, plan);
    var sum = document.getElementById('summary');
    if (sum) sum.innerHTML = renderSummary(course, ev);
    var tl = document.getElementById('timeline');
    if (tl) tl.innerHTML = renderTimeline(course, ev);
    var mp = document.getElementById('map');
    if (mp) mp.innerHTML = renderMap(course, ev);
    var fd = document.getElementById('findings');
    if (fd) fd.innerHTML = renderFindings(course);
    var sv = document.getElementById('saved');
    if (sv) sv.innerHTML = renderSaved();
    var mb = document.getElementById('mobile-bar');
    if (mb) {
      var s = summarize(course, ev);
      mb.innerHTML = '<span class="mb-txt"><b>' + s.km + ' · ' + s.min + '</b> · 1인 ' + s.perPerson + ' · 생존율 ' + ev.total.survival + '%</span>' +
        '<button type="button" class="btn btn-mini" data-act="save">' + ICON.save + '저장</button>' +
        '<button type="button" class="btn btn-mini" data-act="ics">' + ICON.cal +'.ics</button>';
    }
    document.body.setAttribute('data-area', state.area);
    document.body.setAttribute('data-days', state.days);
    document.body.setAttribute('data-criterion', state.criterion);
    document.body.setAttribute('data-chaos', chaosToStr(chaos));
    document.body.setAttribute('data-survival', String(ev.total.survival));
  }

  // ─────────────────────────── 액션 ───────────────────────────
  function setState(patch, opts) {
    opts = opts || {};
    var prev = { area: state.area, days: state.days, criterion: state.criterion };
    Object.keys(patch).forEach(function (k) { state[k] = patch[k]; });
    if (!opts.keepOverrides && (patch.area !== undefined || patch.days !== undefined || patch.criterion !== undefined)) {
      if (prev.area !== state.area || prev.days !== state.days || prev.criterion !== state.criterion) state.overrides = {};
    }
    if (!opts.keepPlanB) planBApplied = null;
    openSwap = null;
    syncUrl();
    writeLast(state);
    render();
    var top = document.getElementById('planner');
    if (opts.scroll && top && window.scrollY > top.offsetTop + 200 && window.innerWidth < 900) top.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function download(filename, text, mime) {
    var blob = new Blob([text], { type: mime || 'text/plain;charset=utf-8' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }

  function icsEscape(s) { return String(s).replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\n/g, '\\n'); }
  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  function nextWeekendKst() {
    var now = new Date(Date.now() + 9 * 3600 * 1000); // KST 기준 UTC 필드 사용
    var dow = now.getUTCDay(); // 0=Sun..6=Sat
    var add = dow === 6 ? 0 : (dow === 0 ? 0 : 6 - dow);
    var sat = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + add));
    return sat;
  }
  function icsDate(dayOffset, minutes) {
    var sat = nextWeekendKst();
    var d = new Date(Date.UTC(sat.getUTCFullYear(), sat.getUTCMonth(), sat.getUTCDate() + dayOffset));
    var h = Math.floor(minutes / 60), mi = minutes % 60;
    return d.getUTCFullYear() + pad2(d.getUTCMonth() + 1) + pad2(d.getUTCDate()) + 'T' + pad2(h) + pad2(mi) + '00';
  }
  function buildIcs(course, ev, opts) {
    opts = opts || {};
    var area = AR[course.areaId];
    var src = opts.planB && opts.planEval ? opts.planEval : (ev || course);
    var stops = src.stops;
    var ch = opts.chaos || chaos;
    var chLabels = CHAOS_KEYS.filter(function (k) { return ch && ch[k]; }).map(function (k) { return CHAOS_META[k].label; });
    var stamp = (function () { var n = new Date(Date.now() + 9 * 3600 * 1000); return n.getUTCFullYear() + pad2(n.getUTCMonth() + 1) + pad2(n.getUTCDate()) + 'T' + pad2(n.getUTCHours()) + pad2(n.getUTCMinutes()) + pad2(n.getUTCSeconds()) + 'Z'; })();
    var planBySlot = {};
    if (opts.planResult) opts.planResult.replaced.forEach(function (r) { planBySlot[r.slot] = r; });
    var lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//꽃한소담//AI 코스 파탄 시뮬레이터 v9.4//KO', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', 'X-WR-CALNAME:' + icsEscape((opts.planB ? '플랜B 보험 · ' : '주말 코스 · ') + area.name + (chLabels.length ? ' · ' + chLabels.join('+') : '')), 'X-WR-TIMEZONE:Asia/Seoul',
      'BEGIN:VTIMEZONE', 'TZID:Asia/Seoul', 'BEGIN:STANDARD', 'DTSTART:19700101T000000', 'TZOFFSETFROM:+0900', 'TZOFFSETTO:+0900', 'TZNAME:KST', 'END:STANDARD', 'END:VTIMEZONE'];
    stops.forEach(function (s, i) {
      var p = s.place, dayOffset = s.slot.day === 2 ? 1 : 0;
      var dtStart = icsDate(dayOffset, s.arrive), dtEnd = icsDate(dayOffset, s.depart);
      var rp = planBySlot[s.slot.key];
      var desc = [
        (opts.planB ? '[플랜B 보험] ' : '') + s.slot.label + ' · ' + p.name,
        'GenRank ' + p.gr.catLabel + ' ' + p.gr.rank + '위 (' + D.meta.edition_week + ' 에디션, 출처: GenRank.com)',
        '주소: ' + p.address,
        '예상 ' + fmtWon(s.price) + ' / ' + p.priceUnit,
        (p.type === 'stay' ? '체크인 ' + p.stay.checkin + ' · 체크아웃 ' + p.stay.checkout : '영업시간 ' + p.hours.label),
        (i === 0 ? '권역 중심에서 ' : '이전 정류장에서 ') + legText(s.leg),
        (s.delay > 0 ? '지연 도착: 원래 ' + hhmm(s.baseArrive) + ' → ' + s.arriveText + ' (+' + s.delay + '분)' : ''),
        (chLabels.length ? '돌발 변수: ' + chLabels.join(' + ') : ''),
        (s.cond && s.cond.hard.length ? ('파탄: ' + s.cond.hard.map(function (h) { return h.text; }).join(' / ')) : ''),
        (s.exposed ? '우천 노출: 야외 정류장 — 우천 시 실내 교체 권장' : ''),
        (rp ? '플랜B 교체: ' + s.slot.label + ' ' + rp.fromName + ' → ' + rp.toName : ''),
        (opts.planB ? '플랜B 적용 일정입니다. 비·지연·웨이팅이 실제로 생기면 이 일정으로 전환하세요.' : '')
      ].filter(Boolean).join('\n');
      lines.push('BEGIN:VEVENT');
      lines.push('UID:wcp9-' + course.areaId + '-' + course.days + 'd-' + course.criterion + '-' + (opts.planB ? 'planb-' : '') + i + '@genrank-weekend-planner');
      lines.push('DTSTAMP:' + stamp);
      lines.push('DTSTART;TZID=Asia/Seoul:' + dtStart);
      lines.push('DTEND;TZID=Asia/Seoul:' + dtEnd);
      lines.push('SUMMARY:' + icsEscape((opts.planB ? '[플랜B] ' : '') + s.slot.label + ' · ' + p.name + ' (GenRank ' + p.gr.rank + '위)'));
      lines.push('LOCATION:' + icsEscape(p.address));
      lines.push('DESCRIPTION:' + icsEscape(desc));
      lines.push('URL:https://leeminkey-ui.github.io/genrank-trust-checker/' + currentQuery());
      lines.push('BEGIN:VALARM', 'TRIGGER:-PT15M', 'ACTION:DISPLAY', 'DESCRIPTION:' + icsEscape(s.slot.label + ' 출발 15분 전'), 'END:VALARM');
      lines.push('END:VEVENT');
    });
    lines.push('END:VCALENDAR');
    return lines.join('\r\n') + '\r\n';
  }

  function buildRecheckIcs() {
    var m = movementInfo();
    var mm = /^(\d{4})-(\d{2})-(\d{2})$/.exec(m.next || '');
    var day = mm ? (mm[1] + mm[2] + mm[3]) : '20270103';
    var stamp = (function () { var n = new Date(Date.now() + 9 * 3600 * 1000); return n.getUTCFullYear() + pad2(n.getUTCMonth() + 1) + pad2(n.getUTCDate()) + 'T' + pad2(n.getUTCHours()) + pad2(n.getUTCMinutes()) + pad2(n.getUTCSeconds()) + 'Z'; })();
    var url = 'https://leeminkey-ui.github.io/genrank-trust-checker/?c=' + encodeState(state);
    var desc = [
      'GenRank.com 한국어 지수 새 에디션(' + m.next + ')이 나오는 날입니다.',
      '보관한 주말 코스를 다시 열어 순위 변동과 영업조건을 재점검하세요.',
      '최근 에디션 ' + m.edition + ' 기준 후보 ' + m.total + '곳 중 ' + m.moved + '곳(' + m.pct + '%) 순위 변동.',
      '출처: GenRank.com'
    ].join('\n');
    var lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//꽃한소담//AI 주말 코스 동선 검증기 v9.2//KO', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', 'X-WR-CALNAME:' + icsEscape('GenRank 주간 재점검 · 주말 코스'), 'X-WR-TIMEZONE:Asia/Seoul',
      'BEGIN:VTIMEZONE', 'TZID:Asia/Seoul', 'BEGIN:STANDARD', 'DTSTART:19700101T000000', 'TZOFFSETFROM:+0900', 'TZOFFSETTO:+0900', 'TZNAME:KST', 'END:STANDARD', 'END:VTIMEZONE'];
    lines.push('BEGIN:VEVENT');
    lines.push('UID:genrank-recheck-' + day + '@genrank-weekend-planner');
    lines.push('DTSTAMP:' + stamp);
    lines.push('DTSTART;TZID=Asia/Seoul:' + day + 'T090000');
    lines.push('DTEND;TZID=Asia/Seoul:' + day + 'T093000');
    lines.push('RRULE:FREQ=WEEKLY;COUNT=8');
    lines.push('SUMMARY:' + icsEscape('GenRank 새 에디션(' + m.next + ') — 주말 코스 순위 재점검'));
    lines.push('LOCATION:' + icsEscape('https://leeminkey-ui.github.io/genrank-trust-checker/'));
    lines.push('DESCRIPTION:' + icsEscape(desc));
    lines.push('URL:' + url);
    lines.push('BEGIN:VALARM', 'TRIGGER:-PT30M', 'ACTION:DISPLAY', 'DESCRIPTION:' + icsEscape('GenRank 새 에디션 — 보관한 주말 코스 순위 재점검'), 'END:VALARM');
    lines.push('END:VEVENT');
    lines.push('END:VCALENDAR');
    return lines.join('\r\n') + '\r\n';
  }

  function toast(msg) {
    var t = document.getElementById('toast');
    if (!t) return;
    t.textContent = msg;
    t.classList.add('is-on');
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { t.classList.remove('is-on'); }, 2600);
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () { return true; }).catch(function () { return legacyCopy(text); });
    }
    return Promise.resolve(legacyCopy(text));
  }
  function legacyCopy(text) {
    try {
      var ta = document.createElement('textarea'); ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select(); var ok = document.execCommand('copy'); ta.remove(); return ok;
    } catch (e) { return false; }
  }

  function saveCourse() {
    var c = lastCourse;
    var saved = readSaved();
    var id = 's' + Date.now();
    var d = new Date(Date.now() + 9 * 3600 * 1000);
    var stamp = d.getUTCFullYear() + '.' + pad2(d.getUTCMonth() + 1) + '.' + pad2(d.getUTCDate()) + ' ' + pad2(d.getUTCHours()) + ':' + pad2(d.getUTCMinutes());
    var item = { id: id, name: autoName(state, c), state: JSON.parse(JSON.stringify(state)), chaos: JSON.parse(JSON.stringify(chaos)), savedAt: stamp, edition: D.meta.edition_week };
    saved.unshift(item);
    if (saved.length > 12) saved = saved.slice(0, 12);
    writeSaved(saved);
    render();
    toast('보관함에 저장했습니다 — ' + item.name);
  }

  // (v9.4) 돌발 변수·플랜B 상태는 state.overrides·chaos 로 표현되므로 보관함에도 그대로 저장된다.

  function onClick(ev) {
    var el = ev.target.closest ? ev.target.closest('[data-act]') : null;
    if (!el) return;
    var act = el.getAttribute('data-act');
    if (act === 'area') setState({ area: el.getAttribute('data-area') }, { scroll: true });
    else if (act === 'days') setState({ days: parseInt(el.getAttribute('data-days'), 10) }, { scroll: true });
    else if (act === 'party') setState({ party: parseInt(el.getAttribute('data-party'), 10) }, { keepOverrides: true });
    else if (act === 'budget') setState({ budget: parseInt(el.getAttribute('data-budget'), 10) }, { keepOverrides: true });
    else if (act === 'criterion') setState({ criterion: el.getAttribute('data-criterion') }, { scroll: true });
    else if (act === 'swap') {
      var k = el.getAttribute('data-slot');
      openSwap = (openSwap === k) ? null : k;
      swapQuery = '';
      render();
      if (openSwap) {
        var panel = document.querySelector('.swap-panel[data-swap="' + openSwap + '"]');
        if (panel && panel.scrollIntoView) panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    } else if (act === 'close_swap') { openSwap = null; swapQuery = ''; render(); }
    else if (act === 'pick') {
      var slot = el.getAttribute('data-slot'), place = el.getAttribute('data-place');
      state.overrides[slot] = place;
      openSwap = null; swapQuery = ''; planBApplied = null;
      syncUrl();
      writeLast(state);
      render();
      toast(PL[place].name + '(으)로 교체 — 이동·예산·영업조건을 다시 계산했습니다');
    } else if (act === 'reset_slot') {
      delete state.overrides[el.getAttribute('data-slot')];
      openSwap = null; swapQuery = ''; planBApplied = null;
      syncUrl();
      render();
    } else if (act === 'reset_all') {
      state.overrides = {}; chaos = {}; planBApplied = null; openSwap = null; swapQuery = ''; syncUrl(); render();
      apiRefresh({ live: false });
    } else if (act === 'chaos') {
      var ck = el.getAttribute('data-chaos');
      if (chaos[ck]) delete chaos[ck]; else chaos[ck] = true;
      planBApplied = null; openSwap = null;
      syncUrl();
      render();
    } else if (act === 'chaos_reset') {
      chaos = {}; planBApplied = null; openSwap = null;
      syncUrl();
      render();
      toast('돌발 변수를 모두 꺼음 — 평온한 날 기준으로 다시 계산했습니다');
    } else if (act === 'chaos_preset') {
      var pk = el.getAttribute('data-preset');
      var pr = CHAOS_PRESETS.filter(function (x) { return x.key === pk; })[0];
      if (pr) {
        chaos = {}; pr.chaos.forEach(function (k) { chaos[k] = true; });
        planBApplied = null; openSwap = null;
        syncUrl();
        render();
        toast('프리셋 ‘' + pr.label + '’ 적용 — ' + (pr.chaos.length ? CHAOS_KEYS.filter(function (k) { return chaos[k]; }).map(function (k) { return CHAOS_META[k].label; }).join(' + ') : '돌발 변수 0개'));
      }
    } else if (act === 'plan_b') {
      var ids = lastCourse.stops.map(function (s) { return s.place.id; });
      var plan = planB(state.area, state.days, state.party, state.budget, state.criterion, ids, chaos);
      if (plan.replaced.length) {
        var prevOv = JSON.parse(JSON.stringify(state.overrides || {}));
        var nextOv = JSON.parse(JSON.stringify(prevOv));
        plan.replaced.forEach(function (r) { nextOv[r.slot] = r.to; });
        state.overrides = nextOv;
        planBApplied = { before: lastEval.total.survival, after: plan.eval.total.survival, replaced: plan.replaced,
          prevOverrides: prevOv, chaosStr: chaosToStr(chaos), area: state.area, days: state.days };
        syncUrl();
        writeLast(state);
        render();
        toast('플랜B 적용 — 생존율 ' + planBApplied.before + '% → ' + planBApplied.after + '% (' + plan.replaced.length + '곳 교체)');
      } else {
        toast('플랜B 불필요 — 무너진 정류장이 없습니다');
      }
    } else if (act === 'undo_planb') {
      if (planBApplied) {
        state.overrides = JSON.parse(JSON.stringify(planBApplied.prevOverrides || {}));
        planBApplied = null;
        syncUrl();
        render();
        toast('플랜B를 되돌렸습니다 — 원래 코스로 복귀');
      }
    } else if (act === 'api_refresh') {
      apiRefresh({ live: true });
    } else if (act === 'clear_filter') {
      swapQuery = '';
      render();
      var f = document.querySelector('.swap-panel[data-swap="' + openSwap + '"] .swap-filter');
      if (f) f.focus();
    } else if (act === 'copy') {
      copyText(urlFor(state)).then(function (ok) { toast(ok ? '공유 링크를 복사했습니다' : '공유 링크: ' + urlFor(state)); });
    } else if (act === 'recheck_ics') {
      var nxt = movementInfo().next || D.meta.next_edition;
      download('genrank-recheck-' + nxt + '.ics', buildRecheckIcs(), 'text/calendar;charset=utf-8');
      toast('다음 측정일(' + nxt + ') 재점검 알림 .ics 를 내려받았습니다');
    } else if (act === 'ics') {
      var blobName = 'weekend-course-' + state.area + '-' + (state.days === 2 ? '2day' : '1day') + '.ics';
      download(blobName, buildIcs(lastCourse, lastEval, { planResult: lastPlan }), 'text/calendar;charset=utf-8');
      toast('주말 일정표 .ics 를 내려받았습니다');
    } else if (act === 'ics_planb') {
      var pids = lastCourse.stops.map(function (s) { return s.place.id; });
      var pl = planB(state.area, state.days, state.party, state.budget, state.criterion, pids, chaos);
      var pbName = 'weekend-planb-insurance-' + state.area + '-' + (state.days === 2 ? '2day' : '1day') + '.ics';
      download(pbName, buildIcs(lastCourse, pl.eval, { planB: true, planEval: pl.eval, planResult: pl }), 'text/calendar;charset=utf-8');
      toast(pl.replaced.length ? ('플랜B 보험 .ics — ' + pl.replaced.length + '곳 교체한 대체 일정을 담았습니다') : ('플랜B 보험 .ics — 지금 코스가 최선이라 그대로 담았습니다'));
    } else if (act === 'save') saveCourse();
    else if (act === 'open_saved') {
      var it = readSaved().filter(function (x) { return x.id === el.getAttribute('data-id'); })[0];
      if (it) { state = JSON.parse(JSON.stringify(it.state)); if (!state.overrides) state.overrides = {}; chaos = it.chaos ? JSON.parse(JSON.stringify(it.chaos)) : {}; openSwap = null; planBApplied = null; syncUrl(); render(); toast('보관함 코스를 열었습니다'); }
    } else if (act === 'del_saved') {
      writeSaved(readSaved().filter(function (x) { return x.id !== el.getAttribute('data-id'); }));
      render();
      toast('보관함에서 삭제했습니다');
    } else if (act === 'restore_last') {
      var last = readLast();
      if (last && last.state) { state = JSON.parse(JSON.stringify(last.state)); if (!state.overrides) state.overrides = {}; openSwap = null; planBApplied = null; syncUrl(); render(); }
    }
  }

  // ─────────────────────────── GenRank.com API v2 연동·오류 안내 ───────────────────────────
  function apiEls() {
    return {
      status: document.getElementById('api-status'),
      slow: document.getElementById('slow-loading-banner'),
      error: document.getElementById('error-banner'),
      empty: document.getElementById('empty-banner'),
      info: document.getElementById('api-info-banner')
    };
  }
  function setBanner(el, html) {
    if (!el) return;
    if (html) { el.innerHTML = html; el.hidden = false; } else { el.innerHTML = ''; el.hidden = true; }
  }
  function fmtKst(iso) {
    if (!iso) return '';
    var d = new Date(iso);
    if (isNaN(d.getTime())) return String(iso);
    function p(n) { return (n < 10 ? '0' : '') + n; }
    var k = new Date(d.getTime() + 9 * 3600 * 1000);
    return k.getUTCFullYear() + '-' + p(k.getUTCMonth() + 1) + '-' + p(k.getUTCDate()) + ' ' + p(k.getUTCHours()) + ':' + p(k.getUTCMinutes()) + ' KST';
  }
  function apiErrorText(err) {
    if (!err) return '알 수 없는 오류';
    if (err.kind === 'timeout') return '응답 시간 초과(' + (API_TIMEOUT_MS / 1000) + '초)';
    if (err.kind === 'empty') return '빈 응답 — ' + (err.message || '순위 0건');
    if (err.kind === 'http') return (err.message || 'HTTP 오류');
    if (err.kind === 'cors') return err.message || 'CORS 차단 또는 401';
    return err.message || String(err);
  }
  function fetchWithTimeout(url, opts, ms) {
    opts = opts || {};
    return new Promise(function (resolve, reject) {
      var ctrl = (typeof AbortController !== 'undefined') ? new AbortController() : null;
      var done = false;
      var timer = setTimeout(function () {
        if (done) return;
        done = true;
        if (ctrl) { try { ctrl.abort(); } catch (e) {} }
        reject({ kind: 'timeout', message: url + ' 응답 시간 초과(' + ((ms || API_TIMEOUT_MS) / 1000) + '초)' });
      }, ms || API_TIMEOUT_MS);
      if (ctrl) opts.signal = ctrl.signal;
      fetch(url, opts).then(function (res) {
        if (done) return;
        done = true; clearTimeout(timer); resolve(res);
      }, function (err) {
        if (done) return;
        done = true; clearTimeout(timer);
        reject({ kind: 'network', message: (err && err.message) ? err.message : '네트워크 오류(CORS 차단 포함)' });
      });
    });
  }
  // (1) 실제 GenRank.com API v2 엔드포인트 호출 시도 — 키 없이 공개 호출.
  //     이 API는 CORS 헤더를 보내지 않아 브라우저에서는 차단(401/CORS)되는 것이 정상이고,
  //     그러면 checkDeployedSnapshot() 이 서버 주간 작업이 갱신한 스냅샷으로 폴백한다.
  function tryLiveApiCall() {
    var url = GENRANK_API_BASE + '/runs?language=ko&weeks=2';
    return fetchWithTimeout(url, { cache: 'no-store', credentials: 'omit', headers: { 'Accept': 'application/json' } }, API_TIMEOUT_MS)
      .then(function (res) {
        if (res.status === 401 || res.status === 403) {
          throw { kind: 'cors', message: 'HTTP ' + res.status + ' UNAUTHORIZED — 키는 서버(GitHub Actions 시크릿)에만 보관' };
        }
        if (!res.ok) throw { kind: 'http', message: 'HTTP ' + res.status + ' ' + res.statusText };
        return res.json();
      })
      .then(function (data) {
        apiState.liveOk = true;
        var runs = (data && data.runs) || [];
        var done = runs.filter(function (r) { return r.scope === 'national' && r.status === 'completed'; });
        done.sort(function (a, b) { return (a.week_start < b.week_start) ? 1 : -1; });
        return { ok: true, latest: done.length ? done[0].week_start : null };
      }, function (err) {
        apiState.liveOk = false;
        apiState.liveNote = (err && err.kind === 'timeout') ? '직접 호출 타임아웃' : 'CORS 또는 401 차단(서버 호출 전용 API)';
        throw err;
      });
  }
  function checkDeployedSnapshot() {
    if (apiState.sim) return simulatedSnapshotCheck();
    return fetchWithTimeout(API_STATUS_URL + '?ts=' + Date.now(), { cache: 'no-store', headers: { 'Accept': 'application/json' } }, API_TIMEOUT_MS)
      .then(function (res) {
        if (!res.ok) throw { kind: 'http', message: 'HTTP ' + res.status + ' ' + res.statusText + ' (' + API_STATUS_URL + ')' };
        return res.json();
      })
      .then(function (st) {
        if (!st || !st.edition_week) throw { kind: 'empty', message: '상태 파일에 에디션 정보가 없습니다(빈 결과)' };
        if (st.status === 'empty') throw { kind: 'empty', message: 'GenRank.com API가 빈 결과를 반환했습니다' };
        return st;
      });
  }
  function simulatedSnapshotCheck() {
    var sim = apiState.sim;
    return new Promise(function (resolve, reject) {
      if (sim === 'slow') {
        setTimeout(function () { resolve({ edition_week: D.meta.edition_week, checked_at_kst: null, status: 'unchanged', simulated: 'slow' }); }, API_SLOW_MS + 600);
      } else if (sim === 'error') {
        setTimeout(function () { reject({ kind: 'http', message: 'HTTP 503 UNAVAILABLE — GenRank.com API 색인 응답 없음 (테스트 시뮬레이션)' }); }, 40);
      } else if (sim === 'empty') {
        setTimeout(function () { reject({ kind: 'empty', message: 'rankings 0건 — API 빈 응답 (테스트 시뮬레이션)' }); }, 40);
      } else {
        resolve({ edition_week: D.meta.edition_week, checked_at_kst: null, status: 'unchanged', simulated: 'ok' });
      }
    });
  }
  function finishApiBusy() {
    apiState.busy = false;
    var btns = document.querySelectorAll('[data-act="api_refresh"]');
    for (var i = 0; i < btns.length; i++) { btns[i].disabled = false; btns[i].classList.remove('is-busy'); }
  }
  function apiRefresh(opts) {
    opts = opts || {};
    if (apiState.busy) return;
    apiState.busy = true;
    var els = apiEls();
    setBanner(els.slow, ''); setBanner(els.error, ''); setBanner(els.empty, ''); setBanner(els.info, '');
    if (els.status) els.status.textContent = 'GenRank.com API v2 확인 중…';
    var btns = document.querySelectorAll('[data-act="api_refresh"]');
    for (var i = 0; i < btns.length; i++) { btns[i].disabled = true; btns[i].classList.add('is-busy'); }
    var t0 = Date.now();
    var slowShown = false;
    var slowTimer = setTimeout(function () {
      slowShown = true;
      setBanner(els.slow, '<b>응답이 느립니다</b> — GenRank.com API v2 확인이 ' + (API_SLOW_MS / 1000) + '초 넘게 걸리고 있습니다. 먼저 캐시 스냅샷(' + esc(D.meta.edition_week) + ' 에디션)으로 화면을 표시하고 있습니다.');
    }, API_SLOW_MS);

    // 시뮬레이션(?sim=) 중에는 외부 GenRank API로 실제 요청을 보내지 않고 같은 상태를 재현한다.
    var liveStep = (opts.live && !apiState.sim)
      ? tryLiveApiCall().catch(function (err) { apiState.liveError = err; return null; })
      : Promise.resolve(null);

    liveStep.then(function () {
      return checkDeployedSnapshot();
    }).then(function (st) {
      clearTimeout(slowTimer);
      var elapsed = Date.now() - t0;
      apiState.last = { ok: true, st: st, elapsed: elapsed };
      var newest = st.edition_week && st.edition_week > D.meta.edition_week;
      var checkedTxt = st.checked_at_kst ? fmtKst(st.checked_at_kst) : '방금';
      if (newest) {
        setBanner(els.info, '<b>새 에디션 ' + esc(st.edition_week) + ' 배포됨</b> — 지금 화면은 ' + esc(D.meta.edition_week) + ' 기준입니다. <a href="' + esc(location.pathname) + '">페이지를 새로 고침</a>하면 새 순위로 코스가 다시 계산됩니다.');
        if (els.status) els.status.textContent = '에디션 ' + D.meta.edition_week + ' 표시 중 · 새 에디션 ' + st.edition_week + ' 배포됨 · 최근 확인 ' + checkedTxt;
      } else {
        var liveTxt = opts.live ? (apiState.liveOk ? ' · 브라우저 직접 호출 성공(/runs)' : ' · 브라우저 직접 호출은 ' + (apiState.liveNote || 'CORS/401 차단') + ' → 서버 주간 갱신 스냅샷 사용') : '';
        setBanner(els.info, '<b>GenRank.com API v2 스냅샷 최신</b> — 에디션 ' + esc(D.meta.edition_week) + ' · 방법론 v' + esc(D.meta.methodology_version) + ' · 확인 ' + esc(checkedTxt) + liveTxt + ' · 다음 에디션 ' + esc(D.meta.next_edition) + ' (일) 00:00 KST');
        if (els.status) els.status.textContent = '에디션 ' + D.meta.edition_week + ' · 방법론 v' + D.meta.methodology_version + ' · 최근 확인 ' + checkedTxt + ' · 주간 자동 갱신 매주 월·화 07:30 KST';
      }
      if (slowShown) {
        setBanner(els.slow, '<b>응답이 느렸습니다</b> — ' + (elapsed / 1000).toFixed(1) + '초 걸렸습니다(' + (API_SLOW_MS / 1000) + '초 기준). 캐시 스냅샷(' + esc(D.meta.edition_week) + ' 에디션)을 먼저 표시한 뒤 결과를 반영했습니다.');
      }
      finishApiBusy();
    }, function (err) {
      clearTimeout(slowTimer);
      var elapsed = Date.now() - t0;
      apiState.last = { ok: false, err: err, elapsed: elapsed };
      var fallback = '대신 캐시 스냅샷(<b>' + esc(D.meta.edition_week) + ' 에디션 · 방법론 v' + esc(D.meta.methodology_version) + ' · 빌드 ' + esc(D.meta.fetched_at) + '</b>)으로 표시 중입니다.';
      if (err && err.kind === 'empty') {
        setBanner(els.empty, '<b>빈 결과</b> — ' + esc(apiErrorText(err)) + '. ' + fallback +
          ' <span class="banner-acts"><button type="button" class="btn btn-mini" data-act="api_refresh">다시 불러오기</button>' +
          '<button type="button" class="btn btn-mini" data-act="reset_all">조건 초기화</button></span>');
        if (els.status) els.status.textContent = '빈 결과 — 캐시 스냅샷(' + D.meta.edition_week + ' 에디션) 표시 중';
      } else {
        setBanner(els.error, '<b>GenRank.com API 오류</b> — 원인: ' + esc(apiErrorText(err)) + '. ' + fallback +
          ' <span class="banner-acts"><button type="button" class="btn btn-mini" data-act="api_refresh">다시 시도</button></span>');
        if (els.status) els.status.textContent = '연결 오류 — 캐시 스냅샷(' + D.meta.edition_week + ' 에디션) 표시 중';
      }
      finishApiBusy();
    });
  }

  function onInput(ev) {
    var el = ev.target;
    if (!el || !el.getAttribute || el.getAttribute('data-act') !== 'filter') return;
    swapQuery = el.value || '';
    var panel = document.querySelector('.swap-panel[data-swap="' + openSwap + '"]');
    if (!panel || !course) return;
    var idx = -1;
    for (var i = 0; i < course.stops.length; i++) { if (course.stops[i].slot.key === openSwap) idx = i; }
    if (idx < 0) return;
    panel.outerHTML = renderSlotCandidates(course, idx);
    var inp = document.querySelector('.swap-panel[data-swap="' + openSwap + '"] .swap-filter');
    if (inp) { try { inp.focus(); if (inp.setSelectionRange) inp.setSelectionRange(inp.value.length, inp.value.length); } catch (e) {} }
  }

  // ─────────────────────────── 초기화 ───────────────────────────
  var course = null;
  var lastEval = null, lastNaiveEv = null, lastPlan = null;
  function init() {
    var m = /[?&]c=([^&#]+)/.exec(location.search);
    if (m) {
      var st = decodeState(decodeURIComponent(m[1]));
      if (st) state = st;
    }
    var cm = /[?&]chaos=([^&#]*)/.exec(location.search);
    if (cm) chaos = chaosFromStr(decodeURIComponent(cm[1]));
    var sim = /[?&]sim=(slow|error|empty|ok)/.exec(location.search);
    if (sim) apiState.sim = sim[1];
    document.addEventListener('click', onClick);
    document.addEventListener('input', onInput);
    render();
    document.documentElement.setAttribute('data-ready', '1');
    apiRefresh({ live: false });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  // 테스트·정적 검증용 노출
  window.WCP = {
    CFG: CFG, SLOTS: SLOTS, build: build, evaluate: evaluate, naiveAi: naiveAi, findings: findings,
    encodeState: encodeState, decodeState: decodeState, buildIcs: buildIcs, buildRecheckIcs: buildRecheckIcs, leg: leg, summarize: summarize,
    CHAOS_KEYS: CHAOS_KEYS, CHAOS_META: CHAOS_META, CHAOS_PRESETS: CHAOS_PRESETS,
    evaluateChaos: evaluateChaos, planB: planB, worstDayRanking: worstDayRanking, survivalScore: survivalScore,
    chaosToStr: chaosToStr, chaosFromStr: chaosFromStr,
    getChaos: function () { return JSON.parse(JSON.stringify(chaos)); },
    getState: function () { return JSON.parse(JSON.stringify(state)); },
    api: { base: GENRANK_API_BASE, docs: GENRANK_API_DOCS, refresh: apiRefresh, live: tryLiveApiCall,
           state: function () { return JSON.parse(JSON.stringify({ busy: apiState.busy, sim: apiState.sim, liveOk: apiState.liveOk, liveNote: apiState.liveNote, last: apiState.last })); } }
  };
})();
