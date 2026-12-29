/* ==========================================================================
   AI 추천 신뢰도 검증기 · 꽃한소담
   GenRank.com API v2 스냅샷(data/genrank_snapshot.json)을 읽어,
   "AI가 왜 이 브랜드를 1위로 추천했는지"를 합의도·출처·다양성·안정성으로 역추적한다.

   모든 점수는 브라우저에서 이 파일의 순수 함수로 계산된다(서버·API 키 없음).
   출처: GenRank.com
   ========================================================================== */
(() => {
  "use strict";

  const DATA_ROOT = document.documentElement.dataset.root || "";
  const DATA_URL = `${DATA_ROOT}data/genrank_snapshot.json`;
  const STATIC_CAT = document.documentElement.dataset.cat || "";
  const STATIC_PAGE = document.documentElement.dataset.page || "";
  const SITE = "https://www.genrank.com/ko-kr";
  const MAXW_GRADE = { green: 75, yellow: 60 };
  const TRAY_MAX = 3;
  const TRAY_KEY = "genrank.tray.v1";
  const CHECKLIST_KEY = "genrank.checklist.v1";
  /* GenRank.com 한국 지수: 주는 일요일 00:00(KST)에 시작하고, 에디션은 보통 그로부터 2일 뒤 completed가 된다.
     브라우저는 API 키 없이(CORS 없음) GenRank API를 직접 부를 수 없어, ‘최신 주차 확인’은 주차 달력과 스냅샷 메타데이터를 대조한다. */
  const EDITION = { readyDaysAfter: 2 };

  /* ── 출처 유형 메타 (GenRank 소스 페이지의 9개 유형 + 공식 홈페이지 보조 유형) ── */
  const TYPE_META = {
    public:    { label: "공공",      color: "#1f6b4a", weight: 1.0,  desc: "정부·공공기관·공식 문서" },
    reference: { label: "참고 자료", color: "#2a7f8f", weight: 0.9,  desc: "백과·위키·사전" },
    official:  { label: "공식 사이트", color: "#c8472b", weight: 0.9,  desc: "브랜드 공식 홈페이지" },
    media:     { label: "언론",      color: "#3b6ea5", weight: 0.85, desc: "뉴스·언론 보도" },
    directory: { label: "리뷰·중개", color: "#7c5cbf", weight: 0.5,  desc: "리뷰·예약·중개 플랫폼" },
    shopping:  { label: "쇼핑",      color: "#d48a2a", weight: 0.5,  desc: "쇼핑몰·상품 페이지" },
    other:     { label: "기타",      color: "#a39a89", weight: 0.4,  desc: "기타·분류 전" },
    portal:    { label: "포털",      color: "#4f9a63", weight: 0.35, desc: "포털·블로그 플랫폼" },
    social:    { label: "소셜",      color: "#d6487e", weight: 0.3,  desc: "SNS·영상" },
    community: { label: "커뮤니티",  color: "#9b5715", weight: 0.3,  desc: "카페·커뮤니티" },
  };
  const AUTH_TYPES = new Set(["public", "media", "reference", "official"]);

  const SIGNAL_META = {
    consensus: { name: "AI 합의도",   weight: 0.30, tab: "consensus", question: "AI 6곳이 얼마나 고르게 이 브랜드를 1위로 꼽았나" },
    quality:   { name: "출처 품질",   weight: 0.30, tab: "sources",   question: "인용된 출처가 공신력 있는 곳인가" },
    diversity: { name: "출처 다양성", weight: 0.15, tab: "sources",   question: "한쪽 출처에 쏠리지 않고 골고루 인용됐나" },
    stability: { name: "4주 안정성",  weight: 0.25, tab: "stability", question: "순위가 일시적이지 않고 유지되고 있나" },
  };

  const LEVELS = {
    green:  { label: "근거 탄탄",     lamp: "초록불", desc: "AI 6곳이 고르게 추천하고, 출처·순위 안정성도 무난해요." },
    yellow: { label: "교차 확인 필요", lamp: "노랑불", desc: "추천은 되지만 근거가 한쪽에 쏠려 있어요. 다른 AI나 공식 자료로 한 번 더 확인해 보세요." },
    red:    { label: "근거 취약",     lamp: "빨강불", desc: "추천 근거가 얇거나 순위가 불안정해요. 광고·후기성 글 위주인지 꼭 확인하세요." },
  };

  const TABS = [
    { id: "summary",   no: "①", label: "요약 & 비교" },
    { id: "consensus", no: "②", label: "AI 6곳 합의" },
    { id: "sources",   no: "③", label: "출처 추적" },
    { id: "answers",   no: "④", label: "실제 질문·답변" },
    { id: "stability", no: "⑤", label: "4주 안정성" },
  ];

  const FEATURED = ["software-ai", "services-financial-banks", "services-financial-insurance", "services-health-checkup", "products-home-water-purifiers", "products-pets-dog-food"];
  const QUICK = [
    { label: "AI 추천", nav: "#/c/software-ai" },
    { label: "은행 추천", nav: "#/c/services-financial-banks" },
    { label: "보험", nav: "#/c/services-financial-insurance" },
    { label: "건강검진", nav: "#/c/services-health-checkup" },
    { label: "정수기", nav: "#/c/products-home-water-purifiers" },
    { label: "강아지 사료", nav: "#/c/products-pets-dog-food" },
  ];
  const SEARCH_SUGGEST = ["은행", "보험", "AI", "스타벅스", "강아지 사료", "정수기", "건강검진"];

  /* ── v6: monochrome line icons (same paths as ICONS in build_static.py) ── */
  const ICONS = {
    grid: '<rect x="4" y="4" width="6.5" height="6.5" rx="1"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1"/>',
    pulse: '<path d="M3 12h4l2.5-6 4.5 12 2.5-6H21"/>',
    card: '<rect x="3" y="6" width="18" height="12" rx="2"/><circle cx="12" cy="12" r="2.4"/><path d="M6.5 9.5v5M17.5 9.5v5"/>',
    bag: '<path d="M5.5 8h13l-1 11h-11l-1-11z"/><path d="M9 8V6.5a3 3 0 0 1 6 0V8"/>',
    cup: '<path d="M5 9h11v4.5a4.5 4.5 0 0 1-4.5 4.5h-2A4.5 4.5 0 0 1 5 13.5V9z"/><path d="M16 10.5h1.6a2.2 2.2 0 0 1 0 4.4H16"/><path d="M8 3.5v3M11.5 3.5v3"/>',
    doc: '<path d="M6 3.5h8l4 4V20.5H6z"/><path d="M14 3.5v4h4"/><path d="M9 12h6M9 15.5h4"/>',
    eye: '<path d="M2.5 12S6 5.8 12 5.8 21.5 12 21.5 12 18 18.2 12 18.2 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.6"/>',
    cpu: '<rect x="7" y="7" width="10" height="10" rx="1.6"/><path d="M9.5 3v4M14.5 3v4M9.5 17v4M14.5 17v4M3 9.5h4M3 14.5h4M17 9.5h4M17 14.5h4"/>',
    trend: '<path d="M3.5 17.5l5.5-5.5 4 3.5 6.5-7.5"/><path d="M15 8h5v5"/>',
    shield: '<path d="M12 3.2l7 2.8v5.2c0 4.3-2.8 7.6-7 9.3-4.2-1.7-7-5-7-9.3V6l7-2.8z"/><path d="M8.8 12l2.2 2.2 4.2-4.4"/>',
    target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3.8"/><circle cx="12" cy="12" r="0.9" fill="currentColor" stroke="none"/>',
    message: '<path d="M4 5.5h16V16H9.5L4 20V5.5z"/><path d="M8 9.5h8M8 12.5h5"/>',
    share: '<path d="M12 15V4"/><path d="M8 8l4-4 4 4"/><path d="M5 13.5V19h14v-5.5"/>',
    link: '<path d="M13.5 5H19v5.5"/><path d="M19 5l-8 8"/><path d="M11 6.5H6V19h12.5v-5"/>',
    refresh: '<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3"/><path d="M19.5 4v4.5H15"/>',
    flame: '<path d="M12 3.2c.9 3 4.8 4.4 4.8 8.8a4.8 4.8 0 0 1-9.6 0c0-1.8.8-2.8 1.9-3.9.3 1.2 1 2 1.9 2 0-2.8.5-4.9 1-6.9z"/>',
    bolt: '<path d="M13.5 3L5 13.5h6l-1 7.5 8.5-11h-6l1-7z"/>',
    clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.2 2"/>',
    calendar: '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M8.5 3v4M15.5 3v4"/>',
    clipboard: '<rect x="5.5" y="5" width="13" height="15.5" rx="2"/><path d="M9 5V3.8h6V5"/><path d="M9 11h6M9 15h4"/>',
    check: '<path d="M5 12.5l4.3 4.3L19 7"/>',
    x: '<path d="M6 6l12 12M18 6L6 18"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    search: '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
    chart: '<path d="M4 20V4"/><path d="M4 20h16"/><path d="M7.5 16l4-5 3.5 3 5-7"/>',
    columns: '<rect x="4" y="5" width="6" height="14" rx="1"/><rect x="14" y="5" width="6" height="14" rx="1"/>',
    info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 7.8h.01"/>',
    edit: '<path d="M4 20h4L19 9l-4-4L4 16v4z"/><path d="M13.5 6.5l4 4"/>',
    flower: '<circle cx="12" cy="6" r="2.6"/><circle cx="17.2" cy="9.8" r="2.6"/><circle cx="15.2" cy="15.9" r="2.6"/><circle cx="8.8" cy="15.9" r="2.6"/><circle cx="6.8" cy="9.8" r="2.6"/>',
    user: '<circle cx="12" cy="8.5" r="3.5"/><path d="M5 20c.8-3.6 3.5-5.5 7-5.5s6.2 1.9 7 5.5"/>',
    bookmark: '<path d="M6.5 3.5h11v17l-5.5-3.8-5.5 3.8z"/>',
    wand: '<path d="M5 19L15.5 8.5"/><path d="M14 7l3.5 3.5"/><path d="M18.5 3v3M17 4.5h3M7 4v2M6 5h2"/>',
  };
  function icon(name, cls = "") {
    const body = ICONS[name] || ICONS.info;
    return `<svg class="ico${cls ? " " + cls : ""}" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;
  }

  const plainTitle = (s) => String(s ?? "").replace(/[\u{1F000}-\u{1FAFF}\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u2300-\u23FF\u2713\u2714]/gu, "").replace(/\s{2,}/g, " ").trim();

  /* ── 구매 전 3단계 팩트체크: 브랜드명이 자동으로 들어가는 공공·공식 딥링크 ── */
  const FACTCHECK_QUERY = {
    consumer24: (q) => `https://www.consumer.go.kr/user/ftc/consumer/totsearch/441/selectTotSearch.do?q=${q}`,
    foodsafe: (q) => `https://www.foodsafetykorea.go.kr/portal/search/searchSelect.do?query=${q}`,
    fine: (q) => `https://www.fss.or.kr/fss/search/search/list.do?query=${q}&siteIdKey=fine%40`,
    hira: (q) => `https://www.hira.or.kr/co/search.do?query=${q}`,
  };
  const FACTCHECK_DEEPLINKS = [
    { id: "consumer24", label: "소비자24 리콜·피해구제", step: 1, make: (q) => `https://www.consumer.go.kr/user/ftc/consumer/totsearch/441/selectTotSearch.do?q=${q}` },
    { id: "foodsafe", label: "식품안전나라 회수·판매중지", step: 1, make: (q) => `https://www.foodsafetykorea.go.kr/portal/search/searchSelect.do?query=${q}` },
    { id: "fine", label: "금감원 파인 (FSS 통합검색)", step: 1, make: (q) => `https://www.fss.or.kr/fss/search/search/list.do?query=${q}&siteIdKey=fine%40` },
    { id: "hira", label: "심평원 병원평가·통합검색", step: 1, make: (q) => `https://www.hira.or.kr/co/search.do?query=${q}` },
    { id: "danawa", label: "다나와 최저가", step: 3, make: (q) => `https://search.danawa.com/dsearch.php?query=${q}` },
    { id: "naverShop", label: "네이버 쇼핑 최저가", step: 3, make: (q) => `https://search.shopping.naver.com/search/all?query=${q}` },
    { id: "naverMap", label: "네이버 지도 방문자 리뷰", step: 3, make: (q) => `https://map.naver.com/p/search/${q}` },
  ];
  function factcheckLinksFor(brand) {
    const q = encodeURIComponent(brand);
    return FACTCHECK_DEEPLINKS.map((d) => ({ id: d.id, label: d.label, step: d.step, url: d.make(q) }));
  }

  /* ── 검증 뒤 바로 할 행동: 공식 확인처 (카테고리별) ──────── */
  const FACT_LINKS = {
    consumer24: ["소비자24 · 한국소비자원", "https://www.consumer.go.kr"],
    foodsafe: ["식품안전나라 · 식약처", "https://www.foodsafetykorea.go.kr"],
    fine: ["금융소비자 정보포털 파인", "https://fine.fss.or.kr/fine/main/main.do"],
    ftc: ["공정거래위원회", "https://www.ftc.go.kr"],
    hira: ["건강보험심사평가원 병원평가", "https://www.hira.or.kr"],
    kca: ["한국소비자원", "https://www.kca.go.kr"],
    visitkr: ["한국관광공사 대한민국 구석구석", "https://www.visitkorea.or.kr"],
    car365: ["자동차365 통합이력조회", "https://www.car365.go.kr"],
    energy: ["에너지효율등급 · 한국에너지공단", "https://eep.energy.or.kr"],
  };
  const CAT_FACTCHECK = {
    "services-restaurant-brands": ["foodsafe", "consumer24"],
    "places-cafes": ["foodsafe", "consumer24"],
    "products-food-coffee": ["foodsafe", "consumer24"],
    "services-financial-banks": ["fine", "consumer24"],
    "services-financial-creditcards": ["fine", "consumer24"],
    "services-financial-insurance": ["fine", "consumer24"],
    "software-ai": ["consumer24", "ftc"],
    "services-telecom-mobile": ["consumer24", "ftc"],
    "software-ecommerce": ["consumer24", "ftc"],
    "content-tv": ["consumer24", "ftc"],
    "products-beauty": ["foodsafe", "consumer24"],
    "products-health-vitamins": ["foodsafe", "consumer24"],
    "products-home-vacuums": ["consumer24", "energy"],
    "products-home-mattresses": ["consumer24", "kca"],
    "products-home-water-purifiers": ["consumer24", "energy"],
    "products-pets-dog-food": ["foodsafe", "consumer24"],
    "products-pets-cat-food": ["foodsafe", "consumer24"],
    "places-accommodations": ["consumer24", "visitkr"],
    "services-travel-booking": ["consumer24", "visitkr"],
    "services-fitness-gyms": ["consumer24", "ftc"],
    "services-health-checkup": ["hira", "consumer24"],
    "services-health-dental": ["hira", "consumer24"],
    "places-study-cafes": ["consumer24", "ftc"],
    "services-auto-repair": ["car365", "consumer24"],
    "products-electronics-computers": ["consumer24", "energy"],
    "products-electronics-phones": ["consumer24", "kca"],
  };
  const GROUP_FACTCHECK = {
    food: ["foodsafe", "consumer24"], money: ["fine", "consumer24"], tech: ["consumer24", "ftc"],
    life: ["consumer24", "kca"], pets: ["foodsafe", "consumer24"], travel: ["consumer24", "visitkr"],
    daily: ["consumer24", "kca"], devices: ["consumer24", "energy"],
  };
  const EXAMPLE_COMPARE = [["software-ai", "chatgpt-2"], ["services-telecom-mobile", "sk텔레콤"], ["products-food-coffee", "스타벅스"]];

  /* ── 상태 ─────────────────────────────────────────────── */
  const S = {
    db: null,
    search: "",
    group: "all",
    catQuery: "",
    compareB: null,
    baseline: null,
    tray: [],
    trayShared: false,
    quizBank: null,
    receipt: null,
    receiptShared: false,
    fieldIndex: null,
    fsSample: "blog",
    fsCustom: null,
    lqQuestion: "수분크림 추천해줘",
  };
  const scoreCache = new Map();
  let insightsCache = null;

  /* ── 유틸 ─────────────────────────────────────────────── */
  const ESC_MAP = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ESC_MAP[c]);
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const round = (v) => Math.round(v);
  const pct = (v) => `${Math.round((v || 0) * 100)}%`;
  const fmtInt = (v) => (v == null ? "–" : Number(v).toLocaleString("ko-KR"));

  function safeUrl(u) {
    try {
      const url = new URL(String(u), location.href);
      return url.protocol === "http:" || url.protocol === "https:" ? url.href : "#";
    } catch { return "#"; }
  }
  const extLink = (href, text, cls = "", title = "") =>
    `<a class="${cls}" href="${esc(safeUrl(href))}" target="_blank" rel="noopener noreferrer"${title ? ` title="${esc(title)}"` : ""}>${text} <span aria-hidden="true">↗</span></a>`;

  const genrankCat = (key) => `${SITE}/c/${encodeURIComponent(key)}`;
  const genrankEntity = (slug) => `${SITE}/e/${encodeURIComponent(slug)}`;
  const genrankQuestion = (slug) => `${SITE}/q/${encodeURIComponent(slug)}`;

  function koDate(iso) {
    if (!iso) return "";
    const [y, m, d] = String(iso).slice(0, 10).split("-").map(Number);
    return `${y}년 ${m}월 ${d}일`;
  }
  /** ISO 시각을 한국 시간(KST) 문자열로. */
  function kstDateTime(iso) {
    const t = Date.parse(iso);
    if (Number.isNaN(t)) return String(iso || "");
    const d = new Date(t + 9 * 3600 * 1000);
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getUTCFullYear()}-${p(d.getUTCMonth() + 1)}-${p(d.getUTCDate())} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())} KST`;
  }
  function shortDate(iso) {
    if (!iso) return "";
    const [, m, d] = String(iso).slice(0, 10).split("-").map(Number);
    return `${m}/${d}`;
  }
  /** GenRank 주차 번호: 1월 1일이 속한 일요일이 1주차 시작이며, 그 주의 해를 연도로 쓴다. */
  function weekNo(iso) {
    if (!iso) return "";
    const t = Date.parse(`${iso.slice(0, 10)}T00:00:00+09:00`);
    const y0 = new Date(t + 9 * 3600 * 1000).getUTCFullYear(); // KST 기준 연도
    const sat = new Date(t + 6 * 86400000 + 9 * 3600 * 1000);
    const y = sat.getUTCFullYear() > y0 ? y0 + 1 : y0; // 주에 다음 해 1월 1일이 들어가면 다음 해 1주차
    const jan1 = Date.parse(`${y}-01-01T00:00:00+09:00`);
    const dow = new Date(jan1 + 9 * 3600 * 1000).getUTCDay();
    const week1Start = jan1 - dow * 86400000;
    const n = Math.floor((t - week1Start) / (7 * 86400000)) + 1;
    return `${y}-${String(n).padStart(2, "0")}`;
  }
  const weekChip = (iso) => `${weekNo(iso)}주 · ${koDate(iso)} 측정`;

  function groupName(id) {
    const g = S.db?.groups?.find((x) => x.id === id);
    return g ? g.name : id;
  }
  function curatedCats() {
    return Object.values(S.db.categories);
  }
  function catByKey(key) { return S.db.categories[key] || null; }
  function sortedMatrix(cat) {
    return cat.matrix.slice().sort((a, b) => (a.rank ?? 999) - (b.rank ?? 999));
  }
  function baselineQuality() {
    if (S.baseline != null) return S.baseline;
    const types = S.db.index_sources?.types || {};
    let tot = 0, q = 0;
    for (const [t, v] of Object.entries(types)) {
      tot += v.total || 0;
      q += (v.total || 0) * typeMeta(t).weight;
    }
    S.baseline = tot ? q / tot : 0.45;
    return S.baseline;
  }
  function typeMeta(t) { return TYPE_META[t] || TYPE_META.other; }
  function majorVer(v) { return String(v ?? "0").split(".")[0]; }

  /* ── 신뢰도 점수 계산 ─────────────────────────────────── */
  function computeScore(cat, slug) {
    const cacheKey = `${cat.key}|${slug}`;
    if (scoreCache.has(cacheKey)) return scoreCache.get(cacheKey);
    const row = cat.matrix.find((r) => r.slug === slug);
    if (!row) return null;

    const surfaces = cat.surfaces;
    const n = surfaces.length;
    const weights = surfaces.map((s) => s.weight_pct ?? Math.round((s.weight || 0) * 100));

    /* 1) AI 합의도 — 각 AI에서 (언급 수 ÷ 그 AI의 최다 언급 수) 가중평균 */
    const perModel = [];
    let wSum = 0, relSum = 0, firstModels = 0, top3Models = 0, presentModels = 0;
    for (let i = 0; i < n; i++) {
      const vals = cat.matrix.map((r) => r.cells[i][1]);
      const max = Math.max(0, ...vals);
      const m = row.cells[i][1];
      const t = row.cells[i][0];
      if (max > 0) { wSum += weights[i]; relSum += weights[i] * (m / max); }
      if (m > 0) presentModels++;
      const isFirst = max > 0 && m === max;
      if (isFirst) firstModels++;
      const distinct = Array.from(new Set(vals)).sort((a, b) => b - a);
      const isTop3 = m > 0 && distinct.indexOf(m) < 3;
      if (isTop3) top3Models++;
      perModel.push({
        index: i, model_id: surfaces[i].model_id, name: surfaces[i].name_ko,
        weight: weights[i], trials: t, mentions: m, max,
        rate: t ? m / t : 0, rel: max ? m / max : 0, isFirst, isTop3,
      });
    }
    const consensus = wSum ? 100 * (relSum / wSum) : 0;

    /* 2) 출처 품질 · 3) 출처 다양성 */
    const ov = (cat.brands || {})[slug];
    const cit = cat.citations || { domains: [] };
    const citByDomain = new Map((cit.domains || []).map((d) => [d.domain, d]));
    const website = String(ov?.website || "").replace(/^www\./i, "").toLowerCase();
    const normType = (domain, type) => {
      const d = String(domain || "").toLowerCase();
      if (website && (d === website || d.endsWith("." + website))) return "official";
      return type || "other";
    };
    let scope = "category";
    let rows = [];
    if (ov && Array.isArray(ov.sources) && ov.sources.length) {
      scope = "brand";
      rows = ov.sources.map((s) => {
        const cd = citByDomain.get(s.domain);
        return { domain: s.domain, type: normType(s.domain, s.type), value: s.answers || 0, urls: cd?.urls || [], by_model: null };
      });
    } else {
      rows = (cit.domains || []).map((d) => ({
        domain: d.domain, type: normType(d.domain, d.type), value: d.responses || 0,
        urls: d.urls || [], by_model: d.by_model || null, questions: d.questions, models: d.models,
      }));
    }
    rows = rows.filter((r) => r.value > 0).sort((a, b) => b.value - a.value);
    const total = rows.reduce((a, r) => a + r.value, 0) || 1;
    rows.forEach((r) => { r.share = r.value / total; });
    const rawQuality = rows.reduce((a, r) => a + r.share * typeMeta(r.type).weight, 0);
    const baseline = baselineQuality();
    const ratio = baseline ? rawQuality / baseline : 1;
    const quality = clamp(100 * (0.5 + 0.5 * (ratio - 1)), 0, 100);
    const authShare = rows.reduce((a, r) => a + (AUTH_TYPES.has(r.type) ? r.share : 0), 0);
    const hhi = rows.reduce((a, r) => a + r.share * r.share, 0);
    const neff = hhi ? 1 / hhi : 1;
    const top1 = rows.length ? rows[0].share : 0;
    const topDomain = rows.length ? rows[0].domain : "–";
    const diversity = clamp(100 * Math.min(1, neff / 12), 0, 100);
    const typeShares = {};
    rows.forEach((r) => { typeShares[r.type] = (typeShares[r.type] || 0) + r.share; });

    const provenance = {
      scope, rows, total, rawQuality, baseline, ratio, quality, authShare,
      neff, top1, topDomain, diversity, typeShares,
      window: scope === "brand" ? "최근 4주 · 상위 10개 도메인" : "최신 1주 · 상위 20개 도메인",
    };

    /* 4) 4주 안정성 — 같은 대형 방법론 버전의 연속 주만 비교 */
    const h = cat.history;
    let stability = null;
    let stabilityInfo = { seq: [], excluded: [], meanChange: null, latestRank: null, streak: 0, comparableWeeks: 0 };
    if (h && h.weeks && h.weeks.length) {
      const versions = h.versions || [];
      const latestMajor = majorVer(versions[versions.length - 1]);
      const compIdx = [];
      const excluded = [];
      for (let i = 0; i < versions.length; i++) {
        if (majorVer(versions[i]) === latestMajor) compIdx.push(i);
        else excluded.push({ week: h.weeks[i], version: versions[i], index: i });
      }
      const ranks = (h.ranks || {})[slug] || [];
      const scores = (h.scores || {})[slug] || [];
      const seq = compIdx.map((i) => {
        const r = ranks[i] ?? null;
        return { week: h.weeks[i], version: versions[i], index: i, rank: r, est: r ?? h.top + 1, score: scores[i] ?? null };
      });
      const meanChange = seq.length > 1
        ? seq.slice(1).reduce((a, p, i) => a + Math.abs(p.est - seq[i].est), 0) / (seq.length - 1)
        : null;
      const latestRank = seq.length ? seq[seq.length - 1].est : null;
      if (seq.length > 1) {
        stability = 100 * (1 - Math.min(1, meanChange / Math.max(5, latestRank)));
      }
      let streak = 0;
      for (let i = seq.length - 1; i >= 0; i--) {
        if (seq[i].rank === 1) streak++; else break;
      }
      stabilityInfo = { seq, excluded, meanChange, latestRank, streak, comparableWeeks: seq.length, latestMajor };
    }

    /* 종합 */
    const parts = { consensus, quality, diversity };
    if (stability !== null) parts.stability = stability;
    const wsum = Object.keys(parts).reduce((a, k) => a + SIGNAL_META[k].weight, 0);
    const totalScore = round(Object.entries(parts).reduce((a, [k, v]) => a + SIGNAL_META[k].weight * v, 0) / wsum);
    const level = totalScore >= MAXW_GRADE.green ? "green" : totalScore >= MAXW_GRADE.yellow ? "yellow" : "red";

    const rankRow = cat.rankings.find((r) => r.slug === slug);
    const ctx = {
      cat, slug, name: row.name, id: row.id,
      rank: row.rank ?? rankRow?.rank ?? null,
      totalRanked: cat.total_ranked,
      score: rankRow?.score ?? null,
      prevRank: rankRow?.prev ?? null,
      consensus, quality, diversity, stability, total: totalScore, level,
      firstModels, top3Models, presentModels,
      perModel, provenance, stabilityInfo,
      weightsUsed: wsum,
    };
    scoreCache.set(cacheKey, ctx);
    return ctx;
  }

  function levelPill(level) {
    return `<span class="light-pill ${level}"><span class="light light-${level}" aria-hidden="true"><i></i><i></i><i></i></span>${LEVELS[level].lamp} · ${LEVELS[level].label}</span>`;
  }
  function levelColor(level) {
    return level === "green" ? "#1f6b4a" : level === "yellow" ? "#9a6208" : "#b3261e";
  }

  /* 자동 요약 문장 */
  function verdictText(ctx) {
    const s = [];
    const { firstModels, top3Models, presentModels, provenance: pv, stabilityInfo: si } = ctx;
    if (firstModels >= 5) s.push(`AI 6곳 중 <b>${firstModels}곳</b>이 4주 동안 이 브랜드를 가장 많이 언급했어요.`);
    else if (firstModels >= 1) s.push(`AI 6곳 중 <b>${firstModels}곳</b>이 1위로 꼽았고, <b>${top3Models}곳</b>이 상위 3위 안에 넣었어요.`);
    else if (top3Models > 0) s.push(`어느 AI에서도 멘션 1위는 아니지만 <b>${top3Models}곳</b>에서 상위 3위 안에 꼽혔어요.`);
    else s.push("AI 6곳 중 상위 3위 안에 든 곳이 없어요.");
    if (presentModels < 6) s.push(`<b>${6 - presentModels}곳</b>은 아예 언급하지 않았어요.`);
    const scopeTxt = pv.scope === "brand" ? "이 브랜드를 언급한 답변" : "이 카테고리 답변";
    s.push(`${scopeTxt}의 인용 출처 중 공공·언론·백과·공식 사이트 비중은 <b>${pct(pv.authShare)}</b>, 출처 품질은 전체 GenRank 지수 평균의 <b>${pv.ratio.toFixed(2)}배</b>예요.`);
    if (pv.rows.length) s.push(`최다 인용 도메인은 <b>${esc(pv.topDomain)}</b>(<b>${pct(pv.top1)}</b>)이고, 실효 출처는 <b>${pv.neff.toFixed(1)}곳</b>이에요.`);
    if (si.comparableWeeks >= 2) {
      let t = `최근 ${si.comparableWeeks}주 순위 변동은 평균 <b>${si.meanChange.toFixed(1)}계단</b>`;
      if (si.streak >= 2) t += `, <b>${si.streak}주 연속 1위</b>`;
      t += ".";
      if (si.excluded.length) t += ` (${shortDate(si.excluded[si.excluded.length - 1].week)} 에디션은 방법론 v${esc(si.excluded[si.excluded.length - 1].version)}로 비교 기준이 달라 제외)`;
      s.push(t);
    }
    return s.join(" ");
  }

  /* ── 알림·복사 ────────────────────────────────────────── */
  let toastTimer = null;
  function toast(msg) {
    let el = document.querySelector(".toast");
    if (!el) { el = document.createElement("div"); el.className = "toast"; el.setAttribute("role", "status"); document.body.appendChild(el); }
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2800);
  }
  async function copyText(text, okMsg) {
    let ok = false;
    try { await navigator.clipboard.writeText(text); ok = true; } catch { ok = false; }
    if (!ok) {
      const ta = document.createElement("textarea");
      ta.value = text; ta.setAttribute("readonly", "");
      ta.style.cssText = "position:fixed;left:-9999px;top:0;opacity:0";
      document.body.appendChild(ta); ta.select();
      try { ok = document.execCommand("copy"); } catch { ok = false; }
      ta.remove();
    }
    toast(ok ? (okMsg || "복사했어요.") : "복사가 막혔어요. 주소창의 링크를 직접 복사해 주세요.");
  }

  /* ── 관심 브랜드 보관함 & 나란히 비교(Compare Tray) ─────── */
  const trayKey = (catKey, slug) => `${catKey}:${slug}`;
  function trayEntry(key) {
    const i = String(key || "").indexOf(":");
    if (i < 1 || !S.db) return null;
    const cat = S.db.categories[key.slice(0, i)];
    const slug = key.slice(i + 1);
    if (!cat || !cat.matrix.some((r) => r.slug === slug)) return null;
    return { cat, slug, key: `${cat.key}:${slug}` };
  }
  function sanitizeTray(list) {
    const out = [];
    for (const k of Array.isArray(list) ? list : []) {
      const e = trayEntry(k);
      if (e && !out.includes(e.key)) out.push(e.key);
      if (out.length >= TRAY_MAX) break;
    }
    return out;
  }
  function readTrayStorage() {
    try { return JSON.parse(localStorage.getItem(TRAY_KEY) || "[]"); } catch { return []; }
  }
  function writeTrayStorage() {
    try { localStorage.setItem(TRAY_KEY, JSON.stringify(S.tray)); } catch { /* 저장 불가 환경 */ }
  }
  function parseCompareParam() {
    let raw = null;
    try { raw = new URLSearchParams(location.search).get("compare"); } catch { return null; }
    if (!raw) return null;
    const out = [];
    for (const part of raw.split(",")) {
      const i = part.indexOf(":");
      if (i < 1) continue;
      let c = part.slice(0, i), s = part.slice(i + 1);
      try { c = decodeURIComponent(c); s = decodeURIComponent(s); } catch { /* 원문 그대로 */ }
      const e = trayEntry(`${c.trim()}:${s.trim()}`);
      if (e && !out.includes(e.key)) out.push(e.key);
    }
    return out.slice(0, TRAY_MAX);
  }
  function toggleTray(key) {
    const e = trayEntry(key);
    if (!e) return;
    const idx = S.tray.indexOf(e.key);
    if (idx >= 0) {
      S.tray.splice(idx, 1);
    } else {
      if (S.tray.length >= TRAY_MAX) { toast(`보관함은 최대 ${TRAY_MAX}개까지 담을 수 있어요. 하나를 빼고 담아 주세요.`); return; }
      S.tray.push(e.key);
    }
    S.trayShared = false;
    writeTrayStorage();
    const y = window.scrollY;
    render();
    window.scrollTo(0, y);
    if (S.search) renderSearchResults();
    toast(idx >= 0 ? "보관함에서 뺐어요." : "보관함에 담았어요. 최대 3개까지 나란히 비교할 수 있어요.");
  }
  function clearTray() {
    S.tray = []; S.trayShared = false; writeTrayStorage();
    const y = window.scrollY; render(); window.scrollTo(0, y);
    toast("보관함을 비웠어요.");
  }
  function rootUrl() { return new URL(DATA_ROOT || "./", location.href).href; }
  function compareShareUrl() {
    return `${rootUrl()}?compare=${S.tray.map((k) => encodeURIComponent(k)).join(",")}`;
  }
  function summaryLine(ctx) {
    const si = ctx.stabilityInfo, pv = ctx.provenance;
    const stab = ctx.stability == null
      ? "4주 안정성 계산 불가"
      : (si.comparableWeeks >= 2 && si.streak >= 2 ? `${si.streak}주 연속 1위` : `최근 ${si.comparableWeeks}주 평균 변동 ${si.meanChange.toFixed(1)}계단`);
    return `${ctx.cat.name} · ${ctx.name} — 신뢰점수 ${ctx.total}/100 (${LEVELS[ctx.level].lamp}·${LEVELS[ctx.level].label}). AI 6곳 중 ${ctx.firstModels}곳 1위·${ctx.top3Models}곳 상위 3위, 공신력 출처 ${pct(pv.authShare)}(최다 ${pv.topDomain} ${pct(pv.top1)}), ${stab}. 출처: GenRank.com ${genrankCat(ctx.cat.key)}`;
  }
  function compareSummaryText(ctxs) {
    return ctxs.map((c) => `${c.name}(${c.cat.name}) ${c.total}점 ${LEVELS[c.level].lamp}`).join(" · ")
      + ` — 신뢰점수가 높은 순: ${ctxs.slice().sort((a, b) => b.total - a.total).map((c) => c.name).join(" > ")}. AI 6곳 합의·공신력 출처·4주 안정성을 나란히 비교. 출처: GenRank.com`;
  }

  /* ── 검증 뒤 바로 할 행동(Action Next) ─────────────────── */
  function factLinksFor(cat, brand) {
    const ids = CAT_FACTCHECK[cat.key] || GROUP_FACTCHECK[cat.group] || ["consumer24", "kca"];
    const q = brand ? encodeURIComponent(brand) : "";
    return ids.map((id) => {
      const base = FACT_LINKS[id];
      if (!base) return null;
      const url = q && FACTCHECK_QUERY[id] ? FACTCHECK_QUERY[id](q) : base[1];
      return [base[0], url];
    }).filter(Boolean);
  }
  function actionSteps(cat, ctx) {
    const pv = ctx.provenance;
    const links = factLinksFor(cat, ctx.name);
    const grade = ctx.level;
    const genrankLatest = genrankCat(cat.key);
    if (grade === "green") {
      return [
        `공식몰·공식 문서에서 가격·약관·성분·구성품을 직접 확인하세요.`,
        `AI가 가장 많이 인용한 도메인 ${pv.topDomain}(${pct(pv.top1)})이 공식·공신력 출처인지 ‘출처 추적’ 탭에서 확인하세요.`,
        `GenRank.com 최신 주차에서 이번 주 순위가 유지되는지 다시 확인하세요.`,
      ];
    }
    if (grade === "yellow") {
      return [
        `인용 1위 도메인 ${pv.topDomain}(${pct(pv.top1)})이 블로그·광고성 글인지 먼저 열어 보세요. 공신력 출처는 ${pct(pv.authShare)}예요.`,
        `${links[0][0]}에서 공식 스펙·인증·피해구제 절차를 교차 확인하세요.`,
        `다른 AI나 공식 자료로 한 번 더 확인한 뒤 결정하세요.`,
      ];
    }
    return [
      `결제·계약 전 공식 약관과 환불·해지 조건을 먼저 읽어 보세요.`,
      `공신력 출처가 ${pct(pv.authShare)}뿐이에요. ${links[0][0]}에서 상담·피해구제 절차를 확인하세요.`,
      `AI 6곳 합의는 ${ctx.firstModels}곳 1위·${ctx.top3Models}곳 상위 3위예요. 다른 후보와 나란히 비교하고 결정하세요.`,
    ];
  }
  function actionNextPanel(cat, ctx, opts = {}) {
    const links = factLinksFor(cat, ctx.name);
    const steps = actionSteps(cat, ctx);
    const inTrayNow = S.tray.includes(trayKey(cat.key, ctx.slug));
    return `<section class="action-next level-${ctx.level}" aria-label="검증 뒤 바로 할 행동">
      <div class="action-head">
        <span class="kicker">Action Next · 검증 뒤 바로 할 행동</span>
        <h3>${esc(ctx.name)}, 지금 신호등은 <b>${LEVELS[ctx.level].lamp}·${LEVELS[ctx.level].label}</b> — 이렇게 확인하세요</h3>
      </div>
      <ol class="action-steps">
        ${steps.map((t) => `<li>${esc(t)}</li>`).join("")}
      </ol>
      <div class="action-links">
        <span class="al-label">공식 확인처</span>
        ${links.map(([label, url]) => extLink(url, esc(label), "link-chip")).join("")}
        ${extLink(genrankCat(cat.key), "GenRank.com 최신 주차 보기", "link-chip")}
      </div>
      <div class="action-btns">
        <button type="button" class="btn btn-primary" data-copy="summary" data-copy-cat="${esc(cat.key)}" data-copy-slug="${esc(ctx.slug)}">한 줄 요약 복사</button>
        <a class="btn btn-ghost" href="${genrankCat(cat.key)}" target="_blank" rel="noopener noreferrer">GenRank 원문 최신 주차 ↗</a>
        ${opts.compareLink === false ? "" : `<a class="btn btn-ghost" href="#/compare">보관함에서 나란히 비교 →</a>`}
        <button type="button" class="btn btn-ghost tray-toggle${inTrayNow ? " is-in" : ""}" data-tray-toggle="${esc(trayKey(cat.key, ctx.slug))}" aria-pressed="${inTrayNow}">${inTrayNow ? `${icon("check")} 저장됨` : "관심 브랜드 저장"}</button>
      </div>
    </section>`;
  }

  /* ── 구매 전 3단계 팩트체크: 체크리스트(localStorage) · .ics · 공유 ── */
  function readChecklist() {
    try { const v = JSON.parse(localStorage.getItem(CHECKLIST_KEY) || "{}"); return v && typeof v === "object" ? v : {}; } catch { return {}; }
  }
  function writeChecklist(obj) {
    try { localStorage.setItem(CHECKLIST_KEY, JSON.stringify(obj)); } catch { /* 저장 불가 환경 */ }
  }
  function checklistFor(key) {
    const v = readChecklist()[key];
    return Array.isArray(v) ? v.filter((n) => n === 1 || n === 2 || n === 3) : [];
  }
  function setChecklist(key, steps) {
    const all = readChecklist();
    if (steps.length) all[key] = Array.from(new Set(steps)).sort(); else delete all[key];
    writeChecklist(all);
  }
  function checklistVerdict(level, n) {
    if (n >= 3) return { key: "safe", label: "안심 구매", note: "3단계 교차확인을 모두 마쳤어요. 결제 전 약관·환불 조건만 한 번 더 확인하세요." };
    if (n >= 1) return { key: "cross", label: "교차확인 필요", note: `${n}/3단계를 확인했어요. 남은 단계까지 마치면 ‘안심 구매’로 바뀝니다.` };
    if (level === "green") return { key: "cross", label: "교차확인 필요", note: "신호등은 초록불이지만 아직 교차확인 전이에요. 3단계를 직접 확인해 보세요." };
    return { key: "ad", label: "광고 편향 주의", note: "신호등이 노랑·빨강이고 아직 교차확인 전이에요. 공식 확인처와 실제 후기를 먼저 확인하세요." };
  }

  function addDaysIso(iso, days) {
    const t = Date.parse(`${String(iso).slice(0, 10)}T00:00:00Z`) + days * 86400000;
    return new Date(t).toISOString().slice(0, 10);
  }
  function nextWeekStart(weekIso) { return addDaysIso(weekIso, 7); }
  /** 다음 주차 에디션 준비 예상일: 다음 주차 시작(일) + 2일 = 화요일. */
  function expectedReadyDate(weekIso) { return addDaysIso(weekIso, 7 + EDITION.readyDaysAfter); }
  function icsEscape(s) {
    return String(s ?? "").replace(/\\/g, "\\\\").replace(/\r?\n/g, "\\n").replace(/,/g, "\\,").replace(/;/g, "\\;");
  }
  function icsFold(line) {
    const enc = new TextEncoder();
    if (enc.encode(line).length <= 74) return line;
    const out = [];
    let cur = ""; let curLen = 0;
    for (const ch of line) {
      const b = enc.encode(ch).length;
      if (curLen + b > 73) { out.push(cur); cur = " " + ch; curLen = 1 + b; }
      else { cur += ch; curLen += b; }
    }
    if (cur) out.push(cur);
    return out.join("\r\n");
  }
  function icsFileName(ctx, ready) {
    const safe = String(ctx.slug).replace(/[^\w.-]+/g, "_").replace(/^_+|_+$/g, "") || "brand";
    return `genrank-recheck-${safe}-${ready}.ics`;
  }
  function icsForBrand(cat, ctx) {
    const meta = S.db.meta;
    const snapWeek = meta.week_start;
    const nextWeek = nextWeekStart(snapWeek);
    const ready = expectedReadyDate(snapWeek);
    const day = ready.replace(/-/g, "");
    const localUrl = `${rootUrl()}#/c/${encodeURIComponent(cat.key)}/${encodeURIComponent(ctx.slug)}/summary`;
    const pv = ctx.provenance;
    const n = checklistFor(`${cat.key}:${ctx.slug}`).length;
    const summary = `AI 추천 변동 재확인 — ${ctx.name} (${cat.name})`;
    const desc = [
      "[AI가 1위라는데 살까 말까? — 구매 전 30초 광고 편향 팩트체크]",
      `지난 스냅샷: ${snapWeek} (${weekNo(snapWeek)}주) 측정 · 신뢰점수 ${ctx.total}/100 (${LEVELS[ctx.level].lamp}·${LEVELS[ctx.level].label})`,
      `AI 6곳 중 ${ctx.firstModels}곳 1위 · 상위 3위 ${ctx.top3Models}곳 · 공신력 출처 ${pct(pv.authShare)} · 최다 인용 ${pv.topDomain} ${pct(pv.top1)}`,
      `3단계 팩트체크 ${n}/3 진행`,
      `새 주차(${nextWeek} 측정 예정${meta.methodology_next?.version ? ` · 방법론 v${meta.methodology_version} → v${meta.methodology_next.version}` : ""}) 에디션이 나오면 순위·출처가 바뀌었는지 다시 확인하세요.`,
      `리포트: ${localUrl}`,
      `GenRank.com: ${genrankCat(cat.key)} · ${genrankEntity(ctx.slug)}`,
      "출처: GenRank.com",
    ].join("\n");
    const dtstamp = `${new Date().toISOString().replace(/[-:]/g, "").slice(0, 15)}Z`;
    const lines = [
      "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AI 추천 신뢰도 검증기//GenRank recheck//KO",
      "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "BEGIN:VEVENT",
      `UID:genrank-recheck-${cat.key}-${ctx.slug}-${nextWeek}@leeminkey-ui.github.io`,
      `DTSTAMP:${dtstamp}`, `DTSTART:${day}T000000Z`, `DTEND:${day}T003000Z`,
      `SUMMARY:${icsEscape(summary)}`, `DESCRIPTION:${icsEscape(desc)}`, `URL:${localUrl}`,
      "BEGIN:VALARM", "TRIGGER:-PT30M", "ACTION:DISPLAY", `DESCRIPTION:${icsEscape(summary)}`, "END:VALARM",
      "END:VEVENT", "END:VCALENDAR",
    ];
    return lines.map(icsFold).join("\r\n") + "\r\n";
  }
  function downloadIcs(filename, text) {
    const blob = new Blob([text], { type: "text/calendar;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = filename; a.style.display = "none";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  }
  function shareSummaryText(cat, ctx) {
    const pv = ctx.provenance;
    const n = checklistFor(`${cat.key}:${ctx.slug}`).length;
    const v = checklistVerdict(ctx.level, n);
    const localUrl = `${rootUrl()}#/c/${encodeURIComponent(cat.key)}/${encodeURIComponent(ctx.slug)}/summary`;
    return [
      `AI가 1위라는데 살까 말까? — ${ctx.name} (${cat.name}) 구매 전 팩트체크`,
      `· 종합 신뢰점수 ${ctx.total}/100 (${LEVELS[ctx.level].lamp}·${LEVELS[ctx.level].label})`,
      `· AI 6곳 중 ${ctx.firstModels}곳 1위 · 상위 3위 ${ctx.top3Models}곳`,
      `· 공신력 출처 ${pct(pv.authShare)} · 최다 인용 ${pv.topDomain} ${pct(pv.top1)} · 실효 출처 ${pv.neff.toFixed(1)}곳`,
      `· 3단계 팩트체크 ${n}/3 — 최종 판단: ${v.label}`,
      `· 리포트: ${localUrl}`,
      `· GenRank.com 원문: ${genrankCat(cat.key)} · ${genrankEntity(ctx.slug)}`,
      "출처: GenRank.com",
    ].join("\n");
  }
  async function shareOrCopy(text, okMsg) {
    if (typeof navigator !== "undefined" && navigator.share) {
      try { await navigator.share({ title: "AI가 1위라는데 살까 말까? — 구매 전 팩트체크", text }); return; }
      catch (err) { if (err && err.name === "AbortError") return; }
    }
    copyText(text, okMsg);
  }

  function factcheckPanel(cat, ctx, opts = {}) {
    const key = `${cat.key}:${ctx.slug}`;
    const links = factcheckLinksFor(ctx.name);
    const step1 = links.filter((l) => l.step === 1);
    const step3 = links.filter((l) => l.step === 3);
    const pv = ctx.provenance;
    const cited = ((pv.rows[0] && pv.rows[0].urls) || []).slice(0, 2);
    const saved = checklistFor(key);
    const n = saved.length;
    const v = checklistVerdict(ctx.level, n);
    const ck = (i) => (saved.includes(i) ? " checked" : "");
    const qSlug = (cat.questions || [])[0]?.slug || "";
    const ready = expectedReadyDate(S.db.meta.week_start);
    const localHref = opts.localHref === undefined
      ? `#/c/${encodeURIComponent(cat.key)}/${encodeURIComponent(ctx.slug)}/summary`
      : opts.localHref;
    const note = opts.note || "AI 추천은 출발점일 뿐이에요. 아래 3단계를 직접 확인하면 ‘광고 편향’에 속지 않을 수 있어요. 체크한 진행률은 이 브라우저(localStorage)에 저장됩니다.";
    return `<section class="factcheck level-${ctx.level}" id="factcheck-${esc(cat.key)}-${esc(ctx.slug)}" data-factcheck data-fc-key="${esc(key)}" data-fc-level="${esc(ctx.level)}" aria-label="구매 전 3단계 팩트체크">
      <div class="fc-head">
        <span class="kicker">구매 전 30초 팩트체크 · 3단계 교차검증</span>
        <h3><b>${esc(ctx.name)}</b>, 사기 전에 이 3가지만 확인하세요</h3>
        <p class="fc-sub">${esc(note)}</p>
      </div>
      <div class="fc-grid">
        <div class="fc-step" data-fc-step="1">
          <div class="fc-step-head"><span class="fc-no">1</span><b>공공데이터·공식 확인처에서 이력 확인</b></div>
          <p class="fc-step-desc">검색어에 <b>${esc(ctx.name)}</b>이 자동으로 들어갑니다. 회수·리콜·제재·피해구제·병원평가 이력을 확인하세요.</p>
          <div class="fc-links">${step1.map((l) => `<a class="fc-link" data-fc-link="${esc(l.id)}" href="${esc(safeUrl(l.url))}" target="_blank" rel="noopener noreferrer">${esc(l.label)} <span aria-hidden="true">↗</span></a>`).join("")}</div>
          <label class="fc-check"><input type="checkbox" data-fc-check="1" value="1"${ck(1)}> <span>공식 확인처에서 이 브랜드의 문제 이력(회수·제재·피해)이 없다는 것을 확인했어요</span></label>
        </div>
        <div class="fc-step" data-fc-step="2">
          <div class="fc-step-head"><span class="fc-no">2</span><b>AI가 인용한 1위 도메인 원문 확인</b></div>
          <p class="fc-step-desc">이 브랜드를 언급한 AI 답변의 인용 1위는 <b>${esc(pv.topDomain)}</b>(${pct(pv.top1)})예요. 원문을 열어 광고·협찬·체험단 글인지, 근거가 있는 글인지 확인하세요. 공신력 출처 비중은 <b>${pct(pv.authShare)}</b>입니다.</p>
          <div class="fc-links">
            ${cited.map((u, i) => `<a class="fc-link" data-fc-cited href="${esc(safeUrl(u.url))}" target="_blank" rel="noopener noreferrer">인용 원문 ${i + 1}: ${esc(plainTitle(u.title) || u.url)} <span aria-hidden="true">↗</span></a>`).join("")}
            ${extLink(genrankCat(cat.key), `GenRank.com ${cat.name} 인용 출처`, "fc-link")}
            ${qSlug ? extLink(genrankQuestion(qSlug), "대표 질문 답변 원문", "fc-link") : ""}
          </div>
          <label class="fc-check"><input type="checkbox" data-fc-check="2" value="2"${ck(2)}> <span>인용 1위 도메인(${esc(pv.topDomain)})의 글을 직접 열어 광고·협찬 여부와 근거를 확인했어요</span></label>
        </div>
        <div class="fc-step" data-fc-step="3">
          <div class="fc-step-head"><span class="fc-no">3</span><b>최저가·실사용 후기로 교차확인</b></div>
          <p class="fc-step-desc">쇼핑 최저가와 지도·커뮤니티의 실제 방문자 후기를 비교하고, GenRank.com 최신 주차에서 순위가 유지되는지 확인하세요.</p>
          <div class="fc-links">${step3.map((l) => `<a class="fc-link" data-fc-link="${esc(l.id)}" href="${esc(safeUrl(l.url))}" target="_blank" rel="noopener noreferrer">${esc(l.label)} <span aria-hidden="true">↗</span></a>`).join("")}</div>
          <label class="fc-check"><input type="checkbox" data-fc-check="3" value="3"${ck(3)}> <span>최저가와 실제 방문자 후기를 교차 확인하고, 공식 약관·환불 조건을 읽었어요</span></label>
        </div>
      </div>
      <div class="fc-progress">
        <div class="fc-progress-head">
          <span class="mini-label">팩트체크 진행률</span>
          <b data-fc-progress>${n} / 3</b>
          <div class="fc-bar" aria-hidden="true"><i data-fc-bar style="width:${Math.round((n / 3) * 100)}%"></i></div>
        </div>
        <div class="fc-verdict verdict-${v.key}" data-fc-verdict aria-live="polite"><span class="mini-label">최종 판단</span> <b data-fc-verdict-label>${esc(v.label)}</b> <span data-fc-verdict-note>${esc(v.note)}</span></div>
      </div>
      <div class="fc-actions">
        <button type="button" class="btn btn-primary" data-ics data-ics-cat="${esc(cat.key)}" data-ics-slug="${esc(ctx.slug)}">다음 주 AI 추천 변동 재확인 일정(.ics) 저장</button>
        <button type="button" class="btn btn-ghost" data-share-summary data-fc-cat="${esc(cat.key)}" data-fc-slug="${esc(ctx.slug)}">검증 요약 복사/공유</button>
        ${localHref ? `<a class="btn btn-ghost" href="${esc(localHref)}">전체 리포트 보기 →</a>` : ""}
      </div>
      <p class="source-note">체크 상태는 이 브라우저에만 저장됩니다(localStorage). ‘.ics 저장’은 캘린더 앱에서 열 수 있는 iCalendar 파일을 내려받아 다음 주 에디션 예상일(${esc(koDate(ready))} 09:00 KST)에 재확인 일정을 등록합니다.</p>
    </section>`;
  }

  function restoreFactchecks() {
    document.querySelectorAll("[data-factcheck]").forEach((panel) => {
      const saved = checklistFor(panel.dataset.fcKey);
      panel.querySelectorAll("[data-fc-check]").forEach((cb) => { cb.checked = saved.includes(Number(cb.value)); });
      syncFactcheck(panel);
    });
  }
  function syncFactcheck(panel) {
    if (!panel) return;
    const steps = Array.from(panel.querySelectorAll("[data-fc-check]:checked")).map((c) => Number(c.value));
    setChecklist(panel.dataset.fcKey, steps);
    const n = steps.length;
    const v = checklistVerdict(panel.dataset.fcLevel, n);
    const pr = panel.querySelector("[data-fc-progress]");
    if (pr) pr.textContent = `${n} / 3`;
    const bar = panel.querySelector("[data-fc-bar]");
    if (bar) bar.style.width = `${Math.round((n / 3) * 100)}%`;
    const vd = panel.querySelector("[data-fc-verdict]");
    if (vd) {
      vd.className = `fc-verdict verdict-${v.key}`;
      const lb = vd.querySelector("[data-fc-verdict-label]");
      const nt = vd.querySelector("[data-fc-verdict-note]");
      if (lb) lb.textContent = v.label;
      if (nt) nt.textContent = v.note;
    }
  }

  /* ── 이번 주 AI 과대포장 주의 브랜드 & 주간 변동 추적 ─────── */
  function overhypeBrands(limit = 6) {
    const all = [];
    for (const cat of curatedCats()) {
      for (const r of cat.matrix) {
        const c = computeScore(cat, r.slug);
        if (c && c.firstModels >= 3 && c.provenance.authShare < 0.10) all.push(c);
      }
    }
    all.sort((a, b) => (b.consensus - a.consensus) || (a.provenance.authShare - b.provenance.authShare) || (b.firstModels - a.firstModels));
    return { total: all.length, list: all.slice(0, limit) };
  }

  function homeHypeSection() {
    const { total, list } = overhypeBrands(6);
    return `<section class="section" id="hype">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">01</span>이번 주 AI 과대포장 주의 브랜드</h2>
          <p class="section-sub">AI 6곳 중 <b>3곳 이상이 1위로 꼽았지만</b> 인용 출처 중 공공·언론·백과·공식 사이트 비중이 <b>10% 미만</b>인 브랜드예요. ‘많이 추천됐다’와 ‘근거가 좋다’는 다릅니다. (312개 브랜드 중 ${total}개, 상위 ${list.length}개 표시)</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      <div class="hype-grid">
        ${list.map((c) => {
          const key = trayKey(c.cat.key, c.slug);
          const inTray = S.tray.includes(key);
          return `<article class="hype-item level-${c.level}">
            <div class="hype-top">${levelPill(c.level)}<span class="hype-cat">${esc(c.cat.name)}</span></div>
            <h3 class="hype-name"><a href="#/c/${encodeURIComponent(c.cat.key)}/${encodeURIComponent(c.slug)}/summary">${esc(c.name)}</a></h3>
            <p class="hype-meta">AI 6곳 중 <b>${c.firstModels}곳 1위</b> · 공신력 출처 <b>${pct(c.provenance.authShare)}</b> · 최다 인용 <b>${esc(c.provenance.topDomain)}</b> ${pct(c.provenance.top1)}</p>
            <div class="hype-links">
              <a class="link-chip" href="#/c/${encodeURIComponent(c.cat.key)}/${encodeURIComponent(c.slug)}/summary">30초 팩트체크 →</a>
              ${extLink(genrankEntity(c.slug), "GenRank 브랜드", "link-chip")}
              ${extLink(genrankCat(c.cat.key), "카테고리", "link-chip")}
              <button type="button" class="link-chip tray-toggle${inTray ? " is-in" : ""}" data-tray-toggle="${esc(key)}" aria-pressed="${inTray}">${inTray ? `${icon("check")} 저장됨` : "+ 관심 브랜드 저장"}</button>
            </div>
          </article>`;
        }).join("")}
      </div>
    </section>`;
  }

  function homeTrackSection() {
    const ctxs = S.tray.map(trayEntry).filter(Boolean).map((e) => computeScore(e.cat, e.slug)).filter(Boolean);
    const nextWeek = nextWeekStart(S.db.meta.week_start);
    const ready = expectedReadyDate(S.db.meta.week_start);
    const examples = EXAMPLE_COMPARE.map(([k, s]) => { const cat = catByKey(k); const row = cat?.matrix.find((r) => r.slug === s); return row ? { cat, slug: s, name: row.name } : null; }).filter(Boolean);
    return `<section class="section" id="track">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">02</span>관심 브랜드 저장 & 주간 변동 추적</h2>
          <p class="section-sub">‘관심 브랜드 저장’으로 최대 3개를 담으면 이 브라우저(localStorage)에 남아, 다시 와도 <b>지난주 → 이번 주 순위 변동</b>을 바로 볼 수 있어요. 다음 주 재확인 일정은 <b>.ics 캘린더 리마인더</b>로 저장됩니다. (다음 주차 ${weekNo(nextWeek)}주 · ${koDate(nextWeek)} 측정 → ${koDate(ready)}쯤 준비)</p>
        </div>
        <a class="btn btn-ghost" href="#/compare">보관함 열기 →</a>
      </div>
      <div class="panel track-panel">
        ${ctxs.length ? `<div class="track-list">${ctxs.map((c) => `<div class="track-item">
            <div class="track-main"><b>${esc(c.name)}</b> <span class="muted small">${esc(c.cat.name)}</span> ${levelPill(c.level)}</div>
            <div class="track-delta">${rankDeltaHTML(c)}</div>
            <div class="track-actions"><a class="link-chip" href="#/c/${encodeURIComponent(c.cat.key)}/${encodeURIComponent(c.slug)}/summary">리포트 →</a><button type="button" class="link-chip tray-toggle is-in" data-tray-toggle="${esc(trayKey(c.cat.key, c.slug))}">${icon("check")} 저장됨</button></div>
          </div>`).join("")}</div>` : `<p class="panel-sub">아직 저장한 브랜드가 없어요. 위 ‘이번 주 AI 과대포장 주의 브랜드’의 <b>+ 관심 브랜드 저장</b>이나 리포트의 <b>관심 브랜드 저장</b>을 누르면 여기에 쌓여요.</p>
          <div class="empty-suggest">
            <span class="mini-label">예시로 담아보기</span>
            ${examples.map((s) => `<button type="button" class="chip add-chip" data-tray-toggle="${esc(trayKey(s.cat.key, s.slug))}"><b>${esc(s.name)}</b><small>${esc(s.cat.name)}</small> 저장</button>`).join("")}
          </div>`}
        <p class="source-note">순위 변동은 GenRank.com 최신 두 에디션의 카테고리 순위 차이(지난주 → 이번 주)예요. 저장 목록은 이 브라우저에만 보관됩니다. 출처: GenRank.com</p>
      </div>
    </section>`;
  }

  /* ── 최신 주차 확인 (주차 달력 · 스냅샷 메타데이터 대조) ───── */
  function expectedLatestWeekStart(nowMs = Date.now()) {
    const k = new Date(nowMs + 9 * 3600 * 1000);
    const midnight = Date.UTC(k.getUTCFullYear(), k.getUTCMonth(), k.getUTCDate());
    const anchor = midnight - k.getUTCDay() * 86400000; // 가장 최근 일요일 00:00 KST
    const elapsed = midnight - anchor;
    const ws = elapsed < EDITION.readyDaysAfter * 86400000 ? anchor - 7 * 86400000 : anchor;
    return new Date(ws).toISOString().slice(0, 10);
  }
  function editionStatusModel(remoteWeek) {
    const snapWeek = S.db.meta.week_start;
    const expected = expectedLatestWeekStart();
    const nextWeek = nextWeekStart(snapWeek);
    const ready = expectedReadyDate(snapWeek);
    if (remoteWeek && remoteWeek > snapWeek) {
      return { state: "remote", text: `사이트에 더 새 스냅샷(${weekNo(remoteWeek)}주 · ${koDate(remoteWeek)} 측정)이 올라와 있어요. 새로고침하면 최신 주차가 열립니다.` };
    }
    if (expected > snapWeek) {
      return { state: "new-expected", text: `달력 기준 최신 주차는 ${weekNo(expected)}주(${koDate(expected)} 측정)예요. 이 사이트 스냅샷은 ${weekNo(snapWeek)}주(${koDate(snapWeek)} 측정) 기준이라 새 주차 데이터가 나왔을 수 있어요. 스냅샷은 scripts/weekly_update.sh(로컬 cron 또는 수동 실행)로 갱신합니다.` };
    }
    return { state: "latest", text: `최신 주차예요 — 스냅샷 ${weekNo(snapWeek)}주(${koDate(snapWeek)} 측정). 다음 주차 ${weekNo(nextWeek)}주는 ${koDate(nextWeek)} 측정 후 ${koDate(ready)}쯤 준비돼요.` };
  }
  async function runEditionCheck(opts = {}) {
    if (!S.db) return;
    let remoteWeek = null;
    try {
      const res = await fetch(`${DATA_URL}?t=${Date.now()}`, { cache: "no-store" });
      if (res.ok) { const j = await res.json(); remoteWeek = j?.meta?.week_start || null; }
    } catch { /* 오프라인 등 — 달력 기준만으로 판단 */ }
    const m = editionStatusModel(remoteWeek);
    const box = document.getElementById("edition-status");
    if (box) { box.textContent = m.text; box.dataset.state = m.state; }
    const pill = document.getElementById("edition-pill");
    if (pill) pill.textContent = `스냅샷 ${weekNo(S.db.meta.week_start)}주 · ${koDate(S.db.meta.week_start)} 측정`;
    if (opts.manual) toast(m.state === "latest" ? "최신 주차예요." : "새 주차 확인이 필요해요 — 안내를 확인하세요.");
  }

  function searchWrapHTML() {
    return `<div class="search-wrap" id="search-wrap">
        <div class="search-box">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="M20 20l-4-4"></path></svg>
          <input id="search-input" type="search" autocomplete="off" placeholder="카테고리나 브랜드 검색 — 예: 은행, 강아지 사료, 스타벅스, 신용카드" value="${esc(S.search)}" aria-label="카테고리 또는 브랜드 검색">
          <button type="button" class="search-go" id="search-go">검증하기</button>
        </div>
        <div id="search-results" class="search-results" hidden>
          <div id="search-result-list"></div>
          <div id="empty-state" class="search-empty" hidden>
            <p><b>“<span id="empty-query"></span>”</b> 검색 결과가 없어요. 26개 심층 카테고리·상위 브랜드·622개 전체 카테고리 이름으로 찾을 수 있어요.</p>
            <div class="empty-suggest">
              <span class="mini-label">이런 검색어는 어떠세요?</span>
              ${SEARCH_SUGGEST.map((k) => `<button type="button" class="chip" data-search-suggest="${esc(k)}">${esc(k)}</button>`).join("")}
            </div>
            <div class="empty-actions">
              <button type="button" class="btn btn-primary btn-sm" data-search-reset>검색어 지우기</button>
              <button type="button" class="btn btn-ghost btn-sm" data-search-suggest="ChatGPT">ChatGPT 검증해 보기</button>
            </div>
          </div>
        </div>
      </div>`;
  }

  function editionCheckHTML() {
    const w = S.db.meta.week_start;
    return `<div class="edition-check" id="edition-check">
        <span class="pill" id="edition-pill">스냅샷 ${esc(weekNo(w))}주 · ${esc(koDate(w))} 측정</span>
        <button type="button" class="btn btn-ghost btn-sm" id="check-edition-btn">최신 주차 확인</button>
        <p class="edition-status" id="edition-status" data-state="static" role="status" aria-live="polite">GenRank 한국 지수는 매주 일요일 00:00(KST) 새 주차가 시작돼요. 이 버튼은 브라우저에서 GenRank API를 직접 부르지 않고(키 노출·CORS 불가) 주차 달력과 스냅샷 메타데이터를 대조해 새 주차 여부를 알려줘요.</p>
      </div>`;
  }

  /* ── 홈: 실제 검증 예시 + 3단계 팩트체크 위젯 ─────────────── */
  function exampleSection() {
    const cat = catByKey("software-ai");
    const ctx = cat ? computeScore(cat, "chatgpt-2") : null;
    if (!ctx) return "";
    const pv = ctx.provenance;
    return `<section class="section" id="example">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">04</span>실제 검증 예시 — “AI가 1위라는데, 광고 블로그만 베낀 건 아닐까?”</h2>
          <p class="section-sub">AI 6곳 만장일치 1위인 ChatGPT(73점 · 노란불)를 열어 보면, 인용의 43%가 blog.naver.com이고 공신력 출처 비중은 0%예요. 그 인용 목록 4위에 genrank.com이 있습니다. 아래 <b>3단계 팩트체크</b>를 직접 눌러 보세요.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      <div class="verdict-card level-${ctx.level}">
        <div class="verdict-main">
          <div class="verdict-top">
            ${ringSVG(ctx.total, ctx.level)}
            <div class="verdict-title">
              <span class="kicker">실제 검증 예시 — 이 브랜드, 믿어도 될까요?</span>
              <h2>${esc(ctx.name)}</h2>
              <div class="verdict-rank">
                ${levelPill(ctx.level)}
                <span>GenRank <b>${ctx.rank}위</b> / ${fmtInt(ctx.totalRanked)}개 브랜드</span>
                <span class="tabular">· 점수 ${ctx.score}</span>
                ${rankDeltaHTML(ctx)}
              </div>
            </div>
          </div>
          <p class="verdict-sentence">${verdictText(ctx)}</p>
          <div class="verdict-links">
            ${extLink(genrankEntity("chatgpt-2"), "GenRank.com에서 ChatGPT 보기", "btn btn-ghost")}
            <a class="btn btn-primary" href="#/c/software-ai/">AI 및 자동화 심층 리포트 보기 →</a>
          </div>
        </div>
        <div class="signals">
          ${signalTile(ctx, "consensus", "#/c/software-ai/chatgpt-2")}
          ${signalTile(ctx, "quality", "#/c/software-ai/chatgpt-2")}
          ${signalTile(ctx, "diversity", "#/c/software-ai/chatgpt-2")}
          ${signalTile(ctx, "stability", "#/c/software-ai/chatgpt-2")}
        </div>
      </div>
      ${factcheckPanel(cat, ctx, { note: "AI 6곳 만장일치 1위인데도 공신력 출처는 " + pct(pv.authShare) + "예요. 아래 3단계를 직접 확인해 보세요. 체크한 진행률은 이 브라우저(localStorage)에 저장됩니다." })}
    </section>`;
  }

  /* ── 횡단 인사이트: AI별 출처 편향 & 역설 리포트 ─────────── */
  function computeInsights() {
    if (insightsCache) return insightsCache;
    const cats = curatedCats();
    const all = [];
    for (const cat of cats) for (const r of cat.matrix) { const c = computeScore(cat, r.slug); if (c) all.push(c); }
    const unanimous = all.filter((c) => c.firstModels === 6).sort((a, b) => a.provenance.authShare - b.provenance.authShare);
    const weakAll = all.filter((c) => c.top3Models === 6 && c.provenance.authShare < 0.10)
      .sort((a, b) => (a.provenance.authShare - b.provenance.authShare) || (b.firstModels - a.firstModels) || (b.consensus - a.consensus));
    const weak = weakAll.slice(0, 10);
    const churn = [];
    for (const cat of cats) {
      const h = cat.history;
      if (!h || !h.weeks || !h.weeks.length) continue;
      const versions = h.versions || [];
      const latestMajor = majorVer(versions[versions.length - 1]);
      const compIdx = versions.map((_, i) => i).filter((i) => majorVer(versions[i]) === latestMajor);
      if (compIdx.length < 2) continue;
      const slugs = sortedMatrix(cat).slice(0, 12).map((r) => r.slug);
      let sum = 0, n = 0, mover = null;
      for (const slug of slugs) {
        const ranks = (h.ranks || {})[slug] || [];
        const seq = compIdx.map((i) => ({ i, week: h.weeks[i], rank: ranks[i] ?? null, est: ranks[i] ?? (h.top + 1) }));
        const ch = seq.slice(1).reduce((a, p, k) => a + Math.abs(p.est - seq[k].est), 0) / (seq.length - 1);
        sum += ch; n++;
        if (!mover || ch > mover.ch) mover = { slug, name: cat.matrix.find((r) => r.slug === slug)?.name || slug, ch, seq };
      }
      if (!n) continue;
      const stabs = slugs.map((s) => computeScore(cat, s)?.stability).filter((v) => v != null);
      churn.push({ cat, avgChange: sum / n, mover, weeks: compIdx.length, avgStability: stabs.length ? stabs.reduce((a, b) => a + b, 0) / stabs.length : null });
    }
    churn.sort((a, b) => b.avgChange - a.avgChange);

    const order = S.db.models.map((m) => m.model_id);
    const agg = new Map(order.map((id) => [id, { total: 0, types: {} }]));
    for (const cat of cats) {
      const cit = cat.citations;
      if (!cit || !cit.types) continue;
      const mo = cit.model_order || order;
      for (const [t, v] of Object.entries(cit.types)) {
        const arr = v.responses || [];
        mo.forEach((mid, idx) => {
          const a = agg.get(mid); if (!a) return;
          const val = arr[idx] || 0;
          a.total += val; a.types[t] = (a.types[t] || 0) + val;
        });
      }
    }
    const aiBias = order.map((mid) => {
      const a = agg.get(mid) || { total: 0, types: {} };
      const m = S.db.models.find((x) => x.model_id === mid);
      const get = (t) => a.types[t] || 0;
      const share = (t) => (a.total ? get(t) / a.total : 0);
      const auth = ["public", "media", "reference", "official"].reduce((s, t) => s + get(t), 0);
      const low = get("portal") + get("social") + get("community");
      const typeShares = {};
      for (const [t, v] of Object.entries(a.types)) if (v > 0) typeShares[t] = a.total ? v / a.total : 0;
      return {
        mid, name: m?.name_ko || mid, total: a.total, types: a.types, typeShares,
        authShare: a.total ? auth / a.total : 0,
        blog64: low,
        portalShare: share("portal"), socialShare: share("social"), communityShare: share("community"),
        shoppingShare: share("shopping"), directoryShare: share("directory"), otherShare: share("other"),
        authCount: auth,
      };
    }).filter((r) => r.total > 0);
    aiBias.sort((a, b) => b.authShare - a.authShare);
    insightsCache = { all, unanimous, weak, weakCount: weakAll.length, churn, aiBias };
    return insightsCache;
  }

  /* ── v6: 이번 주 AI 블라인드스팟 챌린지 · 30초 복붙 자가진단 · 내 AI 편향 면역 프로필 ── */
  const QUIZ_URL = `${DATA_ROOT}data/quiz_bank.json`;
  const QUIZ_KEY = "genrank.quiz.v1";
  const QUIZ = {
    field: "all", phase: "idle", deck: [], i: 0, picks: [],
    streak: 0, maxStreak: 0, score: 0, shared: null, mode: "weekly",
  };
  const QUIZ_TYPES = ["blog-trap", "blind-top", "ai-bias", "surge"];
  const DIAGNOSE_SAMPLE = "가정용 정수기라면 코웨이 아이콘 정수기 3이 리뷰에서 가장 많이 언급되고, SK매직 초소형 플러스 직수 정수기와 청호나이스, 쿠쿠 인스퓨어 MINI100 정수기, 브리타 정수기도 함께 추천됩니다. 집 구조와 관리 방식에 따라 다르니 공식 홈페이지에서 설치 조건과 필터 교체 비용을 확인해 보세요.";
  const MYAI_SHORT = { "openai/gpt-6-luna": "gpt", "serpapi/naver-ai-overview": "naverbrief", "anthropic/claude-haiku-5.5": "claude", "google/gemini-3.5-flash-lite": "gemini", "serpapi/google-ai-overview": "googleai", "serpapi/naver-ai-mode": "naverai" };

  function quizBank() { return S.quizBank; }
  function quizWeekStart() { return S.db?.meta?.week_start || quizBank()?.meta?.week_start || ""; }
  function quizFieldDef(id) {
    const fields = quizBank()?.fields || [];
    return fields.find((f) => f.id === id) || fields[0] || { id: "all", label: "전체 믹스", icon: "grid", desc: "" };
  }
  function quizTypeDef(id) {
    return (quizBank()?.types || {})[id] || { label: id || "퀴즈", short: id || "퀴즈", icon: "info", weakness: "", prescription: "", prompt: "" };
  }
  function quizQuestionById(id) { return (quizBank()?.questions || []).find((q) => q.id === id) || null; }
  function quizHash(str) {
    let h = 2166136261 >>> 0;
    const s = String(str);
    for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  function quizRng(seed) {
    let a = quizHash(seed);
    return function () {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function quizShuffle(list, rng) {
    const a = list.slice();
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rng() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
  }
  function quizPool(field) { return (quizBank()?.questions || []).filter((q) => (q.fields || []).includes(field)); }
  function quizFieldForCat(catKey) {
    const f = (quizBank()?.fields || []).find((x) => Array.isArray(x.cats) && x.cats.includes(catKey));
    return f ? f.id : "all";
  }
  function quizWeeklyStarter(field = QUIZ.field) {
    const bank = quizBank(); if (!bank) return null;
    const ws = quizWeekStart();
    const sid = ((bank.weekly_starters || {})[ws] || {})[field];
    return sid ? quizQuestionById(sid) : null;
  }
  function quizStarter(field = QUIZ.field, mode = QUIZ.mode) {
    const bank = quizBank(); if (!bank) return null;
    if (mode === "weekly") {
      const wq = quizWeeklyStarter(field);
      if (wq) return wq;
    }
    const sid = (bank.starters || {})[field];
    const q = sid ? quizQuestionById(sid) : null;
    if (q) return q;
    const pool = quizPool(field);
    return pool.find((x) => x.type === "blog-trap") || pool[0] || null;
  }
  function quizBuildDeck(field, seed, firstId) {
    const rng = quizRng(seed);
    const pool = quizPool(field);
    const deck = [];
    const used = new Set();
    const first = firstId ? quizQuestionById(firstId) : null;
    if (first) { deck.push(first.id); used.add(first.id); }
    const need = QUIZ_TYPES.filter((t) => !first || first.type !== t);
    for (const t of need) {
      const cand = pool.filter((q) => q.type === t && !used.has(q.id));
      if (!cand.length) continue;
      const pick = cand[Math.floor(rng() * cand.length)];
      deck.push(pick.id); used.add(pick.id);
    }
    while (deck.length < 5) {
      const cand = pool.filter((q) => !used.has(q.id));
      if (!cand.length) break;
      const pick = cand[Math.floor(rng() * cand.length)];
      deck.push(pick.id); used.add(pick.id);
    }
    if (deck.length > 1) {
      const rest = quizShuffle(deck.slice(1), rng);
      deck.splice(1, rest.length, ...rest);
    }
    return deck.slice(0, 5);
  }
  function quizGradeFor(correct) {
    const grades = quizBank()?.grades || [];
    return grades.find((g) => correct >= g.minCorrect) || grades[grades.length - 1] || null;
  }
  function quizWrongByType(picks) {
    const map = {};
    for (const p of picks) {
      const q = p && quizQuestionById(p.qid); if (!q) continue;
      map[q.type] = map[q.type] || { total: 0, wrong: 0 };
      map[q.type].total += 1;
      if (!p.correct) map[q.type].wrong += 1;
    }
    return map;
  }
  function quizResultModel(picks, score, maxStreak, field) {
    const correct = picks.filter((p) => p && p.correct).length;
    const grade = quizGradeFor(correct);
    const byType = quizWrongByType(picks);
    let primary = null, maxWrong = 0;
    for (const t of QUIZ_TYPES) {
      const w = byType[t]?.wrong || 0;
      if (w > maxWrong) { maxWrong = w; primary = t; }
    }
    if (correct >= 5) primary = null;
    return { grade, correct, total: 5, score, maxStreak, field, byType, weak: primary, weakWrong: maxWrong, mode: QUIZ.mode };
  }
  function quizAddDays(iso, days) { return addDaysIso(iso, days); }
  function quizWeeklyInfo() {
    const rec = quizReadRecord();
    const ws = quizWeekStart();
    const done = (rec.weekly || {})[ws] || null;
    let cur = ws;
    if (!done) cur = quizAddDays(ws, -7);
    let streak = 0;
    for (let k = 0; k < 80; k++) {
      if (rec.weekly && rec.weekly[cur]) { streak += 1; cur = quizAddDays(cur, -7); } else break;
    }
    const nextStart = quizAddDays(ws, 7);
    const nextMs = Date.parse(`${nextStart}T00:00:00+09:00`);
    const daysLeft = Number.isFinite(nextMs) ? Math.max(0, Math.ceil((nextMs - Date.now()) / 86400000)) : 0;
    return { weekStart: ws, weekLabel: `${weekNo(ws)}주`, done, streak, daysLeft, nextWeekStart: nextStart, doneWeeks: Object.keys(rec.weekly || {}).length };
  }
  function quizShareTokens(m) {
    const rec = quizReadRecord();
    const mid = MYAI_SHORT[rec.model || ""] || "";
    return ["v1", m.grade?.id || "D", m.correct, m.total || 5, m.field, m.weak || "none", m.score, mid].join("_");
  }
  function quizShareUrl(m) { return `${rootUrl()}?result=${encodeURIComponent(quizShareTokens(m))}#quiz`; }
  function quizShareText(m, url) {
    const type = m.weak ? quizTypeDef(m.weak) : null;
    const f = quizFieldDef(m.field);
    const rec = quizReadRecord();
    const model = (S.db?.models || []).find((x) => x.model_id === rec.model);
    const wk = quizWeeklyInfo();
    return [
      "이 AI 추천, 광고 몇 %일까? — 이번 주 AI 블라인드스팟 챌린지",
      `${m.grade.id}등급 ${m.grade.name} · ${f.label} · ${m.correct}/${m.total} 정답 · ${fmtInt(m.score)}점`,
      (m.mode === "weekly" ? `${wk.weekLabel} 이번 주 챌린지` : "자유 연습") + (model ? ` · 내 AI ${model.name_ko}` : ""),
      type ? `약점: ${type.label} — ${type.weakness}` : "약점 없음 — 완벽 방어!",
      `나도 도전하기: ${url}`,
      "출처: GenRank.com 실제 데이터",
    ].join("\n");
  }
  function quizReadRecord() {
    try {
      const j = JSON.parse(localStorage.getItem(QUIZ_KEY) || "null");
      if (j && typeof j === "object") {
        return {
          best: j.best || null,
          plays: j.plays || 0,
          history: Array.isArray(j.history) ? j.history : [],
          weekly: (j.weekly && typeof j.weekly === "object") ? j.weekly : {},
          types: (j.types && typeof j.types === "object") ? j.types : {},
          model: typeof j.model === "string" ? j.model : null,
        };
      }
    } catch { /* ignore */ }
    return { best: null, plays: 0, history: [], weekly: {}, types: {}, model: null };
  }
  function quizWriteRecord(rec) { try { localStorage.setItem(QUIZ_KEY, JSON.stringify(rec)); } catch { /* ignore */ } }
  function quizSaveRecord(model) {
    const rec = quizReadRecord();
    rec.plays = (rec.plays || 0) + 1;
    const weekStart = quizWeekStart();
    const entry = {
      ts: new Date().toISOString(), field: model.field, correct: model.correct, score: model.score,
      maxStreak: model.maxStreak, grade: model.grade?.id || "", weak: model.weak || "none", mode: model.mode || "weekly",
    };
    rec.history = [entry, ...(rec.history || [])].slice(0, 20);
    for (const [t, b] of Object.entries(model.byType || {})) {
      const acc = rec.types[t] || { total: 0, wrong: 0 };
      acc.total += b.total; acc.wrong += b.wrong; rec.types[t] = acc;
    }
    const better = !rec.best || model.score > rec.best.score || (model.score === rec.best.score && model.correct > (rec.best.correct || 0));
    if (better) rec.best = entry;
    if ((model.mode || "weekly") === "weekly") {
      const prev = rec.weekly[weekStart];
      rec.weekly[weekStart] = {
        ts: entry.ts, field: model.field, correct: model.correct, score: model.score,
        grade: entry.grade, weak: entry.weak, maxStreak: model.maxStreak,
        bestScore: prev ? Math.max(prev.bestScore ?? prev.score ?? 0, model.score) : model.score,
        plays: prev ? (prev.plays || 1) + 1 : 1,
      };
    }
    quizWriteRecord(rec);
    return rec;
  }
  function quizShortTs(ts) {
    const t = Date.parse(ts || "");
    if (Number.isNaN(t)) return "";
    const d = new Date(t + 9 * 3600 * 1000);
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getUTCMonth() + 1}/${d.getUTCDate()} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())}`;
  }
  function quizInitFromUrl() {
    try {
      const sp = new URLSearchParams(location.search);
      const f = sp.get("field");
      if (f && (quizBank()?.fields || []).some((x) => x.id === f)) QUIZ.field = f;
      const raw = sp.get("result");
      if (!raw) { QUIZ.shared = null; return; }
      const parts = raw.split("_");
      if (parts.length < 7 || parts[0] !== "v1") return;
      const grade = (quizBank()?.grades || []).find((g) => g.id === parts[1]);
      const field = (quizBank()?.fields || []).find((x) => x.id === parts[4]);
      const correct = parseInt(parts[2], 10);
      const total = parseInt(parts[3], 10);
      const score = parseInt(parts[6], 10);
      if (!grade || !field || !Number.isFinite(correct) || correct < 0 || correct > 5) return;
      const shortCode = parts[7] || "";
      const modelId = Object.keys(MYAI_SHORT).find((k) => MYAI_SHORT[k] === shortCode) || null;
      QUIZ.shared = {
        grade, correct, total: Number.isFinite(total) ? total : 5, field,
        weak: parts[5] && parts[5] !== "none" ? parts[5] : null,
        score: Number.isFinite(score) ? score : 0,
        modelId,
      };
    } catch { /* ignore */ }
  }

  /* ── 내 AI 편향 면역 프로필 ────────────────────────────── */
  let aiProfCache = null;
  function aiModelProfiles() {
    if (aiProfCache) return aiProfCache;
    const db = S.db; if (!db) return [];
    const AUTH = ["public", "media", "reference", "official"];
    const LOW = ["portal", "shopping", "social", "community"];
    const order = (db.models || []).map((m) => m.model_id);
    const agg = {};
    order.forEach((id) => { agg[id] = { total: 0, auth: 0, low: 0, portal: 0, shopping: 0, social: 0, cats: [] }; });
    for (const cat of curatedCats()) {
      const cit = cat.citations || {}; const types = cit.types || {};
      const mo = cit.model_order || order;
      mo.forEach((mid, idx) => {
        const acc = agg[mid]; if (!acc) return;
        let tot = 0, auth = 0, low = 0, portal = 0, shopping = 0, social = 0;
        for (const [t, v] of Object.entries(types)) {
          const arr = v.responses || []; const n = arr[idx] || 0; tot += n;
          if (AUTH.includes(t)) auth += n;
          if (LOW.includes(t)) low += n;
          if (t === "portal") portal += n;
          if (t === "shopping") shopping += n;
          if (t === "social" || t === "community") social += n;
        }
        if (!tot) return;
        acc.total += tot; acc.auth += auth; acc.low += low; acc.portal += portal; acc.shopping += shopping; acc.social += social;
        acc.cats.push({ key: cat.key, name: cat.name, total: tot, lowShare: low / tot, authShare: auth / tot });
      });
    }
    const list = (db.models || []).map((m) => {
      const a = agg[m.model_id] || { total: 1, auth: 0, low: 0, portal: 0, shopping: 0, social: 0, cats: [] };
      const cats = a.cats.filter((c) => c.total >= 20).sort((x, y) => y.lowShare - x.lowShare);
      const worst = cats[0] || a.cats.slice().sort((x, y) => y.lowShare - x.lowShare)[0] || null;
      return {
        mid: m.model_id, name: m.name_ko, weight: m.weight_pct, total: a.total,
        authShare: a.auth / a.total, lowShare: a.low / a.total,
        portalShare: a.portal / a.total, shoppingShare: a.shopping / a.total, socialShare: a.social / a.total,
        worstCat: worst,
      };
    }).filter((p) => p.total > 0);
    const byAuth = list.slice().sort((a, b) => b.authShare - a.authShare);
    const byLow = list.slice().sort((a, b) => b.lowShare - a.lowShare);
    byAuth.forEach((p, i) => { p.authRank = i + 1; });
    byLow.forEach((p, i) => { p.lowRank = i + 1; });
    aiProfCache = list;
    return list;
  }
  function myAiProfileHTML(opts = {}) {
    const models = S.db?.models || [];
    const rec = quizReadRecord();
    const prof = aiModelProfiles().find((p) => p.mid === rec.model);
    if (!prof) {
      return `<p class="ap-empty">${icon("cpu")} AI를 고르면 이 AI의 <b>공신력 출처 비중</b>·<b>가장 약한 분야</b>·<b>이번 주 내 방어 포인트</b>·<b>가드 프롬프트</b>가 여기에 나타납니다.</p>${opts.context === "result" ? `<div class="myai-picker myai-picker-sm" role="group" aria-label="내가 자주 쓰는 AI 고르기">${models.map((m) => `<button type="button" class="chip myai-chip" data-myai="${esc(m.model_id)}" aria-pressed="false">${icon("cpu")} ${esc(m.name_ko)}</button>`).join("")}</div>` : ""}`;
    }
    const worst = prof.worstCat;
    const myTypes = QUIZ_TYPES.filter((t) => rec.types[t]?.total);
    const weakType = myTypes.map((t) => ({ t, ...rec.types[t] })).sort((a, b) => (b.wrong / b.total) - (a.wrong / a.total))[0];
    const guard = `방금 추천한 브랜드의 근거를 다시 확인해줘. 나는 ${prof.name}을(를) 자주 쓰는데, 이 AI가 ${worst ? worst.name : "일부"} 분야에서 인용한 출처의 ${worst ? pct(worst.lowShare) : "-"}가 블로그·쇼핑몰·SNS·커뮤니티였어. ① 답변에 인용한 출처를 공공·언론·공식 사이트와 블로그·쇼핑몰로 나눠 비중을 보여주고, ② 공신력 출처가 10% 미만인 후보는 먼저 표시해줘. 그다음 공식 자료로 교차확인할 항목을 3개만 정리해줘.`;
    return `<div class="ap-card">
      <div class="ap-head">
        <span class="ap-kicker">${opts.context === "result" ? "내 AI 편향 면역 프로필" : "내 AI 편향 면역 프로필"}</span>
        <h3>${esc(prof.name)} — 공신력 출처 비중 6곳 중 <b>${prof.authRank}위</b> (${pct(prof.authShare)})</h3>
      </div>
      <dl class="ap-rows">
        <div class="ap-row"><dt>인용 출처 중 블로그·쇼핑몰·SNS·커뮤니티</dt><dd><b>${pct(prof.lowShare)}</b> <span>6곳 중 ${prof.lowRank}위(의존도 높은 순) · 포털·블로그 ${pct(prof.portalShare)} · 쇼핑 ${pct(prof.shoppingShare)} · 소셜·커뮤니티 ${pct(prof.socialShare)}</span></dd></div>
        <div class="ap-row"><dt>이 AI가 가장 기대는 분야</dt><dd>${worst ? `<b>${esc(worst.name)}</b> <span>이 분야 답변 인용의 <b>${pct(worst.lowShare)}</b>가 블로그·쇼핑몰·SNS · 공신력 ${pct(worst.authShare)}</span> <a class="link-chip" href="#/c/${encodeURIComponent(worst.key)}">리포트 →</a> <a class="link-chip" href="${esc(genrankCat(worst.key))}" target="_blank" rel="noopener noreferrer">GenRank 카테고리 ↗</a>` : "–"}</dd></div>
        <div class="ap-row"><dt>이번 주 내 방어력</dt><dd>${myTypes.length
          ? myTypes.map((t) => `<span class="ap-type ${rec.types[t].wrong ? "has-miss" : ""}">${esc(quizTypeDef(t).short || quizTypeDef(t).label)} <b>${rec.types[t].total - rec.types[t].wrong}/${rec.types[t].total}</b></span>`).join("") + (weakType && weakType.wrong
            ? `<span class="ap-weak">가장 약한 함정: <b>${esc(quizTypeDef(weakType.t).label)}</b></span>`
            : `<span class="ap-weak ok">${icon("shield")} 모든 함정 유형 방어 중</span>`)
          : `<span>아직 이번 주 챌린지를 풀지 않았어요. 5문제를 풀면 유형별 방어력이 여기에 쌓입니다.</span>`}</dd></div>
      </dl>
      <div class="prompt-box ap-prompt">
        <div class="prompt-head"><span>${icon("message")} ${esc(prof.name)} 가드 프롬프트 — AI 답을 받기 전에 붙여넣기</span><button type="button" class="btn btn-primary btn-sm" data-copy-myai-prompt>프롬프트 복사</button></div>
        <p class="prompt-text" id="myai-prompt-text-${opts.context === "result" ? "r" : "m"}">${esc(guard)}</p>
      </div>
    </div>`;
  }

  /* ── 30초 복붙 자가진단: AI 답변 속 브랜드를 GenRank 312개와 대조 ── */
  let brandIndexCache = null;
  function brandIndex() {
    if (brandIndexCache) return brandIndexCache;
    const seen = new Map();
    for (const cat of curatedCats()) {
      for (const r of sortedMatrix(cat)) {
        const name = String(r.name || "").trim();
        if (!name) continue;
        const key = name.toLowerCase();
        const prev = seen.get(key);
        if (prev && (prev.rank ?? 99) <= (r.rank ?? 99)) continue;
        seen.set(key, { name, lower: name.toLowerCase(), catKey: cat.key, catName: cat.name, slug: r.slug, rank: r.rank });
      }
    }
    brandIndexCache = Array.from(seen.values()).filter((b) => !["다짐", "마이클"].includes(b.name));
    return brandIndexCache;
  }
  function pasteMatchBrands(text) {
    const raw = String(text || "");
    if (!raw.trim()) return [];
    const lower = raw.toLowerCase();
    const hits = [];
    for (const b of brandIndex()) {
      let idx = -1;
      if (/^[\x00-\x7F]+$/.test(b.name)) {
        const escRe = b.lower.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
        const re = new RegExp(`(^|[^a-z0-9])${escRe}($|[^a-z0-9])`, "i");
        const m = re.exec(lower);
        if (m) idx = m.index + (m[1] ? m[1].length : 0);
      } else {
        idx = lower.indexOf(b.lower);
      }
      if (idx >= 0) hits.push({ ...b, idx, len: b.name.length });
    }
    hits.sort((a, b) => b.len - a.len || a.idx - b.idx);
    const kept = [];
    for (const h of hits) {
      if (!kept.some((k) => h.idx >= k.idx && h.idx + h.len <= k.idx + k.len)) kept.push(h);
    }
    kept.sort((a, b) => a.idx - b.idx);
    return kept.map((h) => ({ ...h, ctx: computeScore(catByKey(h.catKey), h.slug) })).filter((h) => h.ctx);
  }
  function pasteResultHTML(text) {
    const hits = pasteMatchBrands(text);
    if (!hits.length) {
      return `<div class="pr-empty"><p>이 글에서 GenRank가 순위를 매긴 브랜드 이름을 찾지 못했어요. 브랜드 이름이 그대로 들어 있는지 확인하거나 <button type="button" class="text-btn" data-paste-example>예시 답변으로 해보기</button>를 눌러 보세요. 브랜드 이름이 없다면 <a href="#brands">브랜드 팩트체크 검색</a>에서 카테고리로 찾아보세요.</p></div>`;
    }
    const low = hits.filter((h) => h.ctx.provenance.authShare < 0.10);
    const cards = hits.slice(0, 8).map((h) => {
      const c = h.ctx, pv = c.provenance;
      return `<li class="pr-item level-${c.level}">
        <div class="pr-head"><span class="pr-name">${esc(h.name)}</span><span class="pr-cat">${esc(h.catName)} · GenRank ${c.rank ?? "–"}위</span>${levelPill(c.level)}</div>
        <p class="pr-meta">AI 6곳 중 <b>${c.firstModels}곳 1위</b> · 공신력 출처 <b>${pct(pv.authShare)}</b> · 최다 인용 <b>${esc(pv.topDomain)}</b> ${pct(pv.top1)} <span class="muted">(${pv.scope === "brand" ? "브랜드 언급 답변 4주" : "카테고리 답변 최신 1주"})</span></p>
        <div class="pr-links">
          <a class="link-chip" href="#/c/${encodeURIComponent(h.catKey)}/${encodeURIComponent(h.slug)}/summary">30초 팩트체크 →</a>
          <a class="link-chip" href="${esc(genrankEntity(h.slug))}" target="_blank" rel="noopener noreferrer">GenRank 브랜드 원문 ↗</a>
          <a class="link-chip" href="${esc(genrankCat(h.catKey))}" target="_blank" rel="noopener noreferrer">GenRank 카테고리 ↗</a>
        </div>
      </li>`;
    }).join("");
    const names = hits.map((h) => h.name).slice(0, 6).join(", ");
    const prompt = `방금 네가 추천한 ${names}에 대해 근거를 다시 확인해줘. ① 각 후보의 인용 출처를 공공·언론·백과·공식 사이트와 블로그·쇼핑몰·SNS·커뮤니티로 나눠 비중을 보여주고, ② 공신력 출처가 10% 미만인 후보를 먼저 표시해줘. ③ 마지막에 공식 홈페이지·공공 데이터로 교차확인할 항목을 후보별로 2개씩만 정리해줘.`;
    return `<div class="pr-summary">
        <p class="pr-count">이 답변에서 브랜드 <b>${hits.length}곳</b>을 찾았어요.${low.length ? ` 그중 <b>${low.length}곳</b>은 공신력 출처가 10% 미만 — 결제 전 교차확인이 필요해요.` : " 공신력 출처가 10% 미만인 브랜드는 없었어요. 그래도 최다 인용 도메인은 직접 확인하세요."}</p>
        <p class="pr-when">${low.length ? `${low.slice(0, 3).map((h) => esc(h.name)).join(", ")}부터 확인하세요.` : "AI가 추천한 순서와 근거의 품질은 다릅니다."}</p>
      </div>
      <ol class="pr-list">${cards}</ol>
      ${hits.length > 8 ? `<p class="muted small">…외 ${hits.length - 8}곳은 브랜드 검색으로 확인하세요.</p>` : ""}
      <div class="prompt-box pr-prompt">
        <div class="prompt-head"><span>${icon("message")} 이 답변에 다시 물어볼 역질문</span><button type="button" class="btn btn-primary btn-sm" data-paste-copy-prompt>프롬프트 복사</button></div>
        <p class="prompt-text" id="paste-prompt-text">${esc(prompt)}</p>
      </div>`;
  }
  function runPasteCheck() {
    const input = document.getElementById("paste-input");
    const out = document.getElementById("paste-result");
    if (!out) return;
    out.innerHTML = pasteResultHTML(input?.value || "");
  }
  function diagnoseSectionHTML() {
    return `    <section class="section diagnose" id="diagnose" aria-label="30초 복붙 자가진단">
      <div class="section-head">
        <div>
          <span class="kicker">AI 답변을 막 받았나요?</span>
          <h2 class="section-title"><span class="num">A</span>30초 복붙 자가진단 — 방금 받은 AI 답변을 그대로 붙여넣으세요</h2>
          <p class="section-sub">AI 6곳(ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭)이 뱉은 답변을 통째로 붙여넣으면, 그 안에 나온 브랜드를 GenRank.com 312개 브랜드와 대조해 <b>공신력 출처가 약한 브랜드</b>부터 표시하고 다음에 물어볼 질문까지 만들어 드려요. 결제 버튼을 누르기 전 30초. 붙여넣은 글은 서버로 보내지 않고 이 브라우저 안에서만 대조합니다.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      <div class="diagnose-box">
        <label class="diagnose-label" for="paste-input">AI 답변 붙여넣기</label>
        <textarea id="paste-input" class="diagnose-input" rows="4" placeholder="방금 AI가 준 답변을 그대로 붙여넣으세요. 예: “가정용 정수기라면 코웨이 아이콘 정수기 3이… SK매직… 청호나이스…”"></textarea>
        <div class="diagnose-actions">
          <button type="button" class="btn btn-primary" id="paste-go">${icon("clipboard")} 이 답변 점검하기</button>
          <button type="button" class="btn btn-ghost" id="paste-sample">예시 답변 넣어보기</button>
          <button type="button" class="btn btn-ghost" id="paste-clear">지우기</button>
          <span class="diagnose-privacy">${icon("shield")} 서버 전송 없음 · 이 브라우저에서만 대조</span>
        </div>
        <div id="paste-result" class="diagnose-result" aria-live="polite"></div>
      </div>
      <p class="source-note">대조 대상: GenRank.com API v2 스냅샷의 26개 심층 카테고리·312개 브랜드(카테고리별 상위 12개). 브랜드 이름이 글 안에 그대로 나온 경우만 찾고, 신뢰점수·신호등은 이 앱의 자체 산식입니다. 출처: GenRank.com</p>
    </section>`;
  }
  function myAiSectionHTML() {
    const models = S.db?.models || [];
    const rec = quizReadRecord();
    return `    <section class="section myai" id="myai" aria-label="내 AI 편향 면역 프로필">
      <div class="section-head">
        <div>
          <span class="kicker">같은 질문, AI마다 근거가 다릅니다</span>
          <h2 class="section-title"><span class="num">B</span>내 AI 편향 면역 프로필</h2>
          <p class="section-sub">요즘 가장 자주 묻는 AI를 하나 고르세요. 그 AI가 26개 카테고리에서 실제로 어떤 출처를 인용했는지(GenRank.com 최신 주)와 이번 주 챌린지에서 내가 틀린 함정 유형을 겹쳐, <b>이번 주 방어 포인트</b>와 <b>가드 프롬프트</b>를 보여 드려요.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      <div class="myai-picker" role="group" aria-label="내가 자주 쓰는 AI 고르기">${models.map((m) => `<button type="button" class="chip myai-chip" data-myai="${esc(m.model_id)}" aria-pressed="${rec.model === m.model_id}">${icon("cpu")} ${esc(m.name_ko)}</button>`).join("")}</div>
      <div id="ai-profile" class="ai-profile" aria-live="polite">${myAiProfileHTML()}</div>
      <p class="source-note">출처: GenRank.com · 26개 카테고리 AI 답변의 인용 출처 유형 합산(최신 주 ${esc(shortDate(S.db.meta.week_start))}) · AI별 가중치는 <a href="https://www.genrank.com/methodology" target="_blank" rel="noopener noreferrer">GenRank 방법론</a> 기준입니다.</p>
    </section>`;
  }

  /* ── 퀴즈 HTML ─────────────────────────────────────────── */
  function quizEvidenceHTML(ev) {
    if (!ev || !Array.isArray(ev.rows) && !Array.isArray(ev.candidates)) return "";
    if (ev.kind === "compare") {
      return `<div class="quiz-evidence ev-compare">
        ${ev.caption ? `<div class="ev-caption">${esc(ev.caption)}</div>` : ""}
        <div class="ev-groups">${(ev.candidates || []).map((c) => `<div class="ev-group">
          <h4>${esc(c.label)}</h4>
          ${(c.rows || []).map((r) => `<div class="ev-row${r.highlight ? " hl" : ""}">
            <span class="ev-label">${esc(r.label)}</span>
            <span class="ev-track"><i style="width:${Math.max(2, Number(r.value) || 0)}%;background:${esc(r.color || "#c8472b")}"></i></span>
            <span class="ev-val tabular">${esc(String(r.value ?? 0))}${esc(r.unit || "%")}</span>
          </div>`).join("")}
        </div>`).join("")}</div>
        ${ev.note ? `<p class="ev-note">${esc(ev.note)}</p>` : ""}
      </div>`;
    }
    const isRank = ev.kind === "rank";
    return `<div class="quiz-evidence ev-bars">
      ${ev.caption ? `<div class="ev-caption">${esc(ev.caption)}</div>` : ""}
      ${(ev.rows || []).map((r) => `<div class="ev-row${r.highlight ? " hl" : ""}">
        <span class="ev-label">${esc(r.label)}${r.sub ? `<small>${esc(r.sub)}</small>` : ""}</span>
        <span class="ev-track"><i style="width:${Math.max(2, isRank ? (Number(r.barPct) || 0) : (Number(r.value) || 0))}%;background:${esc(r.color || "#c8472b")}"></i></span>
        <span class="ev-val tabular">${esc(isRank ? (r.text || `${r.value}위`) : `${r.value ?? 0}${r.unit || "%"}`)}</span>
      </div>`).join("")}
      ${ev.note ? `<p class="ev-note">${esc(ev.note)}</p>` : ""}
    </div>`;
  }
  function quizRevealHTML(q) {
    const links = (q.links || []).map((l) => `<a class="link-chip" href="${esc(safeUrl(l.url))}" target="_blank" rel="noopener noreferrer">${esc(l.label)} <span aria-hidden="true">↗</span></a>`).join("");
    const report = q.cat_key ? `<a class="link-chip" href="#/c/${encodeURIComponent(q.cat_key)}">${esc(q.cat_name)} 브랜드 팩트체크 →</a>` : "";
    return `<p class="reveal-text">${esc(q.reveal)}</p>
      ${quizEvidenceHTML(q.evidence)}
      <div class="reveal-links"><span class="mini-label">GenRank.com 원문</span>${links}${report}</div>`;
  }
  function quizBlindBarsHTML(o, revealed) {
    const bars = (o.blind?.bars || []).filter((b) => Number(b.value) > 0 || b.label === "공신력");
    return `<span class="blind-bars">${bars.map((b) => `<span class="blind-bar-row">
      <span class="bbr-label">${esc(b.label)}</span>
      <span class="bbr-track"><i style="width:${Math.max(0, Number(b.value) || 0)}%;background:${esc(b.color || "#c8472b")}"></i></span>
      ${revealed ? `<span class="bbr-val tabular">${esc(String(b.value ?? 0))}%</span>` : `<span class="bbr-val" aria-hidden="true">?</span>`}
    </span>`).join("")}</span>`;
  }
  function quizOptionsHTML(q, answered, pickId) {
    const isBlind = q.type === "blind-top";
    return `<div class="quiz-options${isBlind ? " quiz-options-blind" : ""}" role="group" aria-label="선택지">
      ${(q.options || []).map((o) => {
        const isAns = answered && o.id === q.answer;
        const isPick = answered && pickId === o.id;
        const cls = `${answered ? (isAns ? " is-answer" : isPick ? " is-picked-wrong" : " is-dim") : ""}`;
        if (isBlind) {
          const b = o.blind || {};
          return `<button type="button" class="quiz-option quiz-blind-opt${cls}" data-quiz-option="${esc(o.id)}"${answered ? " disabled" : ""}>
            <span class="qo-blind-head">
              <span class="qo-id">${esc(o.id.toUpperCase())}</span>
              <span class="qo-text">${answered ? `후보 ${esc(o.id.toUpperCase())} = ${esc(o.name)}` : `후보 ${esc(o.id.toUpperCase())}`}</span>
              ${answered ? `<span class="qo-auth-badge">공신력 ${esc(String(o.authPct))}%</span>` : ""}
            </span>
            <span class="blind-pop">AI 6곳 중 1위 <b>${esc(String(b.firstModels ?? 0))}곳</b> · 4주 순위 <b>${esc(String(b.rank ?? "–"))}위</b></span>
            ${quizBlindBarsHTML(o, answered)}
            ${isAns ? '<span class="qo-mark">정답</span>' : isPick ? '<span class="qo-mark wrong">내 선택</span>' : ""}
          </button>`;
        }
        return `<button type="button" class="quiz-option${cls}" data-quiz-option="${esc(o.id)}"${answered ? " disabled" : ""}>
          <span class="qo-id">${esc(o.id.toUpperCase())}</span>
          <span class="qo-text">${esc(o.text)}</span>
          ${isAns ? '<span class="qo-mark">정답</span>' : isPick ? '<span class="qo-mark wrong">내 선택</span>' : ""}
        </button>`;
      }).join("")}
    </div>`;
  }
  function quizGradesHTML() {
    const grades = quizBank()?.grades || [];
    return `<div class="quiz-grades" aria-label="등급표">
      <span class="mini-label">AI 낚시 판별력 등급표 · 5라운드 정답 수</span>
      <ol class="quiz-grade-list">${grades.map((g) => `<li class="qgrade g-${esc(g.id)}"><span class="qg-badge">${esc(g.id)}</span><span class="qg-name">${esc(g.name)}</span><span class="qg-rule">${g.minCorrect >= 5 ? "5문제 모두 정답" : g.minCorrect === 0 ? "0~1문제 정답" : `${g.minCorrect}문제 정답`}</span></li>`).join("")}</ol>
    </div>`;
  }
  function quizSharedBannerHTML() {
    const s = QUIZ.shared; if (!s) return "";
    const type = s.weak ? quizTypeDef(s.weak) : null;
    const model = s.modelId ? (S.db?.models || []).find((x) => x.model_id === s.modelId) : null;
    return `<div id="shared-result-banner" class="shared-banner" role="note">
      <div class="shared-banner-main">
        <span class="mini-label">친구가 공유한 AI 낚시 판별력 등급</span>
        <p class="shared-grade"><span class="g-badge g-${esc(s.grade.id)}">${esc(s.grade.id)}등급</span> <b>${esc(s.grade.name)}</b></p>
        <p class="shared-meta">${esc(s.field.label)} 분야 · ${s.correct}/${s.total} 정답 · ${fmtInt(s.score)}점${type ? ` · 약점: ${esc(type.label)}` : " · 약점 없음"}${model ? ` · 내 AI ${esc(model.name_ko)}` : ""}</p>
        <p class="shared-desc">${esc(type ? type.weakness : s.grade.desc)}</p>
      </div>
      <button type="button" class="btn btn-primary" data-quiz-share-start>${icon("calendar")} 나도 이번 주 챌린지 도전하기</button>
    </div>`;
  }
  function quizIdleHTML() {
    const bank = quizBank();
    if (!bank || !(bank.questions || []).length) {
      return `<div class="quiz-card quiz-missing"><div class="panel-title">퀴즈 뱅크를 불러오지 못했어요</div><p class="muted">data/quiz_bank.json을 읽지 못했어요. ‘다시 시도’를 누르거나 새로고침해 주세요.</p><button type="button" class="btn btn-primary" id="retry-load">다시 시도</button></div>`;
    }
    const weekly = QUIZ.mode === "weekly";
    const q = quizStarter(QUIZ.field, QUIZ.mode);
    if (!q) return `<div class="quiz-card quiz-missing"><p class="muted">이 분야의 문제를 준비하지 못했어요.</p></div>`;
    const type = quizTypeDef(q.type);
    const fdef = quizFieldDef(QUIZ.field);
    const rec = quizReadRecord();
    const best = rec.best;
    const wk = quizWeeklyInfo();
    const bestChip = weekly
      ? (wk.done ? `${icon("check")} 이번 주 완료 · ${wk.done.correct}/5 · ${fmtInt(wk.done.bestScore ?? wk.done.score)}점` : (wk.streak ? `${icon("flame")} 연속 ${wk.streak}주` : "이번 주 첫 도전"))
      : (best ? `최고 ${fmtInt(best.score)}점 · ${esc(best.grade)}등급` : "자유 연습");
    return `<div class="quiz-card" data-quiz-card data-quiz-phase="idle" data-quiz-mode="${QUIZ.mode}" data-question-id="${esc(q.id)}" data-quiz-type="${esc(q.type)}">
      <div class="quiz-topline">
        <span class="quiz-round-chip">ROUND <b>1</b> / 5</span>
        <span class="quiz-week-chip">${weekly ? `${icon("calendar")} 이번 주 챌린지 · ${esc(wk.weekLabel)}` : `${icon("refresh")} 자유 연습 · 무작위 5문제`}</span>
        <span class="quiz-type-chip type-${esc(q.type)}">${icon(type.icon)} ${esc(type.label)}</span>
        <span class="quiz-cat-chip">${esc(q.cat_name)}</span>
        <span class="quiz-best-chip">${bestChip}</span>
      </div>
      <div class="quiz-field-row" role="group" aria-label="분야 선택">
        <span class="quiz-field-label">분야</span>
        ${(bank.fields || []).map((f) => `<button type="button" class="chip quiz-field-chip" data-quiz-field="${esc(f.id)}" aria-pressed="${f.id === QUIZ.field}">${icon(f.icon)} ${esc(f.label)} <small>${f.count}</small></button>`).join("")}
      </div>
      <p class="quiz-field-desc"><b>${esc(fdef.label)}</b> — ${esc(fdef.desc)}</p>
      <h2 class="quiz-prompt">${esc(q.prompt)}</h2>
      ${quizOptionsHTML(q, false, null)}
      <p class="quiz-hint">${weekly
        ? `선택지를 누르면 바로 시작. <b>${esc(wk.weekLabel)} 이번 주 5문제는 누가 풀어도 같아요.</b> 매주 일요일 00:00 KST에 새 문제로 바뀝니다. <button type="button" class="text-btn" data-quiz-set-mode="practice">자유 연습으로 풀기</button>`
        : `선택지를 누르면 바로 시작. 무작위 5문제로 연습해요(연속 주차에는 세지 않아요). <button type="button" class="text-btn" data-quiz-set-mode="weekly">이번 주 챌린지로 돌아가기</button>`}</p>
      <div class="quiz-rules" aria-label="게임 규칙">
        <span class="rule-chip">${icon("target")} 5라운드</span>
        <span class="rule-chip">${icon("flame")} 콤보 점수 (최대 1,000점)</span>
        <span class="rule-chip">${icon("bolt")} 즉시 반전 해설</span>
        <span class="rule-chip">${icon("link")} GenRank.com 원문 링크</span>
        <span class="rule-chip">${icon("share")} 내 등급 카드 공유</span>
      </div>
      ${quizGradesHTML()}
    </div>`;
  }
  function quizRoundHTML() {
    const q = quizQuestionById(QUIZ.deck[QUIZ.i]);
    if (!q) return quizIdleHTML();
    const type = quizTypeDef(q.type);
    const answered = QUIZ.phase === "answered";
    const cur = answered ? QUIZ.picks[QUIZ.i] : null;
    const wk = quizWeeklyInfo();
    return `<div class="quiz-card${answered ? (cur && cur.correct ? " is-correct" : " is-wrong") : ""}" data-quiz-card data-quiz-phase="${esc(QUIZ.phase)}" data-quiz-mode="${esc(QUIZ.mode)}" data-question-id="${esc(q.id)}" data-quiz-type="${esc(q.type)}">
      <div class="quiz-topline">
        <span class="quiz-round-chip">ROUND <b>${QUIZ.i + 1}</b> / ${QUIZ.deck.length}</span>
        <span class="quiz-week-chip">${QUIZ.mode === "weekly" ? `${icon("calendar")} ${esc(wk.weekLabel)} 이번 주 챌린지` : `${icon("refresh")} 자유 연습`}</span>
        <span class="quiz-type-chip type-${esc(q.type)}">${icon(type.icon)} ${esc(type.label)}</span>
        <span class="quiz-cat-chip">${esc(q.cat_name)}</span>
        <span class="quiz-score-chip">점수 <b>${fmtInt(QUIZ.score)}</b> · 콤보 <b>×${QUIZ.streak}</b></span>
      </div>
      <div class="quiz-progress" aria-hidden="true">${QUIZ.deck.map((_, k) => `<i class="${k < QUIZ.i || (k === QUIZ.i && answered) ? "done" : k === QUIZ.i ? "now" : ""}${QUIZ.picks[k] && !QUIZ.picks[k].correct ? " miss" : ""}"></i>`).join("")}</div>
      <h2 class="quiz-prompt">${esc(q.prompt)}</h2>
      ${quizOptionsHTML(q, answered, cur ? cur.optionId : null)}
      ${answered && cur ? `<div class="quiz-feedback ${cur.correct ? "ok" : "bad"}" role="status">
        <div class="qf-head">${cur.correct
          ? `${icon("check")} 정답! <span class="qf-combo">${icon("flame")} 콤보 ×${QUIZ.streak} · +${fmtInt(cur.gain)}점</span>`
          : `${icon("x")} 아쉽! 정답은 <b>${esc(q.correctText)}</b> <span class="qf-combo muted">콤보 끊김</span>`}</div>
        <div class="quiz-reveal-body">${quizRevealHTML(q)}</div>
        <div class="qf-next"><button type="button" class="btn btn-ghost btn-sm" data-round-prompt-copy="${esc(q.type)}">${icon("message")} 이 함정 역질문 프롬프트 복사</button><button type="button" class="btn btn-primary" data-quiz-next>${QUIZ.i + 1 < QUIZ.deck.length ? "다음 라운드 →" : `${icon("shield")} 내 판별력 등급 카드 보기`}</button></div>
      </div>` : ""}
    </div>`;
  }
  function quizResultHTML() {
    const bank = quizBank();
    const res = quizResultModel(QUIZ.picks, QUIZ.score, QUIZ.maxStreak, QUIZ.field);
    const g = res.grade || { id: "D", name: "도전자", tagline: "", desc: "" };
    const f = quizFieldDef(res.field) || { label: "전체 믹스" };
    const type = res.weak ? quizTypeDef(res.weak) : null;
    const perfect = bank?.perfect || { label: "완벽 방어형", weakness: "", prescription: "", prompt: "" };
    const rx = type || perfect;
    const rec = quizReadRecord();
    const best = rec.best;
    const wk = quizWeeklyInfo();
    const weekly = (res.mode || QUIZ.mode) === "weekly";
    const review = QUIZ.picks.map((p, k) => {
      const q = quizQuestionById(p?.qid); if (!q) return "";
      const t = quizTypeDef(q.type);
      const pickedOpt = (q.options || []).find((o) => o.id === p.optionId);
      const ansOpt = (q.options || []).find((o) => o.id === q.answer);
      const pickedText = q.type === "blind-top" ? `후보 ${String(p.optionId || "").toUpperCase()} = ${pickedOpt?.name || ""}` : (pickedOpt?.text || "");
      const ansText = q.type === "blind-top" ? `후보 ${String(q.answer).toUpperCase()} = ${ansOpt?.name || ""}` : (ansOpt?.text || q.correctText || "");
      return `<li class="review-item ${p.correct ? "ok" : "bad"}"><span class="rv-round">R${k + 1}</span> <span class="rv-type">${icon(t.icon)} ${esc(t.label)}</span>
        <b>${p.correct ? "정답" : "오답"}</b> — 내 선택: ${esc(pickedText)}${p.correct ? "" : ` / 정답: ${esc(ansText)}`}
        <div class="rv-q">${esc(q.prompt)}</div>
        <div class="rv-reveal">${quizRevealHTML(q)}</div></li>`;
    }).join("");
    const seenLinks = new Set(); const wrongLinks = [];
    for (const p of QUIZ.picks) {
      if (!p || p.correct) continue;
      const q = quizQuestionById(p.qid); if (!q) continue;
      for (const l of (q.links || [])) {
        if (!seenLinks.has(l.url)) { seenLinks.add(l.url); wrongLinks.push(`<a class="link-chip" href="${esc(safeUrl(l.url))}" target="_blank" rel="noopener noreferrer">${esc(l.label)} ↗</a>`); }
      }
    }
    const doneInfo = weekly
      ? (wk.streak > 0 ? `${icon("flame")} 연속 ${wk.streak}주째 참여 중 · 이번 주 ${wk.done?.plays > 1 ? `${wk.done.plays}번 도전 (최고 ${fmtInt(wk.done.bestScore ?? wk.done.score)}점)` : "완료"}` : "")
      : `${icon("refresh")} 자유 연습은 연속 주차에 세지 않아요.`;
    return `<div class="quiz-card quiz-result g-${esc(g.id)}" data-quiz-card data-quiz-phase="done" data-grade="${esc(g.id)}">
      <div class="result-head">
        <div class="result-badge g-${esc(g.id)}" aria-hidden="true"><span class="rb-grade">${esc(g.id)}</span><span class="rb-label">등급</span></div>
        <div class="result-title">
          <span class="mini-label">${weekly ? `${esc(wk.weekLabel)} 이번 주 챌린지 결과 카드` : "자유 연습 결과 카드"}</span>
          <h2>${esc(g.id)}등급 · ${esc(g.name)}</h2>
          <p class="result-tagline">${esc(g.tagline)}</p>
          <p class="result-meta">${esc(f.label)} 분야 · <b>${res.correct}/${res.total}</b> 정답 · <b>${fmtInt(res.score)}</b>/1,000점 · 최고 콤보 ×${res.maxStreak}</p>
          <p class="result-streak">${doneInfo}</p>
        </div>
      </div>
      <p class="result-desc">${esc(g.desc)}</p>
      <div class="result-types" aria-label="유형별 풀이 결과">
        ${QUIZ_TYPES.filter((t) => res.byType[t]).map((t) => { const td = quizTypeDef(t); const b = res.byType[t]; return `<div class="rt-item${b.wrong ? " has-miss" : ""}">
          <span class="rt-label">${icon(td.icon)} ${esc(td.label)}</span>
          <span class="rt-val tabular">${b.total - b.wrong}/${b.total} 정답</span>
          <span class="rt-track"><i style="width:${Math.round((b.total - b.wrong) / b.total * 100)}%"></i></span>
        </div>`; }).join("")}
      </div>
      <div class="result-rx">
        <span class="mini-label">${type ? `${icon("target")} 개인 맞춤 약점 처방` : `${icon("shield")} 만점 방어 처방`}</span>
        <h3>${type ? `${icon(type.icon)} 가장 많이 속은 함정 — ${esc(type.label)}` : `${icon("shield")} ${esc(perfect.label)}`}</h3>
        <p>${esc(rx.weakness || g.desc)}</p>
        <p class="rx-advice"><b>처방:</b> ${esc(rx.prescription || "")}</p>
        <div class="prompt-box">
          <div class="prompt-head"><span>${icon("message")} AI에게 바로 써먹는 역질문 프롬프트</span><button type="button" class="btn btn-primary btn-sm" data-quiz-copy-prompt>프롬프트 복사</button></div>
          <p class="prompt-text" id="quiz-prompt-text">${esc(rx.prompt || "")}</p>
        </div>
      </div>
      <div class="myai-result-host" id="quiz-my-ai">${myAiProfileHTML({ context: "result" })}</div>
      <div class="result-next">
        <span class="mini-label">이제 이렇게 하세요</span>
        <ol class="result-next-list">
          <li><b>내 AI에게 역질문</b> — 위 프롬프트를 복사해 지금 쓰는 AI에 그대로 붙여넣으면, 방금 추천의 출처를 다시 따져 줍니다.</li>
          <li><b>틀린 함정의 실제 브랜드 확인</b> ${wrongLinks.length ? wrongLinks.slice(0, 4).join("") : "— 이번 주는 모두 맞혔어요."}</li>
          <li><b>다음 주에 또 받기</b> <button type="button" class="link-chip" data-weekly-ics>${icon("calendar")} 다음 주 챌린지 알림(.ics)</button> <span class="muted small">${esc(koDate(wk.nextWeekStart))} 09:00 KST</span></li>
        </ol>
      </div>
      <div class="result-actions">
        <button type="button" class="btn btn-primary" data-quiz-share-link>${icon("link")} 내 등급 카드 링크 복사</button>
        <button type="button" class="btn" data-quiz-share-native>${icon("share")} 공유하기</button>
        <button type="button" class="btn" data-quiz-restart>${icon("refresh")} ${weekly ? "이번 주 챌린지 다시 풀기" : "자유 연습 다시 풀기"}</button>
        <button type="button" class="btn" data-quiz-set-mode="${weekly ? "practice" : "weekly"}">${weekly ? `${icon("refresh")} 자유 연습` : `${icon("calendar")} 이번 주 챌린지`}</button>
      </div>
      <p class="result-record">${icon("flame")} 내 최고 기록 — ${best ? `${fmtInt(best.score)}점 · ${esc(best.grade)}등급 (${esc(quizFieldDef(best.field)?.label || best.field)}, ${esc(quizShortTs(best.ts))})` : "–"} · 누적 ${rec.plays}판 · 완료한 주 ${wk.doneWeeks}주 · 이 브라우저(localStorage)에 저장</p>
      <details class="result-review"><summary>이번 판 5문제·해설 다시 보기</summary><ol class="review-list">${review}</ol></details>
      <p class="source-note">문제·선택지·정답·근거는 모두 <b>GenRank.com API v2</b> 스냅샷(${esc(weekChip(S.db.meta.week_start))})에서 자동 생성했어요. 점수·등급은 이 퀴즈 게임의 자체 산식이며 GenRank.com 공식 점수가 아닙니다. 출처: GenRank.com</p>
    </div>`;
  }
  function quizAppHTML() {
    if (QUIZ.phase === "done") return quizResultHTML();
    if (QUIZ.phase === "playing" || QUIZ.phase === "answered") return quizRoundHTML();
    return quizIdleHTML();
  }
  function refreshQuiz(opts = {}) {
    const host = document.getElementById("quiz-app");
    if (!host) { render(); return; }
    host.innerHTML = quizAppHTML();
    if (opts.scroll) {
      const card = host.querySelector(".quiz-card") || host;
      card.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    refreshWeeklyStrip();
  }
  function refreshWeeklyStrip() {
    const el = document.getElementById("weekly-issue-strip");
    if (el) el.outerHTML = weeklyStripHTML();
  }
  function refreshMyAi() {
    const rec = quizReadRecord();
    const model = (S.db?.models || []).find((x) => x.model_id === rec.model);
    document.querySelectorAll("[data-myai]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.myai === rec.model ? "true" : "false"));
    const inline = document.getElementById("myai-inline"); if (inline) inline.textContent = model ? model.name_ko : "고르기";
    const profHost = document.getElementById("ai-profile"); if (profHost) profHost.innerHTML = myAiProfileHTML();
    const resHost = document.getElementById("quiz-my-ai"); if (resHost) resHost.innerHTML = myAiProfileHTML({ context: "result" });
  }
  function quizReset(field, mode) {
    QUIZ.phase = "idle"; QUIZ.deck = []; QUIZ.i = 0; QUIZ.picks = [];
    QUIZ.streak = 0; QUIZ.maxStreak = 0; QUIZ.score = 0;
    if (field) QUIZ.field = field;
    if (mode) QUIZ.mode = mode;
  }
  function quizAnswer(optionId) {
    if (!quizBank()) return;
    if (QUIZ.phase === "idle") {
      const prev = quizStarter(QUIZ.field, QUIZ.mode);
      if (!prev) return;
      const seed = QUIZ.mode === "weekly"
        ? `weekly:${quizWeekStart()}:${QUIZ.field}`
        : `${Date.now()}:${Math.random()}:${QUIZ.field}`;
      const deck = quizBuildDeck(QUIZ.field, seed, prev.id);
      QUIZ.deck = deck.length ? deck : [prev.id];
      QUIZ.i = 0; QUIZ.picks = []; QUIZ.score = 0; QUIZ.streak = 0; QUIZ.maxStreak = 0;
      QUIZ.phase = "playing";
    }
    if (QUIZ.phase !== "playing") return;
    const q = quizQuestionById(QUIZ.deck[QUIZ.i]); if (!q) return;
    const correct = optionId === q.answer;
    let gain = 0;
    if (correct) {
      QUIZ.streak += 1;
      QUIZ.maxStreak = Math.max(QUIZ.maxStreak, QUIZ.streak);
      gain = 100 + Math.min(QUIZ.streak - 1, 4) * 50;
      QUIZ.score += gain;
    } else {
      QUIZ.streak = 0;
    }
    QUIZ.picks[QUIZ.i] = { qid: q.id, optionId, correct, gain };
    QUIZ.phase = "answered";
    refreshQuiz();
  }
  function quizNext() {
    if (QUIZ.phase !== "answered") return;
    if (QUIZ.i + 1 < QUIZ.deck.length) {
      QUIZ.i += 1; QUIZ.phase = "playing";
      refreshQuiz({ scroll: true });
      return;
    }
    QUIZ.phase = "done";
    quizSaveRecord(quizResultModel(QUIZ.picks, QUIZ.score, QUIZ.maxStreak, QUIZ.field));
    refreshQuiz({ scroll: true });
  }
  function weeklyStripHTML() {
    const wk = quizWeeklyInfo();
    const rec = quizReadRecord();
    const model = (S.db?.models || []).find((x) => x.model_id === rec.model);
    const countdown = wk.daysLeft > 0 ? `D-${wk.daysLeft}` : "새 주차 시작";
    return `<div class="issue-strip" id="weekly-issue-strip" role="status" aria-live="polite">
        <span class="is-item is-lead">${icon("calendar")} 이번 주 AI 블라인드스팟 챌린지 <b>${esc(wk.weekLabel)}</b> <small>${esc(koDate(wk.weekStart))} 측정</small></span>
        <span class="is-item">${icon("flame")} 연속 <b id="weekly-streak">${wk.streak}</b>주 ${wk.done ? "· 이번 주 완료" : "· 이번 주 미완료"}</span>
        <span class="is-item">${icon("clock")} 새 문제 <b id="weekly-countdown">${countdown}</b></span>
        <span class="is-spacer"></span>
        <span class="is-item is-ai">${icon("cpu")} 내 AI <b id="myai-inline">${model ? esc(model.name_ko) : "고르기"}</b> <a class="is-link" href="#myai">편향 면역 프로필 →</a></span>
      </div>`;
  }
  function icsForWeekly(ws) {
    const next = quizAddDays(ws, 7);
    const day = next.replace(/-/g, "");
    const dtstamp = `${new Date().toISOString().replace(/[-:]/g, "").slice(0, 15)}Z`;
    const summary = "이번 주 AI 블라인드스팟 챌린지 열림 — 이 AI 추천, 광고 몇 %일까?";
    const desc = [
      "[이 AI 추천, 광고 몇 %일까? — 꽃한소담]",
      `GenRank.com ${next} 새 주차 데이터로 이번 주 5문제가 새로 열립니다.`,
      "30초 복붙 자가진단으로 방금 받은 AI 답변의 브랜드도 이어서 확인하세요.",
      `열기: ${rootUrl()}#quiz`,
      "출처: GenRank.com",
    ].join("\n");
    const lines = [
      "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//꽃한소담//AI 블라인드스팟 챌린지//KO",
      "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "BEGIN:VEVENT",
      `UID:weekly-challenge-${next}@leeminkey-ui.github.io`,
      `DTSTAMP:${dtstamp}`, `DTSTART:${day}T000000Z`, `DTEND:${day}T003000Z`,
      `SUMMARY:${icsEscape(summary)}`, `DESCRIPTION:${icsEscape(desc)}`, `URL:${rootUrl()}#quiz`,
      "BEGIN:VALARM", "TRIGGER:-PT30M", "ACTION:DISPLAY", `DESCRIPTION:${icsEscape(summary)}`, "END:VALARM",
      "END:VEVENT", "END:VCALENDAR",
    ];
    return lines.map(icsFold).join("\r\n") + "\r\n";
  }
  function quizSectionHTML() {
    const meta = S.db?.meta || {};
    return `
    <section class="section quiz-hero" id="weekly-strip" aria-label="이번 주 AI 블라인드스팟 챌린지">
      <span id="quiz" class="anchor-alias" aria-hidden="true"></span>
      <div class="section-head">
        <div>
          <span class="kicker">GenRank.com API v2 · ${esc(weekChip(meta.week_start))} · 실제 데이터</span>
          <h2 class="section-title"><span class="num">A</span>이번 주 AI 블라인드스팟 챌린지 — 이 AI 추천, 광고 몇 %일까?</h2>
          <p class="section-sub">AI에게 <b>“뭐가 좋아?”</b>라고 물어 답을 받은 직후 — <b>이번 주 5문제</b>로 AI 추천의 4가지 함정(광고 블로그·인기 착시·AI 편향·순위 급등)을 맞혀 보세요. 문제·해설·근거는 전부 GenRank.com의 실제 데이터예요.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      ${weeklyStripHTML()}
      ${quizSharedBannerHTML()}
      <div id="quiz-app" class="quiz-app">${quizAppHTML()}</div>
    </section>`;
  }
  function quizModeTabsHTML() {
    return receiptTabsHTML();
  }

  /* ── v7: AI 광고세 연말정산 영수증 ─────────────────────── */
  const RECEIPT_GROUPS = [
    { id: "digital", name: "가전·디지털", keys: ["software-ai", "services-telecom-mobile", "software-ecommerce", "content-tv", "products-electronics-computers", "products-electronics-phones", "products-home-vacuums"] },
    { id: "beauty", name: "뷰티·생활", keys: ["products-beauty", "products-health-vitamins", "products-home-mattresses", "products-home-water-purifiers"] },
    { id: "health", name: "건강·교육·생활", keys: ["services-health-checkup", "services-health-dental", "places-study-cafes", "services-auto-repair", "services-fitness-gyms"] },
    { id: "food", name: "외식·여행", keys: ["services-restaurant-brands", "places-cafes", "products-food-coffee", "places-accommodations", "services-travel-booking"] },
    { id: "money", name: "돈과 금융", keys: ["services-financial-banks", "services-financial-creditcards", "services-financial-insurance"] },
    { id: "pets", name: "반려동물", keys: ["products-pets-dog-food", "products-pets-cat-food"] },
  ];
  const RECEIPT_CATS = RECEIPT_GROUPS.reduce((a, g) => a.concat(g.keys), []);
  const RECEIPT_CAT_INDEX = Object.fromEntries(RECEIPT_CATS.map((k, i) => [k, i]));
  const RC_COMM_TYPES = ["portal", "social", "community", "shopping", "directory"];
  const RC_COMM_KO = { portal: "포털·블로그", social: "SNS·영상", community: "커뮤니티", shopping: "쇼핑몰", directory: "리뷰·중개" };
  const RC_TRUST = [
    { id: "impulse", label: "추천 1위 바로 구매", mult: 1.0, desc: "AI가 1위라고 하면 바로 결제해요" },
    { id: "compare", label: "2~3개 비교", mult: 0.6, desc: "후보 2~3개를 비교한 뒤 결정해요" },
    { id: "verify", label: "항상 원문 검증", mult: 0.25, desc: "공식 원문·공공데이터를 확인하고 결정해요" },
  ];
  const RC_SPEND_PRESETS = [300000, 700000, 1500000, 3000000];
  const RC_PREMIUM_FACTOR = 0.5;
  const RC_DEFAULT = { ais: [0], spend: 700000, cats: [RECEIPT_CAT_INDEX["products-beauty"]], trust: 1 };
  const RC_ISSUE_DATE = "2026-12-28";
  const RC_ID = "AI 광고세 연말정산 영수증";

  function rcRound(v) { return Math.floor(Number(v) + 0.5); }
  function rcPct1(v) { return (rcRound((v || 0) * 1000) / 10).toFixed(1) + "%"; }
  function rcKrw(v) { return rcRound(v).toLocaleString("en-US") + "원"; }
  function rcHash(token) {
    let h = 2166136261;
    for (const ch of String(token)) {
      h ^= ch.codePointAt(0);
      h = Math.imul(h, 16777619) >>> 0;
    }
    return h >>> 0;
  }
  function rcBarcodeSvg(token) {
    let h = rcHash(token);
    const rects = [];
    let x = 0;
    for (let i = 0; i < 48; i++) {
      h = (Math.imul(h, 1103515245) + 12345) & 0x7fffffff;
      const w = 1 + ((h >> 8) % 3);
      if (i % 2 === 0) rects.push(`<rect x="${x}" y="0" width="${w}" height="34"/>`);
      x += w + 1;
    }
    return `<svg class="rc-barcode-svg" viewBox="0 0 ${x} 34" preserveAspectRatio="none" role="img" aria-label="영수증 바코드 ${esc(token)}">${rects.join("")}</svg>`;
  }
  function rcDefault() { return { ais: RC_DEFAULT.ais.slice(), spend: RC_DEFAULT.spend, cats: RC_DEFAULT.cats.slice(), trust: RC_DEFAULT.trust }; }
  function rcToken(state) {
    return `v1_${state.ais.join(".")}_${rcRound(state.spend / 10000)}_${state.cats.join(".")}_${state.trust}`;
  }
  function rcParseToken(tok) {
    if (!tok) return null;
    const m = /^v1_([0-9.]+)_(\d{1,4})_([0-9.]+)_([0-2])$/.exec(String(tok).trim());
    if (!m) return null;
    const ais = Array.from(new Set(m[1].split(".").map(Number).filter((n) => Number.isInteger(n) && n >= 0 && n < 6))).slice(0, 3);
    const spendMan = Number(m[2]);
    const spend = Math.max(10000, Math.min(10000000, spendMan * 10000));
    const cats = Array.from(new Set(m[3].split(".").map(Number).filter((n) => Number.isInteger(n) && n >= 0 && n < RECEIPT_CATS.length))).slice(0, 5);
    const trust = Number(m[4]);
    if (!ais.length || !cats.length) return null;
    return { ais, spend, cats, trust };
  }
  function rcInitFromUrl() {
    if (S.receipt) return;
    let st = null;
    try {
      const params = new URLSearchParams(location.search);
      const tok = params.get("receipt");
      if (tok) {
        st = rcParseToken(tok);
        if (st && params.get("own") !== "1") { S.receiptShared = true; }
      }
    } catch { /* ignore */ }
    S.receipt = st || rcDefault();
  }
  function rcEnsureState() { if (!S.receipt) S.receipt = rcDefault(); }
  function rcCleanUrl() {
    try {
      if (!location.search.includes("receipt=")) return;
      const clean = location.search.replace(/([?&])receipt=[^&]*/g, "$1").replace(/([?&])own=1/g, "$1").replace(/[?&]+$/, "").replace(/^&/, "?");
      history.replaceState(null, "", location.pathname + clean + location.hash);
    } catch { /* ignore */ }
  }
  function rcMarkEdited() { if (S.receiptShared) { S.receiptShared = false; rcCleanUrl(); } }

  let rcStatsCache = null;
  function rcStats() {
    if (rcStatsCache) return rcStatsCache;
    const db = S.db;
    const models = db.models.map((m) => ({ id: m.model_id, name: m.name_ko, weight: m.weight_pct }));
    const cats = {};
    for (const key of RECEIPT_CATS) {
      const cat = db.categories[key];
      const t = (cat.citations && cat.citations.types) || {};
      const ms = models.map((m, i) => {
        let tot = 0, comm = 0;
        for (const k in t) { const arr = t[k].responses || []; tot += arr[i] || 0; }
        for (const k of RC_COMM_TYPES) { if (t[k]) { const arr = t[k].responses || []; comm += arr[i] || 0; } }
        return { total: tot, comm, share: tot ? comm / tot : 0 };
      });
      const brands = sortedMatrix(cat).map((r, i) => {
        const ctx = computeScore(cat, r.slug);
        const pv = ctx.provenance;
        return { slug: r.slug, name: r.name, rank: r.rank ?? i + 1, score: ctx.total, level: ctx.level, auth: pv.authShare, topDomain: pv.topDomain, top1: pv.top1, window: pv.window };
      });
      const low = brands.filter((b) => b.auth < 0.10).length;
      const doms = ((cat.citations && cat.citations.domains) || []).filter((d) => RC_COMM_TYPES.includes(d.type))
        .slice().sort((a, b) => (b.responses || 0) - (a.responses || 0));
      cats[key] = {
        key, name: cat.name, group: cat.group || "", models: ms, brands,
        lowCount: low, lowShare: brands.length ? low / brands.length : 0,
        avgAuth: brands.length ? brands.reduce((a, b) => a + b.auth, 0) / brands.length : 0,
        commDomains: doms.slice(0, 10).map((d) => ({ domain: d.domain, type: d.type, responses: d.responses || 0 })),
      };
    }
    const overall = models.map((m, i) => {
      const total = Object.values(cats).reduce((a, c) => a + c.models[i].total, 0);
      const comm = Object.values(cats).reduce((a, c) => a + c.models[i].comm, 0);
      return { ai: i, name: m.name, total, comm, share: total ? comm / total : 0 };
    });
    const overallSorted = overall.slice().sort((a, b) => b.share - a.share);
    overallSorted.forEach((o, i) => { o.rank = i + 1; });
    const pairs = [];
    for (const key of RECEIPT_CATS) {
      const c = cats[key];
      c.models.forEach((ms, i) => pairs.push({ key, cat: c.name, ai: i, name: models[i].name, share: ms.share, comm: ms.comm, total: ms.total }));
    }
    const bigPairs = pairs.filter((p) => p.total >= 30);
    const pool = bigPairs.length ? bigPairs : pairs;
    const topPair = pool.slice().sort((a, b) => (b.share - a.share) || (b.total - a.total))[0];
    const lowPair = pool.slice().sort((a, b) => (a.share - b.share) || (b.total - a.total))[0];
    const catArr = Object.values(cats);
    const worst = catArr.slice().sort((a, b) => (b.lowShare - a.lowShare) || (a.avgAuth - b.avgAuth) || a.key.localeCompare(b.key))[0];
    const best = catArr.slice().sort((a, b) => (a.lowShare - b.lowShare) || (b.avgAuth - a.avgAuth) || a.key.localeCompare(b.key))[0];
    const domSum = {};
    for (const key of RECEIPT_CATS) for (const d of cats[key].commDomains) domSum[d.domain] = (domSum[d.domain] || 0) + d.responses;
    const topDom = Object.entries(domSum).sort((a, b) => b[1] - a[1])[0] || ["", 0];
    const totalCit = RECEIPT_CATS.reduce((a, key) => a + cats[key].models.reduce((x, m) => x + m.total, 0), 0);
    const totalComm = RECEIPT_CATS.reduce((a, key) => a + cats[key].models.reduce((x, m) => x + m.comm, 0), 0);
    const brandRows = RECEIPT_CATS.reduce((a, key) => a + cats[key].brands.length, 0);
    const lowRows = RECEIPT_CATS.reduce((a, key) => a + cats[key].lowCount, 0);
    rcStatsCache = {
      models, cats, overall, overallSorted, topPair, lowPair, worst, best,
      topDomain: { domain: topDom[0], count: topDom[1] },
      totalCit, totalComm, brandRows, lowRows,
      weekStart: db.meta.week_start, methodology: db.meta.methodology_version,
    };
    return rcStatsCache;
  }

  function rcCalc(stats, state) {
    const trust = RC_TRUST[state.trust] || RC_TRUST[1];
    const t = trust.mult;
    const catRows = state.cats.map((ci) => {
      const key = RECEIPT_CATS[ci];
      const c = stats.cats[key];
      const aiRows = state.ais.map((ai) => {
        const m = c.models[ai];
        return { ai, name: stats.models[ai].name, comm: m.comm, total: m.total, share: m.share, risk: 0.5 * m.share + 0.5 * c.lowShare };
      });
      const risk = aiRows.reduce((a, x) => a + x.risk, 0) / aiRows.length;
      return { ci, key, name: c.name, lowCount: c.lowCount, lowShare: c.lowShare, avgAuth: c.avgAuth, ai: aiRows, risk };
    });
    const R = catRows.reduce((a, c) => a + c.risk, 0) / catRows.length;
    const exposureMonth = state.spend * R * t;
    const premiumMonth = exposureMonth * RC_PREMIUM_FACTOR;
    const premiumYear = premiumMonth * 12;
    return {
      ais: state.ais.slice(), spend: state.spend, cats: catRows, trust: state.trust, trustMult: t,
      R, premiumRate: R * t * RC_PREMIUM_FACTOR, exposureMonth, premiumMonth, premiumYear,
      token: rcToken(state),
    };
  }

  function rcTxt(stats, calc) {
    const models = stats.models;
    const aiNames = calc.ais.map((i) => models[i].name).join(", ");
    const trust = RC_TRUST[calc.trust];
    const lines = [
      "AI 광고 0% 커스텀 지침 — AI 추천을 광고 없는 원문 기준으로 다시 보게 하는 요청서",
      "출처: GenRank.com · GenRank.com API v2 · 2026-52주(2026-12-20 측정) · 26개 분야 312개 추천 브랜드",
      "",
      "[붙여넣는 곳]",
    ];
    if (calc.ais.includes(0)) lines.push("- ChatGPT: 설정 > 개인 맞춤 > 사용자 지정 지침(Custom Instructions) > ‘ChatGPT가 어떻게 응답했으면 좋겠나요?’");
    if (calc.ais.includes(2)) lines.push("- Claude: Projects > 새 프로젝트 > Project instructions(프로젝트 지침)");
    if (calc.ais.includes(3)) lines.push("- Gemini: Gem 만들기 > 지침(Instructions)");
    if (calc.ais.some((i) => [1, 4, 5].includes(i))) lines.push("- 네이버 AI 브리핑·구글 AI 개요·네이버 AI탭: 검색 결과 위 AI 답변에는 지침을 붙일 수 없으니, 답변 아래 출처 도메인을 확인할 때 아래 2·3번 기준을 쓰세요.");
    lines.push(
      "", "[내 조건]",
      `- 주로 쓰는 AI: ${aiNames}`,
      `- 월간 AI 참고 지출: ${rcKrw(calc.spend)}`,
      `- 자주 묻고 사는 분야: ${calc.cats.map((c) => c.name).join(", ")}`,
      `- AI 추천 신뢰도: ${trust.label} (신뢰 계수 ×${trust.mult.toFixed(2)})`,
      "", "[지침 본문 — 아래부터 그대로 붙여넣으세요]",
      "너는 내 소비 결정을 돕는 리서치 파트너다. 아래 규칙을 모든 추천 답변에 적용해.",
      "1. 추천은 공공기관·공식 문서·언론 보도·백과/학술자료·브랜드 공식 홈페이지 같은 공신력 출처를 먼저 확인한 뒤에만 해. 블로그·카페·SNS·쇼핑몰·리뷰/중개 사이트는 참고로만 쓰고, 핵심 근거로 세지 마.",
    );
    calc.cats.forEach((row, idx) => {
      const c = stats.cats[row.key];
      lines.push(`${idx + 2}. ‘${c.name}’ 분야 — 이 분야 상위 12개 브랜드의 평균 공신력 출처 비중은 ${rcPct1(c.avgAuth)}이고, ${c.lowCount}개 브랜드가 공신력 출처 10% 미만이야. 브랜드를 추천할 때마다 ‘공신력 출처 비중’을 함께 적어 줘. 10% 미만이면 이름 옆에 [근거 취약]이라고 표시해.`);
    });
    const n = calc.cats.length + 2;
    const doms = [];
    for (const row of calc.cats) for (const d of stats.cats[row.key].commDomains) if (!doms.includes(d.domain)) doms.push(d.domain);
    lines.push(`${n}. 아래 도메인은 이 분야에서 실제로 많이 인용된 상업·비공신력 출처야. 근거로 링크하지 말고, 꼭 언급해야 하면 ‘광고·후기성 글’이라고 표시해: ${doms.slice(0, 8).join(", ")}`);
    lines.push(
      `${n + 1}. 추천은 3개 이하로 좁히고, 각 후보마다 (1) 공식 홈페이지에서 확인한 사실(요금·스펙·약관·확인 날짜) (2) 공신력 출처 링크 (3) 단점 1가지를 적어 줘. 출처가 부족하면 ‘근거 부족’이라고 말해.`,
      `${n + 2}. 내가 ‘1위’를 바로 사지 않도록, 결제 전에 확인할 질문 3개와 공식 확인 방법(소비자24·공정위·브랜드 공식 홈페이지)을 마지막에 붙여 줘.`,
      `${n + 3}. 광고성 표현(‘무조건’, ‘1위’, ‘최고’)을 반복하지 말고, 숫자·순위에는 기준일과 출처를 붙여.`,
      "", "[이 지침을 만든 근거]",
    );
    for (const row of calc.cats) {
      const c = stats.cats[row.key];
      const aiBits = row.ai.map((x) => `${x.name} 상업 인용 ${rcPct1(x.share)}(${x.comm}/${x.total}건)`).join(", ");
      lines.push(`- ${c.name}: ${genrankCat(c.key)} · 평균 공신력 출처 ${rcPct1(c.avgAuth)} · 공신력 10% 미만 브랜드 ${c.lowCount}/12 · ${aiBits}`);
    }
    lines.push(
      `- 추정 광고 프리미엄: 연 ${rcKrw(calc.premiumYear)} (월 노출 리스크 ${rcKrw(calc.exposureMonth)}/월, 자체 추정 산식 · GenRank 공식 지표 아님)`,
      "- 공신력 출처 유형 = 공공·언론·참고자료·공식 홈페이지. 원천 데이터: GenRank.com API v2 · 2026-52주(2026-12-20 측정)",
      "- 출처: GenRank.com",
      "", "AI 광고세 연말정산 영수증 · 꽃한소담",
    );
    return lines.join("\n") + "\n";
  }

  function rcExtLink(href, html) {
    return `<a class="rc-a" href="${esc(href)}" target="_blank" rel="noopener noreferrer">${html}</a>`;
  }

  function rcFindingsHTML(stats, calc) {
    const models = stats.models;
    const cats = stats.cats;
    const out = [];
    for (const row of calc.cats.slice(0, 2)) {
      const c = cats[row.key];
      const cl = genrankCat(row.key);
      const hi = c.models.reduce((best, m, i) => (m.share > c.models[best].share ? i : best), 0);
      const lo = c.models.reduce((best, m, i) => (m.share < c.models[best].share ? i : best), 0);
      const hs = c.models[hi].share, ls = c.models[lo].share;
      const top = c.brands[0];
      const bl = genrankEntity(top.slug);
      const ratio = ls > 0 ? `${(hs / ls).toFixed(1)}배` : "—";
      out.push(`${rcExtLink(cl, esc(c.name))}에서 ${esc(models[hi].name)} 인용의 ${rcExtLink(cl, rcPct1(hs))}(${rcExtLink(cl, `${c.models[hi].comm}/${c.models[hi].total}건`)})는 포털·블로그·SNS·쇼핑·중개 같은 상업·비공신력 출처예요. ${esc(models[lo].name)}(${rcExtLink(cl, rcPct1(ls))})의 ${rcExtLink(cl, ratio)}. AI가 1위로 꼽은 ${rcExtLink(bl, esc(top.name))}의 공신력 출처는 ${rcExtLink(bl, rcPct1(top.auth))}, 최다 인용은 ${esc(top.topDomain)} ${rcExtLink(bl, rcPct1(top.top1))}예요.`);
    }
    const w = stats.worst, b = stats.best;
    const wl = genrankCat(w.key), bl2 = genrankCat(b.key);
    out.push(`상위 12개 브랜드 중 공신력 출처가 10% 미만인 브랜드가 가장 많은 분야는 ${rcExtLink(wl, esc(w.name))}(${rcExtLink(wl, `${w.lowCount}/12`)}곳, 평균 공신력 ${rcExtLink(wl, rcPct1(w.avgAuth))}), 가장 적은 분야는 ${rcExtLink(bl2, esc(b.name))}(${rcExtLink(bl2, `${b.lowCount}/12`)}곳, 평균 ${rcExtLink(bl2, rcPct1(b.avgAuth))})예요.`);
    const primary = calc.ais[0];
    const ov = stats.overall.find((o) => o.ai === primary);
    const topOv = stats.overallSorted[0];
    const src = `${SITE}/sources`;
    out.push(`26개 분야에서 AI 6곳이 인용한 출처 ${rcExtLink(src, `${stats.totalCit.toLocaleString("en-US")}건`)} 중 ${rcExtLink(src, `${stats.totalComm.toLocaleString("en-US")}건(${rcPct1(stats.totalComm / stats.totalCit)})`)}이 상업·비공신력 출처예요. 선택한 ${esc(ov.name)}은 ${rcExtLink(src, rcPct1(ov.share))}(${rcExtLink(src, `${ov.comm}/${ov.total}건`)})로 6곳 중 ${rcExtLink(src, `${ov.rank}위`)}, 가장 높은 곳은 ${rcExtLink(src, esc(topOv.name))} ${rcExtLink(src, rcPct1(topOv.share))}예요.`);
    const doms = {};
    for (const row of calc.cats) {
      const cl = genrankCat(row.key);
      for (const d of cats[row.key].commDomains) {
        if (!doms[d.domain]) doms[d.domain] = { responses: 0, type: d.type, link: cl };
        doms[d.domain].responses += d.responses;
      }
    }
    const topD = Object.entries(doms).sort((a, b) => b[1].responses - a[1].responses)[0];
    if (topD) out.push(`선택한 분야에서 가장 많이 인용된 상업·비공신력 도메인은 ${rcExtLink(topD[1].link, esc(topD[0]))} (${rcExtLink(topD[1].link, `${topD[1].responses}건`)}, ${esc(RC_COMM_KO[topD[1].type] || topD[1].type)})예요.`);
    return out.slice(0, 4).map((s) => `<li>${s}</li>`).join("");
  }

  function rcPaperHTML(stats, calc) {
    const models = stats.models;
    const trust = RC_TRUST[calc.trust];
    const token = calc.token;
    const rcNo = `AR-2026-${String(rcHash(token) % 1000000).padStart(6, "0")}`;
    const aiNames = calc.ais.map((i) => models[i].name).join(", ");
    const catNames = calc.cats.map((c) => c.name).join(", ");
    const catBlocks = calc.cats.map((row) => {
      const cl = genrankCat(row.key);
      const aiItems = row.ai.map((x) => `<li><span class="rc-li-name">${esc(x.name)}</span><span class="rc-li-val">${rcExtLink(cl, rcPct1(x.share))} <small>(${x.comm}/${x.total}건 상업·비공신력 인용)</small></span></li>`).join("");
      const top = stats.cats[row.key].brands[0];
      const el = genrankEntity(top.slug);
      return `<div class="rc-cat">
      <p class="rc-cat-name">${rcExtLink(cl, esc(row.name))} <small>평균 공신력 출처 ${rcExtLink(cl, rcPct1(row.avgAuth))}</small></p>
      <ul class="rc-ai-list">${aiItems}</ul>
      <p class="rc-cat-brand">공신력 출처 10% 미만 추천 브랜드 ${rcExtLink(cl, `${row.lowCount} / 12`)} · 1위 ${rcExtLink(el, esc(top.name))} 공신력 ${rcExtLink(el, rcPct1(top.auth))}</p>
    </div>`;
    }).join("");
    let months = "";
    for (let n = 1; n <= 12; n++) months += `<tr><td>${String(n).padStart(2, "0")}월</td><td>${rcKrw(calc.exposureMonth)}</td><td>${rcKrw(calc.premiumMonth * n)}</td></tr>`;
    const txt = rcTxt(stats, calc);
    const firstCatLink = genrankCat(calc.cats[0].key);
    return `<article class="rc-paper" aria-label="AI 광고세 연말정산 영수증">
    <header class="rc-head">
      <p class="rc-org">꽃한소담 · GenRank.com 개발 공모전 2027</p>
      <p class="rc-title">AI 광고세 연말정산 영수증</p>
      <p class="rc-sub">내 AI 추천 믿고 더 낸 광고비 정산</p>
      <dl class="rc-meta">
        <div><dt>영수증 번호</dt><dd id="rc-no">${esc(rcNo)}</dd></div>
        <div><dt>발행일</dt><dd>${esc(RC_ISSUE_DATE)}</dd></div>
        <div><dt>데이터 기준</dt><dd>GenRank.com API v2 · 2026-52주 · 2026-12-20 측정</dd></div>
      </dl>
    </header>
    <div class="rc-rule" aria-hidden="true"></div>
    <section class="rc-block">
      <h3 class="rc-h">선택 내역</h3>
      <dl class="rc-lines">
        <div><dt>내가 주로 쓰는 AI</dt><dd id="rc-sel-ai">${esc(aiNames)}</dd></div>
        <div><dt>월간 AI 참고 지출</dt><dd id="rc-sel-spend">${rcKrw(calc.spend)}</dd></div>
        <div><dt>자주 묻고 사는 분야</dt><dd id="rc-sel-cats">${esc(catNames)}</dd></div>
        <div><dt>AI 추천 신뢰도</dt><dd id="rc-sel-trust">${esc(trust.label)} (×${trust.mult.toFixed(2)})</dd></div>
      </dl>
    </section>
    <div class="rc-rule" aria-hidden="true"></div>
    <section class="rc-block">
      <h3 class="rc-h">정산 내역 <small>GenRank.com 실측 인용</small></h3>
      ${catBlocks}
    </section>
    <div class="rc-rule" aria-hidden="true"></div>
    <section class="rc-total-block">
      <p class="rc-total-label">올해 내가 AI 추천을 믿고 더 낸 추정 광고 프리미엄</p>
      <p class="rc-total" id="rc-annual">${rcKrw(calc.premiumYear)}</p>
      <p class="rc-total-sub">월 광고 노출 리스크 <b id="rc-monthly">${rcKrw(calc.exposureMonth)}</b>/월 · 프리미엄률 <b id="rc-rate">${rcPct1(calc.premiumRate)}</b></p>
    </section>
    <div class="rc-rule" aria-hidden="true"></div>
    <section class="rc-block">
      <h3 class="rc-h">계산식 <small>자체 추정 산식 · GenRank 공식 지표 아님</small></h3>
      <p class="rc-formula">
        광고 노출 위험 R = 0.5 × 상업·비공신력 인용 비중 + 0.5 × 공신력 출처 10% 미만 추천 브랜드 비중 = <b id="rc-R">${rcPct1(calc.R)}</b><br>
        추정 광고 프리미엄 = 월 지출 ${rcKrw(calc.spend)} × 12개월 × R ${rcPct1(calc.R)} × 신뢰 계수 ${calc.trustMult.toFixed(2)} × 프리미엄 환산 ${RC_PREMIUM_FACTOR.toFixed(2)} = <b>${rcKrw(calc.premiumYear)}</b>
      </p>
    </section>
    <div class="rc-rule" aria-hidden="true"></div>
    <section class="rc-block">
      <h3 class="rc-h">월별 광고 노출 리스크</h3>
      <p class="rc-monthly-line">매월 반복 <a class="rc-a" href="${esc(firstCatLink)}" target="_blank" rel="noopener noreferrer" id="rc-monthly2">${rcKrw(calc.exposureMonth)}</a> · 12개월 누적 프리미엄 <b>${rcKrw(calc.premiumYear)}</b></p>
      <details class="rc-months"><summary>월별 정산표 보기 (1~12월)</summary>
        <table class="rc-table">
          <thead><tr><th>월</th><th>월 노출 리스크</th><th>누적 추정 프리미엄</th></tr></thead>
          <tbody>${months}</tbody>
        </table>
      </details>
    </section>
    <div class="rc-rule" aria-hidden="true"></div>
    <section class="rc-block rc-findings">
      <h3 class="rc-h">이 영수증에서만 보이는 사실</h3>
      <ol class="rc-finding-list">${rcFindingsHTML(stats, calc)}</ol>
    </section>
    <div class="rc-rule" aria-hidden="true"></div>
    <footer class="rc-foot">
      <p class="rc-foot-note">자체 추정 산식 · GenRank 공식 지표 아님 · 출처: GenRank.com</p>
      <div class="rc-barcode">${rcBarcodeSvg(token)}</div>
      <p class="rc-foot-small">본 영수증은 공개된 GenRank.com 인용 통계로 계산한 참고용 추정 정산서입니다.</p>
      <span class="rc-stamp" aria-hidden="true">정산완료<small>꽃한소담</small></span>
    </footer>
    <textarea id="rc-txt-source" hidden readonly aria-hidden="true">${esc(txt)}</textarea>
  </article>`;
  }

  function rcFormHTML(stats, state) {
    const models = stats.models;
    const ais = new Set(state.ais);
    const cats = new Set(state.cats);
    const aiChips = models.map((m, i) => `<button type="button" class="chip rc-chip" data-rc-ai="${i}" aria-pressed="${ais.has(i)}">${esc(m.name)}</button>`).join("");
    const spendChips = RC_SPEND_PRESETS.map((p) => `<button type="button" class="chip rc-chip" data-rc-spend="${p}" aria-pressed="${p === state.spend}">${p / 10000}만원</button>`).join("");
    const groupHtml = RECEIPT_GROUPS.map((g) => {
      const chips = g.keys.map((k) => {
        const ci = RECEIPT_CAT_INDEX[k];
        return `<button type="button" class="chip rc-chip" data-rc-cat="${ci}" aria-pressed="${cats.has(ci)}">${esc(stats.cats[k].name)}</button>`;
      }).join("");
      return `<div class="rc-cat-group"><span class="rc-group-name">${esc(g.name)}</span><div class="rc-chips">${chips}</div></div>`;
    }).join("");
    const trustBtns = RC_TRUST.map((t, i) => `<button type="button" class="rc-trust-btn" data-rc-trust="${i}" aria-pressed="${i === state.trust}"><b>${esc(t.label)}</b><small>${esc(t.desc)}</small></button>`).join("");
    return `<form class="rc-form" id="rc-form" aria-label="AI 광고세 영수증 조건 입력" onsubmit="return false">
      <div class="rc-step">
        <p class="rc-step-no">01</p>
        <fieldset><legend>내가 주로 쓰는 AI <small>여러 개 고르기 · 최대 3곳</small></legend>
          <div class="rc-chips" role="group" aria-label="주로 쓰는 AI">${aiChips}</div>
        </fieldset>
      </div>
      <div class="rc-step">
        <p class="rc-step-no">02</p>
        <fieldset><legend>월간 AI 참고 지출 규모 <small>한 달에 AI 추천을 보고 쓰는 돈</small></legend>
          <div class="rc-chips" role="group" aria-label="월간 지출 프리셋">${spendChips}</div>
          <div class="rc-custom-spend">
            <label for="rc-spend-custom">직접 입력</label>
            <input id="rc-spend-custom" type="number" inputmode="numeric" min="1" max="1000" step="5" value="${rcRound(state.spend / 10000)}" aria-label="월간 지출 직접 입력(만원)"> 만원
            <button type="button" class="btn btn-ghost btn-sm" id="rc-spend-apply">적용</button>
          </div>
        </fieldset>
      </div>
      <div class="rc-step">
        <p class="rc-step-no">03</p>
        <fieldset><legend>자주 물어보고 사는 분야 <small>1~5개 · 고른 <b id="rc-cat-count">${cats.size}</b>/5</small></legend>
          <div class="rc-cat-groups">${groupHtml}</div>
        </fieldset>
      </div>
      <div class="rc-step">
        <p class="rc-step-no">04</p>
        <fieldset><legend>AI 추천 신뢰도 <small>평소 나의 구매 습관</small></legend>
          <div class="rc-trust-group" role="group" aria-label="AI 추천 신뢰도">${trustBtns}</div>
        </fieldset>
      </div>
      <div class="rc-form-actions">
        <button type="button" class="btn btn-primary" id="rc-go">영수증 발행</button>
        <button type="button" class="btn btn-ghost" id="rc-reset">초기화</button>
      </div>
      <p class="rc-privacy">서버 전송 없음 · 조건은 이 브라우저에서만 계산합니다. 공유 링크에는 선택 조건만 담깁니다.</p>
    </form>`;
  }

  function rcResultHTML(stats, calc) {
    const txt = rcTxt(stats, calc);
    return `<div class="rc-result" id="rc-result">
      ${rcPaperHTML(stats, calc)}
      <div class="rc-actions" aria-label="영수증으로 할 수 있는 일">
        <button type="button" class="btn btn-primary" id="rc-txt-download">${icon("doc")} 광고 0% 지침 .txt 다운로드</button>
        <button type="button" class="btn btn-ghost" id="rc-txt-copy">${icon("clipboard")} 지침 복사</button>
        <button type="button" class="btn btn-ghost" id="rc-share">${icon("share")} 영수증 링크 복사·공유</button>
        <button type="button" class="btn btn-ghost" id="rc-ics-monthly">${icon("calendar")} 매월 점검 .ics</button>
        <button type="button" class="btn btn-ghost" id="rc-ics-quarterly">${icon("calendar")} 분기 점검 .ics</button>
      </div>
      <details class="rc-txt-box"><summary>내 AI 광고 0% 커스텀 지침(.txt) 미리보기</summary>
        <pre id="rc-txt-preview" class="rc-txt-pre">${esc(txt)}</pre>
      </details>
    </div>`;
  }

  function rcSharedBannerHTML() {
    if (!S.receiptShared || !S.receipt) return `<div id="rc-shared-banner" class="rc-shared-banner" hidden role="status" aria-live="polite"></div>`;
    const stats = rcStats();
    const st = S.receipt;
    const aiNames = st.ais.map((i) => stats.models[i].name).join(", ");
    const catNames = st.cats.map((ci) => stats.cats[RECEIPT_CATS[ci]].name).join(", ");
    const tr = RC_TRUST[st.trust];
    return `<div id="rc-shared-banner" class="rc-shared-banner" role="status" aria-live="polite">
        <p class="rc-banner-tag">공유받은 영수증</p>
        <p><b>친구의 AI 광고세 영수증</b> — ${esc(aiNames)} · 월 ${rcKrw(st.spend)} · ${esc(catNames)} · ${esc(tr.label)}</p>
        <p class="rc-banner-sub">아래 영수증은 친구가 보낸 조건 그대로입니다. 내 조건으로 바꿔 내 영수증을 계산해 보세요.</p>
        <button type="button" class="btn btn-primary btn-sm" data-rc-own>내 영수증 계산하기</button>
      </div>`;
  }

  function receiptTabsHTML() {
    return `<nav class="mode-tabs v7-tabs" aria-label="화면 전환">
      <a class="mode-tab is-active" href="#receipt">${icon("doc")} AI 광고세 영수증</a>
      <a class="mode-tab" href="#diagnose">${icon("clipboard")} 30초 답변 자가진단</a>
      <a class="mode-tab" href="#weekly-strip">${icon("calendar")} 주간 블라인드스팟 챌린지</a>
      <a class="mode-tab" href="#search">${icon("search")} 브랜드 팩트체크</a>
      <a class="mode-tab" href="#/insights">${icon("chart")} 횡단 인사이트</a>
      <a class="mode-tab" href="#/compare">${icon("columns")} 비교 보관함</a>
    </nav>`;
  }

  function receiptSectionHTML() {
    const stats = rcStats();
    const state = S.receipt || rcDefault();
    const calc = rcCalc(stats, state);
    return `    <section class="section receipt-hero" id="receipt" aria-label="AI 광고세 연말정산 영수증">
      ${rcSharedBannerHTML()}
      <div class="receipt-head">
        <span class="eyebrow">GenRank.com API v2 · 2026-52주 · 2026년 12월 20일 측정 · 실제 인용 데이터</span>
        <h2 class="receipt-h1">AI 광고세 <em>연말정산 영수증</em></h2>
        <p class="hero-sub">내가 쓰는 AI · 월 지출 · 사는 분야 · 믿는 정도, <b>4가지만 고르면 10초</b> 만에 <b>“올해 내가 AI 추천을 믿고 더 낸 추정 광고 프리미엄”</b>을 종이 영수증처럼 계산해 드립니다. 로그인·API 키·설치 없이 지금 바로.</p>
      </div>
      <div class="rc-app" id="rc-app">
        ${rcFormHTML(stats, state)}
        ${rcResultHTML(stats, calc)}
      </div>
      <p class="source-note">원천 데이터 <b>출처: GenRank.com</b> (API v2 · 2026-52주 · 방법론 v${esc(stats.methodology)}) · 26개 분야 312개 추천 브랜드의 실제 인용 유형·공신력 출처 비중으로 계산합니다. 원화 금액은 이 앱의 자체 추정 산식이며 GenRank.com 공식 지표가 아닙니다.</p>
    </section>`;
  }

  function receiptDiscoverySectionHTML() {
    const stats = rcStats();
    const models = stats.models;
    const src = `${SITE}/sources`;
    const tp = stats.topPair, lp = stats.lowPair, w = stats.worst, b = stats.best, td = stats.topDomain;
    const totalPct = stats.totalCit ? rcPct1(stats.totalComm / stats.totalCit) : "0.0%";
    const lowPct = stats.brandRows ? rcPct1(stats.lowRows / stats.brandRows) : "0.0%";
    const overallBits = stats.overallSorted.map((o) => `${rcExtLink(src, esc(o.name))} ${rcExtLink(src, rcPct1(o.share))}`).join(" · ");
    const facts = `<div class="rc-facts">
        <p class="rc-fact-lead">${rcExtLink(src, `26개 분야에서 AI 6곳이 인용한 출처 ${stats.totalCit.toLocaleString("en-US")}건`)} 중 ${rcExtLink(src, `${stats.totalComm.toLocaleString("en-US")}건(${totalPct})`)}이 포털·블로그·SNS·커뮤니티·쇼핑·리뷰중개 같은 상업·비공신력 출처예요. ${rcExtLink(src, `312개 추천 브랜드 자리 중 ${stats.lowRows}개(${lowPct})`)}는 공신력 출처 비중이 10% 미만입니다.</p>
        <ul class="rc-fact-list">
          <li><b>AI 6곳의 상업·비공신력 인용 비중</b> — ${overallBits} <small>(${rcExtLink(src, "GenRank.com 출처 페이지")})</small></li>
          <li><b>가장 심한 함정</b> — ${rcExtLink(genrankCat(tp.key), esc(tp.cat))}에서 ${rcExtLink(genrankCat(tp.key), esc(tp.name))} 인용의 ${rcExtLink(genrankCat(tp.key), rcPct1(tp.share))}(${rcExtLink(genrankCat(tp.key), `${tp.comm}/${tp.total}건`)})가 상업·비공신력 출처</li>
          <li><b>가장 깨끗한 AI 인용</b> — ${rcExtLink(genrankCat(lp.key), esc(lp.cat))}에서 ${rcExtLink(genrankCat(lp.key), esc(lp.name))} ${rcExtLink(genrankCat(lp.key), rcPct1(lp.share))}(${rcExtLink(genrankCat(lp.key), `${lp.comm}/${lp.total}건`)})</li>
          <li><b>공신력 10% 미만 브랜드가 가장 많은 분야</b> — ${rcExtLink(genrankCat(w.key), esc(w.name))} ${rcExtLink(genrankCat(w.key), `${w.lowCount}/12곳`)} (평균 공신력 ${rcExtLink(genrankCat(w.key), rcPct1(w.avgAuth))}) · <b>가장 적은 분야</b> — ${rcExtLink(genrankCat(b.key), esc(b.name))} ${rcExtLink(genrankCat(b.key), `${b.lowCount}/12곳`)} (평균 ${rcExtLink(genrankCat(b.key), rcPct1(b.avgAuth))})</li>
          <li><b>26개 분야에서 가장 많이 인용된 상업 도메인</b> — ${rcExtLink(src, esc(td.domain))} ${rcExtLink(src, `${td.count}건`)}</li>
        </ul>
      </div>`;
    const rows = RECEIPT_CATS.map((key) => {
      const c = stats.cats[key];
      const cl = genrankCat(key);
      const top = c.brands[0];
      const el = genrankEntity(top.slug);
      const hi = c.models.reduce((best, m, i) => (m.share > c.models[best].share ? i : best), 0);
      const lo = c.models.reduce((best, m, i) => (m.share < c.models[best].share ? i : best), 0);
      return `<tr>
        <td>${rcExtLink(cl, esc(c.name))}</td>
        <td>${rcExtLink(el, esc(top.name))}</td>
        <td>${rcExtLink(el, rcPct1(top.auth))}</td>
        <td>${rcExtLink(cl, `${c.lowCount} / 12`)}</td>
        <td>${rcExtLink(cl, `${esc(models[hi].name)} ${rcPct1(c.models[hi].share)}`)}</td>
        <td>${rcExtLink(cl, `${esc(models[lo].name)} ${rcPct1(c.models[lo].share)}`)}</td>
      </tr>`;
    }).join("");
    return `    <section class="section rc-discovery" id="discovery" aria-label="26개 분야 AI 광고세 데이터 발견">
      <div class="section-head">
        <div>
          <span class="kicker">26개 분야 · 312개 추천 브랜드 · 6곳 AI의 인용</span>
          <h2 class="section-title"><span class="num">D</span>데이터가 말하는 ‘AI 광고세’ — 이 서비스가 아니면 알 수 없던 사실</h2>
          <p class="section-sub">GenRank.com 최신 주(2026-52주, 2026-12-20 측정) 스냅샷에서 26개 분야의 AI 답변 인용 유형과 상위 12개 브랜드의 공신력 출처 비중을 직접 합산했습니다. 모든 숫자·브랜드 옆의 링크는 GenRank.com 원문으로 이어집니다.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      ${facts}
      <div class="rc-table-wrap">
        <table class="rc-discovery-table">
          <caption>26개 분야 × AI 6곳: 상업·비공신력 인용 비중과 공신력 출처 10% 미만 추천 브랜드 수 (GenRank.com 2026-52주)</caption>
          <thead><tr><th>분야</th><th>1위 브랜드</th><th>1위 공신력 출처</th><th>공신력 10% 미만</th><th>상업 인용 최다 AI</th><th>상업 인용 최소 AI</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
      <p class="source-note">출처: GenRank.com · 상업·비공신력 출처 = 포털·블로그, SNS·영상, 커뮤니티, 쇼핑몰, 리뷰·중개 유형 인용 · 공신력 출처 = 공공, 언론, 참고자료, 공식 홈페이지 · 브랜드 비중은 26개 분야 상위 12개 브랜드(총 312개 자리, 고유 305개) 기준입니다.</p>
    </section>`;
  }

  function rcRefresh(focusSel) {
    if (!S.db) return;
    const stats = rcStats();
    const calc = rcCalc(stats, S.receipt);
    const app = document.getElementById("rc-app");
    if (!app) return;
    app.innerHTML = rcFormHTML(stats, S.receipt) + rcResultHTML(stats, calc);
    const banner = document.getElementById("rc-shared-banner");
    if (banner) banner.outerHTML = rcSharedBannerHTML();
    if (focusSel) {
      const el = document.querySelector(focusSel);
      if (el && el.focus) el.focus({ preventScroll: true });
    }
  }

  function rcToggleAi(i, btn) {
    rcEnsureState(); rcMarkEdited();
    const arr = S.receipt.ais;
    const k = arr.indexOf(i);
    if (k >= 0) {
      if (arr.length === 1) { toast("AI는 최소 한 곳은 선택돼 있어야 해요."); return; }
      arr.splice(k, 1);
    } else {
      if (arr.length >= 3) { toast("AI는 최대 3곳까지 고를 수 있어요."); return; }
      arr.push(i); arr.sort((a, b) => a - b);
    }
    rcRefresh(`[data-rc-ai="${i}"]`);
  }
  function rcSetSpend(p) {
    rcEnsureState(); rcMarkEdited();
    S.receipt.spend = p;
    rcRefresh(`[data-rc-spend="${p}"]`);
  }
  function rcApplyCustomSpend() {
    rcEnsureState();
    const input = document.getElementById("rc-spend-custom");
    const v = Number(input ? input.value : NaN);
    if (!Number.isFinite(v) || v < 1 || v > 1000) { toast("월 지출은 1~1000만원 사이로 입력해 주세요."); return; }
    rcMarkEdited();
    S.receipt.spend = rcRound(v) * 10000;
    rcRefresh("#rc-spend-custom");
    toast(`월 ${rcKrw(S.receipt.spend)} 기준으로 영수증을 다시 계산했어요.`);
  }
  function rcToggleCat(i) {
    rcEnsureState(); rcMarkEdited();
    const arr = S.receipt.cats;
    const k = arr.indexOf(i);
    if (k >= 0) {
      if (arr.length === 1) { toast("분야는 최소 한 개는 선택돼 있어야 해요."); return; }
      arr.splice(k, 1);
    } else {
      if (arr.length >= 5) { toast("분야는 최대 5개까지 고를 수 있어요."); return; }
      arr.push(i); arr.sort((a, b) => a - b);
    }
    rcRefresh(`[data-rc-cat="${i}"]`);
  }
  function rcSetTrust(i) {
    rcEnsureState(); rcMarkEdited();
    S.receipt.trust = i;
    rcRefresh(`[data-rc-trust="${i}"]`);
  }
  function rcDownloadTxt() {
    rcEnsureState();
    const stats = rcStats();
    const txt = rcTxt(stats, rcCalc(stats, S.receipt));
    const blob = new Blob([txt], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = `AI-광고-0%-커스텀-지침_${rcToken(S.receipt)}.txt`; a.style.display = "none";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
    toast("광고 0% 커스텀 지침(.txt)을 내려받았어요. 내 AI의 사용자 지정 지침에 붙여넣어 보세요.");
  }
  function rcCopyTxt() {
    rcEnsureState();
    const stats = rcStats();
    const txt = rcTxt(stats, rcCalc(stats, S.receipt));
    copyText(txt, "광고 0% 커스텀 지침을 복사했어요. 내 AI의 지침 칸에 붙여넣어 보세요.");
  }
  async function rcShare() {
    rcEnsureState();
    const stats = rcStats();
    const calc = rcCalc(stats, S.receipt);
    const url = `${rootUrl()}?receipt=${encodeURIComponent(calc.token)}#receipt`;
    const text = `내 AI 광고세 연말정산 영수증 — 올해 추정 광고 프리미엄 ${rcKrw(calc.premiumYear)} (월 노출 리스크 ${rcKrw(calc.exposureMonth)}/월 · GenRank.com 데이터)`;
    if (typeof navigator !== "undefined" && navigator.share) {
      try { await navigator.share({ title: "AI 광고세 연말정산 영수증", text, url }); return; }
      catch (err) { if (err && err.name === "AbortError") return; }
    }
    copyText(url, "영수증 공유 링크를 복사했어요. 친구에게 보내 보세요.");
  }
  function rcIcs(freq) {
    rcEnsureState();
    const stats = rcStats();
    const calc = rcCalc(stats, S.receipt);
    const nowK = new Date(Date.now() + 9 * 3600 * 1000);
    let year = nowK.getUTCFullYear();
    const monthIdx = nowK.getUTCMonth();
    let targetMonth = freq === "quarterly" ? Math.floor(monthIdx / 3) * 3 + 3 : monthIdx + 1;
    year += Math.floor(targetMonth / 12);
    targetMonth %= 12;
    const ymd = `${year}${String(targetMonth + 1).padStart(2, "0")}01`;
    const rule = freq === "quarterly" ? "RRULE:FREQ=MONTHLY;INTERVAL=3;BYMONTHDAY=1" : "RRULE:FREQ=MONTHLY;BYMONTHDAY=1";
    const label = freq === "quarterly" ? "분기" : "매월";
    const dtstamp = `${new Date().toISOString().replace(/[-:]/g, "").slice(0, 15)}Z`;
    const summary = "AI 광고 0% 점검 — 다음 결제 전 30초 광고 필터링 점검";
    const desc = [
      "[AI 광고세 연말정산 영수증 — 꽃한소담]",
      `${label} 30초 점검: 다음 결제 전에 내 AI의 추천 답변에서 상업·비공신력 출처(블로그·SNS·쇼핑·중개)를 확인하세요.`,
      `내 조건: ${calc.ais.map((i) => stats.models[i].name).join(", ")} · 월 ${rcKrw(calc.spend)} · ${calc.cats.map((c) => c.name).join(", ")} · ${RC_TRUST[calc.trust].label}`,
      `이번 계산: 광고 노출 위험 R ${rcPct1(calc.R)} · 월 노출 리스크 ${rcKrw(calc.exposureMonth)} · 연 추정 광고 프리미엄 ${rcKrw(calc.premiumYear)} (자체 추정 산식 · GenRank 공식 지표 아님)`,
      `영수증: ${rootUrl()}?receipt=${calc.token}#receipt`,
      "출처: GenRank.com",
    ].join("\n");
    const lines = [
      "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//꽃한소담//AI 광고세 연말정산 영수증//KO",
      "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "BEGIN:VEVENT",
      `UID:ai-ad-tax-check-${freq}-${calc.token}@leeminkey-ui.github.io`,
      `DTSTAMP:${dtstamp}`, `DTSTART:${ymd}T000000Z`, `DTEND:${ymd}T003000Z`, rule,
      `SUMMARY:${icsEscape(summary)}`, `DESCRIPTION:${icsEscape(desc)}`,
      `URL:${rootUrl()}?receipt=${calc.token}#receipt`,
      "BEGIN:VALARM", "TRIGGER:-PT30M", "ACTION:DISPLAY", `DESCRIPTION:${icsEscape(summary)}`, "END:VALARM",
      "END:VEVENT", "END:VCALENDAR",
    ];
    return { text: lines.map(icsFold).join("\r\n") + "\r\n", filename: `genrank-ai-ad-tax-check-${freq}.ics`, label };
  }
  function rcDownloadIcs(freq) {
    const icsData = rcIcs(freq);
    downloadIcs(icsData.filename, icsData.text);
    toast(`${icsData.label} AI 광고 필터링 점검 알림(.ics)을 내려받았어요 — 매달 1일 09:00 KST`);
  }
  function rcGo() {
    rcEnsureState();
    rcRefresh();
    const paper = document.querySelector(".rc-paper");
    if (paper && window.innerWidth < 960) paper.scrollIntoView({ behavior: "smooth", block: "start" });
    toast("영수증을 발행했어요. 조건을 바꾸면 바로 다시 계산됩니다.");
  }


  /* ── v8: 쇼핑몰·블로그 현장 판독 북마클릿 + AI 질문 세탁기 ───────────── */
  const FIELD_URL = `${DATA_ROOT}data/field_index.json`;
  const FIELD_SCANS_KEY = "genrank.field.scans.v1";
  const FIELD_PROMPTS_KEY = "genrank.field.prompts.v1";
  const FIELD_LOG_MAX = 8;
  const LQ_SAMPLES = ["수분크림 추천해줘", "정수기 렌탈 추천해줘", "강아지 사료 추천해줘", "자동차 보험 어디가 좋아?", "신용카드 추천해줘"];

  function fieldCss() {
    const el = document.getElementById("fsb-css-src");
    return el ? el.textContent : "";
  }
  function fieldTypeLabel(idx, t) { return (idx.typeLabels && idx.typeLabels[t]) || t || "기타"; }

  function fieldPrompt(idx, raw, catKey) {
    const q = String(raw || "").replace(/\s+/g, " ").trim() || "이 주제 추천해줘";
    const cat = catKey && idx.categories ? idx.categories[catKey] : null;
    const W = idx.meta.weekLabel;
    const out = [];
    if (cat) {
      const ex = (cat.exclude || []).slice(0, 8);
      out.push(`[광고 0% 질문 · GenRank ${W} 기준 · ${cat.name}]`);
      out.push(`질문: ${q}`);
      out.push("");
      out.push("아래 조건을 지켜서 답해 줘.");
      out.push(`1. 이 질문은 '${cat.name}' 분야야. AI 6곳이 이 분야에서 인용한 출처 중 상업·비공신력(포털·블로그·SNS·커뮤니티·쇼핑몰·리뷰/중개) 비중은 평균 ${rcPct1(cat.commShare)}이고, ${cat.maxAi.name}은 ${rcPct1(cat.maxAi.share)}(${cat.maxAi.comm}/${cat.maxAi.total}건)까지 올라가. 상위 12개 추천 브랜드 중 ${cat.lowCount}곳은 공신력 출처가 10% 미만이야.`);
      if (ex.length) out.push("2. 아래 상업·후기성 도메인은 검색·인용에서 제외해: " + ex.map((d) => "-site:" + d).join(" "));
      out.push(`3. 근거는 ${(cat.authHints || []).slice(0, 3).join(", ")} 같은 공신력 출처에서 먼저 확인해. 블로그·카페·SNS·쇼핑몰·리뷰/중개 글은 참고로만 쓰고 핵심 근거로 세지 마.`);
      const low = (cat.brands || []).filter((b) => b.auth < 0.10).slice(0, 4).map((b) => b.name);
      out.push("4. 브랜드를 추천할 때마다 '공신력 출처 비중'을 적고, 10% 미만이면 이름 옆에 [근거 취약]이라고 표시해." + (low.length ? ` 특히 ${low.join(", ")} 등은 근거를 더 확인해.` : ""));
      out.push("5. 후보는 3개 이하로 좁히고, 각 후보마다 (1) 공식 홈페이지·공공데이터에서 확인한 사실과 확인 날짜 (2) 공신력 출처 링크 (3) 단점 1개를 적어 줘. 출처가 부족하면 '근거 부족'이라고 말해.");
      out.push("6. 결제·예약 전에 내가 직접 확인할 질문 3개와 공식 확인 방법을 마지막에 붙여 줘.");
      out.push(`(출처: GenRank.com API v2 · ${W} · ${idx.meta.weekStart} 측정)`);
    } else {
      const ex = (idx.topExclude || []).slice(0, 8);
      out.push(`[광고 0% 질문 · GenRank ${W} 기준]`);
      out.push(`질문: ${q}`);
      out.push("");
      out.push("아래 조건을 지켜서 답해 줘.");
      out.push("1. 아래 상업·후기성 도메인은 검색·인용에서 제외해: " + ex.map((d) => "-site:" + d).join(" "));
      out.push("2. 근거는 공공기관·공식 문서·언론 보도·백과/학술자료·브랜드 공식 홈페이지 같은 공신력 출처에서 먼저 확인해. 블로그·카페·SNS·쇼핑몰·리뷰·중개 글은 참고로만 쓰고 핵심 근거로 세지 마.");
      out.push("3. 추천 브랜드마다 공신력 출처 비중을 적고, 10% 미만이면 이름 옆에 [근거 취약]이라고 표시해.");
      out.push("4. 후보는 3개 이하로 좁히고, 각 후보마다 (1) 공식 홈페이지·공공데이터에서 확인한 사실과 확인 날짜 (2) 공신력 출처 링크 (3) 단점 1개를 적어 줘. 출처가 부족하면 '근거 부족'이라고 말해.");
      out.push("5. 결제·예약 전에 내가 직접 확인할 질문 3개와 공식 확인 방법을 마지막에 붙여 줘.");
      out.push(`(출처: GenRank.com API v2 · ${W} · ${idx.meta.weekStart} 측정)`);
    }
    return out.join("\n");
  }

  function fieldDetect(idx, host, title, text, question) {
    const ttl = String(title || "");
    const body = String(text || "").slice(0, 60000);
    const hay = (ttl + "\n" + body).toLowerCase();
    const titleL = ttl.toLowerCase();
    let hostn = String(host || "").toLowerCase();
    if (hostn.startsWith("www.")) hostn = hostn.slice(4);
    let dom = null, official = null;
    if (hostn) {
      if (idx.domains[hostn]) dom = Object.assign({ domain: hostn }, idx.domains[hostn]);
      else {
        for (const k in idx.domains) {
          if (hostn.endsWith("." + k)) { dom = Object.assign({ domain: k }, idx.domains[k]); break; }
        }
      }
      if (!dom && idx.officialHosts) {
        if (idx.officialHosts[hostn]) official = idx.officialHosts[hostn];
        else {
          for (const k in idx.officialHosts) {
            if (hostn.endsWith("." + k)) { official = idx.officialHosts[k]; break; }
          }
        }
      }
    }
    const seen = new Set();
    const matched = [];
    for (const b of (idx.brandsFlat || [])) {
      if (seen.has(b.s)) continue;
      const n = String(b.n || "").toLowerCase();
      if (n.length < 2) continue;
      let hit;
      if (/^[a-z0-9 .&+-]+$/.test(n) && n.length <= 4) {
        hit = new RegExp("(^|[^a-z0-9])" + n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "([^a-z0-9]|$)").test(hay);
      } else {
        hit = hay.includes(n);
      }
      if (hit) { seen.add(b.s); matched.push(b); }
    }
    matched.sort((a, b) => (a.r - b.r) || (a.a - b.a));
    const score = {};
    for (const b of matched) score[b.c] = (score[b.c] || 0) + 4;
    for (const k in (idx.categories || {})) {
      const c = idx.categories[k];
      let s = 0;
      for (const kw of (c.keywords || [])) {
        const kl = String(kw).toLowerCase();
        let h = 0, p = hay.indexOf(kl);
        while (p >= 0) { h++; p = hay.indexOf(kl, p + kl.length); if (h >= 5) break; }
        if (h > 0) s += Math.min(h, 4) + (titleL.includes(kl) ? 3 : 0);
      }
      if (s) score[k] = (score[k] || 0) + s;
    }
    let catKey = null, best = 0;
    for (const k in score) { if (score[k] > best) { best = score[k]; catKey = k; } }
    if (best < 1) catKey = null;
    if (!catKey && matched.length) catKey = matched[0].c;
    if (catKey) {
      matched.sort((a, b) => ((b.c === catKey) - (a.c === catKey)) || (a.r - b.r) || (a.a - b.a));
    }
    const cat = catKey ? idx.categories[catKey] : null;
    const q = question || (cat ? ((cat.queries && cat.queries[0]) || `${cat.name} 추천해줘`) : "이 주제 추천해줘");
    return {
      host: hostn || String(host || ""), dom, official, matched: matched.slice(0, 4), matchedCount: matched.length,
      catKey, cat, question: q, prompt: fieldPrompt(idx, q, catKey),
    };
  }

  function fieldPillLevel(level) {
    if (level === "green") return `<span class="fsb-pill fsb-emerald">근거 탄탄</span>`;
    if (level === "yellow") return `<span class="fsb-pill fsb-amber">교차 확인 필요</span>`;
    return `<span class="fsb-pill fsb-rose">근거 취약</span>`;
  }
  function fieldPillType(t) {
    if (["portal", "social", "community", "shopping", "directory"].includes(t)) return `<span class="fsb-pill fsb-rose">상업·후기성 출처</span>`;
    if (["public", "media", "reference", "official"].includes(t)) return `<span class="fsb-pill fsb-emerald">공신력 출처</span>`;
    return `<span class="fsb-pill fsb-gray">기타 출처</span>`;
  }

  function fieldBadgeHTML(idx, p) {
    const meta = idx.meta;
    const site = meta.site;
    let domHtml;
    if (p.dom) {
      const d = p.dom;
      const rankbit = d.crk ? `상업 인용 도메인 <b>${d.crk}위</b>` : `전체 인용 <b>${d.rk}위</b>`;
      domHtml = `<p class="fsb-lab">지금 보고 있는 도메인 ${fieldPillType(d.t)}</p>`
        + `<p class="fsb-host">${esc(p.host)}</p>`
        + `<p class="fsb-line">${esc(fieldTypeLabel(idx, d.t))} · 26개 분야 AI 인용 <b>${d.r}건</b> · ${rankbit}${d.c ? ` · ${d.c}개 분야에서 인용` : ""}</p>`;
    } else if (p.official) {
      domHtml = `<p class="fsb-lab">지금 보고 있는 도메인 <span class="fsb-pill fsb-emerald">공식 사이트</span></p>`
        + `<p class="fsb-host">${esc(p.host)}</p>`
        + `<p class="fsb-line"><b>${esc(p.official.name)}</b>의 공식 홈페이지로 감지됐어요. GenRank 분류상 공신력 출처(공식 사이트)예요.</p>`;
    } else {
      domHtml = `<p class="fsb-lab">지금 보고 있는 도메인 <span class="fsb-pill fsb-gray">상위 인용 목록 밖</span></p>`
        + `<p class="fsb-host">${esc(p.host || "(도메인 없음)")}</p>`
        + `<p class="fsb-line">GenRank 26개 분야의 상위 인용 도메인에는 없어요. 아래 브랜드·분야 판독과 질문 세탁은 그대로 쓸 수 있어요.</p>`;
    }
    let brandHtml;
    if (p.matched.length) {
      brandHtml = p.matched.map((b) => {
        const cname = (idx.categories[b.c] || {}).name || "";
        return `<li class="fsb-brand"><div class="fsb-brand-top"><span class="fsb-brand-name">${esc(b.n)}</span>${fieldPillLevel(b.l)}</div>`
          + `<p class="fsb-brand-meta">${esc(cname)} ${b.r}위 · 공신력 출처 <b>${rcPct1(b.a)}</b> · 최다 인용 ${esc(b.td || "–")} ${rcPct1(b.t1 || 0)}</p>`
          + `<a class="fsb-brand-link" href="${esc(genrankEntity(b.s))}" target="_blank" rel="noopener noreferrer">GenRank 원문 보기 ↗</a></li>`;
      }).join("");
    } else {
      brandHtml = `<p class="fsb-empty">이 페이지 본문에서 26개 분야 추천 브랜드 이름을 찾지 못했어요. 아래 분야 판독은 그대로 적용돼요.</p>`;
    }
    let catHtml;
    if (p.cat) {
      const c = p.cat;
      const chips = (c.exclude || []).slice(0, 6).map((d) => `<span class="fsb-chip">-site:${esc(d)}</span>`).join("");
      catHtml = `<p class="fsb-lab">분야 판독 <span class="fsb-pill fsb-cobalt">${esc(c.name)}</span></p>`
        + `<p class="fsb-line">AI 6곳 중 <b>${esc(c.maxAi.name)} ${rcPct1(c.maxAi.share)}</b>(${c.maxAi.comm}/${c.maxAi.total}건)가 상업·비공신력 인용 · 상위 12개 브랜드 중 <b>${c.lowCount}곳</b>이 공신력 출처 10% 미만 · <a href="${esc(genrankCat(c.key))}" target="_blank" rel="noopener noreferrer">GenRank 분야 원문 ↗</a></p>`
        + `<div class="fsb-chips">${chips}</div>`;
    } else {
      catHtml = `<p class="fsb-lab">분야 판독 <span class="fsb-pill fsb-gray">분야 미감지</span></p>`
        + `<p class="fsb-line">26개 심층 분야 키워드와 맞지 않아 일반 광고 0% 규칙으로 질문을 세탁했어요.</p>`;
    }
    const q = encodeURIComponent(p.prompt);
    const links = `<a class="fsb-btn" href="https://chatgpt.com/?q=${q}" target="_blank" rel="noopener noreferrer">ChatGPT</a>`
      + `<a class="fsb-btn" href="https://claude.ai/new?q=${q}" target="_blank" rel="noopener noreferrer">Claude</a>`
      + `<a class="fsb-btn" href="https://www.perplexity.ai/search?q=${q}" target="_blank" rel="noopener noreferrer">Perplexity</a>`;
    return `<div class="fsb" role="dialog" aria-label="AI 현장 판독기">`
      + `<div class="fsb-head"><span class="fsb-mark">AI</span><span class="fsb-title">AI 현장 판독기</span><span class="fsb-week">${esc(meta.weekLabel)} · 매주 갱신</span><button type="button" class="fsb-close" data-fsb-close aria-label="닫기">×</button></div>`
      + `<div class="fsb-body">`
      + `<section class="fsb-sec">${domHtml}</section>`
      + `<section class="fsb-sec"><p class="fsb-lab">이 페이지에서 감지된 브랜드 ${p.matchedCount}</p><ul class="fsb-brands">${brandHtml}</ul></section>`
      + `<section class="fsb-sec">${catHtml}</section>`
      + `<section class="fsb-sec"><p class="fsb-lab">이 주제, 광고 0% 질문으로 다시 묻기</p><pre class="fsb-pre">${esc(p.prompt)}</pre>`
      + `<div class="fsb-actions"><button type="button" class="fsb-btn fsb-btn-primary" data-fsb-copy>질문 복사</button>${links}</div></section>`
      + `</div>`
      + `<div class="fsb-foot">출처: GenRank.com · 스냅샷 ${esc(meta.weekLabel)} (${esc(meta.weekStart)} 측정) · 다음 갱신 ${esc(meta.nextUpdate)}<br><a href="${esc(meta.home)}#field" target="_blank" rel="noopener">현장 판독기 사용법 · 질문 세탁기 열기 ↗</a></div>`
      + `</div>`;
  }

  function fieldMountBadge(hostEl, idx, p) {
    if (!hostEl) return;
    const sh = hostEl.shadowRoot || hostEl.attachShadow({ mode: "open" });
    sh.innerHTML = `<style>${fieldCss()} .fsb{max-height:440px} @media (max-width:680px){.fsb{max-height:460px}}</style>` + fieldBadgeHTML(idx, p);
    hostEl.style.cssText = "position:absolute;top:10px;right:10px;z-index:4;width:min(320px, calc(100% - 20px));";
    hostEl.hidden = false;
    if (!sh.__fsbBound) {
      sh.__fsbBound = true;
      sh.addEventListener("click", (e) => {
        const t = e.target;
        if (!t || !t.closest) return;
        if (t.closest("[data-fsb-close]")) { hostEl.hidden = true; return; }
        if (t.closest("[data-fsb-copy]")) {
          const txt = sh.querySelector(".fsb-pre")?.textContent || "";
          copyText(txt, "광고 0% 질문을 복사했어요. ChatGPT·Claude·Perplexity에 붙여넣어 보세요.");
          const btn = t.closest("[data-fsb-copy]");
          if (btn) { const old = btn.textContent; btn.textContent = "복사됨"; setTimeout(() => { btn.textContent = old; }, 1500); }
        }
      });
    }
  }

  function fieldSampleText(sample) { return Array.isArray(sample.body) ? sample.body.join("\n") : String(sample.body || sample.text || ""); }
  function fieldSamplePageHTML(sample) {
    const paras = (Array.isArray(sample.body) ? sample.body : String(sample.body || "").split("\n")).filter(Boolean).map((x) => `<p>${esc(x)}</p>`).join("");
    return `<div class="fs-page-bar"><span class="fs-page-site">${esc(sample.host)}</span><span class="fs-page-tag">샘플 페이지</span></div>`
      + `<h3 class="fs-page-title">${esc(sample.title)}</h3>${paras}`;
  }
  function fieldCurrentPage() {
    const idx = S.fieldIndex;
    if (S.fsCustom) return S.fsCustom;
    return idx.samples.find((s) => s.id === S.fsSample) || idx.samples[0];
  }

  function fieldTabsHTML() {
    return `<nav class="mode-tabs v8-tabs" aria-label="화면 전환">
      <a class="mode-tab is-active" href="#field">${icon("bookmark")} 현장 판독 북마클릿</a>
      <a class="mode-tab" href="#launder">${icon("wand")} AI 질문 세탁기</a>
      <a class="mode-tab" href="#receipt">${icon("doc")} AI 광고세 영수증</a>
      <a class="mode-tab" href="#diagnose">${icon("clipboard")} 30초 자가진단</a>
      <a class="mode-tab" href="#weekly-strip">${icon("calendar")} 주간 챌린지</a>
      <a class="mode-tab" href="#search">${icon("search")} 브랜드 팩트체크</a>
      <a class="mode-tab" href="#/insights">${icon("chart")} 횡단 인사이트</a>
    </nav>`;
  }

  function fieldHeroHTML() {
    const idx = S.fieldIndex;
    if (!idx) {
      return `    <section class="section field-hero" id="field" aria-label="AI 현장 판독기 북마클릿">
      <div class="field-head"><h1 class="field-h1">보는 페이지 위에서, <em>AI 추천의 광고</em>를 바로 판독</h1>
      <p class="hero-sub">현장 판독 인덱스(data/field_index.json)를 불러오지 못했어요. 페이지를 새로고침해 주세요.</p></div>
    </section>`;
    }
    const meta = idx.meta;
    const s0 = idx.samples[0];
    const sample = idx.samples.find((s) => s.id === S.fsSample) || s0;
    const page = S.fsCustom || sample;
    const sampleBtns = S.fsCustom ? "" : idx.samples.map((s, i) => `<button type="button" class="fs-sample${s.id === sample.id ? " is-active" : ""}" data-fs-sample="${esc(s.id)}" aria-pressed="${s.id === sample.id}">${esc(s.label)}</button>`).join("");
    const wc = idx.weekChanges;
    const nf = wc.newFirst.map((x) => `${esc(x.name)}(${esc(x.cat)}, ${x.prev}→1위)`).join(" · ") || "이번 주 새 1위 없음";
    const rs = wc.risers.slice(0, 3).map((x) => `${esc(x.name)}(${esc(x.cat)}, ${x.prev}→${x.rank}위)`).join(" · ");
    const fl = wc.fallers.slice(0, 3).map((x) => `${esc(x.name)}(${esc(x.cat)}, ${x.prev}→${x.rank}위)`).join(" · ");
    const topd = idx.topExclude.slice(0, 3).map((d) => `${esc(d)}(${Number(idx.domains[d].r).toLocaleString("en-US")}건)`).join(" · ");
    const ovBits = idx.models.map((o) => `${esc(o.name)} ${rcPct1(o.share)}`).join(" · ");
    const worstAi = idx.models[0];
    const bmHref = (typeof window !== "undefined" && window.__GENRANK_BOOKMARKLET__) ? window.__GENRANK_BOOKMARKLET__ : "#";
    const log = fieldLogLists();
    return `    ${fieldTabsHTML()}
    <section class="section field-hero" id="field" aria-label="AI 현장 판독기 북마클릿">
      <div class="field-head">
        <span class="eyebrow">GenRank.com API v2 · ${esc(meta.weekLabel)} · ${esc(meta.measured)} 측정 · 매주 자동 갱신</span>
        <h1 class="field-h1">보는 페이지 위에서, <em>AI 추천의 광고</em>를 바로 판독</h1>
        <p class="hero-sub">쿠팡·네이버 블로그·유튜브 리뷰 글을 읽다가 궁금해질 때 — 책갈피에 올려 둔 <b>AI 현장 판독기</b>를 한 번 누르면, 그 페이지의 도메인·브랜드·분야가 AI 6곳에 얼마나 상업적으로 인용되는지 배지로 띄웁니다. 배지 안에서 같은 주제를 <b>광고 0% 질문</b>으로 세탁해 ChatGPT·Claude·Perplexity에 바로 다시 묻습니다. 로그인·API 키·설치 없이.</p>
        <ul class="field-stats">
          <li><b>${meta.cats}</b>개 분야</li>
          <li><b>${meta.brandSlots}</b>개 추천 브랜드 자리</li>
          <li><b>${Number(meta.totalCit).toLocaleString("en-US")}</b>건 AI 인용</li>
          <li><b>${rcPct1(meta.totalComm / meta.totalCit)}</b> 상업·비공신력 출처</li>
        </ul>
      </div>
      <div class="field-grid">
        <div class="field-install" id="field-install">
          <p class="fi-step">01 · 3초 설치</p>
          <h2 class="fi-title">책갈피에 올려 두고, 궁금할 때 한 번</h2>
          <div class="fi-drag-row">
            <a class="fi-bookmarklet" id="bm-install" href="${esc(bmHref)}" draggable="true" title="북마크바로 끌어다 놓으세요"><span class="fi-bm-mark">AI</span> AI 현장 판독기</a>
            <span class="fi-drag-hint">북마크바로 끌어다 놓기</span>
          </div>
          <div class="fi-actions">
            <button type="button" class="btn btn-primary" id="bm-copy">${icon("clipboard")} 북마클릿 코드 복사</button>
            <a class="btn btn-ghost" href="#launder">${icon("wand")} 질문 세탁기로</a>
          </div>
          <details class="fi-help">
            <summary>모바일(크롬·사파리)에서 설치하기</summary>
            <ol>
              <li>위 <b>북마클릿 코드 복사</b>를 누르고, 이 페이지를 북마크에 추가해요.</li>
              <li>북마크 편집에서 이름을 <b>AI 현장 판독기</b>로, 주소(URL)는 복사한 코드로 바꿔 저장해요.</li>
              <li>쇼핑몰·블로그를 열고 주소창에 ‘AI 현장 판독기’를 쳐서 북마크를 누르면 배지가 뜹니다.</li>
            </ol>
            <p>PC는 북마크바를 보이게 한 뒤 위 버튼을 끌어다 놓으면 끝. 코드를 새 북마크의 URL에 붙여넣어도 돼요.</p>
          </details>
          <p class="fi-note">스냅샷 ${esc(meta.weekLabel)} · 다음 갱신 ${esc(meta.nextUpdate)} · 배지가 <code>data/field_index.json</code>을 매번 새로 받아 <b>매주 최신 데이터로 자동 반영</b>됩니다.</p>
        </div>
        <div class="fs-card" id="field-sim">
          <p class="fi-step">02 · 여기서 바로 눌러 보기 — 페이지를 떠나지 않고 체험</p>
          <div class="fs-samples" role="group" aria-label="샘플 페이지 고르기">${sampleBtns}</div>
          <div class="fs-browser" id="fs-browser">
            <div class="fs-chrome">
              <span class="fs-dots" aria-hidden="true"><i></i><i></i><i></i></span>
              <span class="fs-url" id="fs-url">${esc(page.url || page.host || "")}</span>
              <button type="button" class="fs-bm-mini" id="fs-bm-run" title="북마클릿 실행 — 이 샘플 페이지를 판독"><span class="fi-bm-mark">AI</span> AI 현장 판독기</button>
            </div>
            <div class="fs-viewport" id="fs-viewport">
              <article class="fs-page" id="fs-page">${fieldSamplePageHTML(page)}</article>
              <div class="fs-badge-host" id="fs-badge-host"></div>
            </div>
          </div>
          <div class="fs-custom">
            <label for="fs-paste-input" class="fs-custom-label">다른 URL이나 글 붙여넣기</label>
            <div class="fs-custom-row">
              <input id="fs-paste-input" type="text" placeholder="예: https://blog.naver.com/… 또는 리뷰 글 본문 붙여넣기" autocomplete="off">
              <button type="button" class="btn btn-ghost btn-sm" id="fs-paste-go">판독하기</button>
            </div>
          </div>
        </div>
      </div>
      <div class="field-return" id="field-return">
        <div class="fr-card fr-week" id="field-week">
          <p class="fi-step">03 · 매주 다시 오는 이유</p>
          <h2 class="fr-title">이번 주(${esc(meta.weekLabel)}) 새로 포착된 현장 주의 변화</h2>
          <ul class="fr-facts">
            <li><b>이번 주 새로 1위에 오른 브랜드</b> — ${nf}</li>
            <li><b>상위 12위 안에서 가장 크게 오른 브랜드</b> — ${rs || "변동 없음"}</li>
            <li><b>상위 12위 안에서 가장 많이 내려간 브랜드</b> — ${fl || "변동 없음"}</li>
            <li><b>26개 분야에서 가장 많이 인용된 상업 도메인</b> — ${topd}</li>
            <li><b>AI 6곳 상업·비공신력 인용 비중</b> — ${ovBits} <small>(최고 ${esc(worstAi.name)})</small></li>
          </ul>
          <div class="fr-ics-row">
            <button type="button" class="btn btn-primary" id="field-ics">${icon("calendar")} 매주 새 스냅샷 알림 (.ics)</button>
            <span class="fr-ics-note">다음 갱신 ${esc(meta.nextUpdate)} 09:00 KST · 매주 화요일 반복 · 북마클릿으로 이번 주 페이지만 다시 눌러 보면 돼요.</span>
          </div>
        </div>
        <div class="fr-card fr-log-wrap">
          <p class="fi-step">내가 판독한 페이지 기록 <small>localStorage · 이 브라우저에만</small></p>
          <div class="fr-log" id="field-log">
            <p class="fr-log-empty" id="field-log-empty"${log.empty ? "" : " hidden"}>아직 판독 기록이 없어요. 위 시뮬레이터에서 책갈피를 눌러 보거나 질문을 세탁하면 최근 기록이 여기에 쌓입니다.</p>
            <ul class="fr-log-list" id="field-log-list">${log.scanItems}</ul>
            <ul class="fr-log-list" id="field-log-prompts">${log.promptItems}</ul>
          </div>
          <div class="fr-log-actions"><button type="button" class="btn btn-ghost btn-sm" id="field-log-clear">기록 지우기</button></div>
        </div>
      </div>
      <p class="source-note">원천 데이터 <b>출처: GenRank.com</b> (API v2 · ${esc(meta.weekLabel)} · 방법론 v${esc(meta.methodology)}) · 도메인·브랜드 판독과 질문 세탁은 이 앱의 자체 해석이며 GenRank.com 공식 판정이 아닙니다.</p>
    </section>`;
  }

  function fieldLaunderOutHTML(idx, res) {
    const cat = res.cat;
    const q = encodeURIComponent(res.prompt);
    let detect, stripped;
    if (cat) {
      detect = `질문에서 ‘${esc(cat.name)}’ 분야를 감지했어요.`;
      const chips = cat.exclude.slice(0, 8).map((d) => `<span class="fsb-chip">-site:${esc(d)}</span>`).join("");
      const low = cat.brands.filter((b) => b.auth < 0.10);
      const lowNames = low.slice(0, 4).map((b) => esc(b.name)).join(", ");
      stripped = `<li><b>상업·후기성 도메인 ${cat.exclude.slice(0, 8).length}개 제외</b><div class="fsb-chips">${chips}</div></li>`
        + `<li><b>공신력 출처 10% 미만 브랜드 ${cat.lowCount}/12곳</b> — 추천 시 이름 옆에 [근거 취약] 표시를 강제해요. ${lowNames}${low.length > 4 ? " 등" : ""}</li>`
        + `<li><b>AI 6곳 실측 근거 첨부</b> — ${esc(cat.maxAi.name)} 상업 인용 ${rcPct1(cat.maxAi.share)}(${cat.maxAi.comm}/${cat.maxAi.total}건), 평균 공신력 출처 ${rcPct1(cat.avgAuth)}</li>`
        + `<li><b>공식 확인 경로 요구</b> — ${esc(cat.authHints.slice(0, 3).join(", "))}</li>`;
    } else {
      detect = "26개 심층 분야 키워드와 맞지 않아 일반 광고 0% 규칙을 적용했어요.";
      const chips = idx.topExclude.slice(0, 8).map((d) => `<span class="fsb-chip">-site:${esc(d)}</span>`).join("");
      stripped = `<li><b>전체 상위 상업 도메인 8개 제외</b><div class="fsb-chips">${chips}</div></li>`
        + `<li><b>공신력 출처 우선·[근거 취약] 표시·공식 확인 경로 요구</b>를 프롬프트에 넣었어요.</li>`;
    }
    return `<div class="lq-out" id="lq-out">
      <div class="lq-meta">
        <span class="fsb-pill fsb-cobalt">${cat ? esc(cat.name) : "일반 규칙"}</span>
        <span class="lq-detect">${detect}</span>
      </div>
      <div class="lq-stripped">
        <p class="fsb-lab">이 질문에서 걷어낸 것</p>
        <ul class="lq-stripped-list">${stripped}</ul>
      </div>
      <pre class="lq-prompt" id="lq-prompt-text">${esc(res.prompt)}</pre>
      <div class="lq-actions">
        <button type="button" class="btn btn-primary" id="lq-copy">${icon("clipboard")} 광고 0% 질문 복사</button>
        <button type="button" class="btn btn-ghost" id="lq-run">${icon("refresh")} 세탁 실행·기록</button>
        <a class="btn btn-ghost" id="lq-chatgpt" href="https://chatgpt.com/?q=${q}" target="_blank" rel="noopener noreferrer">ChatGPT로 열기</a>
        <a class="btn btn-ghost" id="lq-claude" href="https://claude.ai/new?q=${q}" target="_blank" rel="noopener noreferrer">Claude로 열기</a>
        <a class="btn btn-ghost" id="lq-perplexity" href="https://www.perplexity.ai/search?q=${q}" target="_blank" rel="noopener noreferrer">Perplexity로 열기</a>
      </div>
      <p class="lq-note">같은 질문도 AI가 인용하는 출처가 달라집니다. GenRank.com ${esc(idx.meta.weekLabel)} 실측 기준 · 질문 원문과 결과는 이 브라우저에서만 처리돼요.</p>
    </div>`;
  }

  function fieldLaunderHTML() {
    const idx = S.fieldIndex;
    if (!idx) return "";
    const q = S.lqQuestion || "수분크림 추천해줘";
    const res = fieldDetect(idx, "", "", q, q);
    const chips = LQ_SAMPLES.map((s) => `<button type="button" class="chip" data-lq-sample="${esc(s)}">${esc(s)}</button>`).join("");
    const plog = fieldPromptListHTML();
    return `    <section class="section launder" id="launder" aria-label="AI 질문 세탁기 — 광고 0% 질문 변환">
      <div class="section-head">
        <div>
          <span class="kicker">광고 0% 질문 변환 · GenRank ${esc(idx.meta.weekLabel)} 실측</span>
          <h2 class="section-title"><span class="num">A</span>AI 질문 세탁기 — 같은 질문을 ‘광고 뺀 질문’으로</h2>
          <p class="section-sub">AI에게 “수분크림 추천해줘”라고 그냥 묻지 마세요. 이 분야에서 실제로 AI가 많이 인용한 상업·후기성 도메인을 <b>-site:</b> 제외 필터로 걷어내고, 공신력 10% 미만 브랜드에 [근거 취약] 표시를 강제하는 질문으로 바꿔 드립니다. 북마클릿 배지 안에서도 같은 질문 세탁이 바로 됩니다.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      <div class="lq-box">
        <label class="lq-label" for="lq-input">AI에게 물어보려던 질문을 그대로 적어 보세요</label>
        <div class="lq-input-row">
          <input id="lq-input" type="text" value="${esc(q)}" autocomplete="off" placeholder="예: 수분크림 추천해줘 / 정수기 렌탈 추천해줘 / 강아지 사료 추천" aria-label="세탁할 질문">
          <button type="button" class="btn btn-ghost" id="lq-go">${icon("wand")} 질문 세탁</button>
        </div>
        <div class="quick-chips lq-samples"><span class="qc-label">예시 질문</span>${chips}</div>
        <div id="lq-result" aria-live="polite">${fieldLaunderOutHTML(idx, res)}</div>
      </div>
      <div class="lq-history-box">
        <div class="lq-history-head"><p class="fsb-lab">최근 세탁한 질문 (이 브라우저에만 저장)</p><button type="button" class="btn btn-ghost btn-sm" id="lq-history-clear">기록 지우기</button></div>
        <ul class="lq-history-list" id="lq-history-list">${plog.items}</ul>
        <p class="lq-history-empty" id="lq-history-empty"${plog.items ? " hidden" : ""}>아직 세탁 기록이 없어요. 질문을 세탁하고 ‘세탁 실행·기록’을 누르거나, 북마클릿 배지에서 질문을 복사하면 여기에 쌓입니다.</p>
      </div>
    </section>`;
  }

  /* ── v8 localStorage 기록 ── */
  function fieldReadLog(key) {
    try {
      const raw = localStorage.getItem(key);
      const arr = raw ? JSON.parse(raw) : [];
      return Array.isArray(arr) ? arr : [];
    } catch { return []; }
  }
  function fieldWriteLog(key, arr) {
    try { localStorage.setItem(key, JSON.stringify(arr.slice(0, FIELD_LOG_MAX))); } catch { /* ignore */ }
  }
  function fieldAddScan(entry) {
    const arr = fieldReadLog(FIELD_SCANS_KEY);
    arr.unshift(entry);
    fieldWriteLog(FIELD_SCANS_KEY, arr);
  }
  function fieldAddPrompt(entry) {
    const arr = fieldReadLog(FIELD_PROMPTS_KEY);
    arr.unshift(entry);
    fieldWriteLog(FIELD_PROMPTS_KEY, arr);
  }
  function fieldTimeShort(iso) {
    const t = Date.parse(iso);
    if (Number.isNaN(t)) return "";
    const d = new Date(t + 9 * 3600 * 1000);
    const p = (n) => String(n).padStart(2, "0");
    return `${p(d.getUTCMonth() + 1)}/${p(d.getUTCDate())} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())}`;
  }
  function fieldScanItemsHTML() {
    const scans = fieldReadLog(FIELD_SCANS_KEY);
    return scans.map((s) => {
      const bits = [];
      if (s.catName) bits.push(esc(s.catName));
      if (s.brands && s.brands.length) bits.push(esc(s.brands.slice(0, 2).join(", ")));
      return `<li class="fr-log-item"><span class="fr-log-time">${esc(fieldTimeShort(s.t))}</span><span class="fr-log-kind">판독</span><b class="fr-log-main">${esc(s.host || "–")}</b><span class="fr-log-sub">${bits.join(" · ") || "브랜드 미감지"}</span></li>`;
    }).join("");
  }
  function fieldPromptItemsHTML() {
    const prompts = fieldReadLog(FIELD_PROMPTS_KEY);
    return prompts.map((p) => `<li class="fr-log-item"><span class="fr-log-time">${esc(fieldTimeShort(p.t))}</span><span class="fr-log-kind fr-log-kind-p">세탁</span><b class="fr-log-main">${esc(p.question || "")}</b><span class="fr-log-sub">${esc(p.catName || "일반 규칙")}</span></li>`).join("");
  }
  function fieldLogLists() {
    const scans = fieldScanItemsHTML();
    const prompts = fieldPromptItemsHTML();
    return { empty: !scans && !prompts, scanItems: scans, promptItems: prompts };
  }
  function fieldPromptListHTML() {
    const prompts = fieldReadLog(FIELD_PROMPTS_KEY);
    return {
      items: prompts.map((p) => `<li class="lq-history-item"><span class="fr-log-time">${esc(fieldTimeShort(p.t))}</span><b>${esc(p.question || "")}</b><span class="fr-log-sub">${esc(p.catName || "일반 규칙")}</span></li>`).join(""),
    };
  }
  function fieldRefreshLog() {
    const log = fieldLogLists();
    const list = document.getElementById("field-log-list");
    if (list) list.innerHTML = log.scanItems;
    const plist = document.getElementById("field-log-prompts");
    if (plist) plist.innerHTML = log.promptItems;
    const empty = document.getElementById("field-log-empty");
    if (empty) empty.hidden = !log.empty;
    const pl = fieldPromptListHTML();
    const hlist = document.getElementById("lq-history-list");
    if (hlist) hlist.innerHTML = pl.items;
    const hempty = document.getElementById("lq-history-empty");
    if (hempty) hempty.hidden = !!pl.items;
  }

  function fieldRefreshSim(opts = {}) {
    const idx = S.fieldIndex;
    if (!idx) return;
    const page = fieldCurrentPage();
    const urlEl = document.getElementById("fs-url");
    if (urlEl) urlEl.textContent = page.url || page.host || "";
    const pageEl = document.getElementById("fs-page");
    if (pageEl) pageEl.innerHTML = fieldSamplePageHTML(page);
    const host = document.getElementById("fs-badge-host");
    const p = fieldDetect(idx, page.host, page.title, fieldSampleText(page), page.question);
    fieldMountBadge(host, idx, p);
    if (opts.log) {
      fieldAddScan({
        t: new Date().toISOString(), host: p.host || "(도메인 없음)", url: page.url || "",
        title: page.title || "", catKey: p.catKey, catName: p.cat ? p.cat.name : "",
        brands: p.matched.map((b) => b.n), dom: p.dom ? p.dom.domain : (p.official ? "official" : null),
      });
      fieldRefreshLog();
    }
  }

  function fieldRunPaste() {
    const idx = S.fieldIndex;
    const input = document.getElementById("fs-paste-input");
    const val = (input?.value || "").trim();
    if (!val) { toast("판독할 URL이나 글을 붙여넣어 주세요."); input?.focus(); return; }
    let custom;
    if (/^https?:\/\//i.test(val) || /^[\w.-]+\.[a-z]{2,}(\/|$)/i.test(val)) {
      let u;
      try { u = new URL(/^https?:\/\//i.test(val) ? val : "https://" + val); } catch { u = null; }
      if (u) {
        const pathText = decodeURIComponent(u.pathname + " " + u.search).replace(/[-_/=?&.%+]+/g, " ").trim();
        custom = { id: "custom", label: "붙여넣은 URL", host: u.hostname, url: u.href, title: pathText ? `${u.hostname} — ${pathText.slice(0, 60)}` : u.hostname, body: [pathText || u.hostname], question: null };
      }
    }
    if (!custom) {
      const first = val.split(/\n/)[0].slice(0, 70);
      custom = { id: "custom", label: "붙여넣은 글", host: "(붙여넣은 글)", url: "(붙여넣은 글)", title: first, body: [val], question: null };
    }
    S.fsCustom = custom;
    document.querySelectorAll("[data-fs-sample]").forEach((b) => { b.classList.remove("is-active"); b.setAttribute("aria-pressed", "false"); });
    fieldRefreshSim({ log: true });
    toast("붙여넣은 내용을 판독해 배지로 띄웠어요.");
  }

  function fieldRefreshLaunder(logIt) {
    const idx = S.fieldIndex;
    if (!idx) return;
    const input = document.getElementById("lq-input");
    const q = (input ? input.value : S.lqQuestion) || "수분크림 추천해줘";
    S.lqQuestion = q;
    const res = fieldDetect(idx, "", "", q, q);
    const box = document.getElementById("lq-result");
    if (box) box.innerHTML = fieldLaunderOutHTML(idx, res);
    if (logIt) {
      fieldAddPrompt({ t: new Date().toISOString(), question: q.trim(), catKey: res.catKey, catName: res.cat ? res.cat.name : "" });
      fieldRefreshLog();
      toast(res.cat ? `‘${res.cat.name}’ 질문을 광고 0% 질문으로 세탁했어요.` : "일반 광고 0% 규칙으로 질문을 세탁했어요.");
    }
  }

  function fieldCopyLaunderPrompt() {
    const el = document.querySelector("#lq-result .lq-prompt") || document.getElementById("lq-prompt-text");
    const txt = el ? el.textContent : "";
    if (!txt) return;
    copyText(txt, "광고 0% 질문을 복사했어요. ChatGPT·Claude·Perplexity에 붙여넣어 보세요.");
    const idx = S.fieldIndex;
    if (idx) {
      const res = fieldDetect(idx, "", "", S.lqQuestion || "수분크림 추천해줘", S.lqQuestion || "수분크림 추천해줘");
      fieldAddPrompt({ t: new Date().toISOString(), question: (S.lqQuestion || "").trim(), catKey: res.catKey, catName: res.cat ? res.cat.name : "" });
      fieldRefreshLog();
    }
  }

  function fieldIcs() {
    const idx = S.fieldIndex;
    if (!idx) return;
    const meta = idx.meta;
    const day = String(meta.nextUpdate).replace(/-/g, "");
    const dtstamp = `${new Date().toISOString().replace(/[-:]/g, "").slice(0, 15)}Z`;
    const summary = "AI 현장 판독기 — 이번 주 GenRank 스냅샷으로 다시 판독";
    const desc = [
      "[AI 현장 판독기 — 쇼핑몰·블로그 현장 판독 북마클릿 + AI 질문 세탁기]",
      `새 주차 GenRank.com 스냅샷이 나오면 data/field_index.json이 갱신됩니다. 관심 있는 쇼핑몰·블로그 페이지에서 북마클릿을 다시 눌러 이번 주 순위·인용 위험을 확인하세요.`,
      `지난 스냅샷: ${meta.weekLabel} (${meta.weekStart} 측정) · 26개 분야 · ${meta.brandSlots}개 추천 브랜드 자리`,
      `최신 데이터: ${meta.dataUrl}`,
      `판독기·질문 세탁기: ${rootUrl()}#field`,
      "출처: GenRank.com",
    ].join("\n");
    const lines = [
      "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AI 현장 판독기//GenRank field//KO",
      "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "BEGIN:VEVENT",
      `UID:genrank-field-weekly-${meta.nextUpdate}@leeminkey-ui.github.io`,
      `DTSTAMP:${dtstamp}`, `DTSTART:${day}T000000Z`, `DTEND:${day}T003000Z`,
      "RRULE:FREQ=WEEKLY;BYDAY=TU",
      `SUMMARY:${icsEscape(summary)}`, `DESCRIPTION:${icsEscape(desc)}`, `URL:${rootUrl()}#field`,
      "BEGIN:VALARM", "TRIGGER:-PT10M", "ACTION:DISPLAY", `DESCRIPTION:${icsEscape(summary)}`, "END:VALARM",
      "END:VEVENT", "END:VCALENDAR",
    ];
    const text = lines.map(icsFold).join("\r\n") + "\r\n";
    downloadIcs(`genrank-field-weekly-${meta.nextUpdate}.ics`, text);
    toast(`매주 새 스냅샷 알림(.ics)을 내려받았어요 — ${koDate(meta.nextUpdate)} 09:00 KST부터 매주 화요일`);
  }

  function fieldHydrate() {
    const idx = S.fieldIndex;
    if (!idx) return;
    const bm = document.getElementById("bm-install");
    if (bm && window.__GENRANK_BOOKMARKLET__) bm.setAttribute("href", window.__GENRANK_BOOKMARKLET__);
    const host = document.getElementById("fs-badge-host");
    if (host) {
      const page = fieldCurrentPage();
      const p = fieldDetect(idx, page.host, page.title, fieldSampleText(page), page.question);
      fieldMountBadge(host, idx, p);
    }
    fieldRefreshLog();
  }


  /* ── 라우팅 ───────────────────────────────────────────── */
  function parseRoute() {
    const raw = location.hash || "#/";
    if (["#how", "#quiz", "#brands", "#receipt", "#diagnose", "#weekly-strip", "#search", "#myai", "#discovery", "#field", "#launder", "#field-return"].includes(raw)) {
      return { name: "home", scrollTo: raw === "#quiz" ? "weekly-strip" : raw.slice(1) };
    }
    if (!raw.startsWith("#/")) return { name: "home" };
    const parts = raw.slice(2).split("/").filter((x) => x.length);
    if (parts[0] === "c" && parts[1]) {
      const key = decodeURIComponent(parts[1]);
      const slug = parts[2] ? decodeURIComponent(parts[2]) : null;
      const tab = parts[3] && TABS.some((t) => t.id === parts[3]) ? parts[3] : "summary";
      return { name: "report", key, slug, tab };
    }
    if (parts[0] === "ext" && parts[1]) return { name: "ext", key: decodeURIComponent(parts[1]) };
    if (parts[0] === "compare") return { name: "compare" };
    if (parts[0] === "insights") return { name: "insights" };
    return { name: "home" };
  }

  function navigate(hash) {
    if (location.hash === hash) render();
    else location.hash = hash;
  }

  function render() {
    if (!S.db) return;
    const route = parseRoute();
    const app = document.getElementById("app");
    if (route.name === "report" && catByKey(route.key)) {
      const cat = catByKey(route.key);
      const slug = route.slug && cat.matrix.some((r) => r.slug === route.slug) ? route.slug : sortedMatrix(cat)[0].slug;
      document.title = `${cat.name} · ${cat.matrix.find((r) => r.slug === slug)?.name || ""} — AI 추천 신뢰도 검증기`;
      app.innerHTML = renderReport(cat, slug, route.tab);
    } else if (route.name === "ext") {
      document.title = `${S.db.category_index.find((c) => c.key === route.key)?.name || route.key} — AI 추천 신뢰도 검증기`;
      app.innerHTML = renderExt(route.key);
    } else if (route.name === "compare") {
      document.title = "내 관심 브랜드 보관함 · 나란히 비교 — AI 추천 신뢰도 검증기";
      app.innerHTML = renderCompare();
      window.scrollTo(0, 0);
    } else if (route.name === "insights") {
      document.title = "데이터의 새로운 발견 — AI별 출처 편향 & 역설 리포트";
      app.innerHTML = renderInsights();
      window.scrollTo(0, 0);
    } else {
      document.title = HOME_TITLE;
      app.innerHTML = renderHome();
      if (route.scrollTo) {
        requestAnimationFrame(() => document.getElementById(route.scrollTo)?.scrollIntoView({ behavior: "smooth", block: "start" }));
      } else {
        window.scrollTo(0, 0);
      }
    }
    bindAfterRender();
    renderTrayBar();
    restoreFactchecks();
  }

  /* ── 홈 ───────────────────────────────────────────────── */
  const HOME_TITLE = "AI 현장 판독기 — 쇼핑몰·블로그 위 AI 광고 인용 판독 북마클릿 & AI 질문 세탁기 | GenRank.com 데이터";
  function renderHome() {
    const db = S.db;
    const meta = db.meta;
    const cats = curatedCats();
    const featured = FEATURED.map(catByKey).filter(Boolean);
    const groups = db.groups.map((g) => ({ ...g, count: cats.filter((c) => c.group === g.id).length }));
    const shown = S.group === "all" ? cats : cats.filter((c) => c.group === S.group);

    return `
    ${fieldHeroHTML()}

    ${fieldLaunderHTML()}

    ${receiptSectionHTML()}

    ${receiptDiscoverySectionHTML()}

    ${quizSectionHTML()}

    ${diagnoseSectionHTML()}

    ${myAiSectionHTML()}

    <section class="section brands-intro" id="brands">
      <div class="section-head">
        <div>
          <span class="kicker">이미 브랜드 이름이 정해졌다면</span>
          <h2 class="section-title"><span class="num">C</span>브랜드 팩트체크 — AI 추천 브랜드의 출처를 역추적</h2>
          <p class="section-sub">영수증에서 궁금해진 분야·브랜드를 검색해 30초 팩트체크로 이어 보세요. AI 6곳의 합의·인용 출처·4주 순위 흔들림을 ‘신뢰도 신호등’으로 보여주고, 구매 전 3단계 확인까지 안내해요.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      <span id="search" class="anchor-alias" aria-hidden="true"></span>
      ${searchWrapHTML()}
      <div class="quick-chips">
        <span class="qc-label">바로 검증해보기</span>
        ${QUICK.map((q) => `<a class="chip" href="${q.nav}">${esc(q.label)}</a>`).join("")}
      </div>
      ${editionCheckHTML()}
      <div class="moment-banner" role="note">
        <span class="moment-tag">이럴 때 쓰세요</span>
        <p><b>AI 답변을 막 받았거나 결제 버튼을 누르기 전 30초</b> — “AI가 1위라는데 광고 블로그만 베낀 건 아닐까?” 답변을 붙여넣거나 브랜드를 검색해 <b>공신력 출처 비중</b>부터 확인하세요.</p>
      </div>
    </section>

    ${homeHypeSection()}

    ${homeTrackSection()}

    <section class="section" id="featured">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">03</span>이번 주 주목 리포트</h2>
          <p class="section-sub">“AI가 1등이라고 했는데 정말 괜찮은 걸까?” 궁금해지는 카테고리의 1위 브랜드를 먼저 검증해 보세요.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      <div class="featured-grid">
        ${featured.map((cat) => catCard(cat, true)).join("")}
      </div>
    </section>

    ${exampleSection()}

    ${homeInsightsSection()}

    ${homeCompareGuideSection()}

    <section class="section" id="browse">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">07</span>카테고리별 검증 리포트</h2>
          <p class="section-sub">검증하고 싶은 소비 영역을 골라 AI 추천의 근거를 열어 보세요. 26개 카테고리의 상위 12개 브랜드를 분석했습니다.</p>
        </div>
      </div>
      <div class="quick-chips" role="group" aria-label="주제별 필터" style="margin-bottom:14px">
        <button type="button" class="chip" data-group="all" aria-pressed="${S.group === "all"}">전체 ${cats.length}</button>
        ${groups.filter((g) => g.count > 0).map((g) => `<button type="button" class="chip" data-group="${g.id}" aria-pressed="${S.group === g.id}">${esc(g.name)} ${g.count}</button>`).join("")}
      </div>
      <div class="card-grid">
        ${shown.map((cat) => catCard(cat, false)).join("")}
      </div>
    </section>

    <section class="section" id="allcats">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">08</span>전체 카테고리 ${meta.categories_total}개 찾기</h2>
          <p class="section-sub">심층 리포트가 없는 카테고리도 GenRank.com의 실제 순위·질문 페이지로 바로 이어 드려요. 현재 심층 분석은 26개 소비 카테고리(상위 브랜드)만 스냅샷에 담았어요.</p>
        </div>
      </div>
      <div class="allcats-controls">
        <input id="allcats-input" class="allcats-input" type="search" autocomplete="off" placeholder="전체 카테고리명으로 찾기 — 예: 병원, 캠핑, 반려동물" value="${esc(S.catQuery)}" aria-label="전체 카테고리 검색">
      </div>
      <div id="allcats-list" class="allcats-list">${allCatsListHTML()}</div>
    </section>

    ${homeActionSection()}

    <section class="section" id="how">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">10</span>신뢰도는 이렇게 판단해요</h2>
          <p class="section-sub">점수는 GenRank.com 원천 데이터를 이 앱이 자체 산식으로 계산한 것이며, GenRank.com의 공식 점수와는 달라요. 모든 계산 과정을 공개합니다.</p>
        </div>
      </div>
      <div class="how-grid">
        ${howCard("①", "AI 합의도", "30%", 100, "같은 질문에 AI 6곳이 모두 같은 브랜드를 1위로 꼽았는지 봐요. 각 AI에서 이 브랜드의 4주간 언급 수가 그 AI의 최다 언급 브랜드에 얼마나 가까운지(0~1)를 AI별 가중치로 평균하고 100점 만점으로 환산합니다.")}
        ${howCard("②", "출처 품질", "30%", 100, "AI 답변이 근거로 인용한 도메인의 유형을 점수화해요. 공공 1.0 · 공식 사이트 0.9 · 참고 자료 0.9 · 언론 0.85 · 리뷰·중개 0.5 · 쇼핑 0.5 · 기타 0.4 · 포털 0.35 · 소셜·커뮤니티 0.3. 전체 GenRank 지수 평균을 50점으로 놓고 상대 환산합니다.")}
        ${howCard("③", "출처 다양성", "15%", 100, "한두 도메인에만 기대지 않았는지 봐요. 도메인별 인용 비중으로 ‘실효 출처 수’(1 ÷ Σp²)를 구해 12곳이면 100점, 그보다 적으면 비례해서 낮아집니다.")}
        ${howCard("④", "4주 안정성", "25%", 100, "지난 4주 에디션에서 순위가 얼마나 흔들렸는지 봐요. 100 × (1 − 평균 순위 변동 ÷ max(5, 현재 순위)). 단, 대형 방법론 버전이 다른 주는 비교하지 않고 제외합니다.")}
      </div>
      <div class="formula">
        <b>종합 신뢰점수</b> = 0.30 × 합의도 + 0.30 × 출처 품질 + 0.15 × 다양성 + 0.25 × 안정성
        <span class="muted">(안정성을 계산할 수 없을 때는 나머지 신호로 가중치를 재분배)</span><br>
        <b>신뢰도 신호등</b> : <span class="pill pill-green">75점 이상 · 초록불</span> <span class="pill pill-amber">60~74점 · 노랑불</span> <span class="pill pill-red">60점 미만 · 빨강불</span>
      </div>
      <div class="panel" style="margin-top:14px">
        <div class="panel-title">꼭 알아두세요 — 데이터의 한계</div>
        <ul class="limit-list" style="margin-top:10px">
          <li>AI 6곳은 GenRank.com이 매주 측정하는 패널(ChatGPT ${db.models[0].weight_pct}% · 네이버 AI 브리핑 ${db.models[1].weight_pct}% · Claude ${db.models[2].weight_pct}% · Gemini ${db.models[3].weight_pct}% · 구글 AI 개요 ${db.models[4].weight_pct}% · 네이버 AI탭 ${db.models[5].weight_pct}%)의 결과예요. AI 답변은 매주 달라질 수 있고, 이 앱은 <b>${esc(weekChip(meta.week_start))}</b> 스냅샷을 보여줍니다.</li>
          <li>브랜드별 ‘인용 출처’는 GenRank가 상위 3개 브랜드에 제공하는 엔티티 개요 기준(4주·상위 10개 도메인)이고, 그 외 브랜드는 카테고리 전체 답변의 출처(최신 1주·상위 20개 도메인)로 대신 계산해요. 범위는 리포트에 항상 표시됩니다.</li>
          <li>GenRank 소스 유형의 ‘기타’에는 브랜드 공식 홈페이지와 분류되지 않은 사이트가 섞여 있어요. 공식 홈페이지 도메인이 확인되면 별도로 ‘공식 사이트’로 분류했습니다.</li>
          <li>최근 4주 중 ${esc(shortDate(meta.week_start))} 이전 에디션들은 방법론 대형 버전이 바뀌어(4.3 → 7.x) 순위를 직접 비교하지 않았어요. 그래서 안정성은 같은 대형 버전인 최근 3주로 계산합니다.</li>
          <li>“신뢰점수”는 품질 보증이 아니라 <b>의사결정을 돕는 참고 신호</b>예요. 중요한 소비·계약 전에는 공식 문서·약관·직접 후기를 함께 확인하세요.</li>
          <li><b>새 주차 갱신 절차</b> — GenRank.com 한국 지수는 매주 일요일 00:00(KST) 새 주차가 시작되고 에디션은 보통 이틀 뒤 완료돼요. 이 스냅샷은 <code>scripts/fetch_data.py --check-new-week</code>(새 주차 확인)와 <code>scripts/weekly_update.sh</code>(새 주차일 때만 refresh → verify → build → 커밋·푸시)를 로컬 cron으로 주기 실행해 갱신합니다. GitHub Actions 자동 배포는 설정돼 있지 않아요. 첫 화면의 ‘최신 주차 확인’은 브라우저에서 API 키 없이(GenRank API는 CORS 없음) 주차 달력과 스냅샷 메타데이터를 대조해 새 주차 시점인지 알려줍니다.</li>
        </ul>
        <div class="source-note">원천 데이터 <b>출처: GenRank.com</b> (API v2 · 방법론 v${esc(meta.methodology_version)}) · 스냅샷 생성 ${esc(kstDateTime(meta.generated_at))}</div>
      </div>
    </section>`;
  }

  /* ── 홈: 인사이트·비교·행동 가이드 미리보기 ─────────────── */
  function homeInsightsSection() {
    const ins = computeInsights();
    const u = ins.unanimous;
    const top = ins.churn[0];
    const byPortal = ins.aiBias.slice().sort((a, b) => b.portalShare - a.portalShare)[0];
    const byShop = ins.aiBias.slice().sort((a, b) => b.shoppingShare - a.shoppingShare)[0];
    const byAuth = ins.aiBias[0];
    const path = (m) => m.seq.map((p) => (p.rank == null ? `${p.est}위 밖` : `${p.rank}위`)).join(" → ");
    return `<section class="section" id="insights">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">05</span>데이터의 새로운 발견 — AI별 출처 편향 & 역설 리포트</h2>
          <p class="section-sub">단순 카테고리 랭킹을 넘어, 26개 심층 카테고리·312개 브랜드를 가로질러 4주 데이터를 교차 분석했습니다. 만장일치의 배신, 흔들리는 순위, AI마다 다른 출처 취향을 한눈에 보세요.</p>
        </div>
        <a class="btn btn-primary" href="#/insights">전체 인사이트 보기 →</a>
      </div>
      <div class="finding-grid">
        <div class="finding-card">
          <span class="fno">① 만장일치의 역설</span>
          <h3>AI 6곳 만장일치 1위는<br>312개 브랜드 중 단 <b>${u.length}개</b></h3>
          <p>${u.map((c) => `<a href="${esc(genrankEntity(c.slug))}" target="_blank" rel="noopener noreferrer"><b>${esc(c.name)} <span aria-hidden="true">↗</span></b></a>(${esc(c.cat.name)}) 공신력 출처 <b>${pct(c.provenance.authShare)}</b>`).join(" · ")}. 6곳 모두 상위 3위 안에 꼽혔지만 공신력 출처가 10% 미만인 브랜드는 <b>${ins.weakCount}개</b>였어요.</p>
          <a class="fmore" href="#/insights">근거가 약한 만장일치 브랜드 보기 →</a>
        </div>
        <div class="finding-card">
          <span class="fno">② 4주 순위 변동</span>
          <h3>가장 흔들린 카테고리는<br><b>${esc(top.cat.name)}</b></h3>
          <p>상위 12개 브랜드 평균 순위 변동 <b>${top.avgChange.toFixed(1)}계단</b> (비교 가능 ${top.weeks}주). 최대 변동 브랜드 <b>${esc(top.mover.name)}</b> ${path(top.mover)}.</p>
          <a class="fmore" href="#/insights">변동폭 큰 카테고리 순위 보기 →</a>
        </div>
        <div class="finding-card">
          <span class="fno">③ AI별 출처 편향</span>
          <h3>같은 질문에도 AI마다<br>인용하는 출처가 다르다</h3>
          <p><b>${esc(byPortal.name)}</b> 인용의 <b>${pct(byPortal.portalShare)}</b>가 포털·블로그, <b>${esc(byShop.name)}</b>은 <b>${pct(byShop.shoppingShare)}</b>가 쇼핑 페이지. 공신력 출처 비중이 가장 높은 AI는 <b>${esc(byAuth.name)}(${pct(byAuth.authShare)})</b>.</p>
          <a class="fmore" href="#/insights">AI별 출처 편향 자세히 보기 →</a>
        </div>
      </div>
    </section>`;
  }

  function homeCompareGuideSection() {
    const example = EXAMPLE_COMPARE.map(([k, s]) => { const cat = catByKey(k); return cat ? computeScore(cat, s) : null; }).filter(Boolean);
    return `<section class="section" id="compare-guide">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">06</span>내 관심 브랜드 보관함 & 나란히 비교</h2>
          <p class="section-sub">검색 결과나 리포트에서 브랜드를 최대 3개까지 보관함에 담으면, 신뢰점수·AI 6곳 합의·출처 구조·4주 안정성을 한 표에서 나란히 비교할 수 있어요. 담은 브랜드는 이 브라우저에 저장되고, 주소 하나(?compare=…)로 공유됩니다.</p>
        </div>
        <a class="btn btn-primary" href="#/compare">보관함 열기 →</a>
      </div>
      <div class="panel compare-guide">
        <ol class="guide-steps">
          <li><b>담기</b> — 검색 결과의 ‘+ 보관함’ 또는 리포트의 ‘보관함에 담기’ (최대 3개)</li>
          <li><b>비교</b> — 신뢰점수 · AI별 1위 · 공신력 vs 블로그·커뮤니티·쇼핑 비중 · 4주 순위 변동을 한 표로</li>
          <li><b>공유</b> — ‘공유 링크 복사’로 ?compare= 주소를 보내면 같은 비교 표가 열림 · localStorage로 다시 찾아와도 유지</li>
        </ol>
        <div class="mini-label">예시 비교 — ChatGPT · SK텔레콤 · 스타벅스</div>
        <div class="heat-wrap">${compareTableHTML(example, { example: true })}</div>
        <p class="source-note">모든 수치는 GenRank.com API v2 스냅샷(${esc(weekChip(S.db.meta.week_start))})을 이 앱의 산식으로 계산한 값이에요. <a href="#/compare">보관함 열기</a></p>
      </div>
    </section>`;
  }

  function gradeGuideCards() {
    return [
      { level: "green", title: "초록불 · 근거 탄탄", steps: ["공식몰·공식 문서에서 가격·약관·성분·구성품을 직접 확인", "AI가 가장 많이 인용한 도메인이 공식·공신력 출처인지 확인", "GenRank.com 최신 주차에서 순위가 유지되는지 재확인"], ex: "예: 공식 판매 페이지 · 제품 보증서 · GenRank 최신 에디션" },
      { level: "yellow", title: "노랑불 · 교차 확인 필요", steps: ["인용 1위 도메인이 블로그·광고성 글인지 먼저 열어 보기", "공식 스펙·인증·환불 조건을 공식몰·소비자24에서 교차 확인", "다른 AI나 공식 자료로 한 번 더 확인 후 결정"], ex: "예: 소비자24 · 식품안전나라 · 금융소비자 정보포털 파인" },
      { level: "red", title: "빨강불 · 근거 취약", steps: ["결제·계약 전 공식 약관·환불·해지 조건 먼저 읽기", "소비자24(1372 상담)에서 피해구제 절차 확인", "AI 6곳 합의가 얼마나 갈리는지 보고 다른 후보와 나란히 비교"], ex: "예: 한국소비자원 · 공정거래위원회 · 자동차365" },
    ];
  }
  function homeActionSection() {
    return `<section class="section" id="action">
      <div class="section-head">
        <div>
          <h2 class="section-title"><span class="num">09</span>검증 뒤 바로 할 행동 — 신호등별 다음 단계</h2>
          <p class="section-sub">점수를 보고 끝내지 않도록, 신호등 등급마다 실제로 할 수 있는 다음 행동과 공식 확인처를 안내합니다. 모든 리포트의 <b>Action Next</b> 패널에 이 브랜드의 인용 도메인에 맞춰 자동으로 보여줘요.</p>
        </div>
      </div>
      <div class="grade-grid">
        ${gradeGuideCards().map((g) => `<div class="grade-card level-${g.level}">
          <div class="grade-head">${levelPill(g.level)}</div>
          <h3>${esc(g.title)}</h3>
          <ol class="grade-steps">${g.steps.map((s) => `<li>${esc(s)}</li>`).join("")}</ol>
          <p class="grade-ex">${esc(g.ex)}</p>
          <div class="grade-extra"><a href="#/compare">나란히 비교하기 →</a> <span aria-hidden="true">·</span> <a href="${SITE}/sources" target="_blank" rel="noopener noreferrer">GenRank.com 출처 페이지 <span aria-hidden="true">↗</span></a></div>
        </div>`).join("")}
      </div>
    </section>`;
  }

  /* ── 나란히 비교 표 ───────────────────────────────────── */
  function compareTableHTML(ctxs, opts = {}) {
    if (!ctxs.length) return "";
    const brandHead = ctxs.map((c) => `<th scope="col" class="cmp-brand">
        <a class="cmp-name" href="#/c/${encodeURIComponent(c.cat.key)}/${encodeURIComponent(c.slug)}/summary">${esc(c.name)}</a>
        <span class="cmp-cat">${esc(c.cat.name)} · GenRank ${c.rank}위</span>
        ${opts.example ? "" : `<button type="button" class="cmp-remove" data-tray-remove="${esc(trayKey(c.cat.key, c.slug))}" aria-label="${esc(c.name)} 보관함에서 빼기">빼기</button>`}
        <span class="cmp-gr"><a class="cmp-ext" href="${esc(genrankEntity(c.slug))}" target="_blank" rel="noopener noreferrer">GenRank 브랜드 <span aria-hidden="true">↗</span></a> · <a class="cmp-ext" href="${esc(genrankCat(c.cat.key))}" target="_blank" rel="noopener noreferrer">카테고리 <span aria-hidden="true">↗</span></a></span>
      </th>`).join("");
    const td = (fn) => ctxs.map((c) => `<td>${fn(c)}</td>`).join("");
    const row = (label, fn, cls = "") => `<tr class="${cls}"><th scope="row" class="cmp-label">${label}</th>${td(fn)}</tr>`;
    const low = (pv) => (pv.typeShares.portal || 0) + (pv.typeShares.social || 0) + (pv.typeShares.community || 0);
    const rest = (pv) => (pv.typeShares.shopping || 0) + (pv.typeShares.directory || 0) + (pv.typeShares.other || 0);
    return `<table class="compare-table cmp-table">
      <thead><tr><th scope="col" class="cmp-label">비교 항목</th>${brandHead}</tr></thead>
      <tbody>
        ${row("종합 신뢰점수", (c) => `<div class="cmp-score"><b style="color:${levelColor(c.level)}">${c.total}</b><small>/ 100</small></div>${levelPill(c.level)}`)}
        ${row("주간 변동 (지난주 → 이번 주)", (c) => `<span class="cmp-week">${c.prevRank == null ? "새로 진입" : `${c.prevRank}위 → ${c.rank}위`}</span> ${rankDeltaHTML(c)}`)}
        ${row("AI 합의도",  (c) => `<div class="cmp-num"><b>${round(c.consensus)}</b><span class="signal-bar sm"><i style="width:${clamp(c.consensus, 0, 100)}%"></i></span></div><span class="cmp-note">${c.firstModels}/6곳 1위 · ${c.top3Models}/6곳 상위 3위 · ${c.presentModels}/6곳 언급</span>`)}
        ${row("1위로 꼽은 AI", (c) => { const f = c.perModel.filter((m) => m.isFirst).map((m) => esc(m.name)); return f.length ? `<span class="cmp-ai-list">${f.join(" · ")}</span>` : `<span class="muted">없음 (상위 3위 ${c.top3Models}곳)</span>`; })}
        ${row("출처 품질", (c) => `<div class="cmp-num"><b>${round(c.quality)}</b><span class="signal-bar sm"><i style="width:${clamp(c.quality, 0, 100)}%"></i></span></div><span class="cmp-note">공신력 출처 <b>${pct(c.provenance.authShare)}</b> · 전체 지수 평균의 ${c.provenance.ratio.toFixed(2)}배</span>`)}
        ${row("출처 구조", (c) => `${stackBarHTML(c.provenance.typeShares, "sm")}<span class="cmp-note">공신력 <b>${pct(c.provenance.authShare)}</b> · 블로그·SNS·커뮤니티 ${pct(low(c.provenance))} · 쇼핑·중개·기타 ${pct(rest(c.provenance))}</span>`)}
        ${row("최다 인용 도메인", (c) => `<b class="cmp-domain">${esc(c.provenance.topDomain)}</b> <span class="cmp-note">${pct(c.provenance.top1)} · 실효 출처 ${c.provenance.neff.toFixed(1)}곳 (다양성 ${round(c.diversity)})</span>`)}
        ${row("4주 안정성", (c) => { const si = c.stabilityInfo; return c.stability == null ? `<span class="muted">비교 가능한 주 부족</span>` : `<div class="cmp-num"><b>${round(c.stability)}</b><span class="signal-bar sm"><i style="width:${clamp(c.stability, 0, 100)}%"></i></span></div><span class="cmp-note">${si.comparableWeeks}주 비교 · 평균 변동 ${si.meanChange.toFixed(1)}계단${si.streak >= 2 ? ` · <b>${si.streak}주 연속 1위</b>` : ""}</span>`; })}
        ${row("출처 데이터 범위", (c) => `<span class="cmp-note">${c.provenance.scope === "brand" ? "브랜드 언급 답변 (4주 · 상위 10개 도메인)" : "카테고리 전체 답변 (최신 1주 · 상위 20개 도메인)"}</span>`)}
        ${row("GenRank 원문", (c) => `<div class="cmp-actions">${extLink(genrankEntity(c.slug), "브랜드 페이지", "link-chip")}${extLink(genrankCat(c.cat.key), "카테고리 전체 순위", "link-chip")}${c.cat.questions?.[0]?.slug ? extLink(genrankQuestion(c.cat.questions[0].slug), "대표 질문", "link-chip") : ""}</div>`)}
        ${row("다음 행동", (c) => `<div class="cmp-actions"><a class="link-chip" href="#/c/${encodeURIComponent(c.cat.key)}/${encodeURIComponent(c.slug)}/summary">리포트 열기 →</a><button type="button" class="link-chip copy-btn" data-copy="summary" data-copy-cat="${esc(c.cat.key)}" data-copy-slug="${esc(c.slug)}">한 줄 요약 복사</button></div>${factLinksFor(c.cat, c.name).slice(0, 1).map(([l, u]) => `<a class="cmp-ext" href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(l)} <span aria-hidden="true">↗</span></a>`).join("")}`)}
      </tbody>
    </table>`;
  }

  /* ── 보관함 · 비교 화면 ───────────────────────────────── */
  function renderCompare() {
    const entries = S.tray.map(trayEntry).filter(Boolean);
    const ctxs = entries.map((e) => computeScore(e.cat, e.slug)).filter(Boolean);
    const crumb = `<nav class="crumbs" aria-label="경로"><a href="#/">홈</a><span class="sep">/</span><span class="cur">보관함 · 나란히 비교</span></nav>`;
    const head = `<header class="page-head">
      <span class="eyebrow">내 관심 브랜드 보관함 · 최대 ${TRAY_MAX}개 나란히 비교</span>
      <h1>내가 담은 브랜드, <em>한 표에서</em> 나란히 비교</h1>
      <p class="lede">신뢰점수·AI 6곳 합의·출처 구조(공신력 vs 블로그·커뮤니티·쇼핑)·4주 안정성을 같은 기준으로 비교합니다. 담은 목록은 이 브라우저에 저장되고, <code>?compare=</code> 링크로 공유할 수 있어요.</p>
    </header>`;
    if (!ctxs.length) {
      const sugg = EXAMPLE_COMPARE.map(([k, s]) => { const cat = catByKey(k); const row = cat?.matrix.find((r) => r.slug === s); return row ? { cat, slug: s, name: row.name } : null; }).filter(Boolean);
      return `${crumb}${head}
        <div class="panel compare-empty" id="compare-empty">
          <div class="panel-title">아직 담은 브랜드가 없어요</div>
          <p class="panel-sub">검색 결과의 <b>‘+ 보관함’</b> 버튼이나 리포트의 <b>‘보관함에 담기’</b>를 누르면 여기에 모입니다. 최대 3개까지 담아 나란히 비교할 수 있고, 담은 브랜드는 이 브라우저(localStorage)에 저장돼 다음에 다시 와도 그대로 있어요.</p>
          <div class="empty-suggest">
            <span class="mini-label">이런 브랜드로 시작해 보세요</span>
            ${sugg.map((s) => `<button type="button" class="chip add-chip" data-tray-toggle="${esc(trayKey(s.cat.key, s.slug))}"><b>${esc(s.name)}</b><small>${esc(s.cat.name)}</small> 담기</button>`).join("")}
          </div>
          <div class="compare-toolbar">
            <a class="btn btn-primary" href="#/">홈에서 브랜드 검색하기</a>
            <a class="btn btn-ghost" href="#/insights">인사이트 먼저 보기</a>
          </div>
          <p class="source-note">공유 링크 예시: <code>?compare=${esc(EXAMPLE_COMPARE.map((k) => encodeURIComponent(trayKey(k[0], k[1]))).join(","))}</code> — 이 주소로 열면 예시 비교가 바로 보여요.</p>
        </div>`;
    }
    const sorted = ctxs.slice().sort((a, b) => b.total - a.total);
    return `${crumb}${head}
      ${S.trayShared ? `<div class="callout tip shared-note"><strong>공유 링크로 불러온 비교예요.</strong> 내 보관함에 저장하면 다음에 이 브라우저에서 바로 열 수 있어요. <button type="button" class="btn btn-primary btn-sm" data-tray-save-shared>내 보관함에 저장</button></div>` : ""}
      <div class="compare-toolbar">
        <button type="button" class="btn btn-primary" data-copy="compare-link">공유 링크 복사</button>
        <button type="button" class="btn btn-ghost" data-copy="compare-summary">비교 결과 한 줄 요약 복사</button>
        <a class="btn btn-ghost" href="#/">브랜드 더 담기</a>
        <button type="button" class="btn btn-ghost" data-tray-clear>보관함 비우기</button>
        <span class="tray-count-text">${ctxs.length} / ${TRAY_MAX}개 담김${ctxs.length < TRAY_MAX ? ` · ${TRAY_MAX - ctxs.length}개 더 담을 수 있어요` : " · 가득 참"}</span>
      </div>
      <div class="panel compare-panel">
        <div class="panel-head">
          <div>
            <div class="panel-title">나란히 비교 — ${ctxs.map((c) => esc(c.name)).join(" · ")}</div>
            <p class="panel-sub">높을수록 좋은 항목: 신뢰점수·합의도·출처 품질·다양성·안정성. ‘최다 인용 도메인’ 비중은 낮을수록 좋아요. 데이터 범위(브랜드별 vs 카테고리 전체)가 다르면 표에 표시된 범위를 함께 봐 주세요.</p>
          </div>
          <span class="source-seal">출처: GenRank.com</span>
        </div>
        <div class="heat-wrap">${compareTableHTML(ctxs)}</div>
        <div class="compare-verdict"><b>한 줄 비교</b> ${esc(compareSummaryText(sorted))}</div>
        <p class="source-note">출처: GenRank.com API v2 · ${esc(weekChip(S.db.meta.week_start))} 스냅샷 · 모든 점수는 이 앱의 자체 산식(합의도 30% · 출처 품질 30% · 다양성 15% · 안정성 25%)으로 계산한 참고 신호예요.</p>
      </div>
      <div class="panel">
        <div class="panel-title">담은 브랜드별 다음 행동</div>
        <div class="compare-actions-list">
          ${ctxs.map((c) => `<div class="compare-action-row level-${c.level}">
            <div class="car-head"><b>${esc(c.name)}</b> <span class="muted small">${esc(c.cat.name)}</span> ${levelPill(c.level)}</div>
            <ol class="action-steps compact">${actionSteps(c.cat, c).map((t) => `<li>${esc(t)}</li>`).join("")}</ol>
            <div class="action-links">${factLinksFor(c.cat, c.name).map(([l, u]) => extLink(u, esc(l), "link-chip")).join("")}${extLink(genrankEntity(c.slug), "GenRank 브랜드 페이지", "link-chip")}${extLink(genrankCat(c.cat.key), "GenRank.com 최신 주차 보기", "link-chip")}</div>
          </div>`).join("")}
        </div>
      </div>`;
  }

  /* ── 인사이트 전체 화면 ───────────────────────────────── */
  function renderInsights() {
    const ins = computeInsights();
    const u = ins.unanimous, weak = ins.weak, churn = ins.churn, bias = ins.aiBias;
    const byPortal = bias.slice().sort((a, b) => b.portalShare - a.portalShare)[0];
    const bySocial = bias.slice().sort((a, b) => b.socialShare - a.socialShare)[0];
    const byShop = bias.slice().sort((a, b) => b.shoppingShare - a.shoppingShare)[0];
    const byAuth = bias[0];
    const pathTxt = (m) => m.seq.map((p) => (p.rank == null ? `${p.est}위 밖` : `${p.rank}위`)).join(" → ");
    const unanimousRows = u.map((c) => `<tr>
      <td><a href="#/c/${encodeURIComponent(c.cat.key)}/${encodeURIComponent(c.slug)}/summary"><b>${esc(c.name)}</b></a> <a class="gr-mini" href="${esc(genrankEntity(c.slug))}" target="_blank" rel="noopener noreferrer" aria-label="${esc(c.name)} GenRank.com 브랜드">GenRank <span aria-hidden="true">↗</span></a><small class="cell-sub">${esc(c.cat.name)}</small></td>
      <td class="num"><b>${c.total}</b> ${levelPill(c.level)}</td>
      <td class="num"><b>6 / 6</b></td>
      <td class="num"><b class="warn-num">${pct(c.provenance.authShare)}</b></td>
      <td class="num">${round(c.quality)}</td>
      <td><b>${esc(c.provenance.topDomain)}</b> <span class="muted small">${pct(c.provenance.top1)}</span></td>
      <td class="num">${c.provenance.neff.toFixed(1)}곳</td>
    </tr>`).join("");
    const weakRows = weak.map((c) => `<tr>
      <td><a href="#/c/${encodeURIComponent(c.cat.key)}/${encodeURIComponent(c.slug)}/summary"><b>${esc(c.name)}</b></a> <a class="gr-mini" href="${esc(genrankEntity(c.slug))}" target="_blank" rel="noopener noreferrer">GenRank <span aria-hidden="true">↗</span></a> <a class="gr-mini" href="${esc(genrankCat(c.cat.key))}" target="_blank" rel="noopener noreferrer">카테고리 <span aria-hidden="true">↗</span></a><small class="cell-sub">${esc(c.cat.name)} · GenRank ${c.rank}위</small></td>
      <td class="num"><b>${c.total}</b> ${levelPill(c.level)}</td>
      <td class="num">${c.firstModels} / 6</td>
      <td class="num"><b class="warn-num">${pct(c.provenance.authShare)}</b></td>
      <td class="num">${round(c.quality)}</td>
      <td><b>${esc(c.provenance.topDomain)}</b> <span class="muted small">${pct(c.provenance.top1)}</span></td>
    </tr>`).join("");
    const churnRows = churn.slice(0, 8).map((x, i) => `<tr>
      <td class="metric">${i + 1}</td>
      <td><a href="#/c/${encodeURIComponent(x.cat.key)}/summary"><b>${esc(x.cat.name)}</b></a> <a class="gr-mini" href="${esc(genrankCat(x.cat.key))}" target="_blank" rel="noopener noreferrer">GenRank <span aria-hidden="true">↗</span></a></td>
      <td class="num"><b>${x.avgChange.toFixed(1)}계단</b></td>
      <td class="num">${x.weeks}주</td>
      <td><a href="#/c/${encodeURIComponent(x.cat.key)}/${encodeURIComponent(x.mover.slug)}/summary"><b>${esc(x.mover.name)}</b></a> <a class="gr-mini" href="${esc(genrankEntity(x.mover.slug))}" target="_blank" rel="noopener noreferrer">GenRank <span aria-hidden="true">↗</span></a><small class="cell-sub">${pathTxt(x.mover)}</small></td>
      <td class="num">${x.avgStability == null ? "–" : round(x.avgStability)}</td>
    </tr>`).join("");
    const biasRows = bias.map((b) => `<tr>
      <th scope="row">${esc(b.name)}</th>
      <td class="num"><b>${pct(b.authShare)}</b></td>
      <td class="num">${pct(b.portalShare)}</td>
      <td class="num">${pct(b.socialShare + b.communityShare)}</td>
      <td class="num">${pct(b.shoppingShare)}</td>
      <td class="num">${pct(b.directoryShare)}</td>
      <td class="num">${pct(b.otherShare)}</td>
      <td class="num">${fmtInt(b.total)}</td>
    </tr>`).join("");
    return `<nav class="crumbs" aria-label="경로"><a href="#/">홈</a><span class="sep">/</span><span class="cur">데이터의 새로운 발견 · 인사이트</span></nav>
    <header class="page-head insight-head">
      <span class="eyebrow">데이터의 새로운 발견 · 26개 카테고리 · 312개 브랜드 횡단 분석</span>
      <h1>AI가 만장일치로 추천해도, <em>근거는 비어 있을 수 있다</em></h1>
      <p class="lede">단순 카테고리 랭킹을 넘어 26개 심층 카테고리 데이터를 가로질러 교차 분석했습니다. ① 만장일치인데 출처가 약한 브랜드, ② 4주 사이 가장 흔들린 카테고리, ③ AI마다 다른 인용 출처 취향을 한 화면에서 확인하세요.</p>
      <p class="lede-facts">312개 브랜드 중 <b>AI 6곳 만장일치 1위</b>는 <b>${u.length}개</b>뿐이고, 6곳 모두 상위 3위에 꼽혔는데도 <b>공신력 출처가 10% 미만</b>인 브랜드는 <b>${ins.weakCount}개</b>. 가장 흔들린 카테고리 <b>${esc(churn[0].cat.name)}</b>의 주간 평균 순위 변동은 <b>${churn[0].avgChange.toFixed(1)}계단</b>, <b>${esc(byPortal.name)}</b> 인용의 <b>${pct(byPortal.portalShare)}</b>는 포털·블로그입니다.</p>
    </header>

    <section class="section" id="paradox-unanimous">
      <div class="section-head"><div>
        <h2 class="section-title"><span class="num">①</span>만장일치의 역설 — 6곳이 모두 꼽았는데 근거가 약하다</h2>
        <p class="section-sub">312개 브랜드 중 AI 6곳 모두가 1위로 꼽은 브랜드는 단 ${u.length}개. 그런데 두 브랜드 모두 공신력 출처(공공·언론·백과·공식) 비중이 낮습니다.</p>
      </div><span class="source-seal">출처: GenRank.com</span></div>
      <div class="panel">
        <div class="panel-title">AI 6곳 만장일치 1위 — 단 ${u.length}개 브랜드</div>
        <div class="heat-wrap" style="margin-top:10px">
          <table class="compare-table insight-table">
            <thead><tr><th>브랜드</th><th>신뢰점수</th><th>1위 지목</th><th>공신력 출처</th><th>출처 품질</th><th>최다 인용 도메인</th><th>실효 출처</th></tr></thead>
            <tbody>${unanimousRows}</tbody>
          </table>
        </div>
        <p class="source-note">공신력 출처 = 공공 + 언론 + 참고 자료 + 공식 사이트 비중. 출처: GenRank.com · 엔티티 개요 sources (4주 · 상위 10개 도메인)</p>
      </div>
      <div class="panel">
        <div class="panel-title">6곳 모두 상위 3위 안에 꼽았지만 공신력 출처 10% 미만 — ${ins.weakCount}개 중 상위 10</div>
        <p class="panel-sub">‘AI가 여러 곳에서 추천했다’는 이유만으로 안심하기 어렵다는 걸 보여주는 브랜드들이에요. 카테고리 1위가 아닌 브랜드는 카테고리 전체 인용 출처로 계산했어요.</p>
        <div class="heat-wrap" style="margin-top:10px">
          <table class="compare-table insight-table">
            <thead><tr><th>브랜드 (카테고리)</th><th>신뢰점수</th><th>1위 지목</th><th>공신력 출처</th><th>출처 품질</th><th>최다 인용 도메인</th></tr></thead>
            <tbody>${weakRows}</tbody>
          </table>
        </div>
        <p class="source-note">상위 3개 브랜드는 브랜드 언급 답변 기준(4주), 그 외는 카테고리 전체 답변 기준(최신 1주)이에요. 출처: GenRank.com</p>
      </div>
      <div class="callout tip"><strong>읽는 법</strong> — AI 6곳이 같은 말을 해도, 그 근거가 블로그·포털에 몰려 있으면 합의는 품질을 보장하지 않아요. ‘만장일치’ 대신 리포트의 <b>출처 추적</b> 탭에서 인용 도메인을 확인하세요.</div>
    </section>

    <section class="section" id="paradox-churn">
      <div class="section-head"><div>
        <h2 class="section-title"><span class="num">②</span>4주 사이 가장 흔들린 카테고리</h2>
        <p class="section-sub">같은 대형 방법론 버전으로 비교 가능한 최근 ${churn[0].weeks}주 동안, 카테고리 상위 12개 브랜드의 주간 순위가 평균 몇 계단 움직였을까요. 변동폭이 클수록 ‘이번 주 1위’가 다음 주에도 유지될지 불확실해요.</p>
      </div></div>
      <div class="panel">
        <div class="heat-wrap">
          <table class="compare-table insight-table">
            <thead><tr><th>#</th><th>카테고리</th><th>평균 순위 변동</th><th>비교 주</th><th>가장 많이 움직인 브랜드</th><th>평균 안정성 점수</th></tr></thead>
            <tbody>${churnRows}</tbody>
          </table>
        </div>
        <p class="source-note">평균 순위 변동 = 상위 12개 브랜드의 비교 가능 주간 순위 변화 절댓값 평균. 대형 방법론 버전이 다른 주는 제외. 출처: GenRank.com · <code>/categories/{key}/history</code></p>
      </div>
    </section>

    <section class="section" id="paradox-bias">
      <div class="section-head"><div>
        <h2 class="section-title"><span class="num">③</span>AI별 출처 편향 — 같은 질문에도 AI마다 인용하는 곳이 다르다</h2>
        <p class="section-sub">26개 카테고리 전체 답변에서 AI별로 인용한 출처 유형의 구성이에요 (최신 주 ${esc(shortDate(S.db.meta.week_start))}). weights·유형 분류는 GenRank.com 기준입니다.</p>
      </div><span class="source-seal">출처: GenRank.com</span></div>
      <div class="panel">
        <div class="bias-bars">
          ${bias.map((b) => `<div class="bias-row"><span class="mname">${esc(b.name)}</span><div class="bias-track" title="${esc(b.name)}: ${pct(b.authShare)} 공신력">${stackBarHTML(b.typeShares, "inline")}</div><span class="mval">${fmtInt(b.total)}건</span></div>`).join("")}
        </div>
        <div class="heat-wrap" style="margin-top:14px">
          <table class="compare-table insight-table bias-table">
            <thead><tr><th>AI</th><th>공신력<br><small>공공·언론·백과·공식</small></th><th>포털·블로그</th><th>소셜·커뮤니티</th><th>쇼핑</th><th>리뷰·중개</th><th>기타</th><th>인용 응답</th></tr></thead>
            <tbody>${biasRows}</tbody>
          </table>
        </div>
        <div class="callout tip" style="margin-top:12px"><strong>눈여겨볼 점</strong> — 공신력 출처 비중이 가장 높은 AI는 <b>${esc(byAuth.name)}(${pct(byAuth.authShare)})</b>예요. 반면 <b>${esc(byPortal.name)}</b>은 인용의 <b>${pct(byPortal.portalShare)}</b>가 포털·블로그, <b>${esc(bySocial.name)}</b>은 <b>${pct(bySocial.socialShare)}</b>가 소셜, <b>${esc(byShop.name)}</b>은 <b>${pct(byShop.shoppingShare)}</b>가 쇼핑 페이지를 인용했어요. 같은 질문에 답해도 AI마다 ‘근거의 취향’이 이렇게 다릅니다.</div>
        <p class="source-note">한 답변이 여러 유형의 출처를 인용하면 유형별로 각각 집계돼 비중 합계가 100%를 넘을 수 있어요. 출처: GenRank.com · <code>/categories/{key}/citations</code> (26개 카테고리 합산 · 최신 주)</p>
      </div>
    </section>

    <section class="section" id="insights-next">
      <div class="panel insight-next">
        <div class="panel-title">이 발견을 내 선택에 적용하려면</div>
        <p class="panel-sub">관심 있는 브랜드를 보관함에 담아 신뢰점수·출처 구조·4주 안정성을 나란히 비교하고, 리포트의 ‘Action Next’에서 공식 확인처로 이어가세요.</p>
        <div class="compare-toolbar"><a class="btn btn-primary" href="#/compare">보관함 · 나란히 비교 →</a><a class="btn btn-ghost" href="#/">홈에서 카테고리 검색</a><a class="btn btn-ghost" href="#/c/software-ai/chatgpt-2/summary">ChatGPT 리포트 보기 →</a></div>
        <p class="source-note">원천 데이터 출처: GenRank.com API v2 · ${esc(weekChip(S.db.meta.week_start))} · 방법론 v${esc(S.db.meta.methodology_version)} · 스냅샷 ${esc(kstDateTime(S.db.meta.generated_at))} · 모든 수치는 이 앱의 자체 산식으로 계산했습니다.</p>
      </div>
    </section>`;
  }

  /* ── 보관함 바 (하단 고정) ─────────────────────────────── */
  function updateTrayBadge() {
    const b = document.getElementById("tray-count");
    if (b) { b.textContent = String(S.tray.length); b.hidden = !S.tray.length; }
  }
  function renderTrayBar() {
    let bar = document.getElementById("tray-bar");
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "tray-bar";
      bar.className = "tray-bar";
      bar.setAttribute("aria-label", "관심 브랜드 보관함");
      document.body.appendChild(bar);
    }
    const ctxs = S.tray.map(trayEntry).filter(Boolean).map((e) => computeScore(e.cat, e.slug)).filter(Boolean);
    const route = parseRoute();
    if (!ctxs.length || route.name === "compare") { bar.hidden = true; bar.innerHTML = ""; document.body.classList.remove("tray-open"); updateTrayBadge(); return; }
    bar.hidden = false;
    document.body.classList.add("tray-open");
    bar.innerHTML = `<div class="tray-bar-inner">
      <span class="tray-bar-label">보관함 <b>${ctxs.length}</b>/${TRAY_MAX}</span>
      <div class="tray-bar-items">${ctxs.map((c) => `<span class="tray-chip" title="지난주 ${c.prevRank ?? "–"}위 → 이번 주 ${c.rank}위">${esc(c.name)} <small class="tray-delta">${rankDeltaShort(c)}</small><button type="button" data-tray-remove="${esc(trayKey(c.cat.key, c.slug))}" aria-label="${esc(c.name)} 보관함에서 빼기">×</button></span>`).join("")}</div>
      <div class="tray-bar-actions">
        <a class="btn btn-primary btn-sm" href="#/compare">나란히 비교 →</a>
        <button type="button" class="btn btn-ghost btn-sm" data-tray-clear>비우기</button>
      </div>
    </div>`;
    updateTrayBadge();
  }

  function howCard(no, title, weightTxt, _unused, desc) {
    const m = Object.entries(SIGNAL_META).find(([, v]) => v.name === title);
    const w = m ? Math.round(m[1].weight * 100) : 0;
    return `<div class="how-card">
      <span class="hnum">${no} · ${esc(weightTxt)}</span>
      <h3>${esc(title)}</h3>
      <div class="wbar" aria-hidden="true"><i style="width:${w}%"></i></div>
      <p>${esc(desc)}</p>
    </div>`;
  }

  function catCard(cat, featured) {
    const first = sortedMatrix(cat)[0];
    const ctx = computeScore(cat, first.slug);
    if (!ctx) return "";
    const q0 = (cat.questions || [])[0];
    const qTxt = q0 ? (q0.text.length > 26 ? q0.text.slice(0, 26) + "…" : q0.text) : "";
    return `<article class="cat-card${featured ? " featured-card" : ""}">
      <a class="cat-card-main" href="#/c/${encodeURIComponent(cat.key)}">
        <div class="cat-card-top">
          <span class="cat-group">${esc(groupName(cat.group))}</span>
          ${levelPill(ctx.level)}
        </div>
        <div>
          <div class="cat-name">${esc(cat.name)}</div>
        </div>
        <p class="cat-tagline">${esc(cat.tagline)}</p>
        ${featured ? `<p class="verdict-inline">${verdictText(ctx)}</p>` : ""}
        <div class="cat-card-foot">
          <div class="brand-line"><small>GenRank 1위 브랜드</small><b>${esc(first.name)}</b></div>
          <div class="score-mini"><b style="color:${levelColor(ctx.level)}">${ctx.total}</b><small>신뢰점수 / 100</small></div>
        </div>
      </a>
      <div class="cat-card-links">
        <a class="gr-link" href="${esc(genrankEntity(first.slug))}" target="_blank" rel="noopener noreferrer">1위 ${esc(first.name)} GenRank <span aria-hidden="true">↗</span></a>
        <a class="gr-link" href="${esc(genrankCat(cat.key))}" target="_blank" rel="noopener noreferrer">${esc(cat.name)} 카테고리 <span aria-hidden="true">↗</span></a>
        ${q0 ? `<a class="gr-link" href="${esc(genrankQuestion(q0.slug))}" target="_blank" rel="noopener noreferrer">질문: ${esc(qTxt)} <span aria-hidden="true">↗</span></a>` : ""}
      </div>
    </article>`;
  }

  function allCatsListHTML() {
    const q = S.catQuery.trim().toLowerCase();
    let list = S.db.category_index;
    if (q) list = list.filter((c) => c.name.toLowerCase().includes(q) || c.key.toLowerCase().includes(q));
    else list = list.filter((c) => c.level <= 2);
    const total = list.length;
    const shown = list.slice(0, 36);
    if (!shown.length) return `<p class="muted small" style="padding:8px 2px">“${esc(S.catQuery)}”와 일치하는 카테고리가 없어요.</p>`;
    return shown.map((c) => {
      const curated = !!S.db.categories[c.key];
      const href = curated ? `#/c/${encodeURIComponent(c.key)}` : `#/ext/${encodeURIComponent(c.key)}`;
      return `<div class="allcat-item">
        <a class="allcat-main" href="${href}">
          <b>${esc(c.name)}</b>
          ${curated ? '<span class="badge">심층 리포트</span>' : ""}
          <small>질문 ${c.questions} · 브랜드 ${fmtInt(c.brands)}</small>
        </a>
        <a class="allcat-gr" href="${esc(genrankCat(c.key))}" target="_blank" rel="noopener noreferrer" aria-label="${esc(c.name)} GenRank.com 카테고리">GenRank <span aria-hidden="true">↗</span></a>
      </div>`;
    }).join("") + (total > shown.length ? `<p class="muted small" style="grid-column:1/-1;padding:6px 2px">…외 ${total - shown.length}개. 검색어를 좁혀 보세요.</p>` : "");
  }

  /* ── 리포트 ───────────────────────────────────────────── */
  function renderReport(cat, slug, tab) {
    const ctx = computeScore(cat, slug);
    const rows = sortedMatrix(cat);
    const level = ctx.level;
    const delta = rankDeltaHTML(ctx);
    const base = `#/c/${encodeURIComponent(cat.key)}/${encodeURIComponent(slug)}`;

    return `
    <nav class="crumbs" aria-label="경로">
      <a href="#/">홈</a><span class="sep">/</span>
      <span>${esc(groupName(cat.group))}</span><span class="sep">/</span>
      <span class="cur">${esc(cat.name)}</span><span class="sep">/</span>
      <span class="cur">${esc(ctx.name)}</span>
    </nav>

    <header class="report-head">
      <div class="report-title">
        <div>
          <div class="report-kicker">${esc(groupName(cat.group))} · 심층 검증 리포트</div>
          <h1>${esc(cat.name)}</h1>
          <p>${esc(cat.tagline)}</p>
        </div>
      </div>
      <div class="head-meta">
        <span class="pill">${esc(weekChip(cat.week_start))}</span>
        <span class="pill">방법론 v${esc(cat.methodology_version)}</span>
        ${extLink(genrankCat(cat.key), "GenRank.com 전체 순위", "btn btn-primary")}
      </div>
    </header>

    <nav class="brand-bar" aria-label="브랜드 선택 (상위 12개)">
      ${rows.map((r) => {
        const c = computeScore(cat, r.slug);
        const active = r.slug === slug;
        return `<a class="brand-chip${active ? " active" : ""}" href="#/c/${encodeURIComponent(cat.key)}/${encodeURIComponent(r.slug)}/${tab}"${active ? ' aria-current="page"' : ""}>
          <span class="rk">${r.rank ?? "–"}</span>${esc(r.name)}
          <span class="bc-score" style="${active ? "" : `color:${levelColor(c.level)}`}">${c.total}</span>
        </a>`;
      }).join("")}
    </nav>

    <section class="verdict-card level-${level}" aria-label="신뢰도 요약">
      <div class="verdict-main">
        <div class="verdict-top">
          ${ringSVG(ctx.total, level)}
          <div class="verdict-title">
            <span class="kicker">이 브랜드, 믿어도 될까요?</span>
            <h2>${esc(ctx.name)}</h2>
            <div class="verdict-rank">
              ${levelPill(level)}
              <span>GenRank <b>${ctx.rank}위</b> / ${fmtInt(ctx.totalRanked)}개 브랜드</span>
              ${ctx.score != null ? `<span class="tabular">· 점수 ${ctx.score}</span>` : ""}
              ${delta}
            </div>
          </div>
        </div>
        <p class="verdict-sentence">${verdictText(ctx)}</p>
        <div class="verdict-links">
          <a class="btn btn-primary" href="#quiz" data-quiz-goto-field="${esc(quizFieldForCat(cat.key))}">${icon("calendar")} 이 분야 이번 주 챌린지 풀어보기</a>
          ${extLink(genrankEntity(slug), "GenRank.com에서 이 브랜드 보기", "btn btn-ghost")}
          ${ctx.provenance.scope === "brand" && (cat.brands[slug]?.website)
            ? extLink("https://" + cat.brands[slug].website, "공식 사이트 확인", "btn btn-ghost")
            : ""}
        </div>
      </div>
      <div class="signals">
        ${signalTile(ctx, "consensus", base)}
        ${signalTile(ctx, "quality", base)}
        ${signalTile(ctx, "diversity", base)}
        ${signalTile(ctx, "stability", base)}
      </div>
    </section>

    ${actionNextPanel(cat, ctx)}

    ${factcheckPanel(cat, ctx)}

    <nav class="tabs" aria-label="리포트 섹션">
      ${TABS.map((t) => `<a class="tab${t.id === tab ? " active" : ""}" href="${base}/${t.id}"${t.id === tab ? ' aria-current="page"' : ""}><span class="tno">${t.no}</span>${t.label}</a>`).join("")}
    </nav>

    <div class="tab-body" role="tabpanel">
      ${tab === "summary" ? tabSummary(cat, ctx, rows) : ""}
      ${tab === "consensus" ? tabConsensus(cat, ctx, rows) : ""}
      ${tab === "sources" ? tabSources(cat, ctx) : ""}
      ${tab === "answers" ? tabAnswers(cat, ctx) : ""}
      ${tab === "stability" ? tabStability(cat, ctx, rows) : ""}
    </div>

    <div class="genrank-links">
      <span class="gl-label">GenRank.com 연결</span>
      ${linkChip(genrankCat(cat.key), `${cat.name} 전체 순위`)}
      ${linkChip(genrankEntity(slug), `${ctx.name} 페이지`)}
      ${linkChip(genrankQuestion(cat.questions[0]?.slug || ""), "대표 질문 페이지")}
      ${(cat.questions || []).slice(1, 3).map((q) => linkChip(genrankQuestion(q.slug), q.text.length > 22 ? q.text.slice(0, 22) + "…" : q.text)).join("")}
      ${linkChip(`${SITE}/sources`, "AI가 인용한 출처")}
      ${linkChip("https://www.genrank.com/methodology", "GenRank 방법론")}
      <span class="source-seal" style="margin-left:auto">출처: GenRank.com</span>
    </div>
    <p class="source-note" style="border:0">스냅샷 기준: ${esc(weekChip(cat.week_start))} · 방법론 v${esc(cat.methodology_version)} · 원천 데이터 출처: GenRank.com (API v2) · 스냅샷 생성 ${esc(kstDateTime(S.db.meta.generated_at))} · 이 리포트의 신뢰점수는 이 앱의 자체 산식으로 계산한 값입니다.</p>
    `;
  }

  function linkChip(href, text) {
    if (!href || href.endsWith("/q/")) return "";
    return `<a class="link-chip" href="${esc(safeUrl(href))}" target="_blank" rel="noopener noreferrer">${esc(text)} <span aria-hidden="true">↗</span></a>`;
  }

  function rankDeltaShort(ctx) {
    if (ctx.prevRank == null) return "신규";
    const d = ctx.prevRank - ctx.rank;
    return d > 0 ? `▲${d}` : d < 0 ? `▼${Math.abs(d)}` : "—";
  }
  function rankDeltaHTML(ctx) {
    if (ctx.prevRank == null) return `<span class="pill">새로 진입</span>`;
    const d = ctx.prevRank - ctx.rank;
    if (d > 0) return `<span class="delta-up">▲ ${d}계단 (지난주 ${ctx.prevRank}위)</span>`;
    if (d < 0) return `<span class="delta-down">▼ ${Math.abs(d)}계단 (지난주 ${ctx.prevRank}위)</span>`;
    return `<span class="muted">지난주와 같은 ${ctx.rank}위</span>`;
  }

  function ringSVG(score, level) {
    const r = 46, c = 2 * Math.PI * r;
    const off = c * (1 - clamp(score, 0, 100) / 100);
    const col = levelColor(level);
    return `<div class="ring" role="img" aria-label="종합 신뢰점수 ${score}점 (100점 만점)">
      <svg viewBox="0 0 110 110" aria-hidden="true">
        <circle cx="55" cy="55" r="${r}" fill="none" stroke="#e9dfcd" stroke-width="10"></circle>
        <circle cx="55" cy="55" r="${r}" fill="none" stroke="${col}" stroke-width="10" stroke-linecap="round" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${off.toFixed(1)}"></circle>
      </svg>
      <div class="ring-num"><div><b style="color:${col}">${score}</b><small>신뢰점수 / 100</small></div></div>
    </div>`;
  }

  function signalTone(key, val) {
    if (val == null) return "";
    if (key === "stability") return val >= 85 ? "tone-green" : val >= 65 ? "tone-amber" : "tone-red";
    return val >= 70 ? "tone-green" : val >= 50 ? "tone-amber" : "tone-red";
  }

  function signalTile(ctx, key, base) {
    const meta = SIGNAL_META[key];
    const wTxt = `${Math.round(meta.weight * 100)}%`;
    if (key === "consensus") {
      return `<div class="signal ${signalTone("consensus", ctx.consensus)}">
        <div class="signal-head"><span>① AI 합의도 <em class="w">${wTxt}</em></span><b>${round(ctx.consensus)}</b></div>
        <div class="signal-bar"><i style="width:${clamp(ctx.consensus, 0, 100)}%"></i></div>
        <p class="signal-note"><b>6곳 중 ${ctx.firstModels}곳</b>이 1위 · ${ctx.top3Models}곳 TOP3 · ${ctx.presentModels}곳 언급</p>
        <a class="signal-more" href="${base}/consensus">AI별 합의 자세히 →</a>
      </div>`;
    }
    if (key === "quality") {
      const pv = ctx.provenance;
      return `<div class="signal ${signalTone("quality", ctx.quality)}">
        <div class="signal-head"><span>② 출처 품질 <em class="w">${wTxt}</em></span><b>${round(ctx.quality)}</b></div>
        <div class="signal-bar"><i style="width:${clamp(ctx.quality, 0, 100)}%"></i></div>
        <p class="signal-note">공신력 출처 <b>${pct(pv.authShare)}</b> · 전체 지수 평균의 <b>${pv.ratio.toFixed(2)}배</b><br><span class="muted">범위: ${pv.scope === "brand" ? "브랜드 언급 답변" : "카테고리 답변"}</span></p>
        <a class="signal-more" href="${base}/sources">인용 출처 추적 →</a>
      </div>`;
    }
    if (key === "diversity") {
      const pv = ctx.provenance;
      return `<div class="signal ${signalTone("diversity", ctx.diversity)}">
        <div class="signal-head"><span>③ 출처 다양성 <em class="w">${wTxt}</em></span><b>${round(ctx.diversity)}</b></div>
        <div class="signal-bar"><i style="width:${clamp(ctx.diversity, 0, 100)}%"></i></div>
        <p class="signal-note">실효 출처 <b>${pv.neff.toFixed(1)}곳</b> · 최다 <b>${pct(pv.top1)}</b>(${esc(pv.topDomain)})</p>
        <a class="signal-more" href="${base}/sources">도메인 구성 보기 →</a>
      </div>`;
    }
    const si = ctx.stabilityInfo;
    const val = ctx.stability;
    let note = "비교 가능한 주가 부족해 제외";
    if (val != null) {
      note = `${si.comparableWeeks}주 비교 · 평균 변동 <b>${si.meanChange.toFixed(1)}계단</b>${si.streak >= 2 ? ` · <b>${si.streak}주 연속 1위</b>` : ""}${si.excluded.length ? " · 1주 제외" : ""}`;
    }
    return `<div class="signal ${signalTone("stability", val)}">
      <div class="signal-head"><span>④ 4주 안정성 <em class="w">${wTxt}</em></span><b>${val == null ? "–" : round(val)}</b></div>
      <div class="signal-bar"><i style="width:${val == null ? 0 : clamp(val, 0, 100)}%"></i></div>
      <p class="signal-note">${note}</p>
      <a class="signal-more" href="${base}/stability">4주 순위 흐름 →</a>
    </div>`;
  }

  /* ── 탭 1: 요약 & 비교 ───────────────────────────────── */
  function tabSummary(cat, ctx, rows) {
    const ov = (cat.brands || {})[ctx.slug] || null;
    const mRow = cat.matrix.find((r) => r.slug === ctx.slug);
    const mTrials = mRow?.total?.[0] || 0;
    const mMentions = mRow?.total?.[1] || 0;
    const facts = [
      [`GenRank 점수 <span class="muted">(카테고리 내 비교용)</span>`, ctx.score != null ? `${ctx.score}` : "–"],
      [`카테고리 4주 언급률 <span class="muted">(질문 ${cat.questions.length}개 기준)</span>`, mTrials ? `${pct(mMentions / mTrials)} <span class="muted small">(${fmtInt(mMentions)} / ${fmtInt(mTrials)}회)</span>` : "–"],
    ];
    if (ov?.score_summary?.inclusion_rate_4w != null) {
      facts.push([`관련 질문 전체 4주 언급률 <span class="muted">(질문 ${ov.score_summary.questions ?? "–"}개)</span>`, `${pct(ov.score_summary.inclusion_rate_4w)} <span class="muted small">(${fmtInt(ov.score_summary.mentions_4w)} / ${fmtInt(ov.score_summary.trials_4w)}회)</span>`]);
    }
    if (ov?.site) {
      facts.push([`공식 홈페이지 AI 인용 <span class="muted">(4주)</span>`, `${fmtInt(ov.site.cited_answers)}회${ov.site.host ? ` <span class="muted small">${esc(ov.site.host)}</span>` : ""}`]);
    }
    const candidates = rows.filter((r) => r.slug !== ctx.slug);
    const bSlug = S.compareB && candidates.some((r) => r.slug === S.compareB) ? S.compareB : candidates[0]?.slug;
    const bCtx = bSlug ? computeScore(cat, bSlug) : null;

    const compareRows = bCtx ? [
      ["종합 신뢰점수", (c) => c.total, 100],
      ["AI 합의도", (c) => round(c.consensus), 100],
      ["출처 품질", (c) => round(c.quality), 100],
      ["출처 다양성", (c) => round(c.diversity), 100],
      ["4주 안정성", (c) => (c.stability == null ? null : round(c.stability)), 100],
      ["멘션 1위 AI 수", (c) => c.firstModels, 6, (v) => `${v} / 6곳`],
      ["상위 3위 AI 수", (c) => c.top3Models, 6, (v) => `${v} / 6곳`],
      ["공신력 출처 비중", (c) => round(c.provenance.authShare * 100), 100, (v) => `${v}%`],
      ["실효 출처 수", (c) => c.provenance.neff, 12, (v) => `${v.toFixed(1)}곳`],
      ["최다 도메인 집중", (c) => round(c.provenance.top1 * 100), 100, (v) => `${v}%`],
    ] : [];

    return `
    <div class="panel-grid-2">
      <div class="panel">
        <div class="panel-head">
          <div>
            <div class="panel-title">브랜드 한눈에 <span class="pill pill-accent">GenRank ${ctx.rank}위</span></div>
            <p class="panel-sub">${esc(ov?.description || `${cat.name} 카테고리에서 GenRank.com이 집계한 ${ctx.name}의 4주 지표예요.`)}</p>
          </div>
        </div>
        <div class="brand-facts">
          ${facts.map(([label, value]) => `<div class="fact"><small>${label}</small><b class="tabular">${value}</b></div>`).join("")}
        </div>
        ${!ov ? `<p class="source-note">이 브랜드는 상위 3개 브랜드가 아니어서 GenRank.com 엔티티 개요(설명·공식 사이트·함께 언급되는 브랜드)가 스냅샷에 없어요. 점수와 출처는 카테고리 데이터로 계산했습니다. ${extLink(genrankEntity(ctx.slug), "GenRank.com에서 이 브랜드 보기", "")}</p>` : ""}
        ${ov?.categories?.length ? `
        <div style="margin-top:14px">
          <div class="panel-sub" style="margin-bottom:6px">다른 카테고리에서의 순위</div>
          <div class="tag-list">
            ${ov.categories.map((c) => {
              const curated = !!catByKey(c.key);
              const label = `${esc(c.name)} ${c.rank}위`;
              return curated && c.key !== cat.key
                ? `<a class="link-chip" href="#/c/${encodeURIComponent(c.key)}">${label}</a>`
                : `<a class="link-chip" href="${esc(genrankCat(c.key))}" target="_blank" rel="noopener noreferrer">${label} <span aria-hidden="true">↗</span></a>`;
            }).join("")}
          </div>
        </div>` : ""}
        ${ov?.co_mentions?.length ? `
        <div style="margin-top:14px">
          <div class="panel-sub" style="margin-bottom:6px">같은 답변에서 자주 함께 언급되는 브랜드</div>
          <div class="tag-list">
            ${ov.co_mentions.map((c) => {
              const inMatrix = cat.matrix.some((r) => r.slug === c.slug);
              const inner = `${esc(c.name)} <span class="muted">· ${c.answers}개 답변</span>`;
              return inMatrix && c.slug !== ctx.slug
                ? `<a class="chip" href="#/c/${encodeURIComponent(cat.key)}/${encodeURIComponent(c.slug)}/summary">${inner}</a>`
                : `<a class="chip" href="${esc(genrankEntity(c.slug))}" target="_blank" rel="noopener noreferrer">${inner}</a>`;
            }).join("")}
          </div>
        </div>` : ""}
        ${ov?.questions?.length ? `
        <div style="margin-top:14px">
          <div class="panel-sub" style="margin-bottom:6px">이 브랜드가 자주 추천되는 질문</div>
          <div class="q-list">
            ${ov.questions.map((q) => `<div class="q-item">
              <span class="qmark" aria-hidden="true">Q</span>
              <a href="${esc(genrankQuestion(q.slug))}" target="_blank" rel="noopener noreferrer">${esc(q.text)} <span aria-hidden="true">↗</span></a>
              <span class="qmeta">4주 언급률 ${q.inclusion_rate_4w != null ? pct(q.inclusion_rate_4w) : "–"}${q.mean_rank != null ? ` · 평균 ${q.mean_rank}위` : ""}</span>
            </div>`).join("")}
          </div>
        </div>` : ""}
        <div class="source-note">출처: GenRank.com · 엔티티 개요 (4주 기준)</div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <div>
            <div class="panel-title">두 브랜드 나란히 비교</div>
            <p class="panel-sub">같은 카테고리 상위 12개 브랜드 중 하나와 신호별로 비교해 보세요.</p>
          </div>
        </div>
        <div class="compare-controls">
          <label class="small muted" for="compare-b">비교 브랜드</label>
          <select id="compare-b" class="select" aria-label="비교할 브랜드 선택">
            ${candidates.map((r) => `<option value="${esc(r.slug)}"${r.slug === bSlug ? " selected" : ""}>${r.rank}위 · ${esc(r.name)}</option>`).join("")}
          </select>
        </div>
        ${bCtx ? `
        <div class="compare-legend">
          <span><span class="dot a"></span>${esc(ctx.name)}</span>
          <span><span class="dot b"></span>${esc(bCtx.name)}</span>
          <span style="margin-left:auto">종합 차이 <b style="color:${ctx.total >= bCtx.total ? "var(--green)" : "var(--red)"}">${ctx.total >= bCtx.total ? "+" : ""}${ctx.total - bCtx.total}점</b></span>
        </div>
        <table class="compare-table">
          <thead><tr><th scope="col">신호</th><th scope="col">${esc(ctx.name)}</th><th scope="col">${esc(bCtx.name)}</th></tr></thead>
          <tbody>
            ${compareRows.map(([label, fn, max, fmt]) => {
              const va = fn(ctx), vb = fn(bCtx);
              const f = fmt || ((v) => `${v}`);
              const wa = va == null ? 0 : clamp((va / max) * 100, 0, 100);
              const wb = vb == null ? 0 : clamp((vb / max) * 100, 0, 100);
              return `<tr>
                <td class="metric">${label}</td>
                <td><div class="compare-cell a"><div class="bar"><i style="width:${wa}%"></i></div><b>${va == null ? "–" : esc(f(va))}</b></div></td>
                <td><div class="compare-cell b"><div class="bar"><i style="width:${wb}%"></i></div><b>${vb == null ? "–" : esc(f(vb))}</b></div></td>
              </tr>`;
            }).join("")}
          </tbody>
        </table>
        <p class="source-note">‘최다 도메인 집중’은 낮을수록 좋아요. 나머지는 높을수록 좋아요. 출처 범위가 브랜드별(상위 3개) 또는 카테고리 전체로 다를 수 있고, 어느 쪽인지는 ‘출처 추적’ 탭에 표시돼요.</p>
        ` : `<p class="muted small">비교할 다른 브랜드가 없어요.</p>`}
      </div>
    </div>`;
  }

  /* ── 탭 2: AI 6곳 합의 ─────────────────────────────────── */
  function modelTopList(cat, surfaceIndex) {
    return sortedMatrix(cat)
      .slice()
      .sort((a, b) => (b.cells[surfaceIndex][1] - a.cells[surfaceIndex][1]) || ((a.rank ?? 999) - (b.rank ?? 999)));
  }

  function tabConsensus(cat, ctx) {
    const rows = sortedMatrix(cat);
    const n = cat.surfaces.length;
    const tops = [];
    for (let i = 0; i < n; i++) {
      const list = modelTopList(cat, i);
      tops.push({ i, list, first: list[0], second: list[1], third: list[2] });
    }
    const firstNames = new Set(tops.map((t) => t.first.slug));
    const maxRate = Math.max(...rows.flatMap((r) => r.cells.map((c, i) => (c[0] ? c[1] / c[0] : 0))), 0.0001);

    return `
    <div class="panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">같은 질문, AI 6곳이 꼽은 1위는?</div>
          <p class="panel-sub">4주 동안 각 AI의 답변에서 이 카테고리 브랜드가 가장 많이 언급된 곳이에요. (언급 횟수 기준, 동률이면 종합 순위 우선)</p>
        </div>
        ${firstNames.size === 1
          ? `<span class="pill pill-green">6곳 모두 같은 1위</span>`
          : `<span class="pill pill-amber">1위가 ${firstNames.size}갈래로 갈림</span>`}
      </div>
      <div class="model-cards">
        ${tops.map(({ i, first, second, third }) => {
          const s = cat.surfaces[i];
          const rate = first.cells[i][0] ? first.cells[i][1] / first.cells[i][0] : 0;
          const match = first.slug === ctx.slug;
          return `<div class="model-card${match ? " is-match" : ""}">
            <div class="model-card-head"><b>${esc(s.name_ko)}</b><span>가중치 ${s.weight_pct}%</span></div>
            <div class="model-top"><span class="medal">1</span><span class="bname"><a href="${esc(genrankEntity(first.slug))}" target="_blank" rel="noopener noreferrer">${esc(first.name)} <span aria-hidden="true">↗</span></a></span><span class="rate">${pct(rate)}</span></div>
            <div class="model-mini">2위 ${esc(second?.name || "–")} · 3위 ${esc(third?.name || "–")}</div>
            <div class="model-mini">${match ? "지금 검증 중인 브랜드가 이 AI의 1위" : `이 AI의 1위는 ${esc(first.name)}`}</div>
          </div>`;
        }).join("")}
      </div>
      <div class="callout tip" style="margin-top:14px">
        <strong>읽는 법</strong> — AI마다 답변에서 많이 언급한 브랜드가 다르면, “AI 6곳이 모두 1위로 추천”이라는 말은 사실과 달라요.
        ${firstNames.size > 1 ? `이 카테고리의 1위 자리는 <b>${[...firstNames].map((s) => esc(sortedMatrix(cat).find((r) => r.slug === s)?.name || s)).join(", ")}</b>로 갈렸어요.` : `이 카테고리는 6곳 모두 <b>${esc(tops[0].first.name)}</b>를 입을 모아 추천했어요.`}
      </div>
      <div class="source-note">출처: GenRank.com · <code>/categories/${esc(cat.key)}/matrix</code> (4주 window ${esc(cat.matrix_window?.from_week || "")}~${esc(cat.matrix_window?.to_week || "")}) · ${extLink(genrankCat(cat.key), "GenRank.com에서 이 카테고리 보기")}</div>
    </div>

    <div class="panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">브랜드 × AI 추천 매트릭스</div>
          <p class="panel-sub">숫자는 4주 동안 그 AI의 답변에서 브랜드가 언급된 비율(언급 수 ÷ 측정 수), 붉은 테두리는 그 AI에서 가장 많이 언급된 브랜드예요. 행을 누르면 이 브랜드를 검증합니다.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      <div class="heat-wrap">
        <table class="heat-table">
          <thead>
            <tr>
              <th style="text-align:left">브랜드 (GenRank 순위)</th>
              ${cat.surfaces.map((s) => `<th>${esc(s.name_ko)}<small>가중치 ${s.weight_pct}%</small></th>`).join("")}
              <th>1위 지목</th>
            </tr>
          </thead>
          <tbody>
            ${rows.map((r) => {
              const c = computeScore(cat, r.slug);
              return `<tr data-href="#/c/${encodeURIComponent(cat.key)}/${encodeURIComponent(r.slug)}/consensus" tabindex="0" aria-label="${esc(r.name)} 검증하기"${r.slug === ctx.slug ? ' class="is-current"' : ""}>
                <th scope="row"><span class="hrank">${r.rank ?? "–"}</span><a class="hname" href="${esc(genrankEntity(r.slug))}" target="_blank" rel="noopener noreferrer" title="${esc(r.name)} GenRank.com 브랜드 페이지">${esc(r.name)} <span aria-hidden="true">↗</span></a></th>
                ${r.cells.map((cell, i) => {
                  const [t, m] = cell;
                  const rate = t ? m / t : 0;
                  const isTop = rows.every((other) => other.cells[i][1] <= m) && m > 0;
                  const alpha = Math.min(0.85, 0.08 + (rate / maxRate) * 0.72);
                  return `<td class="heat-cell${isTop ? " top" : ""}" style="background:rgba(200,71,43,${alpha.toFixed(2)});color:${alpha > 0.55 ? "#fffaf2" : "var(--ink)"}" title="${esc(surfacesName(cat, i))}: ${m}회 언급 / ${t}회 측정">${Math.round(rate * 100)}%</td>`;
                }).join("")}
                <td class="heat-first">${c.firstModels} / ${n}</td>
              </tr>`;
            }).join("")}
          </tbody>
        </table>
      </div>
      <div class="source-note">‘1위 지목’ = 6개 AI 중 그 AI에서 가장 많이 언급(1위)된 횟수. 좁은 화면에서는 표를 좌우로 밀어 AI 6곳을 모두 볼 수 있어요. 행을 누르면 이 앱의 리포트로, 브랜드 이름을 누르면 GenRank.com 브랜드 페이지로 이동합니다. 출처: GenRank.com · <code>/categories/${esc(cat.key)}/matrix</code></div>
    </div>`;
  }

  function surfacesName(cat, i) { return cat.surfaces[i]?.name_ko || ""; }

  /* ── 탭 3: 출처 추적 ─────────────────────────────────── */
  function stackBarHTML(typeShares, heightClass = "") {
    const entries = Object.entries(typeShares).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
    if (!entries.length) return "";
    return `<div class="stack-bar ${heightClass}" role="img" aria-label="출처 유형별 비중">
      ${entries.map(([t, v]) => `<span class="seg" style="width:${(v * 100).toFixed(1)}%;background:${typeMeta(t).color}" title="${esc(typeMeta(t).label)} ${pct(v)}"></span>`).join("")}
    </div>`;
  }
  function stackLegendHTML(typeShares) {
    const entries = Object.entries(typeShares).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
    return `<div class="stack-legend">
      ${entries.map(([t, v]) => {
        const m = typeMeta(t);
        return `<div class="legend-item"><span class="swatch" style="background:${m.color}"></span><span>${esc(m.label)} <small>${esc(m.desc)}</small></span><b>${pct(v)}</b></div>`;
      }).join("")}
    </div>`;
  }

  function tabSources(cat, ctx) {
    const pv = ctx.provenance;
    const cit = cat.citations;
    const dbOrder = S.db.models.map((m) => m.model_id);
    const modelName = (id) => S.db.models.find((m) => m.model_id === id)?.name_ko || id;
    const typeKeys = Object.keys(TYPE_META);

    /* AI별 출처 유형 (카테고리 최신 1주) */
    const citOrder = cit?.model_order || [];
    const aiRows = (citOrder.length ? citOrder : dbOrder).map((mid) => {
      const dist = {};
      let total = 0;
      for (const t of typeKeys) {
        const idx = citOrder.indexOf(mid);
        const v = cit?.types?.[t]?.responses?.[idx] || 0;
        if (v > 0) { dist[t] = v; total += v; }
      }
      return { mid, name: modelName(mid), dist, total };
    }).filter((r) => r.total > 0);
    const aiMax = Math.max(1, ...aiRows.map((r) => r.total));

    /* 전체 지수 */
    const ix = S.db.index_sources;
    const ixTypes = {};
    let ixTotal = 0;
    for (const [t, v] of Object.entries(ix?.types || {})) { ixTypes[t] = v.total; ixTotal += v.total; }
    const ixShares = {};
    for (const [t, v] of Object.entries(ixTypes)) ixShares[t] = ixTotal ? v / ixTotal : 0;
    const ixTop = (ix?.domains || []).slice(0, 6);
    const grIdx = ixTop.findIndex((d) => d.domain === "genrank.com");

    return `
    <div class="panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">${pv.scope === "brand" ? "이 브랜드를 언급한 답변은 어디를 인용했나" : "이 카테고리 답변은 어디를 인용했나"}
            <span class="pill">${pv.scope === "brand" ? "브랜드별 출처" : "카테고리 전체 기준"}</span></div>
          <p class="panel-sub">${pv.scope === "brand"
            ? `GenRank.com 엔티티 개요가 집계한 ‘이 브랜드를 언급한 AI 답변’의 인용 도메인 (${esc(pv.window)}). 상위 3개 브랜드만 제공됩니다.`
            : `이 브랜드는 브랜드별 출처 데이터가 없어 카테고리 전체 답변의 인용 도메인 (${esc(pv.window)})으로 대신 계산했어요.`}</p>
        </div>
      </div>
      ${pv.rows.length ? `
      ${stackBarHTML(pv.typeShares)}
      ${stackLegendHTML(pv.typeShares)}
      <p class="qledger"><b>공신력 출처 비중 ${pct(pv.authShare)}</b> <span>공공·언론·백과·공식</span> · 전체 지수 평균 대비 <b>${pv.ratio.toFixed(2)}배</b> <span>(평균 = 50점 환산)</span> · 실효 출처 <b>${pv.neff.toFixed(1)}곳</b> <span>1 ÷ Σ(비중²)</span> · 최다 도메인 집중 <b>${pct(pv.top1)}</b> <span>${esc(pv.topDomain)}</span></p>
      <div class="domain-list">
        ${pv.rows.slice(0, pv.scope === "brand" ? 10 : 20).map((r, i) => {
          const m = typeMeta(r.type);
          return `<div class="domain-row">
            <span class="dnum">${i + 1}</span>
            <div class="domain-main">
              <div class="domain-name">${esc(r.domain)}</div>
              <div class="domain-meta">
                <span class="type-chip" style="background:${m.color}">${esc(m.label)}</span>
                <span class="muted small">${fmtInt(r.value)}개 답변</span>
                ${r.models ? `<span class="muted small">· AI ${r.models}곳</span>` : ""}
              </div>
            </div>
            <div>
              ${r.urls && r.urls.length ? `<ul class="url-list">${r.urls.slice(0, 3).map((u) => `<li><a href="${esc(safeUrl(u.url))}" target="_blank" rel="noopener noreferrer"><span class="ut">${esc(plainTitle(u.title) || u.url)}</span></a><span class="uurl">${esc(u.url)}</span></li>`).join("")}</ul>` : `<span class="muted small">${pv.scope === "brand" ? "인용 페이지 예시는 GenRank.com에서" : "인용 페이지 정보 없음"}</span>`}
            </div>
            <div class="domain-share">${pct(r.share)}<small>${fmtInt(r.value)} / ${fmtInt(pv.total)}</small></div>
          </div>`;
        }).join("")}
      </div>
      <div class="source-note">출처: GenRank.com · ${pv.scope === "brand" ? "엔티티 개요 sources (4주)" : `<code>/categories/${esc(cat.key)}/citations</code> (${esc(cat.citations?.week_start || "")} 주간)`} · ‘공신력 출처’ = 공공 + 언론 + 참고 자료 + 공식 사이트 · ${extLink(genrankCat(cat.key), "GenRank.com에서 이 카테고리 보기")} · ${extLink(genrankEntity(ctx.slug), `${ctx.name} 브랜드 페이지`)}</div>
      ` : `<p class="muted">이 카테고리는 아직 인용 출처 데이터가 없어요.</p>`}
    </div>

    ${aiRows.length ? `
    <div class="panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">AI 6곳은 주로 어디서 인용하나</div>
          <p class="panel-sub">이 카테고리 전체 답변에서 AI별로 인용한 출처 유형의 구성이에요 (${esc(shortDate(cat.citations?.week_start))} 주간). AI마다 답변의 ‘취향’이 어떻게 다른지 볼 수 있어요.</p>
        </div>
      </div>
      <div class="ai-bars">
        ${aiRows.map((r) => `<div class="ai-bar-row">
          <span class="mname">${esc(r.name)}</span>
          <div class="ai-bar-track" title="${esc(r.name)}: ${Object.entries(r.dist).map(([t, v]) => `${typeMeta(t).label} ${v}`).join(", ")}">
            ${Object.entries(r.dist).sort((a, b) => b[1] - a[1]).map(([t, v]) => `<i style="width:${((v / r.total) * 100).toFixed(1)}%;background:${typeMeta(t).color}"></i>`).join("")}
          </div>
          <span class="mval">${fmtInt(r.total)}건</span>
        </div>`).join("")}
      </div>
      <p class="source-note">한 답변이 여러 유형의 출처를 인용하면 유형별로 각각 집계돼요. 막대 색은 위 출처 유형 범례와 같고, 출처 유형은 GenRank.com 분류 기준을 따릅니다. 출처: GenRank.com · <code>/categories/${esc(cat.key)}/citations</code> · ${extLink(genrankCat(cat.key), "GenRank.com 카테고리 페이지")}</p>
    </div>` : ""}

    <div class="panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">전체 GenRank 지수와 비교</div>
          <p class="panel-sub">${esc(weekChip(ix?.week_start))} · 전체 ${fmtInt(ix?.surfaces?.[0]?.asked)}개 질문에 대한 AI 답변의 인용 출처예요. (모든 카테고리 합산)</p>
        </div>
        ${extLink(`${SITE}/sources`, "GenRank.com 출처 페이지", "btn btn-ghost")}
      </div>
      ${stackBarHTML(ixShares)}
      ${stackLegendHTML(ixShares)}
      <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:14px">
        ${ixTop.map((d, i) => `<span class="pill"${grIdx === i ? ' style="background:var(--accent-soft);border-color:var(--accent);color:var(--accent-ink)"' : ""}>${i + 1}. ${esc(d.domain)} · ${fmtInt(d.responses)}답변 <span class="type-chip" style="background:${typeMeta(d.type).color};font-size:10px">${esc(typeMeta(d.type).label)}</span></span>`).join("")}
      </div>
      ${grIdx >= 0 ? `<div class="callout tip" style="margin-top:12px">눈여겨볼 점 — <strong>genrank.com이 전체 지수에서 인용 4위(${fmtInt(ixTop[grIdx].responses)}개 답변)</strong>예요. AI가 브랜드를 추천할 때 GenRank.com의 순위 데이터 자체를 근거로 인용하기 시작했다는 뜻이에요.</div>` : ""}
      <div class="source-note">출처: GenRank.com · <code>/sources?language=ko</code> · 유형별 합계는 한 답변이 여러 유형을 인용하면 중복 집계됩니다.</div>
    </div>`;
  }

  /* ── 탭 4: 실제 질문·답변 ─────────────────────────────── */
  function tabAnswers(cat, ctx) {
    const qs = cat.questions || [];
    const sp = cat.spotlight;
    const order = cat.surfaces.map((s) => s.model_id);
    const responses = sp ? sp.responses.slice().sort((a, b) => order.indexOf(a.model_id) - order.indexOf(b.model_id)) : [];
    const modelInfo = (mid) => cat.surfaces.find((s) => s.model_id === mid) || S.db.models.find((m) => m.model_id === mid) || { name_ko: mid, weight_pct: 0 };
    const avatar = (name) => name.replace(/[^A-Za-z가-힣]/g, "").slice(0, 2).toUpperCase();

    return `
    <div class="panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">AI에게 실제로 묻는 질문 <span class="pill">${qs.length}개</span></div>
          <p class="panel-sub">GenRank.com은 이 카테고리에서 아래 질문들을 매주 AI 6곳에 똑같이 묻습니다. 질문을 누르면 GenRank.com의 질문 페이지로 이동해요.</p>
        </div>
      </div>
      <div class="q-list">
        ${qs.map((q) => `<div class="q-item">
          <span class="qmark" aria-hidden="true">Q</span>
          <a href="${esc(genrankQuestion(q.slug))}" target="_blank" rel="noopener noreferrer">${esc(q.text)} <span aria-hidden="true">↗</span></a>
          <span class="qmeta">${q.weeks_measured ? `${q.weeks_measured}주 측정` : ""}</span>
        </div>`).join("")}
      </div>
      <div class="source-note">출처: GenRank.com · <code>/categories/${esc(cat.key)}/questions</code> · ${extLink(genrankCat(cat.key), "GenRank.com 카테고리 페이지")}</div>
    </div>

    ${sp ? `
    <div class="panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">실제 답변 엿보기 — 같은 질문에 AI 6곳은 뭐라고 답했나</div>
          <p class="panel-sub">${esc(shortDate(sp.week_start))} 주간 측정한 답변 원문 중 일부를 발췌했어요. 답변은 매주 새로 측정되며, 인용 목록은 GenRank가 수집한 일부예요.</p>
        </div>
        <span class="pill pill-accent">대표 질문</span>
      </div>
      <p class="spotlight-q">“${esc(sp.text)}”</p>
      <div class="answer-grid" style="margin-top:14px">
        ${responses.map((r) => {
          const mi = modelInfo(r.model_id);
          const hit = r.entities.find((e) => e.slug === ctx.slug || e.name === ctx.name);
          const long = (r.excerpt || "").length > 260;
          return `<article class="answer-card${hit ? " mentions-brand" : ""}">
            <div class="answer-head">
              <span class="avatar" aria-hidden="true">${esc(avatar(mi.name_ko))}</span>
              <div><b>${esc(mi.name_ko)}</b><div class="answer-sub">가중치 ${mi.weight_pct}% · ${r.status === "ok" ? "답변 있음" : r.status === "empty" ? "답변 없음" : "측정 실패"}</div></div>
              ${hit ? `<span class="badge">이 브랜드 ${hit.rank != null ? hit.rank + "위로 " : ""}언급</span>` : `<span class="badge" style="background:var(--paper-2);color:var(--ink-3)">이 브랜드 미언급</span>`}
            </div>
            <div>
              <div class="panel-sub" style="margin-bottom:4px">답변에 등장한 브랜드 ${r.entities.length}개</div>
              <div class="entity-chips">
                ${r.entities.slice(0, 8).map((e) => `<a class="ent-chip${e.slug === ctx.slug ? " hit" : ""}" href="${esc(genrankEntity(e.slug))}" target="_blank" rel="noopener noreferrer">${esc(e.name)}${e.rank != null ? `<span class="r">${e.rank}위</span>` : ""}</a>`).join("")}
              </div>
            </div>
            ${r.citations.length ? `<div>
              <div class="panel-sub" style="margin-bottom:4px">인용한 출처 ${r.citations.length}개</div>
              <ul class="cite-list">
                ${r.citations.slice(0, 4).map((c) => `<li><a href="${esc(safeUrl(c.url))}" target="_blank" rel="noopener noreferrer">${esc(c.title || c.url)}</a> <span class="cdom">${esc(c.domain || "")}</span></li>`).join("")}
                ${r.citations.length > 4 ? `<li><details><summary class="small muted" style="cursor:pointer">인용 ${r.citations.length - 4}개 더 보기</summary>${r.citations.slice(4).map((c) => `<div><a href="${esc(safeUrl(c.url))}" target="_blank" rel="noopener noreferrer">${esc(c.title || c.url)}</a> <span class="cdom">${esc(c.domain || "")}</span></div>`).join("")}</details></li>` : ""}
              </ul>
            </div>` : ""}
            <div>
              <div class="panel-sub" style="margin-bottom:4px">답변 발췌</div>
              ${r.excerpt ? `<div class="excerpt${long ? " clamp" : ""}">${esc(r.excerpt)}</div>${long ? `<button type="button" class="expand-btn" data-expand>답변 더 보기</button>` : ""}` : `<span class="muted small">답변 원문이 비어 있어요.</span>`}
            </div>
          </article>`;
        }).join("")}
      </div>
      <div class="source-note">출처: GenRank.com · <code>/questions/${esc(sp.slug)}/results</code> · 질문 페이지: ${extLink(genrankQuestion(sp.slug), esc(sp.text), "")} · ${extLink(genrankCat(cat.key), "카테고리 전체 순위")}</div>
    </div>` : ""}`;
  }

  /* ── 탭 5: 4주 안정성 ─────────────────────────────────── */
  function tabStability(cat, ctx, rows) {
    const h = cat.history;
    if (!h) return `<div class="panel"><p class="muted">이 카테고리는 순위 이력 데이터가 없어요.</p></div>`;
    const si = ctx.stabilityInfo;
    const topSlugs = rows.slice(0, 4).map((r) => r.slug);
    const seriesSlugs = Array.from(new Set([ctx.slug, ...topSlugs])).slice(0, 4);
    const palette = ["#c8472b", "#3b6ea5", "#7c5cbf", "#d48a2a"];
    const colorOf = (slug) => palette[seriesSlugs.indexOf(slug) % palette.length];

    /* SVG 차트 */
    const W = 760, H = 300, padL = 52, padR = 30, padT = 26, padB = 44, xPad = 18;
    const weeks = h.weeks;
    const versions = h.versions || [];
    const latestMajor = si.latestMajor;
    const compIdx = weeks.map((_, i) => i).filter((i) => majorVer(versions[i]) === latestMajor);
    const firstComp = compIdx[0] ?? 0;
    const allRanks = seriesSlugs.flatMap((s) => compIdx.map((i) => (h.ranks[s]?.[i] ?? (h.top + 1))));
    const maxRank = Math.max(6, Math.min(20, Math.min(20, Math.max(...allRanks, 1)) + 1));
    const xOf = (i) => padL + xPad + (weeks.length > 1 ? (i / (weeks.length - 1)) * (W - padL - padR - xPad * 2) : 0);
    const yOf = (r) => padT + ((clamp(r, 1, maxRank) - 1) / (maxRank - 1)) * (H - padT - padB);

    const yTicks = Array.from(new Set([1, Math.ceil(maxRank / 2), maxRank].filter((v) => v <= maxRank)));
    const boundaryX = firstComp > 0 ? (xOf(firstComp - 1) + xOf(firstComp)) / 2 : null;

    const lines = seriesSlugs.map((slug) => {
      const name = rows.find((r) => r.slug === slug)?.name || (cat.brands[slug]?.name) || slug;
      const pts = compIdx.map((i) => {
        const r = h.ranks[slug]?.[i] ?? (h.top + 1);
        return { i, r, est: h.ranks[slug]?.[i] == null, x: xOf(i), y: yOf(r) };
      });
      const d = pts.map((p, k) => `${k === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
      return { slug, name, pts, d, color: colorOf(slug), isA: slug === ctx.slug };
    });

    const chart = `<div class="chart-card">
      <svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(ctx.name)}의 최근 4주 순위 흐름 차트">
        ${firstComp > 0 ? `<rect x="${padL - 16}" y="${padT - 10}" width="${Math.max(0, boundaryX - padL + 16)}" height="${H - padT - padB + 20}" fill="rgba(163,154,137,0.13)" rx="8"></rect>
          <text x="${padL - 6}" y="${padT + 2}" font-size="11" fill="#877c6b" font-weight="700">방법론 v${esc(versions[0])} · 비교 제외</text>` : ""}
        ${boundaryX != null ? `<line x1="${boundaryX}" y1="${padT - 14}" x2="${boundaryX}" y2="${H - padB + 6}" stroke="#cdbfa6" stroke-dasharray="4 4"></line>` : ""}
        ${yTicks.map((t) => `<line x1="${padL}" y1="${yOf(t)}" x2="${W - padR}" y2="${yOf(t)}" stroke="#e3d8c5" stroke-width="1"></line>
          <text x="${padL - 8}" y="${yOf(t) + 4}" text-anchor="end" font-size="11" fill="#877c6b">${t}위</text>`).join("")}
        ${weeks.map((w, i) => `<text x="${xOf(i)}" y="${H - padB + 20}" text-anchor="middle" font-size="11.5" fill="${compIdx.includes(i) ? "#584f41" : "#a39a89"}" font-weight="700">${shortDate(w)}</text>
          <text x="${xOf(i)}" y="${H - padB + 34}" text-anchor="middle" font-size="10" fill="#a39a89">${weekNo(w)}주 · v${esc(versions[i] || "")}</text>`).join("")}
        ${lines.map((l) => `<path d="${l.d}" fill="none" stroke="${l.color}" stroke-width="${l.isA ? 3.4 : 2}" stroke-linecap="round" stroke-linejoin="round" ${l.isA ? "" : 'stroke-dasharray="5 5" opacity="0.85"'}></path>`).join("")}
        ${lines.map((l) => l.pts.map((p) => `<g><circle cx="${p.x}" cy="${p.y}" r="${l.isA ? 6 : 4.5}" fill="#fffdf8" stroke="${l.color}" stroke-width="${l.isA ? 3 : 2}"></circle>
          <text x="${p.x}" y="${p.y - 11}" text-anchor="middle" font-size="11.5" font-weight="800" fill="${l.color}">${p.est ? "권외" : p.r + "위"}</text>
          <title>${esc(l.name)} · ${esc(weeks[p.i])} · ${p.est ? `${h.top}위 밖` : `${p.r}위`}</title></g>`).join("")).join("")}
        ${boundaryX != null ? `<text x="${boundaryX + 8}" y="${H - padB + 34}" font-size="10" fill="#877c6b">← 비교 가능 →</text>` : ""}
      </svg>
      <div class="chart-legend">
        ${lines.map((l) => `<span><span class="dot" style="background:${l.color}"></span>${esc(l.name)}${l.isA ? " (검증 중)" : ""}</span>`).join("")}
      </div>
    </div>`;

    const rankTable = si.seq.length ? `
      <table class="history-table">
        <thead><tr><th>에디션 (주간)</th><th>방법론</th><th>${esc(ctx.name)} 순위</th><th>점수</th><th>전주 대비</th></tr></thead>
        <tbody>
          ${h.weeks.map((w, i) => {
            const isComp = majorVer(versions[i]) === latestMajor;
            const rank = h.ranks[ctx.slug]?.[i];
            const sc = h.scores[ctx.slug]?.[i];
            const pos = si.seq.findIndex((p) => p.index === i);
            let chg = '<span class="muted">–</span>';
            if (isComp && pos > 0) {
              const prev = si.seq[pos - 1].est;
              const cur = rank ?? h.top + 1;
              const d = prev - cur;
              chg = d > 0 ? `<span class="delta-up">▲ ${d}</span>` : d < 0 ? `<span class="delta-down">▼ ${Math.abs(d)}</span>` : `<span class="muted">변동 없음</span>`;
            }
            return `<tr>
              <td>${esc(koDate(w))} <span class="muted small">(${weekNo(w)}주)</span></td>
              <td>v${esc(versions[i] || "")}${isComp ? "" : ' <span class="break">· 비교 제외</span>'}</td>
              <td class="num">${!isComp ? '<span class="muted">—</span>' : rank == null ? `<span class="muted">${h.top}위 밖</span>` : `<span class="rank-badge">${rank}위</span>`}</td>
              <td class="num">${!isComp || sc == null ? '<span class="muted">—</span>' : esc(sc)}</td>
              <td>${!isComp ? '<span class="muted small">방법론 변경</span>' : chg}</td>
            </tr>`;
          }).join("")}
        </tbody>
      </table>` : "";

    return `
    <div class="panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">최근 4주 순위 흐름</div>
          <p class="panel-sub">위로 갈수록 상위 순위예요. 실선은 지금 검증 중인 브랜드, 점선은 카테고리 상위 3개 브랜드입니다. 회색 영역은 대형 방법론 버전이 달라 직접 비교하지 않는 주예요.</p>
        </div>
        <span class="source-seal">출처: GenRank.com</span>
      </div>
      ${chart}
      <div class="callout ${ctx.stability != null && ctx.stability >= 85 ? "ok" : "warn"}" style="margin-top:12px">
        ${ctx.stability != null
          ? `<strong>${si.comparableWeeks}주 비교 결과</strong> — 평균 순위 변동은 <b>${si.meanChange.toFixed(1)}계단</b>, 안정성 점수는 <b>${round(ctx.stability)}점</b>이에요.${si.streak >= 2 ? ` 최근 <b>${si.streak}주 연속 1위</b>를 지키고 있어요.` : ""}`
          : `<strong>안정성을 계산할 수 없어요</strong> — 같은 방법론 버전으로 비교 가능한 주가 2주 미만이에요. 종합 점수는 나머지 신호로 가중치를 재분배했습니다.`}
        ${si.excluded.length ? `<br><span class="small muted">비교 제외: ${si.excluded.map((e) => `${esc(koDate(e.week))} (v${esc(e.version)})`).join(", ")} — GenRank.com 안내상 대형 방법론 버전이 다른 순위는 직접 비교할 수 없어요. 현재 방법론 v${esc(versions[versions.length - 1])}.</span>` : ""}
      </div>
    </div>
    <div class="panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">주간 순위표 — ${esc(ctx.name)}</div>
          <p class="panel-sub">GenRank.com 주간 에디션 기준. ‘${h.top}위 밖’은 집계한 상위 ${h.top}개 브랜드에 들지 못한 주예요 (안정성 계산에서는 ${h.top + 1}위로 간주).</p>
        </div>
      </div>
      <div style="overflow-x:auto">${rankTable}</div>
      <div class="source-note">출처: GenRank.com · <code>/categories/${esc(cat.key)}/history?weeks=4&amp;top=${h.top}</code> · ${extLink(genrankCat(cat.key), "GenRank.com에서 이 카테고리 순위 이력 보기")}</div>
    </div>`;
  }

  /* ── 외부 카테고리(스냅샷 외) ──────────────────────────── */
  function renderExt(key) {
    const c = S.db.category_index.find((x) => x.key === key);
    if (!c) {
      return `<div class="ext-card"><h1>카테고리를 찾을 수 없어요</h1><p class="muted" style="margin:10px 0 16px">요청한 카테고리 키 “${esc(key)}”가 GenRank.com 한국 지수에 없어요.</p><a class="btn btn-primary" href="#/">홈으로 돌아가기</a></div>`;
    }
    const levelTxt = c.level === 1 ? "분야" : c.level === 2 ? "카테고리" : "세부 카테고리";
    return `
    <nav class="crumbs"><a href="#/">홈</a><span class="sep">/</span><span class="cur">${esc(c.name)}</span></nav>
    <section class="ext-card">
      <span class="eyebrow">GenRank.com 카테고리 미리보기 · ${levelTxt}</span>
      <h1>${esc(c.name)}</h1>
      <p class="muted" style="margin-top:8px">질문 ${c.questions}개 · 브랜드 ${fmtInt(c.brands)}개가 GenRank.com에 등록돼 있어요.</p>
      ${c.leaders?.length ? `
        <div class="panel-sub" style="margin-top:18px">현재 GenRank.com 상위 3개 브랜드</div>
        <div class="ext-leaders">
          ${c.leaders.map((l, i) => `<a class="ext-leader" href="${esc(genrankEntity(l.slug))}" target="_blank" rel="noopener noreferrer"><span class="rk">${i + 1}</span><b>${esc(l.name)}</b></a>`).join("")}
        </div>` : ""}
      <div class="callout warn" style="margin:16px 0">
        이 카테고리는 이 앱의 심층 스냅샷(소비 생활 밀착 ${S.db.meta.categories_included}개 카테고리)에 포함되지 않았어요. 대신 GenRank.com에서 이 카테고리의 전체 순위·질문·답변을 바로 확인할 수 있어요.
      </div>
      <div class="verdict-links">
        ${extLink(genrankCat(c.key), "GenRank.com에서 전체 순위 보기", "btn btn-primary")}
        <a class="btn btn-ghost" href="#/">심층 리포트가 있는 카테고리 보기</a>
      </div>
      <div class="source-note">출처: GenRank.com · 카테고리 목록 API의 리더 정보</div>
    </section>`;
  }

  /* ── 검색 ─────────────────────────────────────────────── */
  function searchAll(qRaw) {
    const q = qRaw.trim().toLowerCase();
    if (!q) return null;
    const cats = curatedCats();
    const catHits = cats.filter((c) => c.name.toLowerCase().includes(q) || c.key.toLowerCase().includes(q) || (c.tagline || "").toLowerCase().includes(q)).slice(0, 5);
    const brandHits = [];
    for (const cat of cats) {
      for (const r of sortedMatrix(cat)) {
        if (r.name.toLowerCase().includes(q) || r.slug.toLowerCase().includes(q)) {
          brandHits.push({ cat, r });
        }
      }
    }
    brandHits.sort((a, b) => (a.r.rank ?? 99) - (b.r.rank ?? 99));
    const seen = new Set();
    const brands = brandHits.filter((b) => { const k = b.cat.key + "|" + b.r.slug; if (seen.has(k)) return false; seen.add(k); return true; }).slice(0, 7);
    const idxHits = S.db.category_index.filter((c) => !S.db.categories[c.key] && (c.name.toLowerCase().includes(q) || c.key.toLowerCase().includes(q))).slice(0, 5);
    return { catHits, brands, idxHits };
  }

  function renderSearchResults() {
    const box = document.getElementById("search-results");
    if (!box) return;
    const listEl = document.getElementById("search-result-list");
    const emptyEl = document.getElementById("empty-state");
    const res = searchAll(S.search);
    if (!res) {
      box.hidden = true;
      if (listEl) listEl.innerHTML = "";
      if (emptyEl) emptyEl.hidden = true;
      return;
    }
    const { catHits, brands, idxHits } = res;
    const isEmpty = !catHits.length && !brands.length && !idxHits.length;
    box.hidden = false;
    if (emptyEl) {
      emptyEl.hidden = !isEmpty;
      const q = document.getElementById("empty-query");
      if (q) q.textContent = S.search;
    }
    if (isEmpty) {
      if (listEl) listEl.innerHTML = "";
      return;
    }
    const group = (title, items) => items.length ? `<div class="search-result-group"><h5>${title}</h5>${items.join("")}</div>` : "";
    const catItem = (c) => `<div class="search-item cat-item">
        <button type="button" class="search-main" data-nav="#/c/${encodeURIComponent(c.key)}"><span class="si-idx">${esc(groupName(c.group))}</span><span class="si-main">${esc(c.name)}</span><span class="si-sub">심층 리포트</span></button>
        <a class="search-gr" href="${esc(genrankCat(c.key))}" target="_blank" rel="noopener noreferrer" aria-label="${esc(c.name)} GenRank.com 카테고리">GenRank <span aria-hidden="true">↗</span></a>
      </div>`;
    const brandItem = ({ cat, r }) => {
      const key = trayKey(cat.key, r.slug);
      const inTray = S.tray.includes(key);
      return `<div class="search-item brand-item">
        <button type="button" class="search-main" data-nav="#/c/${encodeURIComponent(cat.key)}/${encodeURIComponent(r.slug)}/summary">
          <span class="si-main">${esc(r.name)}</span><span class="si-sub">${esc(cat.name)} · ${r.rank}위</span>
        </button>
        <a class="search-gr" href="${esc(genrankEntity(r.slug))}" target="_blank" rel="noopener noreferrer" aria-label="${esc(r.name)} GenRank.com 브랜드 페이지">GenRank <span aria-hidden="true">↗</span></a>
        <button type="button" class="search-tray-btn${inTray ? " is-in" : ""}" data-tray-toggle="${esc(key)}" aria-pressed="${inTray}" aria-label="${esc(r.name)} 관심 브랜드 저장">${inTray ? "저장됨" : "+ 저장"}</button>
      </div>`;
    };
    const idxItem = (c) => `<div class="search-item cat-item">
        <button type="button" class="search-main" data-nav="#/ext/${encodeURIComponent(c.key)}"><span class="si-idx">전체</span><span class="si-main">${esc(c.name)}</span><span class="si-sub">질문 ${c.questions} · 브랜드 ${fmtInt(c.brands)}</span></button>
        <a class="search-gr" href="${esc(genrankCat(c.key))}" target="_blank" rel="noopener noreferrer" aria-label="${esc(c.name)} GenRank.com 카테고리">GenRank <span aria-hidden="true">↗</span></a>
      </div>`;
    if (!listEl) { box.innerHTML = [group("심층 검증 카테고리", catHits.map(catItem)), group("브랜드 (심층 스냅샷)", brands.map(brandItem)), group("전체 카테고리 (GenRank.com 연결)", idxHits.map(idxItem))].join(""); return; }
    listEl.innerHTML = [
      group("심층 검증 카테고리", catHits.map(catItem)),
      group("브랜드 (심층 스냅샷)", brands.map(brandItem)),
      group("전체 카테고리 (GenRank.com 연결)", idxHits.map(idxItem)),
    ].join("");
  }

  function setSearch(q, focus = true) {
    S.search = q;
    const input = document.getElementById("search-input");
    if (input) { input.value = q; if (focus) input.focus(); }
    renderSearchResults();
  }

  function handleCopy(el) {
    const kind = el.dataset.copy;
    if (kind === "summary") {
      const cat = catByKey(el.dataset.copyCat);
      const ctx = cat ? computeScore(cat, el.dataset.copySlug) : null;
      if (ctx) copyText(summaryLine(ctx), "한 줄 요약을 복사했어요.");
      return;
    }
    if (kind === "compare-link") {
      if (!S.tray.length) return;
      copyText(compareShareUrl(), "공유 링크를 복사했어요. 붙여넣으면 같은 비교 표가 열려요.");
      return;
    }
    if (kind === "compare-summary") {
      const ctxs = S.tray.map(trayEntry).filter(Boolean).map((e) => computeScore(e.cat, e.slug)).filter(Boolean);
      if (ctxs.length) copyText(compareSummaryText(ctxs.slice().sort((a, b) => b.total - a.total)), "비교 결과 한 줄 요약을 복사했어요.");
      return;
    }
    if (kind === "example-link") {
      copyText(`${rootUrl()}?compare=${EXAMPLE_COMPARE.map(([k, s]) => encodeURIComponent(trayKey(k, s))).join(",")}`, "예시 비교 링크를 복사했어요.");
      return;
    }
  }

  /* ── 이벤트 ───────────────────────────────────────────── */
  function bindAfterRender() {
    fieldHydrate();
    const input = document.getElementById("allcats-input");
    if (input) {
      input.addEventListener("input", () => {
        S.catQuery = input.value;
        const list = document.getElementById("allcats-list");
        if (list) list.innerHTML = allCatsListHTML();
      });
    }
    restoreFactchecks();
  }

  function bindGlobalOnce() {
    document.addEventListener("click", (e) => {
      /* ── v8 현장 판독 북마클릿 · AI 질문 세탁기 ─────────── */
      if (e.target.closest("#bm-copy")) {
        e.preventDefault();
        const code = (typeof window !== "undefined" && window.__GENRANK_BOOKMARKLET__) || "";
        if (code) copyText(code, "북마클릿 코드를 복사했어요. 새 북마크의 주소(URL)에 붙여넣거나 북마크바로 끌어다 놓으세요.");
        else toast("북마클릿 코드를 불러오지 못했어요. 새로고침 후 다시 시도해 주세요.");
        return;
      }
      const fsSampleBtn = e.target.closest("[data-fs-sample]");
      if (fsSampleBtn) {
        e.preventDefault();
        S.fsSample = fsSampleBtn.dataset.fsSample;
        S.fsCustom = null;
        document.querySelectorAll("[data-fs-sample]").forEach((b) => { const on = b === fsSampleBtn; b.classList.toggle("is-active", on); b.setAttribute("aria-pressed", on ? "true" : "false"); });
        fieldRefreshSim();
        return;
      }
      if (e.target.closest("#fs-bm-run")) {
        e.preventDefault();
        fieldRefreshSim({ log: true });
        toast("북마클릿을 실행했어요 — 이 페이지 판독 배지를 기록에 남겼습니다.");
        return;
      }
      if (e.target.closest("#fs-paste-go")) { e.preventDefault(); fieldRunPaste(); return; }
      const lqSample = e.target.closest("[data-lq-sample]");
      if (lqSample) {
        e.preventDefault();
        const inp = document.getElementById("lq-input");
        if (inp) inp.value = lqSample.dataset.lqSample;
        S.lqQuestion = lqSample.dataset.lqSample;
        fieldRefreshLaunder(true);
        return;
      }
      if (e.target.closest("#lq-go") || e.target.closest("#lq-run")) { e.preventDefault(); fieldRefreshLaunder(true); return; }
      if (e.target.closest("#lq-copy")) { e.preventDefault(); fieldCopyLaunderPrompt(); return; }
      if (e.target.closest("#field-ics")) { e.preventDefault(); fieldIcs(); return; }
      if (e.target.closest("#field-log-clear") || e.target.closest("#lq-history-clear")) {
        e.preventDefault();
        try { localStorage.removeItem(FIELD_SCANS_KEY); localStorage.removeItem(FIELD_PROMPTS_KEY); } catch { /* ignore */ }
        fieldRefreshLog();
        toast("판독·세탁 기록을 지웠어요.");
        return;
      }
      /* ── v7 AI 광고세 연말정산 영수증 ───────────────────── */
      const rcAiBtn = e.target.closest("[data-rc-ai]");
      if (rcAiBtn) { e.preventDefault(); rcToggleAi(Number(rcAiBtn.dataset.rcAi)); return; }
      const rcSpendBtn = e.target.closest("[data-rc-spend]");
      if (rcSpendBtn) { e.preventDefault(); rcSetSpend(Number(rcSpendBtn.dataset.rcSpend)); return; }
      const rcCatBtn = e.target.closest("[data-rc-cat]");
      if (rcCatBtn) { e.preventDefault(); rcToggleCat(Number(rcCatBtn.dataset.rcCat)); return; }
      const rcTrustBtn = e.target.closest("[data-rc-trust]");
      if (rcTrustBtn) { e.preventDefault(); rcSetTrust(Number(rcTrustBtn.dataset.rcTrust)); return; }
      if (e.target.closest("#rc-spend-apply")) { e.preventDefault(); rcApplyCustomSpend(); return; }
      if (e.target.closest("#rc-go")) { e.preventDefault(); rcGo(); return; }
      if (e.target.closest("#rc-reset")) {
        e.preventDefault(); S.receipt = rcDefault(); S.receiptShared = false; rcCleanUrl(); rcRefresh();
        toast("기본 조건으로 되돌렸어요."); return;
      }
      if (e.target.closest("[data-rc-own]")) {
        e.preventDefault(); S.receipt = rcDefault(); S.receiptShared = false; rcCleanUrl(); rcRefresh();
        document.getElementById("rc-form")?.scrollIntoView({ behavior: "smooth", block: "start" });
        toast("내 조건을 골라 영수증을 다시 발행해 보세요."); return;
      }
      if (e.target.closest("#rc-txt-download")) { e.preventDefault(); rcDownloadTxt(); return; }
      if (e.target.closest("#rc-txt-copy")) { e.preventDefault(); rcCopyTxt(); return; }
      if (e.target.closest("#rc-share")) { e.preventDefault(); rcShare(); return; }
      if (e.target.closest("#rc-ics-monthly")) { e.preventDefault(); rcDownloadIcs("monthly"); return; }
      if (e.target.closest("#rc-ics-quarterly")) { e.preventDefault(); rcDownloadIcs("quarterly"); return; }
      /* ── v6 주간 챌린지 · 내 AI · 30초 복붙 자가진단 ───────── */
      const quizModeBtn = e.target.closest("[data-quiz-set-mode]");
      if (quizModeBtn) {
        e.preventDefault();
        quizReset(null, quizModeBtn.dataset.quizSetMode === "practice" ? "practice" : "weekly");
        refreshQuiz({ scroll: true });
        return;
      }
      const myAiBtn = e.target.closest("[data-myai]");
      if (myAiBtn) {
        e.preventDefault();
        const rec = quizReadRecord();
        rec.model = rec.model === myAiBtn.dataset.myai ? null : myAiBtn.dataset.myai;
        quizWriteRecord(rec);
        refreshMyAi();
        toast(rec.model ? `${myAiBtn.textContent.trim()} — 편향 면역 프로필을 갱신했어요.` : "내 AI 선택을 해제했어요.");
        return;
      }
      const myAiCopy = e.target.closest("[data-copy-myai-prompt]");
      if (myAiCopy) {
        e.preventDefault();
        const txt = myAiCopy.closest(".ap-prompt")?.querySelector(".prompt-text")?.textContent || "";
        copyText(txt, "가드 프롬프트를 복사했어요. AI에게 보내기 전에 붙여넣어 보세요.");
        return;
      }
      if (e.target.closest("[data-weekly-ics]")) {
        e.preventDefault();
        const next = quizAddDays(quizWeekStart(), 7);
        downloadIcs(`genrank-weekly-challenge-${next}.ics`, icsForWeekly(quizWeekStart()));
        toast(`다음 주 챌린지 알림(.ics)을 내려받았어요 — ${koDate(next)} 09:00 KST`);
        return;
      }
      const roundPromptBtn = e.target.closest("[data-round-prompt-copy]");
      if (roundPromptBtn) {
        e.preventDefault();
        const td = quizTypeDef(roundPromptBtn.dataset.roundPromptCopy);
        copyText(td.prompt || "", "이 함정 유형의 역질문 프롬프트를 복사했어요.");
        return;
      }
      if (e.target.closest("#paste-go")) {
        e.preventDefault();
        runPasteCheck();
        const out = document.getElementById("paste-result");
        if (out && out.innerHTML) out.scrollIntoView({ behavior: "smooth", block: "nearest" });
        return;
      }
      if (e.target.closest("#paste-sample") || e.target.closest("[data-paste-example]")) {
        e.preventDefault();
        const input = document.getElementById("paste-input");
        if (input) input.value = DIAGNOSE_SAMPLE;
        runPasteCheck();
        return;
      }
      if (e.target.closest("#paste-clear")) {
        e.preventDefault();
        const input = document.getElementById("paste-input");
        if (input) { input.value = ""; input.focus(); }
        const out = document.getElementById("paste-result");
        if (out) out.innerHTML = "";
        return;
      }
      if (e.target.closest("[data-paste-copy-prompt]")) {
        e.preventDefault();
        const txt = document.getElementById("paste-prompt-text")?.textContent || "";
        copyText(txt, "이 답변에 다시 물어볼 역질문을 복사했어요. AI에게 그대로 붙여넣어 보세요.");
        return;
      }
      /* ── v5 퀴즈 게임 ─────────────────────────────── */
      const quizGo = e.target.closest("[data-quiz-goto-field]");
      if (quizGo) {
        e.preventDefault();
        quizReset(quizGo.dataset.quizGotoField || "all", "weekly");
        if (location.hash === "#quiz") render();
        else location.hash = "#quiz";
        return;
      }
      const quizFieldBtn = e.target.closest("[data-quiz-field]");
      if (quizFieldBtn) {
        e.preventDefault();
        quizReset(quizFieldBtn.dataset.quizField);
        refreshQuiz({ scroll: true });
        return;
      }
      const quizOpt = e.target.closest("[data-quiz-option]");
      if (quizOpt && !quizOpt.disabled && !quizOpt.closest("[data-quiz-static]")) { e.preventDefault(); quizAnswer(quizOpt.dataset.quizOption); return; }
      if (e.target.closest("[data-quiz-next]")) { e.preventDefault(); quizNext(); return; }
      if (e.target.closest("[data-quiz-restart]")) { e.preventDefault(); quizReset(null); refreshQuiz({ scroll: true }); return; }
      if (e.target.closest("[data-quiz-copy-prompt]")) {
        e.preventDefault();
        const el = document.getElementById("quiz-prompt-text");
        copyText(el?.textContent || "", "역질문 프롬프트를 복사했어요. AI에게 그대로 붙여넣어 보세요.");
        return;
      }
      if (e.target.closest("[data-quiz-share-link]")) {
        e.preventDefault();
        const m = quizResultModel(QUIZ.picks, QUIZ.score, QUIZ.maxStreak, QUIZ.field);
        copyText(quizShareUrl(m), "내 등급 카드 링크를 복사했어요. 친구에게 보내 보세요.");
        return;
      }
      if (e.target.closest("[data-quiz-share-native]")) {
        e.preventDefault();
        const m = quizResultModel(QUIZ.picks, QUIZ.score, QUIZ.maxStreak, QUIZ.field);
        shareOrCopy(quizShareText(m, quizShareUrl(m)), "공유 링크를 복사했어요.");
        return;
      }
      if (e.target.closest("[data-quiz-share-start]")) {
        e.preventDefault();
        const f = QUIZ.shared?.field?.id || "all";
        quizReset(f);
        QUIZ.shared = null;
        try {
          const cleanSearch = location.search.replace(/([?&])result=[^&]*/g, "$1").replace(/[?&]+$/, "").replace(/^&/, "?");
          history.replaceState(null, "", location.pathname + cleanSearch + "#quiz");
        } catch { /* ignore */ }
        render();
        requestAnimationFrame(() => document.getElementById("quiz")?.scrollIntoView({ behavior: "smooth", block: "start" }));
        return;
      }
      if (e.target.closest("#check-edition-btn")) { e.preventDefault(); runEditionCheck({ manual: true }); return; }
      if (e.target.closest("#retry-load")) { e.preventDefault(); loadData(); return; }
      if (e.target.closest("#slow-retry")) { e.preventDefault(); hideSlowNotice(); loadData(); return; }
      const icsBtn = e.target.closest("[data-ics]");
      if (icsBtn) {
        e.preventDefault();
        const cat = catByKey(icsBtn.dataset.icsCat);
        const ctx = cat ? computeScore(cat, icsBtn.dataset.icsSlug) : null;
        if (ctx) {
          const ready = expectedReadyDate(S.db.meta.week_start);
          downloadIcs(icsFileName(ctx, ready), icsForBrand(cat, ctx));
          toast(`다음 주 재확인 일정(.ics)을 내려받았어요 — ${koDate(ready)} 09:00 KST`);
        }
        return;
      }
      const shareBtn = e.target.closest("[data-share-summary]");
      if (shareBtn) {
        e.preventDefault();
        const cat = catByKey(shareBtn.dataset.fcCat);
        const ctx = cat ? computeScore(cat, shareBtn.dataset.fcSlug) : null;
        if (ctx) shareOrCopy(shareSummaryText(cat, ctx), "검증 요약을 복사했어요.");
        return;
      }
      const trayBtn = e.target.closest("[data-tray-toggle]");
      if (trayBtn) { e.preventDefault(); toggleTray(trayBtn.dataset.trayToggle); return; }
      const trayRm = e.target.closest("[data-tray-remove]");
      if (trayRm) { e.preventDefault(); toggleTray(trayRm.dataset.trayRemove); return; }
      if (e.target.closest("[data-tray-clear]")) { e.preventDefault(); clearTray(); return; }
      if (e.target.closest("[data-tray-save-shared]")) {
        e.preventDefault(); S.trayShared = false; writeTrayStorage(); toast("내 보관함에 저장했어요.");
        const y = window.scrollY; render(); window.scrollTo(0, y); return;
      }
      const copyBtn = e.target.closest("[data-copy]");
      if (copyBtn) { e.preventDefault(); handleCopy(copyBtn); return; }
      const sugBtn = e.target.closest("[data-search-suggest]");
      if (sugBtn) { e.preventDefault(); setSearch(sugBtn.dataset.searchSuggest); return; }
      if (e.target.closest("[data-search-reset]")) { e.preventDefault(); setSearch(""); return; }
      const navEl = e.target.closest("[data-nav]");
      if (navEl) {
        e.preventDefault();
        location.hash = navEl.dataset.nav;
        S.search = "";
        return;
      }
      const grp = e.target.closest("[data-group]");
      if (grp) {
        S.group = grp.dataset.group;
        const y = window.scrollY;
        document.getElementById("app").innerHTML = renderHome();
        bindAfterRender();
        window.scrollTo(0, y);
        return;
      }
      const row = e.target.closest("tr[data-href]");
      if (row && !e.target.closest("a")) {
        location.hash = row.dataset.href;
        return;
      }
      const exp = e.target.closest("[data-expand]");
      if (exp) {
        const card = exp.closest(".answer-card");
        const ex = card?.querySelector(".excerpt");
        if (ex) {
          const clamped = ex.classList.toggle("clamp");
          exp.textContent = clamped ? "답변 더 보기" : "접기";
        }
        return;
      }
      /* 검색 바깥을 누르면 드롭다운 닫기 */
      if (!e.target.closest("#search-wrap")) {
        const box = document.getElementById("search-results");
        if (box) box.hidden = true;
      }
    });

    document.addEventListener("input", (e) => {
      if (e.target.id === "search-input") {
        S.search = e.target.value;
        renderSearchResults();
      }
      if (e.target.id === "lq-input") {
        S.lqQuestion = e.target.value;
        fieldRefreshLaunder(false);
      }
    });

    document.addEventListener("keydown", (e) => {
      if (e.target.id === "lq-input" && e.key === "Enter") { e.preventDefault(); fieldRefreshLaunder(true); return; }
      if (e.target.id === "fs-paste-input" && e.key === "Enter") { e.preventDefault(); fieldRunPaste(); return; }
      if (e.target.id === "rc-spend-custom" && e.key === "Enter") {
        e.preventDefault(); rcApplyCustomSpend(); return;
      }
      if (e.target.id === "search-input") {
        if (e.key === "Enter") {
          e.preventDefault();
          const first = document.querySelector("#search-results [data-nav]");
          if (first) first.click();
        } else if (e.key === "Escape") {
          const box = document.getElementById("search-results");
          if (box) box.hidden = true;
        }
        return;
      }
      const heatRow = e.target.closest && e.target.closest("tr[data-href]");
      if (heatRow && (e.key === "Enter" || e.key === " ")) {
        e.preventDefault();
        location.hash = heatRow.dataset.href;
      }
    });

    document.addEventListener("click", (e) => {
      if (e.target.id === "search-go") {
        const first = document.querySelector("#search-results [data-nav]");
        if (first) first.click();
      }
    });

    document.addEventListener("change", (e) => {
      if (e.target.id === "rc-spend-custom") {
        rcApplyCustomSpend(); return;
      }
      if (e.target.id === "compare-b") {
        S.compareB = e.target.value;
        render();
      }
      const fcCheck = e.target.closest && e.target.closest("[data-fc-check]");
      if (fcCheck) {
        const panel = fcCheck.closest("[data-factcheck]");
        syncFactcheck(panel);
        const n = panel ? panel.querySelectorAll("[data-fc-check]:checked").length : 0;
        if (n >= 3) toast("3단계 교차확인 완료 — 최종 판단: 안심 구매");
      }
    });

    window.addEventListener("hashchange", () => {
      render();
      const main = document.getElementById("app");
      if (parseRoute().name !== "home") window.scrollTo({ top: 0 });
      main?.focus?.({ preventScroll: true });
    });
  }

  /* ── 시작 ─────────────────────────────────────────────── */
  let slowTimer = null, slowTicker = null, slowStart = 0;
  function hideSlowNotice() {
    if (slowTimer) clearTimeout(slowTimer);
    if (slowTicker) clearInterval(slowTicker);
    slowTimer = null; slowTicker = null;
    const el = document.getElementById("slow-loading-banner");
    if (el) el.hidden = true;
  }
  function ensureStatusRegion() {
    if (document.getElementById("slow-loading-banner") && document.getElementById("error-banner")) return;
    const host = document.getElementById("app");
    if (!host) return;
    const div = document.createElement("div");
    div.id = "app-status-fallback";
    div.className = "app-status";
    div.innerHTML = `<div id="slow-loading-banner" class="load-status" role="status" aria-live="polite" hidden><div><strong id="slow-loading-title">불러오는 중…</strong><p id="slow-loading-text">GenRank.com 스냅샷 응답이 평소보다 느려요.</p></div><div class="load-error-actions"><button type="button" class="btn btn-ghost btn-sm" id="slow-retry">다시 시도</button></div></div>
      <div id="error-banner" class="load-error" role="alert" hidden><div><strong id="error-title">데이터를 불러오지 못했어요</strong><p id="error-text"></p></div><div class="load-error-actions"><button type="button" class="btn btn-primary" id="retry-load">다시 시도</button><a class="btn btn-ghost" id="error-json-link" href="${esc(DATA_URL)}" target="_blank" rel="noopener">스냅샷 JSON 열기</a></div></div>`;
    host.before(div);
  }
  function showSlowNotice() {
    ensureStatusRegion();
    const el = document.getElementById("slow-loading-banner");
    if (!el || !el.hidden) return;
    slowStart = Date.now();
    const paint = () => {
      const sec = Math.max(1, Math.round((Date.now() - slowStart) / 1000));
      const app = document.getElementById("app");
      const hasStaticNow = !!app && !!app.querySelector(".hero, .verdict-card, .report-head");
      const title = document.getElementById("slow-loading-title");
      const text = document.getElementById("slow-loading-text");
      if (title) title.textContent = `불러오는 중… ${sec}초 경과`;
      if (text) text.textContent = `GenRank.com 스냅샷 응답이 평소보다 느려요. ${hasStaticNow ? "아래 정적 리포트는 그대로 읽을 수 있고, " : ""}로딩이 끝나면 검색·비교·인사이트가 활성화됩니다.`;
    };
    el.hidden = false;
    paint();
    slowTicker = setInterval(paint, 1000);
  }
  function showLoadError(err, hasStatic) {
    ensureStatusRegion();
    const el = document.getElementById("error-banner");
    if (!el) return;
    const offline = typeof navigator !== "undefined" && navigator.onLine === false;
    const detail = err && err.message ? err.message : "네트워크 오류";
    const title = document.getElementById("error-title");
    const text = document.getElementById("error-text");
    if (title) title.textContent = offline ? "오프라인 상태예요" : "데이터를 불러오지 못했어요";
    if (text) text.textContent = offline
      ? "인터넷 연결을 확인한 뒤 ‘다시 시도’를 눌러 주세요."
      : `GenRank.com 스냅샷을 읽지 못했어요 (${detail}). 잠시 후 다시 시도해 주세요.${hasStatic ? " 아래 정적 리포트는 그대로 볼 수 있어요." : ""}`;
    const jsonLink = document.getElementById("error-json-link");
    if (jsonLink) jsonLink.setAttribute("href", DATA_URL);
    el.hidden = false;
  }

  async function loadData() {
    const app = document.getElementById("app");
    if (!app) return false;
    ensureStatusRegion();
    const hasStatic = !!app.querySelector(".hero, .verdict-card, .crumbs, .report-head");
    const eb = document.getElementById("error-banner");
    if (eb) eb.hidden = true;
    hideSlowNotice();
    if (!hasStatic) {
      app.innerHTML = `<div class="loading" role="status" aria-live="polite"><div class="loading-flower" aria-hidden="true">${icon("flower")}</div><p>GenRank.com 데이터를 불러오는 중…</p></div>`;
    }
    slowTimer = setTimeout(showSlowNotice, 1200);
    const bankP = fetch(QUIZ_URL, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    const fieldP = fetch(FIELD_URL, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    try {
      const res = await fetch(DATA_URL, { cache: "no-cache" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      S.db = await res.json();
    } catch (err) {
      hideSlowNotice();
      showLoadError(err, hasStatic);
      return false;
    }
    hideSlowNotice();
    checkSlowDone();
    S.quizBank = await bankP;
    S.fieldIndex = await fieldP;
    rcInitFromUrl();
    quizInitFromUrl();
    if (!trayReady) {
      trayReady = true;
      const shared = parseCompareParam();
      if (shared !== null && shared.length) { S.tray = shared; S.trayShared = true; }
      else S.tray = sanitizeTray(readTrayStorage());
    }
    const m = S.db.meta;
    const fi = document.getElementById("footer-data-info");
    if (fi) fi.textContent = `데이터 기준: ${m.week_start} (${weekNo(m.week_start)}주) · 방법론 v${m.methodology_version} · 스냅샷 ${kstDateTime(m.generated_at)}`;
    if (!location.hash) {
      const target = STATIC_CAT ? `#/c/${encodeURIComponent(STATIC_CAT)}/summary`
        : STATIC_PAGE === "insights" ? "#/insights"
        : (S.trayShared && S.tray.length ? "#/compare" : "#/");
      history.replaceState(null, "", location.pathname + location.search + target);
    }
    render();
    runEditionCheck();
    return true;
  }
  let trayReady = false;
  function checkSlowDone() { /* 로딩 완료 후 늦은 안내 정리 */ hideSlowNotice(); }

  async function init() {
    ensureStatusRegion();
    bindGlobalOnce();
    window.addEventListener("online", () => { if (!S.db) loadData(); });
    window.addEventListener("offline", () => {
      if (!S.db) return;
      showLoadError(null, true);
      const text = document.getElementById("error-text");
      const title = document.getElementById("error-title");
      if (title) title.textContent = "오프라인 상태예요";
      if (text) text.textContent = "이미 불러온 리포트는 계속 볼 수 있어요. 연결이 돌아오면 ‘다시 시도’를 눌러 주세요.";
    });
    await loadData();
  }

  init();
})();
