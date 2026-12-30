/* AI 주말 코스 동선 검증기 — 꽃한소담 (v9)
 * GenRank.com 순위(2026-12-27 에디션) + OpenStreetMap 좌표를 엮어
 * 주말 코스 타임라인·이동·예상 지출·영업 조건 충돌을 계산한다.
 * scripts/course_core.py 와 같은 산식(거리·이동·영업조건)을 쓴다.
 */
(function () {
  'use strict';

  var D = window.COURSE_DATA;
  if (!D) return;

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

  // ─────────────────────────── 상태 ───────────────────────────
  var DEFAULT_STATE = { area: 'seongsu', days: 1, party: 2, budget: 100000, criterion: 'ai', overrides: {} };
  var state = { area: DEFAULT_STATE.area, days: DEFAULT_STATE.days, party: DEFAULT_STATE.party, budget: DEFAULT_STATE.budget, criterion: DEFAULT_STATE.criterion, overrides: {} };
  var openSwap = null;      // 열려 있는 교체 목록의 slot key
  var lastCourse = null;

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
    return base + '?c=' + encodeState(st);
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
    var pool = area.pools[slot.type].filter(function (id) { return !usedElse[id]; }).map(function (id) { return PL[id]; });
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
        '</div>' +
        '<div class="cand-side">' + deltaTxt +
          (cur ? '' : '<button type="button" class="btn btn-swap" data-act="pick" data-slot="' + slot.key + '" data-place="' + c.id + '">이 정류장으로</button>') +
        '</div>' +
      '</li>';
    }).join('');
    return '<div class="swap-panel" data-swap="' + slot.key + '">' +
      '<div class="swap-head"><b>' + esc(slot.label) + ' 후보 ' + pool.length + '곳</b>' +
      '<span>GenRank 순위·이동 거리·도착 시각의 영업조건을 함께 표시합니다.</span>' +
      (state.overrides[slot.key] ? '<button type="button" class="btn btn-text" data-act="reset_slot" data-slot="' + slot.key + '">기본 추천으로 되돌리기</button>' : '') +
      '<button type="button" class="btn btn-text" data-act="close_swap" aria-label="후보 닫기">닫기</button></div>' +
      '<ul class="cand-list">' + rows + '</ul>' +
    '</div>';
  }

  function renderTimeline(course) {
    var html = '', dayDone = {};
    for (var i = 0; i < course.stops.length; i++) {
      var s = course.stops[i];
      if (s.slot.day === 2 && !dayDone[2]) {
        dayDone[2] = true;
        html += '<li class="day-sep"><span>2일차 · 일요일</span><small>숙소에서 출발 (' + esc(course.stops[i - 1].place.name) + ')</small></li>';
      }
      if (i > 0 && s.slot.day === 1 && s.isFirst === false && s.slot.day !== course.stops[i - 1].slot.day) { /* noop */ }
      // 이동 구간
      html += '<li class="leg" data-mode="' + s.leg.mode + '">' +
        '<span class="leg-line" aria-hidden="true"></span>' +
        '<span class="leg-info">' + MODE_ICON[s.leg.mode] + '<span>' + (i === 0 ? '권역 중심에서 ' : (s.slot.day !== course.stops[i - 1].slot.day ? '숙소에서 ' : '')) + esc(legText(s.leg)) + '</span></span>' +
      '</li>';
      var p = s.place, gr = p.gr;
      var open = openSwap === s.slot.key;
      html += '<li class="stop' + (s.cond.hard.length ? ' has-hard' : '') + (open ? ' is-open' : '') + '" data-slot="' + s.slot.key + '" data-place="' + p.id + '">' +
        '<div class="stop-time"><b>' + s.arriveText + '</b><span>– ' + s.departText + '</span><em>' + s.slot.dur + '분</em></div>' +
        '<div class="stop-body">' +
          '<div class="stop-head">' +
            '<span class="stop-kind kind-' + p.type + '">' + esc(s.slot.label) + '</span>' +
            '<span class="rank-chip"><a href="' + gr.url + '" target="_blank" rel="noopener">GenRank ' + esc(gr.catLabel) + ' <b>' + gr.rank + '위</b></a>' + deltaChip(gr.prev, gr.rank) + '</span>' +
          '</div>' +
          '<h3 class="stop-name">' + esc(p.name) + '</h3>' +
          '<p class="stop-meta"><span>' + esc(p.address) + '</span><span>' + esc(hoursLine(p)) + '</span><span>' + fmtWon(s.price) + ' <small>' + esc(p.priceUnit) + '</small></span></p>' +
          (p.note ? '<p class="stop-note">' + esc(p.note) + '</p>' : '') +
          '<div class="stop-flags">' + flagsFor(s) + '</div>' +
          '<div class="stop-actions">' +
            '<button type="button" class="btn btn-swap" data-act="swap" data-slot="' + s.slot.key + '" aria-expanded="' + (open ? 'true' : 'false') + '">' + ICON.swap + '다른 후보로 교체</button>' +
            '<a class="stop-link" href="' + gr.url + '" target="_blank" rel="noopener">순위 근거</a>' +
            '<a class="stop-link" href="' + gr.entityUrl + '" target="_blank" rel="noopener">' + esc(p.brand) + ' GenRank</a>' +
          '</div>' +
          (open ? renderSlotCandidates(course, i) : '') +
        '</div>' +
      '</li>';
    }
    return html;
  }

  function summarize(course) {
    var t = course.total;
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

  function renderSummary(course) {
    var s = summarize(course);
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

  // ─────────────────────────── 지도 SVG ───────────────────────────
  function renderMap(course) {
    var W = 400, H = 300, PAD = 34;
    var area = AR[course.areaId], c = area.center;
    var cosLat = Math.cos(rad(c.lat));
    function proj(lat, lng) { return { x: (lng - c.lng) * cosLat, y: -(lat - c.lat) }; }
    var pts = course.stops.map(function (s) { return { s: s, p: proj(s.place.lat, s.place.lng) }; });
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
    var cxy = { x: X(proj(c.lat, c.lng)), y: Y(proj(c.lat, c.lng)) };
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
      var n = i + 1, hard = q.s.cond.hard.length > 0;
      svg += '<g class="map-pin' + (hard ? ' pin-hard' : '') + '" data-slot="' + q.s.slot.key + '">' +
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

    var legend = course.stops.map(function (s, i) {
      return '<li><span class="lg-num">' + (i + 1) + '</span><span class="lg-name">' + esc(s.place.name) + '</span><span class="lg-type">' + esc(TYPE_LABEL[s.place.type]) + '</span></li>';
    }).join('');
    return '<figure class="map-fig">' +
      '<div class="map-head"><h2 class="panel-title">동선 지도</h2><span class="map-sub">' + esc(area.name) + ' · ' + (course.days === 2 ? '1박 2일' : '당일치기') + '</span></div>' +
      svg +
      '<figcaption><ol class="map-legend">' + legend + '</ol>' +
      '<p class="map-note">권역 중심 기준 좌표 투영(등비). 실선 도보 · 점선 대중교통 · 파선 택시. 권역 밖 후보는 가장자리 표시. 좌표: OpenStreetMap</p></figcaption>' +
    '</figure>';
  }

  // ─────────────────────────── 발견 카드 ───────────────────────────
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
          (dp !== 0 ? ' · 예산 ' + (dp > 0 ? '+' : '−') + fmtWon(Math.abs(dp)) : '')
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
          ' · 1인 지출 ' + (dpp === 0 ? '0원' : (dpp > 0 ? '+' : '−') + fmtWon(Math.abs(dpp)))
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
      cards.push({ kind: 'conflict', title: '영업 조건 충돌 ' + hardNaive.length + '건 — AI 1위를 그대로 넣으면 안 되는 이유', lead: parts.join(' / '), rows: [], line: '지금 코스 영업조건 충돌 ' + cur.total.hard + '건 · 피크타임 겹침 ' + cur.total.soft + '곳' });
    } else if (cur.total.hard > 0) {
      var curHard = [];
      cur.stops.forEach(function (s) { s.cond.hard.forEach(function (h) { curHard.push(s.slot.label + ' ' + s.arriveText + ' ' + s.place.name + ' — “' + h.text + '”'); }); });
      cards.push({
        kind: 'conflict', title: '지금 코스 영업 조건 충돌 ' + cur.total.hard + '건 — 직접 교체한 정류장 확인',
        lead: curHard.join(' / ') + '. 같은 정류장의 다른 후보 중 ‘도착 OK’인 곳으로 바꾸거나 도착 시각을 늦추세요.',
        rows: [], line: '검사 규칙: 오픈 전 도착 · 마감 초과 · 브레이크타임 겹침 · 체크인 전 도착'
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
        rows: [], line: '검사 규칙: 오픈 전 도착 · 마감 초과 · 브레이크타임 겹침 · 체크인 전 도착'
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
        line: '‘AI 최다 추천’ 기준은 GenRank 백분위(순위÷전체)로 고르기 때문에, 권역 밖 스팟이 1순위가 될 수 있습니다.'
      });
    }

    // 4) 숙소 카드
    var stayCands = area.pools.stay.map(function (id) { return { p: PL[id], d: haversine(area.center, PL[id]) }; }).sort(function (a, b) { return a.d - b.d; });
    var nearStay = stayCands[0];
    var stayStop = null; cur.stops.forEach(function (s) { if (s.place.type === 'stay') stayStop = s; });
    var stayLine = (course.days === 2 && stayStop ? '지금 숙소: ' + stayStop.place.name + '(' + stayStop.place.gr.rank + '위) — 중심에서 ' + stayStop.fromCenterKm.toFixed(1) + 'km, 체크인 ' + stayStop.place.stay.checkin + ', 1박 ' + fmtWon(stayStop.place.price) + '(2인 1실). ' : '') +
      '가장 가까운 GenRank 숙소는 ' + nearStay.p.name + '(' + nearStay.p.gr.rank + '위) ' + nearStay.d.toFixed(1) + 'km · ' + legText(leg(area.center, nearStay.p)) + ' — 1박 ' + fmtWon(nearStay.p.price) + ' / 체크인 ' + nearStay.p.stay.checkin + '.';
    cards.push({ kind: 'stay', title: course.days === 2 ? '숙소 동선 검증' : '1박 2일로 바꾸면 붙는 숙소', lead: stayLine, rows: stayCands.slice(0, 3).map(function (x) { return [x.p.name + ' · ' + x.p.gr.rank + '위', x.d.toFixed(1) + 'km · 1박 ' + fmtWon(x.p.price) + ' · 체크인 ' + x.p.stay.checkin]; }), line: '' });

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
      rows: [], line: ''
    });

    return cards.slice(0, 5);
  }

  function renderFindings(course) {
    var cards = findings(course);
    return cards.map(function (c) {
      var rows = (c.rows && c.rows.length) ? '<dl class="find-rows">' + c.rows.map(function (r) { return '<div><dt>' + esc(r[0]) + '</dt><dd>' + esc(r[1]) + '</dd></div>'; }).join('') + '</dl>' : '';
      return '<article class="find find-' + c.kind + '">' +
        '<h3 class="find-title">' + esc(c.title) + '</h3>' +
        '<p class="find-lead">' + esc(c.lead) + '</p>' + rows +
        (c.line ? '<p class="find-line">' + esc(c.line) + '</p>' : '') +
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
  function renderSaved() {
    var saved = readSaved();
    var last = readLast();
    var html = '<div class="saved-head"><h2 class="panel-title">주말 코스 보관함</h2><span class="saved-count">' + saved.length + '개 저장됨 · 이 브라우저(localStorage)에만 보관</span></div>';
    if (last && last.state && JSON.stringify(last.state) !== JSON.stringify(state)) {
      html += '<div class="saved-last"><span>지난번 보던 코스: <b>' + esc(autoName(last.state, null)) + '</b></span><button type="button" class="btn btn-text" data-act="restore_last">이어서 보기</button></div>';
    }
    if (!saved.length) {
      html += '<p class="saved-empty">아직 저장한 코스가 없습니다. 위 코스에서 <b>보관함에 저장</b>을 누르면 브라우저에 남아 다음 주말에 다시 열 수 있습니다.</p>';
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
    return html;
  }

  // ─────────────────────────── 전체 렌더 ───────────────────────────
  function render() {
    course = build(state.area, state.days, state.party, state.budget, state.criterion, state.overrides);
    lastCourse = course;
    var controls = document.getElementById('ctl-root');
    if (controls) controls.innerHTML = renderControls();
    var sum = document.getElementById('summary');
    if (sum) sum.innerHTML = renderSummary(course);
    var tl = document.getElementById('timeline');
    if (tl) tl.innerHTML = renderTimeline(course);
    var mp = document.getElementById('map');
    if (mp) mp.innerHTML = renderMap(course);
    var fd = document.getElementById('findings');
    if (fd) fd.innerHTML = renderFindings(course);
    var sv = document.getElementById('saved');
    if (sv) sv.innerHTML = renderSaved();
    var mb = document.getElementById('mobile-bar');
    if (mb) {
      var s = summarize(course);
      mb.innerHTML = '<span class="mb-txt"><b>' + s.km + ' · ' + s.min + '</b> · 1인 ' + s.perPerson + ' · 충돌 ' + s.hard + '</span>' +
        '<button type="button" class="btn btn-mini" data-act="save">' + ICON.save + '저장</button>' +
        '<button type="button" class="btn btn-mini" data-act="ics">' + ICON.cal +'.ics</button>';
    }
    document.body.setAttribute('data-area', state.area);
    document.body.setAttribute('data-days', state.days);
    document.body.setAttribute('data-criterion', state.criterion);
  }

  // ─────────────────────────── 액션 ───────────────────────────
  function setState(patch, opts) {
    opts = opts || {};
    var prev = { area: state.area, days: state.days, criterion: state.criterion };
    Object.keys(patch).forEach(function (k) { state[k] = patch[k]; });
    if (!opts.keepOverrides && (patch.area !== undefined || patch.days !== undefined || patch.criterion !== undefined)) {
      if (prev.area !== state.area || prev.days !== state.days || prev.criterion !== state.criterion) state.overrides = {};
    }
    openSwap = null;
    if (history.replaceState) {
      var u = location.pathname + '?c=' + encodeState(state);
      history.replaceState(null, '', u);
    }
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
  function buildIcs(course) {
    var area = AR[course.areaId];
    var stamp = (function () { var n = new Date(Date.now() + 9 * 3600 * 1000); return n.getUTCFullYear() + pad2(n.getUTCMonth() + 1) + pad2(n.getUTCDate()) + 'T' + pad2(n.getUTCHours()) + pad2(n.getUTCMinutes()) + pad2(n.getUTCSeconds()) + 'Z'; })();
    var lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//꽃한소담//AI 주말 코스 동선 검증기 v9//KO', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', 'X-WR-CALNAME:' + icsEscape('주말 코스 · ' + area.name), 'X-WR-TIMEZONE:Asia/Seoul',
      'BEGIN:VTIMEZONE', 'TZID:Asia/Seoul', 'BEGIN:STANDARD', 'DTSTART:19700101T000000', 'TZOFFSETFROM:+0900', 'TZOFFSETTO:+0900', 'TZNAME:KST', 'END:STANDARD', 'END:VTIMEZONE'];
    course.stops.forEach(function (s, i) {
      var p = s.place, dayOffset = s.slot.day === 2 ? 1 : 0;
      var dtStart = icsDate(dayOffset, s.arrive), dtEnd = icsDate(dayOffset, s.depart);
      var desc = [
        s.slot.label + ' · ' + p.name,
        'GenRank ' + p.gr.catLabel + ' ' + p.gr.rank + '위 (' + D.meta.edition_week + ' 에디션, 출처: GenRank.com)',
        '주소: ' + p.address,
        '예상 ' + fmtWon(s.price) + ' / ' + p.priceUnit,
        (p.type === 'stay' ? '체크인 ' + p.stay.checkin + ' · 체크아웃 ' + p.stay.checkout : '영업시간 ' + p.hours.label),
        (i === 0 ? '권역 중심에서 ' : '이전 정류장에서 ') + legText(s.leg),
        s.cond.hard.length ? ('주의: ' + s.cond.hard.map(function (h) { return h.text; }).join(' / ')) : ''
      ].filter(Boolean).join('\n');
      lines.push('BEGIN:VEVENT');
      lines.push('UID:wcp-' + course.areaId + '-' + course.days + 'd-' + course.criterion + '-' + i + '@genrank-weekend-planner');
      lines.push('DTSTAMP:' + stamp);
      lines.push('DTSTART;TZID=Asia/Seoul:' + dtStart);
      lines.push('DTEND;TZID=Asia/Seoul:' + dtEnd);
      lines.push('SUMMARY:' + icsEscape(s.slot.label + ' · ' + p.name + ' (GenRank ' + p.gr.rank + '위)'));
      lines.push('LOCATION:' + icsEscape(p.address));
      lines.push('DESCRIPTION:' + icsEscape(desc));
      lines.push('URL:https://leeminkey-ui.github.io/genrank-trust-checker/?c=' + encodeState(state));
      lines.push('BEGIN:VALARM', 'TRIGGER:-PT15M', 'ACTION:DISPLAY', 'DESCRIPTION:' + icsEscape(s.slot.label + ' 출발 15분 전'), 'END:VALARM');
      lines.push('END:VEVENT');
    });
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
    var item = { id: id, name: autoName(state, c), state: JSON.parse(JSON.stringify(state)), savedAt: stamp, edition: D.meta.edition_week };
    saved.unshift(item);
    if (saved.length > 12) saved = saved.slice(0, 12);
    writeSaved(saved);
    render();
    toast('보관함에 저장했습니다 — ' + item.name);
  }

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
      render();
      if (openSwap) {
        var panel = document.querySelector('.swap-panel[data-swap="' + openSwap + '"]');
        if (panel && panel.scrollIntoView) panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    } else if (act === 'close_swap') { openSwap = null; render(); }
    else if (act === 'pick') {
      var slot = el.getAttribute('data-slot'), place = el.getAttribute('data-place');
      state.overrides[slot] = place;
      openSwap = null;
      if (history.replaceState) history.replaceState(null, '', location.pathname + '?c=' + encodeState(state));
      writeLast(state);
      render();
      toast(PL[place].name + '(으)로 교체 — 이동·예산·영업조건을 다시 계산했습니다');
    } else if (act === 'reset_slot') {
      delete state.overrides[el.getAttribute('data-slot')];
      openSwap = null;
      if (history.replaceState) history.replaceState(null, '', location.pathname + '?c=' + encodeState(state));
      render();
    } else if (act === 'reset_all') {
      state.overrides = {}; openSwap = null; render();
    } else if (act === 'copy') {
      copyText(urlFor(state)).then(function (ok) { toast(ok ? '공유 링크를 복사했습니다' : '공유 링크: ' + urlFor(state)); });
    } else if (act === 'ics') {
      var blobName = 'weekend-course-' + state.area + '-' + (state.days === 2 ? '2day' : '1day') + '.ics';
      download(blobName, buildIcs(lastCourse), 'text/calendar;charset=utf-8');
      toast('주말 일정표 .ics 를 내려받았습니다');
    } else if (act === 'save') saveCourse();
    else if (act === 'open_saved') {
      var it = readSaved().filter(function (x) { return x.id === el.getAttribute('data-id'); })[0];
      if (it) { state = JSON.parse(JSON.stringify(it.state)); openSwap = null; if (history.replaceState) history.replaceState(null, '', location.pathname + '?c=' + encodeState(state)); render(); toast('보관함 코스를 열었습니다'); }
    } else if (act === 'del_saved') {
      writeSaved(readSaved().filter(function (x) { return x.id !== el.getAttribute('data-id'); }));
      render();
      toast('보관함에서 삭제했습니다');
    } else if (act === 'restore_last') {
      var last = readLast();
      if (last && last.state) { state = JSON.parse(JSON.stringify(last.state)); openSwap = null; render(); }
    }
  }

  // ─────────────────────────── 초기화 ───────────────────────────
  var course = null;
  function init() {
    var m = /[?&]c=([^&#]+)/.exec(location.search);
    if (m) {
      var st = decodeState(decodeURIComponent(m[1]));
      if (st) state = st;
    }
    document.addEventListener('click', onClick);
    render();
    document.documentElement.setAttribute('data-ready', '1');
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  // 테스트·정적 검증용 노출
  window.WCP = {
    CFG: CFG, SLOTS: SLOTS, build: build, evaluate: evaluate, naiveAi: naiveAi, findings: findings,
    encodeState: encodeState, decodeState: decodeState, buildIcs: buildIcs, leg: leg, summarize: summarize,
    getState: function () { return JSON.parse(JSON.stringify(state)); }
  };
})();
