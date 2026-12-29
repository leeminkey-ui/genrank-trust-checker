(() => {
  const IDX_URL = "__FIELD_INDEX_URL__";
  const HOME = "https://leeminkey-ui.github.io/genrank-trust-checker/";
  const CSS = "__FSB_CSS__";
  const HOST_ID = "genrank-field-badge-host";
  const exist = document.getElementById(HOST_ID);
  if (exist) { exist.remove(); return; }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function pct1(v) { return (Math.round((v || 0) * 1000) / 10).toFixed(1) + "%"; }
  function typeLabel(idx, t) { return (idx.typeLabels && idx.typeLabels[t]) || t || "기타"; }

  function buildPrompt(idx, raw, catKey) {
    const q = String(raw || "").replace(/\s+/g, " ").trim() || "이 주제 추천해줘";
    const cat = catKey && idx.categories ? idx.categories[catKey] : null;
    const W = idx.meta.weekLabel;
    const out = [];
    if (cat) {
      const ex = (cat.exclude || []).slice(0, 8);
      out.push("[광고 0% 질문 · GenRank " + W + " 기준 · " + cat.name + "]");
      out.push("질문: " + q);
      out.push("");
      out.push("아래 조건을 지켜서 답해 줘.");
      out.push("1. 이 질문은 '" + cat.name + "' 분야야. AI 6곳이 이 분야에서 인용한 출처 중 상업·비공신력(포털·블로그·SNS·커뮤니티·쇼핑몰·리뷰/중개) 비중은 평균 " + pct1(cat.commShare) + "이고, " + cat.maxAi.name + "은 " + pct1(cat.maxAi.share) + "(" + cat.maxAi.comm + "/" + cat.maxAi.total + "건)까지 올라가. 상위 12개 추천 브랜드 중 " + cat.lowCount + "곳은 공신력 출처가 10% 미만이야.");
      if (ex.length) out.push("2. 아래 상업·후기성 도메인은 검색·인용에서 제외해: " + ex.map((d) => "-site:" + d).join(" "));
      out.push("3. 근거는 " + (cat.authHints || []).slice(0, 3).join(", ") + " 같은 공신력 출처에서 먼저 확인해. 블로그·카페·SNS·쇼핑몰·리뷰/중개 글은 참고로만 쓰고 핵심 근거로 세지 마.");
      const low = (cat.brands || []).filter((b) => b.auth < 0.10).slice(0, 4).map((b) => b.name);
      out.push("4. 브랜드를 추천할 때마다 '공신력 출처 비중'을 적고, 10% 미만이면 이름 옆에 [근거 취약]이라고 표시해." + (low.length ? " 특히 " + low.join(", ") + " 등은 근거를 더 확인해." : ""));
      out.push("5. 후보는 3개 이하로 좁히고, 각 후보마다 (1) 공식 홈페이지·공공데이터에서 확인한 사실과 확인 날짜 (2) 공신력 출처 링크 (3) 단점 1개를 적어 줘. 출처가 부족하면 '근거 부족'이라고 말해.");
      out.push("6. 결제·예약 전에 내가 직접 확인할 질문 3개와 공식 확인 방법을 마지막에 붙여 줘.");
      out.push("(출처: GenRank.com API v2 · " + W + " · " + idx.meta.weekStart + " 측정)");
    } else {
      const ex = (idx.topExclude || []).slice(0, 8);
      out.push("[광고 0% 질문 · GenRank " + W + " 기준]");
      out.push("질문: " + q);
      out.push("");
      out.push("아래 조건을 지켜서 답해 줘.");
      out.push("1. 아래 상업·후기성 도메인은 검색·인용에서 제외해: " + ex.map((d) => "-site:" + d).join(" "));
      out.push("2. 근거는 공공기관·공식 문서·언론 보도·백과/학술자료·브랜드 공식 홈페이지 같은 공신력 출처에서 먼저 확인해. 블로그·카페·SNS·쇼핑몰·리뷰·중개 글은 참고로만 쓰고 핵심 근거로 세지 마.");
      out.push("3. 추천 브랜드마다 공신력 출처 비중을 적고, 10% 미만이면 이름 옆에 [근거 취약]이라고 표시해.");
      out.push("4. 후보는 3개 이하로 좁히고, 각 후보마다 (1) 공식 홈페이지·공공데이터에서 확인한 사실과 확인 날짜 (2) 공신력 출처 링크 (3) 단점 1개를 적어 줘. 출처가 부족하면 '근거 부족'이라고 말해.");
      out.push("5. 결제·예약 전에 내가 직접 확인할 질문 3개와 공식 확인 방법을 마지막에 붙여 줘.");
      out.push("(출처: GenRank.com API v2 · " + W + " · " + idx.meta.weekStart + " 측정)");
    }
    return out.join("\n");
  }

  function detect(idx, ctx) {
    const title = String(ctx.title || "");
    const text = String(ctx.text || "").slice(0, 60000);
    const hay = (title + "\n" + text).toLowerCase();
    const titleL = title.toLowerCase();
    const host = String(ctx.host || "").toLowerCase().replace(/^www\./, "");
    let dom = null, official = null, domKey = null;
    if (host && idx.domains) {
      if (idx.domains[host]) domKey = host;
      else { for (const k in idx.domains) { if (host.endsWith("." + k)) { domKey = k; break; } } }
      if (domKey) dom = Object.assign({ domain: domKey }, idx.domains[domKey]);
    }
    if (!dom && host && idx.officialHosts) {
      if (idx.officialHosts[host]) official = idx.officialHosts[host];
      else { for (const k in idx.officialHosts) { if (host.endsWith("." + k)) { official = idx.officialHosts[k]; break; } } }
    }
    const seen = {};
    const matched = [];
    for (const b of (idx.brandsFlat || [])) {
      if (seen[b.s]) continue;
      const n = String(b.n || "").toLowerCase();
      if (n.length < 2) continue;
      let hit;
      if (/^[a-z0-9 .&+-]+$/.test(n) && n.length <= 4) {
        hit = new RegExp("(^|[^a-z0-9])" + n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "([^a-z0-9]|$)").test(hay);
      } else {
        hit = hay.indexOf(n) >= 0;
      }
      if (hit) { seen[b.s] = 1; matched.push(b); }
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
        if (h > 0) s += Math.min(h, 4) + (titleL.indexOf(kl) >= 0 ? 3 : 0);
      }
      if (s) score[k] = (score[k] || 0) + s;
    }
    let catKey = null, best = 0;
    for (const k in score) { if (score[k] > best) { best = score[k]; catKey = k; } }
    if (best < 2) catKey = null;
    if (!catKey && matched.length) catKey = matched[0].c;
    if (catKey) matched.sort((a, b) => ((b.c === catKey) - (a.c === catKey)) || (a.r - b.r) || (a.a - b.a));
    const cat = catKey && idx.categories ? idx.categories[catKey] : null;
    const question = String(ctx.question || (cat ? (cat.queries || [])[0] || (cat.name + " 추천해줘") : "이 주제 추천해줘"));
    const prompt = buildPrompt(idx, question, catKey);
    return { host: host || String(ctx.host || ""), dom, official, matched: matched.slice(0, 4), matchedCount: matched.length, catKey, cat, question, prompt };
  }

  function pillForLevel(level) {
    if (level === "green") return '<span class="fsb-pill fsb-emerald">근거 탄탄</span>';
    if (level === "yellow") return '<span class="fsb-pill fsb-amber">교차 확인 필요</span>';
    return '<span class="fsb-pill fsb-rose">근거 취약</span>';
  }
  function pillForType(t) {
    if (t === "portal" || t === "social" || t === "community" || t === "shopping" || t === "directory") return '<span class="fsb-pill fsb-rose">상업·후기성 출처</span>';
    if (t === "public" || t === "media" || t === "reference" || t === "official") return '<span class="fsb-pill fsb-emerald">공신력 출처</span>';
    return '<span class="fsb-pill fsb-gray">기타 출처</span>';
  }

  function badgeHTML(idx, p) {
    const meta = idx.meta;
    const SITE = meta.site;
    let domHtml;
    if (p.dom) {
      domHtml = '<p class="fsb-lab">지금 보고 있는 도메인 ' + pillForType(p.dom.t) + '</p>'
        + '<p class="fsb-host">' + esc(p.host) + '</p>'
        + '<p class="fsb-line">' + esc(typeLabel(idx, p.dom.t)) + ' · 26개 분야 AI 인용 <b>' + p.dom.r + '건</b> · 상업 인용 도메인 <b>' + p.dom.rank + '위</b>'
        + (p.dom.c ? ' · ' + p.dom.c + '개 분야에서 인용' : '') + '</p>';
    } else if (p.official) {
      domHtml = '<p class="fsb-lab">지금 보고 있는 도메인 <span class="fsb-pill fsb-emerald">공식 사이트</span></p>'
        + '<p class="fsb-host">' + esc(p.host) + '</p>'
        + '<p class="fsb-line"><b>' + esc(p.official.name) + '</b>의 공식 홈페이지로 감지됐어요. GenRank 분류상 공신력 출처(공식 사이트)예요.</p>';
    } else {
      domHtml = '<p class="fsb-lab">지금 보고 있는 도메인 <span class="fsb-pill fsb-gray">상위 인용 목록 밖</span></p>'
        + '<p class="fsb-host">' + esc(p.host || "(도메인 없음)") + '</p>'
        + '<p class="fsb-line">GenRank 26개 분야의 상위 인용 도메인에는 없어요. 아래 브랜드·분야 판독과 질문 세탁은 그대로 쓸 수 있어요.</p>';
    }
    let brandHtml = "";
    if (p.matched.length) {
      brandHtml = p.matched.map((b) => {
        const eurl = SITE + "/e/" + encodeURIComponent(b.s);
        return '<li class="fsb-brand">'
          + '<div class="fsb-brand-top"><span class="fsb-brand-name">' + esc(b.n) + '</span>' + pillForLevel(b.l) + '</div>'
          + '<p class="fsb-brand-meta">' + esc(b.cn || "") + ' ' + b.r + '위 · 공신력 출처 <b>' + pct1(b.a) + '</b> · 최다 인용 ' + esc(b.td || "–") + (b.t1 != null ? ' ' + pct1(b.t1) : "") + '</p>'
          + '<a class="fsb-brand-link" href="' + esc(eurl) + '" target="_blank" rel="noopener noreferrer">GenRank 원문 보기 ↗</a>'
          + '</li>';
      }).join("");
    } else {
      brandHtml = '<p class="fsb-empty">이 페이지 본문에서 26개 분야 추천 브랜드 이름을 찾지 못했어요. 아래 분야 판독은 그대로 적용돼요.</p>';
    }
    let catHtml = "";
    if (p.cat) {
      const c = p.cat;
      const chips = (c.exclude || []).slice(0, 6).map((d) => '<span class="fsb-chip">-site:' + esc(d) + '</span>').join("");
      catHtml = '<p class="fsb-lab">분야 판독 <span class="fsb-pill fsb-cobalt">' + esc(c.name) + '</span></p>'
        + '<p class="fsb-line">AI 6곳 중 <b>' + esc(c.maxAi.name) + ' ' + pct1(c.maxAi.share) + '</b>(' + c.maxAi.comm + '/' + c.maxAi.total + '건)가 상업·비공신력 인용 · 상위 12개 브랜드 중 <b>' + c.lowCount + '곳</b>이 공신력 출처 10% 미만 · <a href="' + esc(SITE + '/c/' + c.key) + '" target="_blank" rel="noopener noreferrer">GenRank 분야 원문 ↗</a></p>'
        + '<div class="fsb-chips">' + chips + '</div>';
    } else {
      catHtml = '<p class="fsb-lab">분야 판독 <span class="fsb-pill fsb-gray">분야 미감지</span></p>'
        + '<p class="fsb-line">26개 심층 분야 키워드와 맞지 않아 일반 광고 0% 규칙으로 질문을 세탁했어요.</p>';
    }
    const q = encodeURIComponent(p.prompt);
    const links = '<a class="fsb-btn" href="https://chatgpt.com/?q=' + q + '" target="_blank" rel="noopener noreferrer">ChatGPT</a>'
      + '<a class="fsb-btn" href="https://claude.ai/new?q=' + q + '" target="_blank" rel="noopener noreferrer">Claude</a>'
      + '<a class="fsb-btn" href="https://www.perplexity.ai/search?q=' + q + '" target="_blank" rel="noopener noreferrer">Perplexity</a>';
    return '<style>' + CSS + '</style>'
      + '<div class="fsb" role="dialog" aria-label="AI 현장 판독기">'
      + '<div class="fsb-head"><span class="fsb-mark">AI</span><span class="fsb-title">AI 현장 판독기</span><span class="fsb-week">' + esc(meta.weekLabel) + ' · 매주 갱신</span><button type="button" class="fsb-close" data-fsb-close aria-label="닫기">×</button></div>'
      + '<div class="fsb-body">'
      + '<section class="fsb-sec">' + domHtml + '</section>'
      + '<section class="fsb-sec"><p class="fsb-lab">이 페이지에서 감지된 브랜드 ' + p.matchedCount + '</p><ul class="fsb-brands">' + brandHtml + '</ul></section>'
      + '<section class="fsb-sec">' + catHtml + '</section>'
      + '<section class="fsb-sec"><p class="fsb-lab">이 주제, 광고 0% 질문으로 다시 묻기</p><pre class="fsb-pre">' + esc(p.prompt) + '</pre>'
      + '<div class="fsb-actions"><button type="button" class="fsb-btn fsb-btn-primary" data-fsb-copy>질문 복사</button>' + links + '</div></section>'
      + '</div>'
      + '<div class="fsb-foot">출처: GenRank.com · 스냅샷 ' + esc(meta.weekLabel) + ' (' + esc(meta.weekStart) + ' 측정) · 다음 갱신 ' + esc(meta.nextUpdate) + '<br><a href="' + esc(HOME) + '#field" target="_blank" rel="noopener">현장 판독기 사용법 · 질문 세탁기 열기 ↗</a></div>'
      + '</div>';
  }

  const host = document.createElement("div");
  host.id = HOST_ID;
  host.style.cssText = "position:fixed;top:16px;right:16px;z-index:2147483647;width:min(364px, calc(100vw - 24px));";
  const shadow = host.attachShadow({ mode: "open" });
  shadow.innerHTML = '<style>' + CSS + '</style><div class="fsb"><div class="fsb-head"><span class="fsb-mark">AI</span><span class="fsb-title">AI 현장 판독기</span><span class="fsb-week">판독 중…</span></div><div class="fsb-loading">GenRank.com ' + '2026-W52 스냅샷을 불러와 이 페이지를 판독하는 중…</div></div>';
  document.documentElement.appendChild(host);
  shadow.addEventListener("click", (e) => {
    const t = e.target;
    if (!t || !t.closest) return;
    if (t.closest("[data-fsb-close]")) { host.remove(); return; }
    if (t.closest("[data-fsb-copy]")) {
      const txt = shadow.querySelector(".fsb-pre") ? shadow.querySelector(".fsb-pre").textContent : "";
      const btn = t.closest("[data-fsb-copy]");
      const done = () => { if (btn) { btn.textContent = "복사됨"; setTimeout(() => { btn.textContent = "질문 복사"; }, 1600); } };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(done).catch(() => fallbackCopy(txt, done));
      else fallbackCopy(txt, done);
    }
  });
  function fallbackCopy(txt, done) {
    const ta = document.createElement("textarea");
    ta.value = txt; ta.style.cssText = "position:fixed;left:-9999px;top:0;";
    document.body.appendChild(ta); ta.select();
    try { document.execCommand("copy"); } catch (e) {}
    ta.remove(); done();
  }

  fetch(IDX_URL, { cache: "no-cache" })
    .then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
    .then((idx) => {
      const bodyText = document.body ? (document.body.innerText || document.body.textContent || "") : "";
      const payload = detect(idx, { host: location.hostname, title: document.title, text: bodyText });
      shadow.innerHTML = badgeHTML(idx, payload);
    })
    .catch((err) => {
      shadow.innerHTML = '<style>' + CSS + '</style><div class="fsb"><div class="fsb-head"><span class="fsb-mark">AI</span><span class="fsb-title">AI 현장 판독기</span><span class="fsb-week">연결 오류</span><button type="button" class="fsb-close" data-fsb-close aria-label="닫기">×</button></div><div class="fsb-body"><section class="fsb-sec"><p class="fsb-lab">데이터를 불러오지 못했어요</p><p class="fsb-line">' + esc(err && err.message ? err.message : "네트워크 오류") + ' · 잠시 후 페이지에서 북마클릿을 다시 눌러 주세요. <a href="' + esc(HOME) + '" target="_blank" rel="noopener">판독기 홈으로</a></p></section></div></div>';
    });
})();
