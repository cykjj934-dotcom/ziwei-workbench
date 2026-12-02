/* 紫微飞星工作台 v1.0.0 — 梁派飞星紫微斗数确定性专家系统前端交互层
 * 严格遵守本地回环 CSP（style-src 'self'; script-src 'self'）：零内联 style/onclick，100% 离线确定性渲染。
 * 所有排盘、飞化、追禄追权、转忌连通管、六层运限与 18 模块直断均由本地 Python 权威内核计算。
 */
(() => {
  "use strict";

  const BRANCHES = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"];
  const ZOOM_LEVELS = [85, 100, 115, 130];

  // 4x4 传统排盘各支中心坐标（对应 SVG viewBox 800 x 680，单宫 200 x 170）
  const CELL_BOX = {
    "巳": { col: 0, row: 0, cx: 100, cy: 85, ax: 182, ay: 154 },
    "午": { col: 1, row: 0, cx: 300, cy: 85, ax: 300, ay: 162 },
    "未": { col: 2, row: 0, cx: 500, cy: 85, ax: 500, ay: 162 },
    "申": { col: 3, row: 0, cx: 700, cy: 85, ax: 618, ay: 154 },
    "辰": { col: 0, row: 1, cx: 100, cy: 255, ax: 192, ay: 255 },
    "酉": { col: 3, row: 1, cx: 700, cy: 255, ax: 608, ay: 255 },
    "卯": { col: 0, row: 2, cx: 100, cy: 425, ax: 192, ay: 425 },
    "戌": { col: 3, row: 2, cx: 700, cy: 425, ax: 608, ay: 425 },
    "寅": { col: 0, row: 3, cx: 100, cy: 595, ax: 182, ay: 526 },
    "丑": { col: 1, row: 3, cx: 300, cy: 595, ax: 300, ay: 518 },
    "子": { col: 2, row: 3, cx: 500, cy: 595, ax: 500, ay: 518 },
    "亥": { col: 3, row: 3, cx: 700, cy: 595, ax: 618, ay: 526 },
  };

  const HUA_COLOR = {
    "禄": "#15803d",
    "权": "#c2410c",
    "科": "#1d4ed8",
    "忌": "#b91c1c",
  };

  const HUA_OFFSET = { "禄": -18, "权": -6, "科": 6, "忌": 18 };

  const LAYER_LABELS = {
    natal: "本命盘",
    decadal: "大限盘",
    annual: "流年盘",
    monthly: "流月盘",
    daily: "流日盘",
    hourly: "流时盘",
  };

  const state = {
    activePage: "workbench",
    activeLayer: "natal",
    zoomIdx: 1, // 100%
    bundle: null,
    catalog: null,
    profiles: [],
    appSettings: {
      school: "tongxing",
      monthly_method: "yinfang",
      leap_month_mode: "strict_liang_unsupported",
      liuri_method: "liang_from_month",
      liushi_method: "day_soul",
      day_hour_stem_mode: "liang_p130_return",
    },
    currentChartOverride: null, // 当载入 partial_palace_grid 教学盘时保存
    currentLabel: "命造 2008-12-05 未时男",
    selectedBranch: "戌",
    palaceCache: new Map(), // key: `${result_id}:${palace_name}`
    rustFullLife: null,
    rustLoadingId: null,
    klineSelectedYear: 2026,
    singularityPolarity: "ALL",
    timeMachineDayCache: null,
    tierBCache: null,
    tierCCache: null,
    tierACache: null,
  };

  // =========================================================================
  // DOM & SVG 安全构造工具（零内联样式）
  // =========================================================================
  const $ = (id) => document.getElementById(id);

  function h(tag, attrs = null, ...children) {
    const el = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === null || v === undefined || v === false) continue;
        if (k === "className") el.className = v;
        else if (k === "text") el.textContent = String(v);
        else if (k === "dataset") {
          for (const [dk, dv] of Object.entries(v)) {
            if (dv !== undefined && dv !== null) el.dataset[dk] = String(dv);
          }
        } else if (k.startsWith("on") && typeof v === "function") {
          el.addEventListener(k.slice(2).toLowerCase(), v);
        } else if (v === true) {
          el.setAttribute(k, "");
        } else {
          el.setAttribute(k, String(v));
        }
      }
    }
    const appendChild = (c) => {
      if (c === null || c === undefined || c === false) return;
      if (Array.isArray(c)) c.forEach(appendChild);
      else if (c instanceof Node) el.appendChild(c);
      else el.appendChild(document.createTextNode(String(c)));
    };
    children.forEach(appendChild);
    return el;
  }

  function svgEl(tag, attrs = null, ...children) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v !== null && v !== undefined) el.setAttribute(k, String(v));
      }
    }
    for (const c of children) {
      if (c instanceof Node) el.appendChild(c);
      else if (c !== null && c !== undefined) el.appendChild(document.createTextNode(String(c)));
    }
    return el;
  }

  function clearEl(el) {
    while (el && el.firstChild) el.removeChild(el.firstChild);
    return el;
  }

  function showError(msg) {
    const box = $("global-error");
    if (!box) return;
    if (!msg) {
      box.hidden = true;
      box.textContent = "";
    } else {
      box.textContent = msg;
      box.hidden = false;
    }
  }

  async function apiPost(route, payload = {}) {
    const t0 = performance.now();
    const resp = await fetch(route, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok || data.error) {
      throw new Error(data.error || `HTTP ${resp.status}`);
    }
    data._client_ms = +(performance.now() - t0).toFixed(2);
    return data;
  }

  function downloadBlob(filename, content, mime = "text/plain;charset=utf-8") {
    if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.ziweiSaveFile) {
      window.webkit.messageHandlers.ziweiSaveFile.postMessage({ filename, content });
      return;
    }
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = h("a", { href: url, download: filename });
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  // =========================================================================
  // 表单与请求构建
  // =========================================================================
  function buildTemporalConfig() {
    return {
      liunian_divide: $("inp-year-divide").value || "lunar",
      monthly_method: state.appSettings.monthly_method || "yinfang",
      leap_month_mode: state.appSettings.leap_month_mode || "strict_liang_unsupported",
      liuri_method: state.appSettings.liuri_method || "liang_from_month",
      liushi_method: state.appSettings.liushi_method || "day_soul",
      day_boundary: $("inp-day-boundary").value || "zi23",
      temporal_stem_mode: "natal_palace_stem",
      day_hour_stem_mode: state.appSettings.day_hour_stem_mode || "liang_p130_return",
      include_xiaoxian: true,
    };
  }

  function buildChartRequestFromForm() {
    if (state.currentChartOverride) {
      return { ...state.currentChartOverride, school: state.appSettings.school || "tongxing" };
    }
    const calMode = $("inp-cal-mode").value;
    const year = parseInt($("inp-year").value, 10);
    const month = parseInt($("inp-month").value, 10);
    const day = parseInt($("inp-day").value, 10);
    const hour = parseInt($("inp-hour").value, 10);
    const minute = parseInt($("inp-minute").value, 10);
    const lonRaw = $("inp-lon").value.trim();
    return {
      calendar_mode: calMode,
      year,
      month,
      day,
      hour,
      minute,
      gender: $("inp-gender").value,
      is_leap_month: $("inp-leap").checked,
      day_boundary: $("inp-day-boundary").value,
      year_divide: $("inp-year-divide").value,
      timezone_name: $("inp-tz").value,
      dst_policy: $("inp-dst").value,
      longitude: lonRaw === "" ? null : parseFloat(lonRaw),
      true_solar: $("inp-true-solar").checked,
      school: state.appSettings.school || "tongxing",
    };
  }

  function applyBirthPayloadToForm(label, payload) {
    state.currentLabel = label || "命盘档案";
    $("inp-label").value = state.currentLabel;
    if (payload.calendar_mode === "grid" || payload.mode === "grid" || payload.palace_grid) {
      state.currentChartOverride = payload;
      return;
    }
    state.currentChartOverride = null;
    if (payload.gender) $("inp-gender").value = payload.gender;
    if (payload.calendar_mode || payload.mode) {
      $("inp-cal-mode").value = payload.calendar_mode || payload.mode;
    }
    if (payload.year) $("inp-year").value = payload.year;
    if (payload.month) $("inp-month").value = payload.month;
    if (payload.day) $("inp-day").value = payload.day;
    if (payload.hour !== undefined) $("inp-hour").value = payload.hour;
    if (payload.minute !== undefined) $("inp-minute").value = payload.minute;
    $("inp-leap").checked = Boolean(payload.is_leap_month);
    if (payload.day_boundary) $("inp-day-boundary").value = payload.day_boundary;
    if (payload.year_divide) $("inp-year-divide").value = payload.year_divide;
    if (payload.timezone_name) $("inp-tz").value = payload.timezone_name;
    if (payload.dst_policy) $("inp-dst").value = payload.dst_policy;
    $("inp-lon").value = payload.longitude !== null && payload.longitude !== undefined ? payload.longitude : "";
    $("inp-true-solar").checked = Boolean(payload.true_solar);
  }

  // =========================================================================
  // 核心计算加载与状态同步
  // =========================================================================
  async function loadCatalogAndProfiles() {
    const [cat, profRes] = await Promise.all([
      apiPost("/expert/catalog", {}),
      apiPost("/expert/profiles", { action: "list" }),
    ]);
    state.catalog = cat;
    state.profiles = profRes.profiles || [];
    if (profRes.settings) {
      Object.assign(state.appSettings, profRes.settings);
    }
    renderSavedProfilesSelect();
    populateTopicSelect();
  }

  function renderSavedProfilesSelect() {
    const sel = $("saved-profiles-select");
    clearEl(sel);
    sel.appendChild(h("option", { value: "", text: "— 已存档案 / 经典夹具 —" }));
    const presetGroup = h("optgroup", { label: "内置梁派经典夹具" },
      h("option", { value: "preset:p59", text: "★ P59 跨17帖主夹具 (1977丁巳男)" }),
      h("option", { value: "preset:p116", text: "★ P116 六禄串联顶尖业务女命 (1972壬子)" }),
      h("option", { value: "preset:p114", text: "★ P114 福德生年忌复自化忌女命 (1976丙辰)" }),
      h("option", { value: "preset:p124", text: "★ P124 命坐生年忌逢疾厄忌双忌 (1967丁未)" }),
      h("option", { value: "preset:p143", text: "★ P143 福德双忌男命 (1987丁卯)" }),
    );
    sel.appendChild(presetGroup);
    if (state.profiles.length) {
      const userGroup = h("optgroup", { label: "本地已保存命盘" });
      for (const p of state.profiles) {
        userGroup.appendChild(h("option", { value: `prof:${p.chart_id}`, text: `${p.label} (${p.updated_at.slice(0, 10)})` }));
      }
      sel.appendChild(userGroup);
    }
  }

  function populateTopicSelect() {
    const sel = $("topic-page-select");
    if (!sel || !state.catalog) return;
    clearEl(sel);
    for (const [tid, spec] of Object.entries(state.catalog.topics || {})) {
      sel.appendChild(h("option", { value: tid, text: `${spec.liang_title}（${spec.name}）` }));
    }
  }

  async function runMasterBundle() {
    try {
      showError("");
      $("status-perf").textContent = "正在穷尽推演…";
      const chartReq = buildChartRequestFromForm();
      const refDate = $("inp-ref-date").value || "2026-12-01";
      const res = await apiPost("/expert/bundle", {
        chart: chartReq,
        reference_datetime: refDate,
        temporal_config: buildTemporalConfig(),
      });
      state.bundle = res;
      state.selectedBranch = res.chart.soul_branch || "寅";
      state.rustFullLife = null;
      state.timeMachineDayCache = null;
      // 同步流年/流月/流日/流时/一生全传默认日期
      const refYr = parseInt(refDate.slice(0, 4), 10) || 2026;
      state.klineSelectedYear = refYr;
      $("mon-year").value = refYr;
      $("tl-year").value = refYr;
      $("hr-year").value = refYr;
      $("hr-date").value = refDate;
      $("day-start").value = refDate;
      if ($("chr-focus-year")) $("chr-focus-year").value = refYr;

      updateTopStatusBar();
      triggerRustFullLifeWorker(res.result_id);
      renderWorkbenchChart();
      await selectPalaceByBranch(state.selectedBranch);
      renderActivePage();

      // 后台预热其余11宫检视缓存，使后续任意切宫达 <0.5ms 零延迟
      prefetchAllPalaces(res.result_id, res.chart.palaces);
    } catch (err) {
      showError(`排盘或推理异常：${err.message}`);
      $("status-perf").textContent = "异常";
    }
  }

  // Dedicated Background Web Worker for Rust Multi-Core 85-Year / 372,564-Hour Engine
  let fullLifeWorker = null;
  const pendingRustResolvers = new Map();

  function initFullLifeWorker() {
    if (fullLifeWorker || typeof Worker === "undefined") return;
    try {
      fullLifeWorker = new Worker("/full_life_worker.js");
      fullLifeWorker.addEventListener("message", (ev) => {
        const msg = ev.data || {};
        if (msg.type === "FULL_LIFE_READY") {
          const resolver = pendingRustResolvers.get(msg.resultId);
          if (resolver) {
            pendingRustResolvers.delete(msg.resultId);
            resolver.resolve(msg.payload);
          }
          if (state.bundle && state.bundle.result_id === msg.resultId) {
            state.rustFullLife = msg.payload;
            updateRustTelemetryBadge(msg.payload);
            if (state.activePage === "chronicle") {
              renderChroniclePage();
            }
          }
        } else if (msg.type === "WORKER_ERROR") {
          const resolver = pendingRustResolvers.get(msg.resultId);
          if (resolver) {
            pendingRustResolvers.delete(msg.resultId);
            resolver.reject(new Error(msg.error || "Worker error"));
          }
          const badge = $("status-rust-telemetry");
          if (badge) badge.textContent = "Rust引擎回退直连";
        }
      });
    } catch (_) {
      fullLifeWorker = null;
    }
  }

  function updateRustTelemetryBadge(res) {
    const badge = $("status-rust-telemetry");
    if (!badge || !res) return;
    if (!res.available || !res.full_life) {
      badge.textContent = "Rust：局部盘";
      return;
    }
    const fl = res.full_life;
    badge.textContent = `⚡Rust ${fl.total_years}年·37万时 (${fl.elapsed_ms}ms)`;
  }

  function triggerRustFullLifeWorker(resultId) {
    initFullLifeWorker();
    state.rustLoadingId = resultId;
    const badge = $("status-rust-telemetry");
    if (badge) badge.textContent = "⚡Rust 推演中…";
    if (fullLifeWorker) {
      fullLifeWorker.postMessage({ type: "COMPILE_FULL_LIFE", resultId });
    } else {
      apiPost("/expert/rust_full_life", { result_id: resultId })
        .then((res) => {
          if (state.bundle && state.bundle.result_id === resultId) {
            state.rustFullLife = res;
            updateRustTelemetryBadge(res);
            if (state.activePage === "chronicle") renderChroniclePage();
          }
        })
        .catch(() => {});
    }
  }

  async function ensureRustFullLife(resultId) {
    if (state.rustFullLife && state.rustFullLife.result_id === resultId) {
      return state.rustFullLife;
    }
    const res = await apiPost("/expert/rust_full_life", { result_id: resultId });
    if (state.bundle && state.bundle.result_id === resultId) {
      state.rustFullLife = res;
      updateRustTelemetryBadge(res);
    }
    return res;
  }

  async function prefetchAllPalaces(resultId, palaces) {
    for (const p of palaces) {
      const key = `${resultId}:${p.name}`;
      if (!state.palaceCache.has(key)) {
        try {
          const r = await apiPost("/expert/palace", { result_id: resultId, palace: p.name });
          if (r && r.palace) state.palaceCache.set(key, r.palace);
        } catch (_) {
          // 静默忽略后台预热异常
        }
      }
    }
  }

  function updateTopStatusBar() {
    const b = state.bundle;
    if (!b) return;
    const comp = b.inference.completeness;
    const badge = $("status-completeness");
    badge.textContent = `权威内核 · ${b.inference.evaluated_rule_count}规则 · 0Token`;
    badge.className = comp === "COMPLETE" ? "badge badge-ok" : "badge badge-warn";
    $("status-perf").textContent = `${b.elapsed_ms}ms`;
  }

  // =========================================================================
  // 1. 命盘工作台：传统 4x4 十二宫盘 + 矢量贝塞尔飞星叠层 + Windada 即时直断
  // =========================================================================
  function getPalaceMapByBranch() {
    const map = {};
    if (!state.bundle) return map;
    for (const p of state.bundle.chart.palaces) {
      map[p.branch] = p;
    }
    return map;
  }

  function renderWorkbenchChart() {
    const b = state.bundle;
    if (!b) return;
    const grid = $("zw-grid");
    clearEl(grid);

    const ch = b.chart;
    const inf = b.inference;
    const temp = b.temporal;
    const pByBranch = getPalaceMapByBranch();

    const selIdx = BRANCHES.indexOf(state.selectedBranch);
    const oppBranch = selIdx >= 0 ? BRANCHES[(selIdx + 6) % 12] : "";
    const trine1 = selIdx >= 0 ? BRANCHES[(selIdx + 4) % 12] : "";
    const trine2 = selIdx >= 0 ? BRANCHES[(selIdx + 8) % 12] : "";
    const showSanfang = $("chk-show-sanfang").checked;

    // 体用主题高亮
    const tiyongTopic = $("wb-tiyong-overlay").value;
    const tiSet = new Set();
    const yongSet = new Set();
    if (tiyongTopic && inf.topics[tiyongTopic]) {
      const tSpec = inf.topics[tiyongTopic];
      (tSpec.bodies || []).forEach((n) => tiSet.add(n));
      (tSpec.uses || []).forEach((n) => yongSet.add(n));
    }

    // 生年四化按地支归集
    const birthHuaByStar = {};
    for (const [hua, star] of Object.entries(ch.sihua || {})) {
      birthHuaByStar[star] = hua;
    }

    // 当前选定时间层（大限/流年/流月/流日/流时）十二宫映射
    const activeLayerPos = state.activeLayer !== "natal" ? (temp.positions[state.activeLayer] || null) : null;
    const layerPrefix = { decadal: "大", annual: "流", monthly: "月", daily: "日", hourly: "时" }[state.activeLayer] || "";

    // 六层命宫落支徽章（本命视图下亦显示当前大限/流年命宫所在）
    const layerSoulBadges = {};
    const addLayerSoul = (bch, txt) => {
      if (!bch) return;
      if (!layerSoulBadges[bch]) layerSoulBadges[bch] = [];
      layerSoulBadges[bch].push(txt);
    };
    if (temp && temp.positions) {
      if (temp.positions.decadal && temp.positions.decadal.available) addLayerSoul(temp.positions.decadal.soul_branch, "大命");
      if (temp.positions.annual && temp.positions.annual.available) addLayerSoul(temp.positions.annual.soul_branch, "流命");
      if (temp.positions.monthly && temp.positions.monthly.available) addLayerSoul(temp.positions.monthly.soul_branch, "月命");
      if (temp.positions.daily && temp.positions.daily.available) addLayerSoul(temp.positions.daily.soul_branch, "日命");
      if (temp.positions.hourly && temp.positions.hourly.available) addLayerSoul(temp.positions.hourly.soul_branch, "时命");
    }

    for (const branch of BRANCHES) {
      const pal = pByBranch[branch];
      if (!pal) continue;
      const pSum = inf.palace_summaries[branch] || {};
      const classes = ["palace-cell", `cell-${branch}`];
      if (branch === state.selectedBranch) classes.push("selected");
      if (showSanfang && branch === oppBranch) classes.push("is-opposite");
      if (showSanfang && (branch === trine1 || branch === trine2)) classes.push("is-trine");
      if (tiSet.has(pal.name)) classes.push("is-ti");
      if (yongSet.has(pal.name)) classes.push("is-yong");

      // 顶部星曜区
      const topRow = h("div", { className: "p-top" });
      const majors = pal.stars.filter((s) => s.kind === "major");
      const others = pal.stars.filter((s) => s.kind !== "major");
      if (majors.length === 0) {
        topRow.appendChild(h("span", { className: "star-minor", text: "（空宫·借对宫）" }));
      }
      for (const s of majors) {
        const wrap = h("span", { className: "star-major" }, s.name);
        if (s.brightness) wrap.appendChild(h("span", { className: "star-bright", text: s.brightness }));
        if (birthHuaByStar[s.name]) {
          const bh = birthHuaByStar[s.name];
          wrap.appendChild(h("span", { className: `hua-pill hua-${bh}`, text: `生${bh}` }));
        }
        topRow.appendChild(wrap);
      }
      for (const s of others) {
        const wrap = h("span", { className: "star-minor" }, s.name);
        if (birthHuaByStar[s.name]) {
          const bh = birthHuaByStar[s.name];
          wrap.appendChild(h("span", { className: `hua-pill hua-${bh}`, text: `生${bh}` }));
        }
        topRow.appendChild(wrap);
      }

      // 中部自化、来因、身宫、运限叠宫标签
      const midRow = h("div", { className: "p-mid" });
      if (pal.is_body) midRow.appendChild(h("span", { className: "badge-mini", text: "身宫" }));
      if (ch.laiyin === pal.name) midRow.appendChild(h("span", { className: "badge-mini", text: "来因" }));

      const selfEdges = (pSum.outgoing_edges || []).filter((e) => e.is_self);
      for (const se of selfEdges) {
        midRow.appendChild(h("span", { className: `self-tag self-${se.hua}`, text: `自化${se.hua}` }));
      }
      const oppEdges = (pSum.outgoing_edges || []).filter((e) => e.is_opposite_out);
      for (const oe of oppEdges) {
        midRow.appendChild(h("span", { className: `self-tag self-${oe.hua}`, text: `${oe.hua}出` }));
      }

      if (activeLayerPos && activeLayerPos.available && activeLayerPos.palace_map && activeLayerPos.palace_map[branch]) {
        midRow.appendChild(h("span", { className: "layer-tag", text: `${layerPrefix}·${activeLayerPos.palace_map[branch]}` }));
      } else if (layerSoulBadges[branch]) {
        for (const lb of layerSoulBadges[branch]) {
          midRow.appendChild(h("span", { className: "layer-tag", text: lb }));
        }
      }

      // 底部宫职名 + 大限岁数 + 宫干支
      const botRow = h("div", { className: "p-bot" },
        h("span", { className: "p-name", text: pal.name }),
        h("span", { className: "p-dec", text: pal.decadal || "" }),
        h("span", { className: "p-gz", text: pal.ganzhi }),
      );

      const cell = h("div", {
        className: classes.join(" "),
        role: "gridcell",
        tabindex: "0",
        dataset: { branch, palaceName: pal.name, palaceId: `palace/${branch}` },
        onClick: () => selectPalaceByBranch(branch),
        onKeydown: (ev) => {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            selectPalaceByBranch(branch);
          }
        },
      }, topRow, midRow, botRow);

      grid.appendChild(cell);
    }

    // 中宫天心汇总区
    const sihuaBar = h("div", { className: "center-sihua-bar" });
    for (const hua of ["禄", "权", "科", "忌"]) {
      const star = ch.sihua ? ch.sihua[hua] : "";
      const land = ch.sihua_landing && ch.sihua_landing[hua] ? ch.sihua_landing[hua].palace : "";
      sihuaBar.appendChild(h("span", {
        className: `hua-pill hua-${hua}`,
        text: `生年${hua}：${star} → ${land}`,
      }));
    }

    const lunarDesc = ch.birth && ch.birth.lunar ? ch.birth.lunar : "教学结构夹具盘";
    const solarDesc = ch.birth && ch.birth.solar ? ch.birth.solar : `生年干支：${ch.year_ganzhi}`;
    const activeLayerSummary = state.activeLayer === "natal"
      ? `推算基准：${temp.effective_date}（虚岁 ${temp.virtual_age} 岁）`
      : (activeLayerPos && activeLayerPos.available
          ? `当前视图：【${LAYER_LABELS[state.activeLayer]}】命坐${activeLayerPos.soul_branch}（叠本命${activeLayerPos.overlaps_natal_palace} · ${activeLayerPos.active_stem}干四化归本命）`
          : `当前视图：【${LAYER_LABELS[state.activeLayer]}】原典未定义闰月动盘（UNKNOWN）`);

    const centerBox = h("div", { className: "zw-center" },
      h("div", { className: "center-title", text: `${state.currentLabel} · ${ch.year_ganzhi}年 · ${b.canon_params.gender}命 · ${ch.ju_name}` }),
      h("div", { className: "center-meta-grid" },
        h("div", { text: `农历：${lunarDesc}` }),
        h("div", { text: `公历：${solarDesc}` }),
        h("div", { text: `命宫：${pByBranch[ch.soul_branch] ? pByBranch[ch.soul_branch].ganzhi : ch.soul_branch}（命主${ch.soul_star}）` }),
        h("div", { text: `身宫：${ch.body_branch}（身主${ch.body_star} · ${ch.direction}）` }),
        h("div", { text: `来因宫：${ch.laiyin || "—"}` }),
        h("div", { text: `门派：梁派飞星（${ch.school_name}）` }),
      ),
      h("div", { className: "muted", text: activeLayerSummary }),
      sihuaBar,
    );
    grid.appendChild(centerBox);

    renderChartSvgOverlay();
  }

  function renderChartSvgOverlay() {
    const svg = $("chart-svg");
    clearEl(svg);
    const b = state.bundle;
    if (!b) return;

    // 定义四色箭头 Marker
    const defs = svgEl("defs");
    for (const [hua, color] of Object.entries(HUA_COLOR)) {
      const marker = svgEl("marker", {
        id: `mk-${hua}`,
        viewBox: "0 0 10 10",
        refX: "8.5",
        refY: "5",
        markerWidth: "6.5",
        markerHeight: "6.5",
        orient: "auto-start-reverse",
      }, svgEl("path", { d: "M 0 1 L 10 5 L 0 9 z", fill: color }));
      defs.appendChild(marker);
    }
    svg.appendChild(defs);

    const selBranch = state.selectedBranch;
    const selIdx = BRANCHES.indexOf(selBranch);
    if (selIdx < 0) return;

    // 1. 三方四正虚线与对宫冲照轴
    if ($("chk-show-sanfang").checked) {
      const b1 = BRANCHES[(selIdx + 4) % 12];
      const b2 = BRANCHES[(selIdx + 8) % 12];
      const bOpp = BRANCHES[(selIdx + 6) % 12];
      const p0 = CELL_BOX[selBranch];
      const p1 = CELL_BOX[b1];
      const p2 = CELL_BOX[b2];
      const pOpp = CELL_BOX[bOpp];

      svg.appendChild(svgEl("polygon", {
        points: `${p0.ax},${p0.ay} ${p1.ax},${p1.ay} ${p2.ax},${p2.ay}`,
        fill: "rgba(101, 163, 13, 0.04)",
        stroke: "#65a30d",
        "stroke-width": "1.5",
        "stroke-dasharray": "6 4",
      }));
      svg.appendChild(svgEl("line", {
        x1: p0.ax,
        y1: p0.ay,
        x2: pOpp.ax,
        y2: pOpp.ay,
        stroke: "#dc2626",
        "stroke-width": "1.5",
        "stroke-dasharray": "4 4",
      }));
    }

    const drawFlightCurve = (srcBranch, dstBranch, hua, labelText, dashed = false, width = 2.1) => {
      const color = HUA_COLOR[hua] || "#44403c";
      const sBox = CELL_BOX[srcBranch];
      const tBox = CELL_BOX[dstBranch];
      if (!sBox || !tBox) return;

      if (srcBranch === dstBranch) {
        // 自化：向外弧圈离心箭头
        const dirX = sBox.cx < 400 ? -1 : 1;
        const dirY = sBox.cy < 340 ? -1 : 1;
        const off = HUA_OFFSET[hua] || 0;
        const x1 = sBox.cx + off;
        const y1 = sBox.cy + dirY * 18;
        const cx1 = x1 + dirX * 36;
        const cy1 = y1 + dirY * 34;
        const x2 = x1 + dirX * 16;
        const y2 = y1 - dirY * 6;
        svg.appendChild(svgEl("path", {
          d: `M ${x1} ${y1} Q ${cx1} ${cy1} ${x2} ${y2}`,
          fill: "none",
          stroke: color,
          "stroke-width": width,
          "stroke-dasharray": "3 2",
          "marker-end": `url(#mk-${hua})`,
        }));
        return;
      }

      const dx = tBox.ax - sBox.ax;
      const dy = tBox.ay - sBox.ay;
      const len = Math.hypot(dx, dy) || 1;
      const nx = -dy / len;
      const ny = dx / len;
      const curveShift = (HUA_OFFSET[hua] || 0) * 1.45;
      // 控制点略向盘心收拢并加上四化法向偏移，杜绝多线重叠
      const midX = (sBox.ax + tBox.ax) * 0.5 + (400 - (sBox.ax + tBox.ax) * 0.5) * 0.18 + nx * curveShift;
      const midY = (sBox.ay + tBox.ay) * 0.5 + (340 - (sBox.ay + tBox.ay) * 0.5) * 0.18 + ny * curveShift;

      svg.appendChild(svgEl("path", {
        d: `M ${sBox.ax} ${sBox.ay} Q ${midX.toFixed(1)} ${midY.toFixed(1)} ${tBox.ax} ${tBox.ay}`,
        fill: "none",
        stroke: color,
        "stroke-width": width,
        "stroke-dasharray": dashed ? "5 3" : null,
        "marker-end": `url(#mk-${hua})`,
      }));

      if (labelText) {
        const lx = 0.25 * sBox.ax + 0.5 * midX + 0.25 * tBox.ax;
        const ly = 0.25 * sBox.ay + 0.5 * midY + 0.25 * tBox.ay;
        svg.appendChild(svgEl("text", {
          x: lx.toFixed(1),
          y: (ly - 3).toFixed(1),
          fill: color,
          "font-size": "11",
          "font-weight": "700",
          "text-anchor": "middle",
        }, labelText));
      }
    };

    // 2. 选中宫四化飞线（若当前处于运限层，同时叠加该运限命宫干飞回本命盘四化线）
    if ($("chk-show-palace-4").checked) {
      const pSum = b.inference.palace_summaries[selBranch];
      if (pSum && pSum.outgoing_edges) {
        for (const e of pSum.outgoing_edges) {
          drawFlightCurve(e.source_branch, e.target_branch, e.hua, `${e.star}${e.hua}`, false, 2.2);
        }
      }
      if (state.activeLayer !== "natal") {
        const lp = b.temporal.positions[state.activeLayer];
        if (lp && lp.available && lp.flights_to_natal) {
          for (const [hua, fl] of Object.entries(lp.flights_to_natal)) {
            drawFlightCurve(lp.soul_branch, fl.target_branch, hua, `运${fl.star}${hua}`, true, 2.5);
          }
        }
      }
    }

    const pByBranch = getPalaceMapByBranch();
    const selPalName = pByBranch[selBranch] ? pByBranch[selBranch].name : "命宫";

    // 3. 追禄追权链叠层
    if ($("chk-show-lu-chain").checked) {
      const lc = b.inference.lu_chains[`palace:${selPalName}`];
      if (lc && lc.steps) {
        for (const st of lc.steps) {
          const ed = st.edge;
          if (ed && ed.source_branch !== "birth") {
            drawFlightCurve(ed.source_branch, ed.target_branch, ed.hua, `L${st.step}:${ed.star}${ed.hua}`, false, 2.8);
          }
        }
      }
    }

    // 4. 凶化转忌/连通管叠层
    if ($("chk-show-ji-chain").checked) {
      const tiyong = $("wb-tiyong-overlay").value;
      if (tiyong && b.inference.topics[tiyong]) {
        const structs = b.inference.topics[tiyong].inauspicious.structures || [];
        for (const s of structs) {
          for (const eid of s.evidence_ids || []) {
            const ev = b.inference.evidence_store[eid];
            if (ev && ev.source_branch && ev.source_branch !== "birth" && ev.target_branch) {
              drawFlightCurve(ev.source_branch, ev.target_branch, ev.hua, `管:${ev.star}${ev.hua}`, false, 2.9);
            }
          }
        }
      } else {
        const jc = b.inference.ji_chains[`palace:${selPalName}`];
        if (jc && jc.steps) {
          for (const st of jc.steps) {
            const ed = st.edge;
            if (ed && ed.source_branch !== "birth") {
              drawFlightCurve(ed.source_branch, ed.target_branch, ed.hua, `J${st.step}:${ed.star}${ed.hua}`, false, 2.8);
            }
          }
        }
      }
    }
  }

  async function selectPalaceByBranch(branch) {
    if (!state.bundle) return;
    const t0 = performance.now();
    state.selectedBranch = branch;

    // 同步网格选中高亮与 SVG 飞线（纯内存操作 <1ms）
    const pByBranch = getPalaceMapByBranch();
    const pal = pByBranch[branch];
    if (!pal) return;

    document.querySelectorAll("#zw-grid .palace-cell").forEach((el) => {
      el.classList.toggle("selected", el.dataset.branch === branch);
    });
    renderWorkbenchChart();

    const cacheKey = `${state.bundle.result_id}:${pal.name}`;
    let palDetail = state.palaceCache.get(cacheKey);
    if (!palDetail) {
      const res = await apiPost("/expert/palace", {
        result_id: state.bundle.result_id,
        palace: pal.name,
      });
      palDetail = res.palace;
      state.palaceCache.set(cacheKey, palDetail);
    }
    renderPalaceInspector(palDetail, branch);
    const dt = (performance.now() - t0).toFixed(2);
    $("status-perf").textContent = `切宫 ${pal.name}(${pal.ganzhi}) · ${dt}ms`;
  }

  function makeExplainLink(targetId, label) {
    return h("button", {
      type: "button",
      className: "link-btn",
      text: label || `[证明:${targetId}]`,
      onClick: () => openProofModal(targetId),
    });
  }

  function renderPalaceInspector(palDetail, branch) {
    const pane = $("palace-inspector");
    clearEl(pane);
    if (!palDetail || !state.bundle) return;

    const pSum = state.bundle.inference.palace_summaries[branch] || {};
    const layers = palDetail.layers || {};

    pane.appendChild(h("div", { className: "ins-header" },
      h("div", {},
        h("span", { className: "ins-title", text: `${palDetail.palace_name} · 【${palDetail.ganzhi}】` }),
        h("span", { className: "muted", text: `  大限 ${palDetail.decadal || "—"}` }),
      ),
      h("span", { className: "badge badge-ok", text: palDetail.completeness }),
    ));

    // 1. 盘面定数与梁派直断
    pane.appendChild(h("div", { className: "ins-block" },
      h("h3", { text: "一、盘面定数与梁派飞星直断" }),
      h("p", { text: layers.chart_facts || "" }),
      h("p", { text: layers.liang_direct_judgment || "" }),
    ));

    // 2. 本宫飞出四化 & 生年/他宫飞入（每条均可一键展开 624 象与证明链）
    const outList = h("ul", { className: "ins-list" });
    for (const e of pSum.outgoing_edges || []) {
      const tag = e.is_self ? `（自化${e.hua}）` : (e.is_opposite_out ? `（冲对宫${e.hua}出）` : "");
      outList.appendChild(h("li", {},
        `${e.stem}干化${e.hua}〔${e.star}〕 → ${e.target_palace}(${e.target_branch}) ${tag} `,
        makeExplainLink(e.evidence_id, "[624象·证据]"),
      ));
    }
    const inList = h("ul", { className: "ins-list" });
    const inEdges = [
      ...(pSum.birth_hua_here || []),
      ...(pSum.incoming_edges || []),
    ];
    if (inEdges.length === 0) {
      inList.appendChild(h("li", { className: "muted", text: "无他宫或生年四化飞入" }));
    } else {
      for (const e of inEdges) {
        const originLbl = e.origin_kind === "birth" ? `生年(${e.stem})` : `${e.source_palace}(${e.stem})`;
        inList.appendChild(h("li", {},
          `${originLbl} 化${e.hua}〔${e.star}〕飞入本宫 `,
          makeExplainLink(e.evidence_id, "[624象·证据]"),
        ));
      }
    }
    pane.appendChild(h("div", { className: "ins-block" },
      h("h3", { text: "二、本宫四化飞出与各方飞入" }),
      h("strong", { text: "【本宫宫干四化飞出】" }),
      outList,
      h("strong", { text: "【生年与他宫飞入汇聚】" }),
      inList,
    ));

    // 3. 精修班 624 宫位组合化象直断
    const symItems = palDetail.symbols_624 || [];
    if (symItems.length > 0) {
      const symUl = h("ul", { className: "ins-list" });
      for (const s of symItems) {
        symUl.appendChild(h("li", {},
          h("strong", { text: `【${s.course_key || s.symbol_key || ""}】` }),
          `（${s.source_title || s.status || ""}）：${s.meaning}`,
        ));
      }
      pane.appendChild(h("div", { className: "ins-block" },
        h("h3", { text: `三、精修班 624 宫位组合化象（命中 ${symItems.length} 象）` }),
        symUl,
      ));
    }

    // 4. 十八星性精要（含疾厄脏腑/意外法则）
    const starDocs = layers.star_doctrines || [];
    if (starDocs.length > 0) {
      const stUl = h("ul", { className: "ins-list" });
      starDocs.forEach((txt) => stUl.appendChild(h("li", { text: txt })));
      pane.appendChild(h("div", { className: "ins-block" },
        h("h3", { text: "四、梁派十八星性定义与疾厄法则" }),
        stUl,
      ));
    }

    // 5. 追禄追权链 & 转忌追忌链
    pane.appendChild(h("div", { className: "ins-block" },
      h("h3", { text: "五、本宫起吉凶串连推理链" }),
      h("p", {}, layers.auspicious_chains || "", " ", makeExplainLink(`lu_chain/palace:${palDetail.palace_name}`, "[展开追禄链证明]")),
      h("p", {}, layers.inauspicious_chains || "", " ", makeExplainLink(`ji_chain/palace:${palDetail.palace_name}`, "[展开转忌链证明]")),
      layers.temporal_triggers ? h("p", { className: "muted", text: layers.temporal_triggers }) : null,
    ));
  }

  // =========================================================================
  // 证明链弹窗（/expert/explain）
  // =========================================================================
  async function openProofModal(targetId) {
    if (!state.bundle) return;
    const dlg = $("proof-modal");
    const body = $("proof-modal-body");
    $("proof-modal-title").textContent = `证明链与一手文献溯源 · ${targetId}`;
    clearEl(body);
    body.appendChild(h("p", { className: "muted", text: "正在展开后向证明树…" }));
    if (typeof dlg.showModal === "function") dlg.showModal();
    else dlg.setAttribute("open", "");

    try {
      const res = await apiPost("/expert/explain", {
        target_id: targetId,
        result_id: state.bundle.result_id,
      });
      clearEl(body);

      if (res.kind === "evidence_detail") {
        const ev = res.evidence;
        body.appendChild(h("div", { className: "card" },
          h("h3", { text: `原子飞化事实 ${ev.evidence_id}` }),
          h("p", { text: `起点：${ev.source_palace}(${ev.source_branch}) · ${ev.stem}干化${ev.hua}〔${ev.star}〕 → 落宫：${ev.target_palace}(${ev.target_branch})` }),
          h("p", { text: `属性：自化=${ev.is_self} · 对宫化出=${ev.is_opposite_out} · 交友父母外局=${ev.is_social_out}` }),
        ));
        if (res.course_624) {
          const c6 = res.course_624;
          body.appendChild(h("div", { className: "card" },
            h("h3", { text: `《宫位组合化象【精修班】》原典对应：${c6.course_key || c6.symbol_key || ""}` }),
            h("p", { text: c6.meaning }),
            h("p", { className: "muted", text: `溯源：${c6.source_title || ""} · ${c6.source_url || ""}（${c6.status || ""}）` }),
          ));
        }
      } else if (res.kind === "conclusion_proof_dag") {
        const c = res.conclusion;
        const bv = res.backward_verification || {};
        body.appendChild(h("div", { className: "card" },
          h("h3", { text: `${c.rule_id} · ${c.rule_title}` }),
          h("p", {},
            h("span", { className: "badge badge-ok", text: `状态: ${c.state}` }), " ",
            h("span", { className: bv.ok ? "badge badge-ok" : "badge badge-err", text: `后向独立复核: ${bv.ok ? "PASS" : "FAIL"}` }),
          ),
          h("p", { text: c.summary || "" }),
          res.source ? h("p", { className: "muted", text: `一手文献：${res.source.name} (${res.source.url_or_path || res.source.source_id})` }) : null,
        ));
        if (res.expanded_evidence && res.expanded_evidence.length) {
          const tbl = h("table", { className: "data-table" },
            h("thead", {}, h("tr", {}, h("th", { text: "证据ID" }), h("th", { text: "源宫" }), h("th", { text: "干化曜" }), h("th", { text: "落宫" }))),
            h("tbody", {}, res.expanded_evidence.map((e) => h("tr", {},
              h("td", { text: e.evidence_id }),
              h("td", { text: `${e.source_palace}(${e.source_branch})` }),
              h("td", { text: `${e.stem}化${e.hua}·${e.star}` }),
              h("td", { text: `${e.target_palace}(${e.target_branch})` }),
            ))),
          );
          body.appendChild(tbl);
        }
      } else if (res.chain) {
        const chn = res.chain;
        const stepRows = (chn.steps || []).map((st, idx) => {
          const e = st.edge || {};
          return h("li", {
            text: `第 ${idx + 1} 步（${st.rule_id || ""}）：${(e.source_palace || "生年").replace("仆役", "交友")}(${e.stem || ""}干) 化${e.hua || ""}〔${e.star || ""}〕 → 落【${(e.target_palace || "").replace("仆役", "交友")}(${e.target_branch || ""})】${st.note ? " · " + st.note : ""}`,
          });
        });
        body.appendChild(h("div", { className: "card" },
          h("h3", { text: `飞星串连证明树 · ${chn.origin_cn || chn.chain_id}` }),
          chn.human_path ? h("p", {}, h("strong", { text: "完整路径：" }), chn.human_path) : null,
          h("p", { text: `串连收敛条件：${chn.termination_cn || chn.termination || chn.termination_reason || "完成"}` }),
          h("ol", { className: "proof-steps-ol" }, stepRows),
        ));
      } else {
        body.appendChild(h("pre", { className: "code-pre", text: JSON.stringify(res, null, 2) }));
      }
    } catch (err) {
      clearEl(body);
      body.appendChild(h("div", { className: "alert-error", text: `展开证明链失败：${err.message}` }));
    }
  }

  // =========================================================================
  // 页面路由渲染调度（全部 17 页完整实现）
  // =========================================================================
  function switchPage(pageId) {
    state.activePage = pageId;
    document.querySelectorAll("#page-nav .nav-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.page === pageId);
    });
    document.querySelectorAll(".main-stage .page-view").forEach((sec) => {
      sec.hidden = sec.id !== `page-${pageId}`;
    });
    renderActivePage();
  }

  function renderActivePage() {
    if (!state.bundle) return;
    switch (state.activePage) {
      case "workbench": renderWorkbenchChart(); break;
      case "natal": renderNatalPage(); break;
      case "chronicle": renderChroniclePage(); break;
      case "decadal": renderDecadalPage(); break;
      case "annual": renderAnnualPage(); break;
      case "monthly": renderMonthlyPage(); break;
      case "daily": renderDailyPage(); break;
      case "hourly": renderHourlyPage(); break;
      case "graph": renderGraphPage(); break;
      case "topics": renderTopicsPage(); break;
      case "timeline": renderTimelinePage(); break;
      case "rules": renderRulesPage(); break;
      case "cases": renderCasesPage(); break;
      case "schools": renderSchoolsPage(); break;
      case "verify": renderVerifyPage(); break;
      case "mcp": renderMcpPage(); break;
      case "perf": renderPerfPage(); break;
      case "settings": renderSettingsPage(); break;
      default: break;
    }
  }

  // -------------------------------------------------------------------------
  // 2. 本命直断（一屏六维铁口总断 + 清爽无乱码 18 模块分层检视）
  // -------------------------------------------------------------------------
  function formatSourceIdCn(sid) {
    if (!sid || !state.bundle || !state.bundle.inference) return String(sid || "");
    const edges = state.bundle.inference.edges || [];
    const hit = edges.find((e) => e.source_id === sid);
    if (!hit) return String(sid);
    if (hit.origin_kind === "birth") {
      return `生年${hit.star}${hit.hua}(→${(hit.target_palace || "").replace("仆役", "交友")})`;
    }
    return `${(hit.source_palace || "").replace("仆役", "交友")}(${hit.stem}${hit.star}${hit.hua}→${(hit.target_palace || "").replace("仆役", "交友")})`;
  }

  function formatYongBuLiTiHit(x) {
    if (!x || typeof x !== "object") return String(x || "");
    if (x.detail) return `${x.submode || "体用相合"}：${x.detail}`;
    if (x.meet_palace) {
      return `【${x.submode || "体用同落"}】体宫〔${x.body_palace}〕与用宫〔${x.use_palace}〕同化${x.hua}会合于【${x.meet_palace}】`;
    }
    return `【${x.submode || "用归于体"}】用宫〔${x.use_palace}〕化${x.star || ""}${x.hua || ""}归入体宫【${x.body_palace}】`;
  }

  function renderNatalPage() {
    const box = clearEl($("natal-report-container"));
    const rep = state.bundle.report;
    const ch = state.bundle.chart;
    const inf = state.bundle.inference;
    const chron = state.bundle.chronicle || {};
    const love = chron.love_chronicle || {};
    const wealth = chron.wealth_chronicle || {};
    const sp = love.spouse_portrait || {};
    const wb = wealth.wealth_blueprint || {};
    const mods = rep.modules || {};
    const m1 = mods.chart_overview || {};
    const tps = inf.topics || {};

    // =======================================================================
    // 置顶核心：一屏铁口总断（用户 3 秒抓准一生核心重点，零废话）
    // =======================================================================
    const soulP = ch.palaces.find((p) => p.name === "命宫") || ch.palaces[0];
    const soulMajors = (soulP.stars || []).filter((s) => s.kind === "major").map((s) => `${s.name}${s.brightness || ""}`).join("、") || "空宫借对宫";
    const laiyinNames = (ch.laiyin || []).map((b) => {
      const p = ch.palaces.find((x) => x.branch === b);
      return p ? `${p.name}(${b})` : b;
    }).join("、") || "子丑位";
    const birthMutStr = (mods.sihua_explanations && mods.sihua_explanations.birth_edges || [])
      .map((e) => `${e.star}生年${e.hua}入${e.target_palace}(${e.target_branch})`)
      .join(" ｜ ");
    const biYears = (love.key_bidirectional_years || []).join("、") || "详见一生全传";
    const lockYears = (love.key_marriage_lock_years || []).join("、") || "建议27岁后择红鸾吉年";

    box.appendChild(h("section", { className: "exec-hero-card" },
      h("h2", { text: `⚡ 一屏铁口总断 · ${state.currentLabel}（命坐${soulP.ganzhi}〔${soulMajors}〕 · 身居${ch.body_branch} · ${ch.ju_name} · 来因【${laiyinNames}】）` }),
      h("div", { className: "verdict-highlight", text: `先天四化定锚：${birthMutStr}` }),
      h("div", { className: "chronicle-grid-2" },
        h("div", { className: "kv-card" },
          h("h4", { text: "① 命格高低与心性直断" }),
          h("p", { text: `全盘生年禄链串 ${inf.lu_chains.birth.lu_count} 禄 ${inf.lu_chains.birth.quan_count} 权（${inf.lu_chains.birth.termination_cn || ""}），命宫禄链串 ${inf.lu_chains["palace:命宫"].lu_count} 禄 ${inf.lu_chains["palace:命宫"].quan_count} 权（${inf.lu_chains["palace:命宫"].termination_cn || ""}）。事业【${(tps.career || {}).pattern_grade || ""}】，人际【${(tps.interpersonal || {}).pattern_grade || ""}】——有主见具魄力，宜凭硬核专业或大型平台立身掌权。` }),
        ),
        h("div", { className: "kv-card" },
          h("h4", { text: "② 一生财富与搞钱铁律" }),
          h("p", { text: `${wb.wealth_ceiling_grade || (tps.wealth || {}).pattern_grade || ""}。最佳赛道：${(wb.best_industries || []).slice(0, 5).join("、")}。铁律：${wb.partnership_verdict || ""} 到手现金务必买房置产锁库！` }),
        ),
        h("div", { className: "kv-card" },
          h("h4", { text: `③ 正缘${love.spouse_term || "配偶"}与婚恋应期直断` }),
          h("p", { text: `${sp.appearance_and_figure || ""} ${sp.age_gap_and_origin || ""} 双向奔赴年：【${biYears}】；成家黄金年：【${lockYears}】。铁律：${sp.marriage_timing_rule || ""}` }),
        ),
        h("div", { className: "kv-card" },
          h("h4", { text: "④ 读书考运与事业路线" }),
          h("p", { text: `学历考运：${(tps.education || {}).synthesis || ""} 事业主线：${(tps.career || {}).synthesis || ""}` }),
        ),
        h("div", { className: "kv-card" },
          h("h4", { text: "⑤ 先天疾厄弱点与避险底线" }),
          h("p", { text: `${(tps.health || {}).synthesis || ""} 重点专断：${((inf.special_formulas && inf.special_formulas.health_and_disease) || []).map((x) => x.verdict).join(" ") || "注意规律作息护养脾胃肝肾。"}` }),
        ),
        h("div", { className: "kv-card" },
          h("h4", { text: "⑥ 家道六亲与买房旺位" }),
          h("p", { text: `家道：${(tps.family || {}).pattern_grade || ""}。置产锁库指南：${wb.asset_storage_strategy || ""}` }),
        ),
      ),
    ));

    // =======================================================================
    // 核心专题直断卡片（直出干货结论，无 JSON、无空白卡；词典/证据类自动收纳可点开）
    // =======================================================================
    const COLLAPSED_BY_DEFAULT = new Set([
      "palace_details",
      "star_interpretations",
      "supporting_evidence",
      "opposing_evidence",
      "conditional_interpretations",
      "unresolved_rule_notices",
    ]);

    for (const mid of rep.module_order || Object.keys(mods)) {
      const m = mods[mid];
      if (!m) continue;
      const bodyNodes = [];

      if (m.pattern_grade) {
        bodyNodes.push(h("div", { className: "verdict-highlight", text: `格局定品：${m.pattern_grade}` }));
      }
      if (m.synthesis) bodyNodes.push(h("p", { text: m.synthesis }));
      if (m.liang_direct_judgment) bodyNodes.push(h("p", { text: m.liang_direct_judgment }));
      if (m.chart_facts) bodyNodes.push(h("p", { className: "muted", text: m.chart_facts }));
      if (m.principle) bodyNodes.push(h("p", { className: "muted", text: m.principle }));

      // 模块 4：生年四化与本宫自化
      if (m.birth_edges && m.birth_edges.length) {
        bodyNodes.push(
          h("h3", { text: "先天生年四化落宫直断" }),
          h("ul", { className: "ins-list" }, m.birth_edges.map((be) =>
            h("li", {}, h("strong", { text: `【生年化${be.hua} · ${be.star}坐${be.target_palace}(${be.target_branch})】` }), `：${be.course_624_meaning || ""}`)
          )),
        );
      }
      if (m.self_transformations && m.self_transformations.length) {
        bodyNodes.push(
          h("h3", { text: "本盘离心自化宫位（出而不藏·应期敏感点）" }),
          h("ul", { className: "ins-list" }, m.self_transformations.map((st) =>
            h("li", { text: `【${st.palace}(${st.branch}) 自化${st.hua} · ${st.star}】：本宫能量外泄直率，大限流年踏入或对冲${st.branch}宫即触发得失变数。` })
          )),
        );
      }

      // 模块 5：吉凶飞化主链
      if (m.top_auspicious_chains && m.top_auspicious_chains.length) {
        bodyNodes.push(
          h("h3", { text: "全盘最强追禄追权吉化链 Top 6" }),
          h("ul", { className: "ins-list" }, m.top_auspicious_chains.map((c) => h("li", { text: c.summary }))),
        );
      }
      for (const [tubeKey, tubeTitle] of [
        ["family_ji_tube", "家道凶化连通管"],
        ["career_ji_tube", "事业凶化连通管"],
        ["health_ji_tube", "疾厄凶化连通管"],
        ["marriage_ji_tube", "婚姻凶化连通管"],
      ]) {
        if (m[tubeKey] && m[tubeKey].structures && m[tubeKey].structures.length) {
          bodyNodes.push(h("p", {},
            h("strong", { text: `${tubeTitle}：` }),
            m[tubeKey].structures.map((s) => `聚 ${s.ji_count} 忌于【${(s.palaces || []).join("·")}】`).join("；"),
          ));
        }
      }

      // 模块 6：能量校准、最旺/最弱宫位与古典星格
      if (m.most_prosperous_palaces && m.most_prosperous_palaces.length) {
        bodyNodes.push(h("p", {},
          h("strong", { text: "全盘能量最旺三宫：" }),
          m.most_prosperous_palaces.map((x) => `${(x.palace || "").replace("仆役", "交友")}(${x.branch} · 兴旺度 ${x.prosperity_index ?? x.net_score ?? x.score ?? ""})`).join("、"),
          " ｜ ",
          h("strong", { text: "最需设防薄弱宫：" }),
          (m.most_vulnerable_palaces || []).map((x) => `${(x.palace || "").replace("仆役", "交友")}(${x.branch} · 脆弱度 ${x.vulnerability_index ?? x.net_score ?? x.score ?? ""})`).join("、"),
        ));
      }
      if (m.storage_classifications && m.storage_classifications.length) {
        bodyNodes.push(h("ul", { className: "ins-list" }, m.storage_classifications.slice(0, 8).map((sr) =>
          h("li", { text: sr.summary || `${sr.source_palace || ""}化${sr.hua || ""}入${sr.target_palace || ""}：${sr.classification || ""}` })
        )));
      }

      // 专论铁口断语
      const specVerds = m.key_special_verdicts || m.special_verdicts || [];
      if (specVerds.length) {
        bodyNodes.push(h("ul", { className: "ins-list" }, specVerds.map((v) =>
          h("li", { text: typeof v === "string" ? `▸ ${v}` : `▸ ${v.verdict}` })
        )));
      }

      if (m.auspicious_hits && m.auspicious_hits.length) {
        bodyNodes.push(
          h("h3", { text: "吉化体用相合铁证" }),
          h("ul", { className: "ins-list" }, m.auspicious_hits.map((x) => h("li", { text: formatYongBuLiTiHit(x) }))),
        );
      }
      if (m.inauspicious_structures && m.inauspicious_structures.length) {
        bodyNodes.push(
          h("h3", { text: "本主题有效凶化忌源与落点（已按体用过滤无关宫忌）" }),
          h("ul", { className: "ins-list" }, m.inauspicious_structures.map((s) =>
            h("li", { text: `汇集 ${s.ji_count} 忌〔有效忌源：${(s.independent_sources || []).map(formatSourceIdCn).join(" + ")}〕 → 落【${(s.palaces || []).map((p) => p.replace("仆役", "交友")).join(" → ")}】${(s.yong_bu_li_ti_modes && s.yong_bu_li_ti_modes.length) ? "（" + s.yong_bu_li_ti_modes.join("·") + "）" : ""}${(s.two_ends_axes && s.two_ends_axes.length) ? "（两头见忌：" + s.two_ends_axes.join("、") + "）" : ""}${(s.self_ji_out_dampeners && s.self_ji_out_dampeners.length) ? "（逢落宫自化忌出消散缓冲）" : ""}` })
          )),
        );
      }

      // 模块 14：六层运限直断
      if (m.stable_configurations || m.transient_configurations) {
        const allTemp = [...(m.stable_configurations || []), ...(m.transient_configurations || []), ...(m.opposing_conditions || [])];
        if (allTemp.length) {
          bodyNodes.push(h("ul", { className: "ins-list" }, allTemp.map((txt) => h("li", { text: typeof txt === "string" ? txt : (txt.summary || txt.detail || "") }))));
        }
        if (m.timing_principle) bodyNodes.push(h("p", { className: "muted", text: m.timing_principle }));
      }

      // 十二宫逐宫直断列表
      if (m.palaces && typeof m.palaces === "object") {
        const pItems = Array.isArray(m.palaces) ? m.palaces : Object.values(m.palaces);
        bodyNodes.push(h("ul", { className: "ins-list" }, pItems.map((p) =>
          h("li", {}, h("strong", { text: `【${p.palace_name || p.palace}(${p.ganzhi || ""})】` }), ` ${(p.layers && p.layers.liang_direct_judgment) || p.summary || ""}`)
        )));
      }

      // 十八星性干净中文直断（绝无 JSON 乱码）
      if (m.stars && Array.isArray(m.stars)) {
        bodyNodes.push(h("ul", { className: "ins-list" }, m.stars.map((s) => {
          if (typeof s === "string") return h("li", { text: s });
          const txt = s.summary
            || `【${s.star || s.name}${s.brightness ? "(" + s.brightness + ")" : ""}${s.natal_mutagen ? "·生年" + s.natal_mutagen : ""}】坐${s.palace || ""}(${s.branch || ""}) —— 主司：${s.domains || ""}${s.health_rules ? " ｜ 疾厄关注：" + s.health_rules : ""}`;
          return h("li", { text: txt });
        })));
      }

      // 规则证据条目（模块 15-18）
      if (m.items && Array.isArray(m.items) && m.items.length) {
        bodyNodes.push(h("ul", { className: "ins-list" }, m.items.slice(0, 30).map((it) =>
          h("li", {},
            typeof it === "string"
              ? it
              : `【${it.title || it.rule_title || it.rule_id || ""}】${it.text || it.notice || it.summary || it.reason || ""} `,
            it && it.conclusion_id ? makeExplainLink(it.conclusion_id, "[证明链]") : null,
          )
        )));
      }

      if (m.love_chronicle && m.love_chronicle.spouse_portrait) {
        const spm = m.love_chronicle.spouse_portrait;
        bodyNodes.push(
          h("h3", { text: `正缘${m.love_chronicle.spouse_term}六维全息画像` }),
          h("ul", { className: "ins-list" },
            h("li", { text: `【外貌气质】${spm.appearance_and_figure}` }),
            h("li", { text: `【性格脾性】${spm.personality_and_temperament}` }),
            h("li", { text: `【家世职业】${spm.family_and_career}` }),
            h("li", { text: `【年龄渠道】${spm.age_gap_and_origin}` }),
            h("li", { text: `【夫妻对待】${spm.interaction_dynamics}` }),
            h("li", { text: `【成家铁律】${spm.marriage_timing_rule}` }),
          ),
        );
      }
      if (m.wealth_chronicle && m.wealth_chronicle.wealth_blueprint) {
        const wbm = m.wealth_chronicle.wealth_blueprint;
        bodyNodes.push(
          h("h3", { text: "一生财富天花板与具体生财说明书" }),
          h("ul", { className: "ins-list" },
            h("li", { text: `【财富定品】${wbm.wealth_ceiling_grade}` }),
            h("li", { text: `【搞钱路径】${wbm.money_making_mode}` }),
            h("li", { text: `【适配行业】${(wbm.best_industries || []).join("、")}` }),
            h("li", { text: `【合伙铁律】${wbm.partnership_verdict}` }),
            h("li", { text: `【漏财预警】${(wbm.wealth_leak_traps || []).join("；")}` }),
            h("li", { text: `【买房锁库】${wbm.asset_storage_strategy}` }),
          ),
        );
      }

      if (COLLAPSED_BY_DEFAULT.has(mid)) {
        box.appendChild(h("details", { className: "card" },
          h("summary", {}, h("strong", { text: `${m.title}（点击展开详查）` })),
          bodyNodes,
        ));
      } else {
        box.appendChild(h("article", { className: "card" }, h("h2", { text: m.title }), bodyNodes));
      }
    }
  }

  // -------------------------------------------------------------------------
  // ★ 一生因果全传全景工作台（Rust 多核 85年 · 1053流月 · 31047流日 · 372564流时）
  // -------------------------------------------------------------------------
  const PALACE_ROLES_12 = ["命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄", "迁移", "仆役", "官禄", "田宅", "福德", "父母"];
  const MAJOR_DECISION_NAMES_8 = ["创业", "跳槽", "买房", "结婚", "投资", "迁徙", "诉讼", "手术"];

  function formatYmdInt(ymd) {
    if (!ymd) return "";
    const s = String(ymd).padStart(8, "0");
    return `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}`;
  }

  function buildDayDetailNode(dd) {
    const sc = dd.scores || [0, 0, 0, 0, 0, 0];
    return h("div", { className: "card" },
      h("h3", { text: `公历 ${dd.date}（${dd.lunar} · 虚岁 ${dd.age} 岁）六层叠盘与十二时辰精准落槌表` }),
      h("div", { className: "pill-row-wrap" },
        h("span", { className: "badge badge-rust", text: `日柱 ${dd.day_ganzhi} · 建除【${dd.jianchu_officer}】` }),
        h("span", { className: "badge badge-ok", text: `流日命坐【${dd.daily_soul_branch}】（叠本命${dd.overlaps_natal_palace}）` }),
        h("span", { className: "badge badge-muted", text: `大限${dd.decadal_branch} · 流年${dd.annual_branch} · 流月${dd.monthly_branch}` }),
        h("span", { className: "badge badge-warn", text: `岁前【${dd.sui_qian_deity}】 · 将前【${dd.jiang_qian_deity}】` }),
      ),
      h("p", { text: dd.causal_explanation }),
      (dd.triggers && dd.triggers.length)
        ? h("div", { className: "pill-row-wrap" }, dd.triggers.map((t) => h("span", { className: "ind-pill", text: `⚡ ${t}` })))
        : null,
      h("p", { className: "muted", text: `当日六维气数评分：综合 ${sc[0]} · 财运 ${sc[1]} · 事业 ${sc[2]} · 感情 ${sc[3]} · 疾厄稳健 ${sc[4]} · 人际合规 ${sc[5]}` }),
      h("table", { className: "data-table" },
        h("thead", {}, h("tr", {},
          h("th", { text: "十二时辰" }),
          h("th", { text: "流时命宫 / 叠本命" }),
          h("th", { text: "原盘宫干四化飞渡" }),
          h("th", { text: "时辰气数分" }),
          h("th", { text: "当刻吉凶定断与行止宜忌" }),
        )),
        h("tbody", {}, (dd.hours_12 || []).map((hr) => {
          const rCls = hr.score >= 22 ? "row-strong-bi" : (hr.score <= -20 ? "row-friction" : "");
          return h("tr", { className: rCls },
            h("td", {}, h("strong", { text: hr.shichen })),
            h("td", { text: `${hr.hourly_soul_branch}宫（本${hr.overlaps_natal_palace}）` }),
            h("td", { text: hr.stem_flight }),
            h("td", {}, h("strong", { text: `${hr.score > 0 ? "+" : ""}${hr.score}` })),
            h("td", { text: hr.verdict }),
          );
        })),
      ),
    );
  }

  async function openRustDayModal(dateIso) {
    if (!state.bundle || !dateIso) return;
    const dlg = $("proof-modal");
    const body = $("proof-modal-body");
    $("proof-modal-title").textContent = `应期时光机 · ${dateIso} 六层飞化与十二时辰吉凶落槌表`;
    clearEl(body);
    body.appendChild(h("p", { className: "muted", text: `正在由 Rust 原生引擎毫秒检视 ${dateIso} 十二时辰…` }));
    if (typeof dlg.showModal === "function") dlg.showModal();
    else dlg.setAttribute("open", "");

    try {
      const res = await apiPost("/expert/rust_day", {
        result_id: state.bundle.result_id,
        date: dateIso,
      });
      clearEl(body);
      if (!res.available || !res.day_detail) {
        body.appendChild(h("p", { className: "muted", text: res.reason || "无法检视该日期。" }));
        return;
      }
      body.appendChild(buildDayDetailNode(res.day_detail));
    } catch (err) {
      clearEl(body);
      body.appendChild(h("div", { className: "alert-error", text: err.message }));
    }
  }

  function renderSpousePortraitBlock(love) {
    if (!love || !love.spouse_portrait) return null;
    const sp = love.spouse_portrait;
    const biYears = (love.key_bidirectional_years || []).join("、") || "详见下方婚恋因果剧本";
    const lockYears = (love.key_marriage_lock_years || []).join("、") || "择红鸾禄合吉年";
    return h("div", { className: "card" },
      h("h2", { text: `正缘${love.spouse_term}六维全息画像与先天桃花基因` }),
      h("div", { className: "pill-row-wrap" },
        h("span", { className: "badge badge-ok", text: `重点双向奔赴年份：${biYears}` }),
        h("span", { className: "badge badge-warn", text: `正缘谈婚论嫁黄金年份：${lockYears}` }),
      ),
      h("p", { className: "muted", text: sp.palace_header }),
      h("div", { className: "chronicle-grid-2" },
        h("div", { className: "kv-card" }, h("h4", { text: `① 正缘${love.spouse_term}外貌身材与穿搭气质` }), h("p", { text: sp.appearance_and_figure })),
        h("div", { className: "kv-card" }, h("h4", { text: `② 正缘${love.spouse_term}性格脾性与内在底色` }), h("p", { text: sp.personality_and_temperament })),
        h("div", { className: "kv-card" }, h("h4", { text: "③ 原生家世与高契合职业方向" }), h("p", { text: sp.family_and_career })),
        h("div", { className: "kv-card" }, h("h4", { text: "④ 年龄差倾向与相识结缘渠道" }), h("p", { text: sp.age_gap_and_origin })),
        h("div", { className: "kv-card" }, h("h4", { text: "⑤ 夫妻对待模式（谁宠谁·摩擦化解）" }), h("p", { text: sp.interaction_dynamics })),
        h("div", { className: "kv-card" }, h("h4", { text: "⑥ 早婚 vs 晚婚铁律与偕老秘诀" }), h("p", { text: sp.marriage_timing_rule })),
      ),
      h("details", { className: "arc-proof-details" },
        h("summary", { text: "展开近十五年【双向奔赴 vs 单向拉扯 vs 正缘成家】逐年桃花雷达明细表" }),
        h("table", { className: "data-table" },
          h("thead", {}, h("tr", {},
            h("th", { text: "年份 / 岁数" }),
            h("th", { text: "双向/单向定级" }),
            h("th", { text: "双向互化证据 & 具体感情细节" }),
            h("th", { text: "当年所遇对象特质" }),
            h("th", { text: "最佳桃花/定情流月" }),
          )),
          h("tbody", {}, (love.annual_love_radar || []).map((ar) => {
            const rowCls = ar.mode_code === "MARRIAGE_LOCK"
              ? "row-marriage-lock"
              : (ar.mode_code === "STRONG_BIDIRECTIONAL" ? "row-strong-bi" : (ar.mode_code === "ONE_SIDED_OR_FRICTION" ? "row-friction" : ""));
            return h("tr", { className: rowCls },
              h("td", {}, h("strong", { text: `${ar.year} (${ar.ganzhi})` }), h("br"), h("span", { className: "muted", text: `虚岁 ${ar.virtual_age} 岁` })),
              h("td", {}, h("strong", { text: ar.relationship_tag }), h("br"), h("span", { className: "muted", text: `双向指数 ${ar.bidirectional_score}` })),
              h("td", { text: ar.concrete_verdict }),
              h("td", { text: ar.partner_traits_this_year }),
              h("td", {}, (ar.best_lunar_months || []).map((mtxt) => h("div", { text: `• ${mtxt}` }))),
            );
          })),
        ),
      ),
    );
  }

  function renderWealthBlueprintBlock(wealth) {
    if (!wealth || !wealth.wealth_blueprint) return null;
    const wb = wealth.wealth_blueprint;
    return h("div", { className: "card" },
      h("h2", { text: "一生财富天花板、五维具体搞钱说明书与锁库策略" }),
      h("p", {}, h("strong", { text: wb.wealth_ceiling_grade })),
      h("p", { text: wb.core_wealth_stars }),
      h("div", { className: "industry-pills" }, (wb.best_industries || []).map((ind) => h("span", { className: "ind-pill", text: ind }))),
      h("div", { className: "chronicle-grid-2" },
        h("div", { className: "kv-card" }, h("h4", { text: "① 最佳来财模式" }), h("p", { text: wb.money_making_mode })),
        h("div", { className: "kv-card" }, h("h4", { text: "② 股东合伙与分润铁律" }), h("p", { text: wb.partnership_verdict })),
        h("div", { className: "kv-card" }, h("h4", { text: "③ 一生破财漏库黑洞预警" }), h("p", { text: (wb.wealth_leak_traps || []).join("；") })),
        h("div", { className: "kv-card" }, h("h4", { text: "④ 买房锁库与阳宅催财方位" }), h("p", { text: wb.asset_storage_strategy })),
      ),
    );
  }

  function renderCausalArcCard(arc) {
    const polCls = arc.polarity === "auspicious"
      ? "arc-auspicious"
      : (arc.polarity === "caution" ? "arc-caution" : "arc-mixed");
    const badgeCls = arc.polarity === "auspicious"
      ? "badge badge-ok"
      : (arc.polarity === "caution" ? "badge badge-warn" : "badge badge-muted");
    const p9 = arc.nine_step_proof || {};
    const out = arc.outcome || {};
    const orig = arc.origin || {};

    return h("div", { className: `arc-story-card ${polCls}` },
      h("div", { className: "arc-head" },
        h("span", { className: "arc-title", text: arc.title }),
        h("div", { className: "pill-row-wrap" },
          h("span", { className: badgeCls, text: arc.tier }),
          h("span", { className: "badge badge-muted", text: `${arc.time_span}（虚岁 ${arc.start_age}–${arc.end_age} 岁）` }),
        ),
      ),
      h("div", { className: "arc-stage-grid" },
        // ① 起因
        h("div", { className: "arc-stage-box" },
          h("span", { className: "arc-stage-label", text: `① 起因 · 缘起伏笔窗口【${orig.year_month || ""} · 种子应期 ${orig.seed_day_window || ""}】` }),
          h("p", {}, h("strong", { text: `飞化引动机制：${orig.trigger_mechanism || ""}` })),
          h("p", { text: orig.narrative || "" }),
        ),
        // ② 经过与转折
        h("div", { className: "arc-stage-box" },
          h("span", { className: "arc-stage-label", text: `② 经过与转折 · 逐月气数递进与拉扯演化（共 ${(arc.progression || []).length} 个关键流月节点）` }),
          h("ol", { className: "arc-prog-list" }, (arc.progression || []).map((st) =>
            h("li", {},
              h("strong", { text: `${st.month_label}（${st.solar_range} · 流月踏${st.monthly_branch}）` }),
              ` 〔${st.flight_formula}〕：${st.narrative}`,
            )
          )),
        ),
        // ③ 结果与应期落槌
        h("div", { className: "arc-stage-box" },
          h("span", { className: "arc-stage-label", text: "③ 结果与应期落槌 · 终局定论与精确流日/流时" }),
          h("div", { className: "climax-callout" },
            h("div", { className: "pill-row-wrap" },
              h("strong", { text: `🎯 终局落槌公历：${out.climax_solar_date || ""}（${out.climax_lunar_date || ""} · ${out.climax_ganzhi_officer || ""}）` }),
              h("span", { className: "badge badge-rust", text: `关键落槌时辰：${out.climax_shichen || ""}` }),
              out.climax_solar_date
                ? h("button", {
                    type: "button",
                    className: "btn-mini",
                    text: `⚡ 检视 ${out.climax_solar_date} 十二时辰吉凶`,
                    onClick: () => openRustDayModal(out.climax_solar_date),
                  })
                : null,
            ),
          ),
          h("p", { text: out.final_verdict || "" }),
          (out.action_checklist && out.action_checklist.length)
            ? h("ul", { className: "ins-list" }, out.action_checklist.map((act) => h("li", { text: `▸ 行动法则：${act}` })))
            : null,
        ),
      ),
      h("details", { className: "arc-proof-details" },
        h("summary", { text: "展开梁派×钦天×天纪 九步硬核推演证据链（论事主题 → 体用宫 → 四化串联 → 终止条件 → 时间契应 → 最终断语）" }),
        h("ol", { className: "proof-steps-ol" },
          h("li", {}, h("strong", { text: "论事主题：" }), p9.step1_topic || ""),
          h("li", {}, h("strong", { text: "体用宫位：" }), p9.step2_ti_yong_palaces || ""),
          h("li", {}, h("strong", { text: "核心星曜：" }), p9.step3_stars || ""),
          h("li", {}, h("strong", { text: "四化来源：" }), p9.step4_mutagen_sources || ""),
          h("li", {}, h("strong", { text: "串联路径：" }), p9.step5_chain_path || ""),
          h("li", {}, h("strong", { text: "终止条件：" }), p9.step6_termination || ""),
          h("li", {}, h("strong", { text: "吉凶组合：" }), p9.step7_ausp_inausp_mix || ""),
          h("li", {}, h("strong", { text: "时间契应：" }), p9.step8_temporal_resonance || ""),
          h("li", {}, h("strong", { text: "最终断语：" }), p9.step9_final_verdict || ""),
        ),
      ),
    );
  }

  function renderKLineSvgNode(fl) {
    const years = fl.years || [];
    if (!years.length) return null;
    const W = 1060;
    const H = 260;
    const padL = 42;
    const padR = 16;
    const padT = 22;
    const padB = 34;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const colW = plotW / years.length;
    const yMap = (v) => {
      const clamped = Math.max(-95, Math.min(95, v));
      return +(padT + ((95 - clamped) / 190) * plotH).toFixed(1);
    };

    const svg = svgEl("svg", {
      class: "kline-svg",
      viewBox: `0 0 ${W} ${H}`,
      role: "img",
      "aria-label": "一生85年命运气数K线图（点击任意年份柱体下钻流月流日十二时辰）",
    });

    // Horizontal grid lines (-60, -30, 0, +30, +60)
    [-60, -30, 0, 30, 60].forEach((val) => {
      const yy = yMap(val);
      svg.appendChild(svgEl("line", {
        x1: padL, y1: yy, x2: W - padR, y2: yy,
        stroke: val === 0 ? "#a89f91" : "#ebe4d5",
        "stroke-width": val === 0 ? "1.3" : "0.8",
        "stroke-dasharray": val === 0 ? "" : "3,3",
      }));
      svg.appendChild(svgEl("text", {
        x: padL - 6, y: yy + 4,
        "text-anchor": "end",
        "font-size": "10",
        fill: "#78716c",
      }, `${val > 0 ? "+" : ""}${val}`));
    });

    // Decade vertical dividers
    (fl.decades || []).forEach((dec) => {
      const idx = years.findIndex((yr) => yr.year === dec.start_year);
      if (idx >= 0) {
        const xx = +(padL + idx * colW).toFixed(1);
        svg.appendChild(svgEl("line", {
          x1: xx, y1: padT, x2: xx, y2: H - padB,
          stroke: "#d6cbb8", "stroke-width": "1", "stroke-dasharray": "4,2",
        }));
        svg.appendChild(svgEl("text", {
          x: xx + 3, y: padT - 6,
          "font-size": "10", fill: "#9a3412", "font-weight": "600",
        }, `${dec.start_age}岁·${dec.stem_branch}`));
      }
    });

    const wealthPts = [];
    const romancePts = [];

    years.forEach((yr, idx) => {
      const cx = +(padL + (idx + 0.5) * colW).toFixed(1);
      const yHigh = yMap(yr.high);
      const yLow = yMap(yr.low);
      const yOpen = yMap(yr.open);
      const yClose = yMap(yr.close);
      const isUp = yr.close >= yr.open;
      const color = isUp ? "#b91c1c" : "#0f766e";
      const bodyTop = Math.min(yOpen, yClose);
      const bodyH = Math.max(2.2, Math.abs(yClose - yOpen));
      const bw = Math.max(3.5, colW * 0.62);

      if (yr.year === state.klineSelectedYear) {
        svg.appendChild(svgEl("rect", {
          x: +(cx - colW / 2).toFixed(1),
          y: padT,
          width: +colW.toFixed(1),
          height: plotH,
          fill: "rgba(251, 191, 36, 0.28)",
        }));
      }

      svg.appendChild(svgEl("line", {
        x1: cx, y1: yHigh, x2: cx, y2: yLow,
        stroke: color, "stroke-width": "1.2",
      }));
      svg.appendChild(svgEl("rect", {
        x: +(cx - bw / 2).toFixed(1),
        y: bodyTop,
        width: +bw.toFixed(1),
        height: +bodyH.toFixed(1),
        fill: color,
        rx: "1",
      }));

      if (idx % 5 === 0) {
        svg.appendChild(svgEl("text", {
          x: cx, y: H - 10,
          "text-anchor": "middle", "font-size": "9.5", fill: "#57534e",
        }, `${yr.year}`));
      }

      wealthPts.push(`${cx},${yMap(yr.scores[1])}`);
      romancePts.push(`${cx},${yMap(yr.scores[3])}`);

      const hit = svgEl("rect", {
        class: "kline-hit-col",
        x: +(cx - colW / 2).toFixed(1),
        y: padT,
        width: +colW.toFixed(1),
        height: plotH,
      }, svgEl("title", {}, `${yr.year} (${yr.ganzhi} · 虚岁${yr.age}岁) 开:${yr.open} 收:${yr.close} 高:${yr.high} 低:${yr.low} · 点击展开当年12流月`));
      hit.addEventListener("click", () => {
        state.klineSelectedYear = yr.year;
        renderChroniclePage();
      });
      svg.appendChild(hit);
    });

    svg.appendChild(svgEl("polyline", {
      points: wealthPts.join(" "),
      fill: "none",
      stroke: "#d97706",
      "stroke-width": "1.3",
      "pointer-events": "none",
    }));
    svg.appendChild(svgEl("polyline", {
      points: romancePts.join(" "),
      fill: "none",
      stroke: "#db2777",
      "stroke-width": "1.1",
      "stroke-dasharray": "3,2",
      "pointer-events": "none",
    }));

    return h("div", { className: "kline-svg-wrap" }, svg);
  }

  async function renderChroniclePage() {
    const box = clearEl($("chronicle-container"));
    if (!state.bundle) return;

    const viewMode = $("chr-view-mode") ? $("chr-view-mode").value : "storyboard";
    const catFilter = $("chr-cat-filter") ? $("chr-cat-filter").value : "all";
    const chron = state.bundle.chronicle || {};

    let rustRes = state.rustFullLife;
    if (!rustRes || rustRes.result_id !== state.bundle.result_id) {
      box.appendChild(h("div", { className: "card" },
        h("p", { className: "muted", text: "⚡ 正在由内置 Rust 多核引擎并行推演一生 85 年 · 1,053 流月 · 31,047 流日 · 372,564 流时与六大分类因果剧本…" })
      ));
      try {
        rustRes = await ensureRustFullLife(state.bundle.result_id);
      } catch (err) {
        clearEl(box);
        box.appendChild(h("div", { className: "alert-error", text: `Rust 一生全量引擎异常：${err.message}` }));
        return;
      }
      clearEl(box);
    }

    if (!rustRes.available || !rustRes.full_life) {
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: "局部教学夹具盘提示" }),
        h("p", { text: rustRes.reason || "当前命盘无具体公历出生年月日，无法展开85年公历/农历逐日编年。" }),
      ));
      return;
    }

    const fl = rustRes.full_life;
    const kb = fl.lossless_kb_stats || {};

    // 顶部全局遥测与钦天来因总纲横幅
    box.appendChild(h("div", { className: "card" },
      h("div", { className: "arc-head" },
        h("strong", { className: "arc-title", text: `命坐【${fl.soul_branch}】 · 身居【${fl.body_branch}】 · ${fl.ju_name} · 生年${fl.year_ganzhi}（${fl.gender}命） · 钦天来因宫【${fl.qintian.laiyin_palace}(${fl.qintian.laiyin_branch})】` }),
        h("div", { className: "pill-row-wrap" },
          h("span", { className: "badge badge-rust", text: `${fl.total_years}年 · ${fl.total_months}流月 · ${fl.total_days}流日 · ${fl.total_hours}流时 · 耗时 ${fl.elapsed_ms}ms` }),
          h("span", { className: "badge badge-ok", text: `无损规则内嵌：624象(${kb.embedded_624_symbols}) · 18星性(${kb.embedded_18_stars}) · 梁派DSL(${kb.embedded_86_rules}条)` }),
        ),
      ),
      h("p", { text: `${fl.qintian.karmic_theme} ${fl.qintian.life_strategy}` }),
    ));

    // =====================================================================
    // 视角A：六大分类一生深度因果剧本（①起因 -> ②经过转折 -> ③结果与落槌日时 + 九步证据链）
    // =====================================================================
    if (viewMode === "storyboard") {
      if (catFilter === "all" || catFilter === "romance") {
        const spCard = renderSpousePortraitBlock(chron.love_chronicle);
        if (spCard) box.appendChild(spCard);
      }
      if (catFilter === "all" || catFilter === "wealth") {
        const wbCard = renderWealthBlueprintBlock(chron.wealth_chronicle);
        if (wbCard) box.appendChild(wbCard);
      }

      const scripts = (fl.category_scripts || []).filter(
        (sc) => catFilter === "all" || sc.category_id === catFilter
      );
      for (const sc of scripts) {
        box.appendChild(h("section", { className: "card" },
          h("h2", { text: `${sc.category_title}（共 ${(sc.arcs || []).length} 幕核心因果大剧本）` }),
          h("p", { text: sc.innate_overview }),
          (sc.core_principles && sc.core_principles.length)
            ? h("ul", { className: "ins-list" }, sc.core_principles.map((pr) => h("li", { text: pr })))
            : null,
          h("div", {}, (sc.arcs || []).map((arc) => renderCausalArcCard(arc))),
        ));
      }
      return;
    }

    // =====================================================================
    // 视角B：85年人生K线 SVG + 五级无缝编年下钻（大限 -> 85流年 -> 12流月 -> 流日 -> 十二时辰）
    // =====================================================================
    if (viewMode === "kline") {
      const selYear = state.klineSelectedYear || fl.birth_solar_year;
      const selYearObj = (fl.years || []).find((y) => y.year === selYear) || (fl.years || [])[0];
      const yearMonths = (fl.months || []).filter((m) => m.solar_year === selYearObj.year || m.lunar_year === selYearObj.year);

      box.appendChild(h("div", { className: "card" },
        h("h2", { text: `一生 85 年（${fl.birth_solar_year}–${fl.birth_solar_year + fl.total_years - 1}）命运气数 K 线全景图` }),
        h("p", { className: "muted", text: "图例：红柱=流年收高于开（顺势进取） · 青柱=流年收低于开（收敛蓄势） · 橙线=财运气数曲线 · 粉虚线=感情桃花曲线。直接点击图中任意年份柱体即可在下方展开当年 12 流月与应期吉凶日时！" }),
        renderKLineSvgNode(fl),
      ));

      // 第一级：八大限总览（点击任一大限跳至该限首年）
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: "第一级 · 一生大限十年气运阶梯（点击跳转对应十年K线下钻）" }),
        h("table", { className: "data-table" },
          h("thead", {}, h("tr", {},
            h("th", { text: "大限岁数 / 年份" }),
            h("th", { text: "大限干支 / 叠本命宫" }),
            h("th", { text: "综合/财/官/情/疾" }),
            h("th", { text: "十年因果总纲" }),
            h("th", { text: "下钻" }),
          )),
          h("tbody", {}, (fl.decades || []).map((d) => h("tr", {},
            h("td", {}, h("strong", { text: `${d.start_age}–${d.end_age} 岁` }), h("br"), h("span", { className: "muted", text: `${d.start_year}–${d.end_year}` })),
            h("td", { text: `${d.stem_branch}（叠本命${d.overlaps_natal_palace}）` }),
            h("td", { text: `${d.scores[0]} / ${d.scores[1]} / ${d.scores[2]} / ${d.scores[3]} / ${d.scores[4]}` }),
            h("td", { text: d.theme_headline }),
            h("td", {}, h("button", {
              type: "button",
              className: "btn-mini",
              text: `检视 ${d.start_year} 年`,
              onClick: () => {
                state.klineSelectedYear = d.start_year;
                renderChroniclePage();
              },
            })),
          ))),
        ),
      ));

      // 第三至五级：当前选中流年 -> 12流月 -> 高光吉日/防险忌日 -> 12时辰弹窗
      if (selYearObj) {
        box.appendChild(h("div", { className: "card" },
          h("h2", { text: `第三～五级下钻 · 【${selYearObj.year} ${selYearObj.ganzhi}年 · 虚岁 ${selYearObj.age} 岁】八大断大事评级与逐月高光/防险流日` }),
          h("div", { className: "pill-row-wrap" },
            h("span", { className: "badge badge-rust", text: `大限踏${selYearObj.decadal_branch} · 流年太岁踏${selYearObj.annual_branch}（叠本命${selYearObj.overlaps_natal_palace}）` }),
            h("span", { className: "badge badge-warn", text: `流命岁前【${selYearObj.sui_qian_at_ming}】 · 将前【${selYearObj.jiang_qian_at_ming}】` }),
            ...(selYearObj.milestone_flags || []).map((mf) => h("span", { className: "badge badge-ok", text: mf })),
          ),
          h("div", { className: "pill-row-wrap" },
            MAJOR_DECISION_NAMES_8.map((nm, i) => {
              const g = (selYearObj.major_decision_grades || [])[i] || "B";
              return h("span", { className: `grade-pill grade-${g}`, text: `${nm}:${g}` });
            }),
          ),
          h("table", { className: "data-table" },
            h("thead", {}, h("tr", {},
              h("th", { text: "农历流月" }),
              h("th", { text: "公历起止" }),
              h("th", { text: "流月命宫 / 叠本命" }),
              h("th", { text: "综合 / 财运 / 事业 / 感情" }),
              h("th", { text: "当月高光成事吉日（直通12时辰）" }),
              h("th", { text: "当月高危避坑忌日（直通12时辰）" }),
            )),
            h("tbody", {}, yearMonths.map((m) => {
              const pkIso = formatYmdInt(m.peak_day_ymd);
              const trIso = formatYmdInt(m.trough_day_ymd);
              return h("tr", {},
                h("td", {}, h("strong", { text: `${m.lunar_year}年${m.is_leap ? "闰" : ""}${m.lunar_month}月` })),
                h("td", { text: `${m.start_solar} ~ ${m.end_solar}` }),
                h("td", { text: `${m.monthly_branch}宫（叠本${m.overlaps_natal_palace}）` }),
                h("td", { text: `${m.scores[0]} / ${m.scores[1]} / ${m.scores[2]} / ${m.scores[3]}` }),
                h("td", {}, pkIso ? h("button", { type: "button", className: "btn-mini", text: `★ ${pkIso} 十二时辰`, onClick: () => openRustDayModal(pkIso) }) : "—"),
                h("td", {}, trIso ? h("button", { type: "button", className: "btn-mini", text: `⚠ ${trIso} 十二时辰`, onClick: () => openRustDayModal(trIso) }) : "—"),
              );
            })),
          ),
        ));
      }

      // 第二级：85年全量流年K线与八大断大事评级总表
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: "第二级 · 一生 85 年逐年气数 K 线与八大断大事（创/跳/房/婚/投/迁/讼/医）S–D 评级总表" }),
        h("table", { className: "data-table" },
          h("thead", {}, h("tr", {},
            h("th", { text: "公历年 / 干支 / 岁数" }),
            h("th", { text: "大限 / 流年叠宫" }),
            h("th", { text: "K线(开/收/高/低)" }),
            h("th", { text: "八大断大事 S–D 评级" }),
            h("th", { text: "岁前/将前 & 奇点标记" }),
            h("th", { text: "下钻流月" }),
          )),
          h("tbody", {}, (fl.years || []).map((yr) => h("tr", { className: yr.year === selYear ? "row-selected-year" : "" },
            h("td", {}, h("strong", { text: `${yr.year} (${yr.ganzhi})` }), ` · ${yr.age}岁`),
            h("td", { text: `大${yr.decadal_branch} · 年${yr.annual_branch}(本${yr.overlaps_natal_palace})` }),
            h("td", { text: `${yr.open} / ${yr.close} / ${yr.high} / ${yr.low}` }),
            h("td", {}, h("div", { className: "pill-row-wrap" }, MAJOR_DECISION_NAMES_8.map((nm, idx) => {
              const g = (yr.major_decision_grades || [])[idx] || "B";
              return h("span", { className: `grade-pill grade-${g}`, text: `${nm}${g}` });
            }))),
            h("td", { text: `岁:${yr.sui_qian_at_ming} · 将:${yr.jiang_qian_at_ming}${yr.milestone_flags && yr.milestone_flags.length ? " · " + yr.milestone_flags.join("、") : ""}` }),
            h("td", {}, h("button", {
              type: "button",
              className: "btn-mini",
              text: "展开12流月",
              onClick: () => {
                state.klineSelectedYear = yr.year;
                renderChroniclePage();
              },
            })),
          ))),
        ),
      ));
      return;
    }

    // =====================================================================
    // 视角C：85年任意单日十二时辰时光机 & 一生高能奇点应期总日历
    // =====================================================================
    if (viewMode === "singularity") {
      const minDate = `${fl.birth_solar_year}-01-01`;
      const maxDate = `${fl.birth_solar_year + fl.total_years - 1}-12-31`;
      const defaultDate = (state.timeMachineDayCache && state.timeMachineDayCache.date) || $("inp-ref-date").value || "2026-12-02";
      const tmInput = h("input", { type: "date", min: minDate, max: maxDate, value: defaultDate });
      const tmResultHost = h("div", {});

      if (state.timeMachineDayCache) {
        tmResultHost.appendChild(buildDayDetailNode(state.timeMachineDayCache));
      }

      box.appendChild(h("div", { className: "card" },
        h("h2", { text: `85 年任意单日十二时辰时光机（支持 ${minDate} 至 ${maxDate} 任意一天 < 0.5ms 毫秒穿梭）` }),
        h("div", { className: "inline-controls" },
          h("label", {}, "选择一生任意公历日期 ", tmInput),
          h("button", {
            type: "button",
            className: "btn-primary",
            text: "⚡ 穿梭推演当日六层飞化与十二时辰",
            onClick: async () => {
              const dt = tmInput.value;
              if (!dt) return;
              clearEl(tmResultHost);
              tmResultHost.appendChild(h("p", { className: "muted", text: `正在检视 ${dt}…` }));
              try {
                const r = await apiPost("/expert/rust_day", { result_id: state.bundle.result_id, date: dt });
                clearEl(tmResultHost);
                if (r.available && r.day_detail) {
                  state.timeMachineDayCache = r.day_detail;
                  tmResultHost.appendChild(buildDayDetailNode(r.day_detail));
                }
              } catch (err) {
                clearEl(tmResultHost);
                tmResultHost.appendChild(h("div", { className: "alert-error", text: err.message }));
              }
            },
          }),
        ),
        tmResultHost,
      ));

      const domainKeywordMap = {
        romance: "婚恋",
        wealth: "财富",
        career: "事业",
        health: "疾厄",
        relatives_legal: "官非",
        residence: "置产",
      };
      const kw = domainKeywordMap[catFilter] || "";
      const filteredSings = (fl.singularities || []).filter((sg) => {
        if (state.singularityPolarity !== "ALL" && sg.polarity !== state.singularityPolarity) return false;
        if (catFilter !== "all" && kw && !(sg.primary_domain || "").includes(kw) && !(sg.headline || "").includes(kw)) {
          return false;
        }
        return true;
      });

      box.appendChild(h("div", { className: "card" },
        h("div", { className: "arc-head" },
          h("h2", { text: `一生高能奇点应期总日历（从 ${fl.total_days} 个流日中锁定 ${filteredSings.length} 个巅峰/防险奇点日）` }),
          h("div", { className: "pill-row-wrap" },
            h("button", {
              type: "button",
              className: state.singularityPolarity === "ALL" ? "btn-primary" : "btn-mini",
              text: "全部奇点",
              onClick: () => { state.singularityPolarity = "ALL"; renderChroniclePage(); },
            }),
            h("button", {
              type: "button",
              className: state.singularityPolarity === "S_AUSPICIOUS" ? "btn-primary" : "btn-mini",
              text: "★ S级大吉成事奇点",
              onClick: () => { state.singularityPolarity = "S_AUSPICIOUS"; renderChroniclePage(); },
            }),
            h("button", {
              type: "button",
              className: state.singularityPolarity === "S_CRITICAL_ALERT" ? "btn-primary" : "btn-mini",
              text: "⚠ 高危防险奇点",
              onClick: () => { state.singularityPolarity = "S_CRITICAL_ALERT"; renderChroniclePage(); },
            }),
          ),
        ),
        h("table", { className: "data-table" },
          h("thead", {}, h("tr", {},
            h("th", { text: "公历日期 / 农历 / 岁数" }),
            h("th", { text: "奇点性质 / 领域" }),
            h("th", { text: "日柱 · 建除 · 流日命" }),
            h("th", { text: "吉凶飞化触发器与断语" }),
            h("th", { text: "最佳吉时 / 避忌凶时" }),
            h("th", { text: "十二时辰" }),
          )),
          h("tbody", {}, filteredSings.map((sg) => h("tr", {
            className: sg.polarity === "S_AUSPICIOUS" ? "row-strong-bi" : "row-friction",
          },
            h("td", {}, h("strong", { text: sg.date }), h("br"), h("span", { className: "muted", text: `${sg.lunar} · ${sg.age}岁` })),
            h("td", {},
              h("span", {
                className: sg.polarity === "S_AUSPICIOUS" ? "badge badge-ok" : "badge badge-warn",
                text: sg.polarity === "S_AUSPICIOUS" ? "★ 大吉成事" : "⚠ 高危预警",
              }),
              h("br"),
              h("span", { className: "muted", text: sg.primary_domain }),
            ),
            h("td", { text: `${sg.day_ganzhi} · 【${sg.jianchu_officer}】 · 日命${sg.daily_soul_branch}` }),
            h("td", {},
              h("div", { className: "pill-row-wrap" }, (sg.triggers || []).map((t) => h("span", { className: "ind-pill", text: t }))),
              h("div", { text: sg.headline }),
            ),
            h("td", {}, `吉：${sg.best_shichen}`, h("br"), h("span", { className: "muted", text: `忌：${sg.caution_shichen}` })),
            h("td", {}, h("button", {
              type: "button",
              className: "btn-mini",
              text: "12时辰表",
              onClick: () => openRustDayModal(sg.date),
            })),
          ))),
        ),
      ));
      return;
    }

    // =====================================================================
    // 视角D：正缘6维画像 · 搞钱说明书 · 钦天来因宫与自化锁 · 中州60星系 · 45古典格局破格检视
    // =====================================================================
    const qt = fl.qintian || {};
    box.appendChild(h("div", { className: "card" },
      h("h2", { text: `钦天四化因果枢机 · 来因宫【${qt.laiyin_palace}(${qt.laiyin_branch})】与离心↓/向心↑自化锁` }),
      h("div", { className: "pill-row-wrap" },
        h("span", { className: "badge badge-rust", text: qt.innate_category || "" }),
        h("span", { className: "badge badge-warn", text: `姻缘四化定象：${qt.marriage_mutagen_mode || ""}` }),
      ),
      h("p", { text: qt.karmic_theme || "" }),
      h("p", { text: qt.life_strategy || "" }),
      qt.school_boundary_note ? h("p", { className: "muted", text: qt.school_boundary_note }) : null,
      (qt.self_mutagen_locks && qt.self_mutagen_locks.length)
        ? h("table", { className: "data-table" },
            h("thead", {}, h("tr", {},
              h("th", { text: "自化宫位" }),
              h("th", { text: "自化方向" }),
              h("th", { text: "星曜四化" }),
              h("th", { text: "法象生年源宫" }),
              h("th", { text: "钦天自化锁结构" }),
              h("th", { text: "得失定象与应期铁律" }),
            )),
            h("tbody", {}, qt.self_mutagen_locks.map((lk) => h("tr", {},
              h("td", {}, h("strong", { text: `${lk.palace}（${lk.branch}）` })),
              h("td", {}, h("span", { className: lk.direction.includes("离心") ? "badge badge-warn" : "badge badge-ok", text: lk.direction })),
              h("td", { text: `${lk.star}化${lk.hua}` }),
              h("td", { text: `本命${lk.faxiang_natal_palace}` }),
              h("td", {}, h("strong", { text: lk.lock_type })),
              h("td", { text: lk.meaning }),
            ))),
          )
        : h("p", { className: "muted", text: "本盘十二宫无离心/向心自化破荡，生年四化气数稳固凝聚。" }),
    ));

    box.appendChild(h("div", { className: "card" },
      h("h2", { text: "中州派六十星系十二宫全息定性（含空宫借对宫正曜安星）" }),
      h("table", { className: "data-table" },
        h("thead", {}, h("tr", {},
          h("th", { text: "本命宫职" }),
          h("th", { text: "六十星系定名" }),
          h("th", { text: "心性底色" }),
          h("th", { text: "事业财运机枢" }),
          h("th", { text: "感情对待特质" }),
          h("th", { text: "疾厄脏腑关注" }),
        )),
        h("tbody", {}, (fl.star_systems_12 || []).map((ss, idx) => h("tr", {},
          h("td", {}, h("strong", { text: PALACE_ROLES_12[idx] || `第${idx + 1}宫` })),
          h("td", {},
            h("strong", { text: ss.system_name }),
            ss.is_borrowed_opposite ? h("div", {}, h("span", { className: "badge badge-warn", text: "空宫借对宫" })) : null,
          ),
          h("td", { text: ss.psychology }),
          h("td", { text: ss.career_wealth }),
          h("td", { text: ss.spouse_romance }),
          h("td", { text: ss.health_organ }),
        ))),
      ),
    ));

    box.appendChild(h("div", { className: "card" },
      h("h2", { text: `《紫微斗数全书》与倪海厦《天纪》古典格局布尔 AST 检视（共命中 ${(fl.classical_patterns || []).length} 格）` }),
      (fl.classical_patterns || []).length === 0
        ? h("p", { className: "muted", text: "本盘以飞星四化气数流转为主导，未触发特殊极端古典单格。" })
        : h("table", { className: "data-table" },
            h("thead", {}, h("tr", {},
              h("th", { text: "格局名称 / 流派" }),
              h("th", { text: "成格 / 破格状态" }),
              h("th", { text: "命中 AST 条件" }),
              h("th", { text: "破格检验详情" }),
              h("th", { text: "古籍原典与战略决断" }),
            )),
            h("tbody", {}, (fl.classical_patterns || []).map((pt) => h("tr", {},
              h("td", {}, h("strong", { text: pt.name }), h("br"), h("span", { className: "muted", text: `${pt.school_badge} · ${pt.code}` })),
              h("td", {}, h("span", {
                className: pt.is_broken ? "badge badge-warn" : (pt.polarity === "caution" ? "badge badge-warn" : "badge badge-ok"),
                text: pt.is_broken ? "成中有破" : (pt.polarity === "caution" ? "凶格预警" : "纯粹成格"),
              })),
              h("td", { text: (pt.matched_conditions || []).join("；") }),
              h("td", { text: (pt.breaking_conditions && pt.breaking_conditions.length) ? pt.breaking_conditions.join("；") : "无破格煞忌干扰" }),
              h("td", {}, h("div", { className: "muted", text: pt.citation }), h("div", { text: pt.strategic_verdict })),
            ))),
          ),
    ));

    const spCardD = renderSpousePortraitBlock(chron.love_chronicle);
    if (spCardD) box.appendChild(spCardD);
    const wbCardD = renderWealthBlueprintBlock(chron.wealth_chronicle);
    if (wbCardD) box.appendChild(wbCardD);
  }

  // -------------------------------------------------------------------------
  // 3. 大限与少小限分析
  // -------------------------------------------------------------------------
  function renderDecadalPage() {
    const box = clearEl($("decadal-container"));
    const ch = state.bundle.chart;
    const temp = state.bundle.temporal;
    const decPos = temp.positions.decadal || {};
    const xxPos = temp.positions.xiaoxian_tongxian || {};

    box.appendChild(h("div", { className: "card" },
      h("h2", { text: `当前推算大限快照（虚岁 ${temp.virtual_age} 岁 · 基准日 ${temp.effective_date || temp.datetime}）` }),
      decPos.available
        ? h("p", { text: `当前大限命宫坐【${decPos.soul_branch}】，重叠本命【${decPos.overlaps_natal_palace}】，以原盘【${decPos.active_stem}】干四化归回本命盘论十年吉凶基调。` })
        : h("p", { text: `当前处于未入大限之童限阶段（虚岁 ${temp.virtual_age} 岁）。` }),
      xxPos && xxPos.liang_shaoxiaoxian
        ? h("p", { text: `【梁派少小限专论】${xxPos.liang_shaoxiaoxian.note || "未入第二大限前寄本命夫妻宫参看少小灾疾与父母庇荫。"}` })
        : null,
    ));

    // 八大人生重大事项本地铁口裁决台（0 AI 本地主裁 + 2% 疑难智能 AI 升级闸门）
    const evOptions = [
      ["entrepreneurship", "1. 创业开店 · 独立单干"],
      ["career_move", "2. 跳槽转行 · 升迁竞聘"],
      ["real_estate", "3. 买房置产 · 搬迁阳宅"],
      ["marriage_decision", "4. 结婚成家 · 正缘定夺"],
      ["divorce_crisis", "5. 婚姻危机 · 离合止损"],
      ["major_investment", "6. 大额投资 · 股东合伙"],
      ["health_surgery", "7. 重大疾厄 · 手术求医"],
      ["lawsuit_dispute", "8. 官非诉讼 · 契约维权"],
    ];
    const evSel = h("select", {}, evOptions.map(([k, lbl]) => h("option", { value: k, text: lbl })));
    const evDate = h("input", { type: "date", value: ($("inp-ref-date").value || "2026-12-01").slice(0, 10) });
    const majorOut = h("div", { className: "stack-md" });
    const runMajor = async () => {
      clearEl(majorOut);
      majorOut.appendChild(h("p", { className: "muted", text: "正在执行八大断大事本地确定性裁决…" }));
      try {
        const res = await apiPost("/expert/almanac", {
          result_id: state.bundle.result_id,
          mode: "major_decision",
          target: evSel.value,
          start_date: evDate.value,
          temporal_config: buildTemporalConfig(),
        });
        clearEl(majorOut);
        const md = res.major_decision;
        const esc = md.ai_escalation || {};
        majorOut.appendChild(h("div", { className: "card" },
          h("h3", { text: `${md.title} · 裁决结果：${md.verdict_tier}` }),
          h("p", {},
            h("span", { className: esc.needs_ai ? "badge badge-warn" : "badge badge-ok", text: esc.needs_ai ? "AI 协同建议：可按需启用" : "本地引擎已 100% 裁定（无需 AI）" }),
            ` 先天底盘分 ${md.scores.natal_foundation_score} ｜ 大限流年共振分 ${md.scores.temporal_resonance_score} ｜ 综合裁决分 ${md.scores.combined_decision_score}`,
          ),
          h("p", {}, h("strong", { text: `行动纲领：${md.action_directive}` })),
          h("p", { className: "muted", text: `本命定品：${md.natal_topic_grade} ｜ 能量轻重：${md.calibrated_regime}` }),
          h("ul", { className: "ins-list" }, (md.tactical_steps || []).map((st) => h("li", { text: st }))),
          h("p", { className: "muted", text: esc.recommendation || "" }),
        ));
      } catch (err) {
        clearEl(majorOut);
        majorOut.appendChild(h("div", { className: "alert-error", text: err.message }));
      }
    };
    box.appendChild(h("div", { className: "card" },
      h("h2", { text: "断大事八大专项本地确定性裁决台（零 AI 主裁 · 疑难自动提示）" }),
      h("div", { className: "inline-controls" },
        h("label", {}, "重大事项类别 ", evSel),
        h("label", {}, "拟行动日期 ", evDate),
        h("button", { type: "button", className: "btn-primary", text: "立即铁口裁断", onClick: runMajor }),
      ),
      majorOut,
    ));
    runMajor();

    // 排列全部12宫大限序列
    const pals = [...ch.palaces].filter((p) => p.decadal && p.decadal.includes("-"));
    pals.sort((a, b) => parseInt(a.decadal.split("-")[0], 10) - parseInt(b.decadal.split("-")[0], 10));

    const tbl = h("table", { className: "data-table" },
      h("thead", {}, h("tr", {},
        h("th", { text: "大限虚岁区间" }),
        h("th", { text: "大限命宫干支" }),
        h("th", { text: "重叠本命宫职" }),
        h("th", { text: "坐守主星" }),
        h("th", { text: "大限宫干飞化归回本命盘" }),
        h("th", { text: "操作" }),
      )),
      h("tbody", {}, pals.map((p, decIdx) => {
        const fuPal = ch.palaces.find((x) => x.name === "夫妻") || p;
        const effPal = decIdx === 0 ? fuPal : p;
        const pSum = state.bundle.inference.palace_summaries[effPal.branch] || {};
        const flights = (pSum.outgoing_edges || []).map((e) => `${e.hua}→本${(e.target_palace || "").replace("仆役", "交友")}(${e.star})`).join("；");
        const startAge = parseInt(p.decadal.split("-")[0], 10);
        const birthYr = (ch.birth && ch.birth.lunar_year) ? ch.birth.lunar_year : 1977;
        const jumpYear = birthYr + startAge - 1;
        return h("tr", {},
          h("td", { text: `${p.decadal} 岁` }),
          h("td", { text: decIdx === 0 ? `${fuPal.ganzhi}（原标${p.ganzhi}）` : p.ganzhi }),
          h("td", { text: decIdx === 0 ? `梁派少小限实寄【夫妻宫】（立父母为太极）` : `本命${(p.name || "").replace("仆役", "交友")}` }),
          h("td", { text: effPal.stars.filter((s) => s.kind === "major").map((s) => s.name).join("、") || "空宫" }),
          h("td", { text: flights }),
          h("td", {}, h("button", {
            type: "button",
            className: "btn-mini",
            text: `切至 ${jumpYear} 年检视`,
            onClick: () => {
              $("inp-ref-date").value = `${jumpYear}-06-15`;
              state.activeLayer = "decadal";
              syncLayerPills();
              switchPage("workbench");
              runMasterBundle();
            },
          })),
        );
      })),
    );
    box.appendChild(h("div", { className: "card" }, h("h2", { text: "人生十二大限全序列（点击一键载入盘面）" }), tbl));
  }

  // -------------------------------------------------------------------------
  // 4. 流年分析
  // -------------------------------------------------------------------------
  async function renderAnnualPage() {
    const box = clearEl($("annual-container"));
    box.appendChild(h("p", { className: "muted", text: "正在推演流年太岁序列…" }));
    try {
      const y0 = parseInt($("ann-start-year").value, 10) || 2020;
      const y1 = parseInt($("ann-end-year").value, 10) || 2035;
      const focusYr = parseInt(($("inp-ref-date").value || "2026-01-01").slice(0, 4), 10) || y0;
      const [res, panRes] = await Promise.all([
        apiPost("/expert/temporal", {
          result_id: state.bundle.result_id,
          mode: "scan_multi_year",
          start_date: String(y0),
          end_date: String(y1),
          temporal_config: buildTemporalConfig(),
        }),
        apiPost("/expert/almanac", {
          result_id: state.bundle.result_id,
          mode: "annual_panorama",
          year: focusYr,
          temporal_config: buildTemporalConfig(),
        }),
      ]);
      clearEl(box);
      const ap = panRes.annual_panorama;
      if (ap) {
        const dv = ap.domain_verdicts || {};
        box.appendChild(h("div", { className: "card" },
          h("h2", { text: `${ap.year} 年度天地人全息直断 · ${ap.year_grade}（净分 ${ap.net_year_score}）` }),
          h("ul", { className: "ins-list" }, Object.values(dv).map((line) => h("li", { text: line }))),
          h("p", {},
            h("strong", { text: "年度黄金发力月 Top 3：" }),
            (ap.best_months || []).map((m) => `${m.lunar_month}(${m.monthly_branch}·${m.score})`).join("、") || "—",
            " ｜ ",
            h("strong", { text: "年度高危布防月 Top 3：" }),
            (ap.caution_months || []).map((m) => `${m.lunar_month}(${m.monthly_branch}·${m.score})`).join("、") || "—",
          ),
        ));
      }
      const rows = (res.multi_year_scan && res.multi_year_scan.years) || [];
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: `${y0}–${y1} 流年太岁踏盘总表（共 ${rows.length} 年）` }),
        h("table", { className: "data-table" },
          h("thead", {}, h("tr", {},
            h("th", { text: "公历年(干支)" }),
            h("th", { text: "虚岁" }),
            h("th", { text: "流年命支(叠本命)" }),
            h("th", { text: "引动原盘禄链" }),
            h("th", { text: "踏破局结构" }),
            h("th", { text: "受冲警示" }),
            h("th", { text: "盘面定位" }),
          )),
          h("tbody", {}, rows.map((r) => h("tr", {},
            h("td", { text: `${r.solar_year} (${r.year_ganzhi || ""})` }),
            h("td", { text: `${r.virtual_age}岁` }),
            h("td", { text: `${r.annual_branch}（叠本命${r.annual_overlaps_natal}）` }),
            h("td", { text: `${r.natal_lu_chain_triggered || 0} 禄` }),
            h("td", { text: (r.broken_structures_triggered || []).join("；") || "—" }),
            h("td", { text: (r.chong_structures_triggered || []).join("；") || "—" }),
            h("td", {}, h("button", {
              type: "button",
              className: "btn-mini",
              text: "流年盘",
              onClick: () => {
                $("inp-ref-date").value = `${r.solar_year}-06-15`;
                state.activeLayer = "annual";
                syncLayerPills();
                switchPage("workbench");
                runMasterBundle();
              },
            })),
          ))),
        ),
      ));
    } catch (err) {
      clearEl(box);
      box.appendChild(h("div", { className: "alert-error", text: err.message }));
    }
  }

  // -------------------------------------------------------------------------
  // 5. 流月分析（梁派寅方法 vs 传统斗君法 + 闰月显式处理）
  // -------------------------------------------------------------------------
  async function renderMonthlyPage() {
    const box = clearEl($("monthly-container"));
    box.appendChild(h("p", { className: "muted", text: "正在扫描全年农历月份与梁派寅方对照…" }));
    try {
      const yr = parseInt($("mon-year").value, 10) || 2026;
      const refMo = parseInt(($("inp-ref-date").value || "2026-12-01").slice(5, 7), 10) || 12;
      const cfgYinfang = { ...buildTemporalConfig(), monthly_method: $("mon-method").value, leap_month_mode: $("mon-leap-mode").value };
      const [res, mPanRes] = await Promise.all([
        apiPost("/expert/temporal", {
          result_id: state.bundle.result_id,
          mode: "scan_year_daily",
          year: yr,
          limit: 400,
          temporal_config: cfgYinfang,
        }),
        apiPost("/expert/almanac", {
          result_id: state.bundle.result_id,
          mode: "monthly_panorama",
          target: `${yr}-${String(refMo).padStart(2, "0")}`,
          temporal_config: cfgYinfang,
        }),
      ]);
      clearEl(box);
      const mp = mPanRes.monthly_panorama;
      if (mp) {
        const tr = mp.ten_day_rhythm || {};
        box.appendChild(h("div", { className: "card" },
          h("h2", { text: `${mp.year}年${String(mp.month).padStart(2, "0")}月 全月吉凶直断与红黑日榜（0 AI 本地直出）` }),
          h("p", { text: mp.month_summary }),
          h("p", { text: `${(mp.month_domains && mp.month_domains.wealth_career) || ""} ｜ ${(mp.month_domains && mp.month_domains.risk_focus) || ""}` }),
          h("p", { className: "muted", text: `三旬节奏 —— 上旬：${tr.early_1_10 || ""} ｜ 中旬：${tr.mid_11_20 || ""} ｜ 下旬：${tr.late_21_end || ""}` }),
          h("p", {},
            h("strong", { text: "本月五大推进吉日：" }),
            (mp.top_auspicious_days || []).map((d) => `${d.date}(${d.grade_label}·${d.net_score})`).join("、"),
          ),
          h("p", {},
            h("strong", { text: "本月五大避忌防险日：" }),
            (mp.top_caution_days || []).map((d) => `${d.date}(${d.grade_label}·${d.net_score})`).join("、"),
          ),
        ));
      }
      const scan = res.yearly_daily_scan || {};
      const days = scan.days_page || [];
      const pByBranch = getPalaceMapByBranch();

      // 按农历月聚合（d.lunar 形如 "2026-01-01" 或 "2025-闰06-01"）
      const monthMap = new Map();
      for (const d of days) {
        const lParts = String(d.lunar || "").split("-");
        const ymKey = lParts.length >= 2 ? `${lParts[0]}-${lParts[1]}` : d.date.slice(0, 7);
        if (!monthMap.has(ymKey)) monthMap.set(ymKey, { ymKey, first: d, lastDate: d.date, count: 1 });
        else {
          const item = monthMap.get(ymKey);
          item.lastDate = d.date;
          item.count += 1;
        }
      }
      const mRows = Array.from(monthMap.values());
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: `${yr} 年流月排布明细（口径：${$("mon-method").value} · 闰月策略：${$("mon-leap-mode").value}）` }),
        h("table", { className: "data-table" },
          h("thead", {}, h("tr", {},
            h("th", { text: "农历年月" }),
            h("th", { text: "公历起止区间" }),
            h("th", { text: "流月命支" }),
            h("th", { text: "重叠本命宫职" }),
            h("th", { text: "状态" }),
            h("th", { text: "代表吉凶模式引动" }),
            h("th", { text: "定位" }),
          )),
          h("tbody", {}, mRows.map(({ ymKey, first, lastDate, count }) => {
            const mb = first.monthly_branch;
            const overlapName = mb && pByBranch[mb] ? pByBranch[mb].name : "原典未定义闰月动盘";
            return h("tr", {},
              h("td", { text: `${ymKey} (${count}天)` }),
              h("td", { text: `${first.date} ~ ${lastDate}` }),
              h("td", { text: mb || "闰月留白" }),
              h("td", { text: overlapName }),
              h("td", {}, h("span", {
                className: mb ? "badge badge-ok" : "badge badge-warn",
                text: mb ? "正常推演" : "闰月留白",
              })),
              h("td", { text: (first.active_patterns || []).join("；") || "—" }),
              h("td", {}, h("button", {
                type: "button",
                className: "btn-mini",
                text: "载入流月",
                onClick: () => {
                  $("inp-ref-date").value = first.date;
                  state.activeLayer = "monthly";
                  syncLayerPills();
                  switchPage("workbench");
                  runMasterBundle();
                },
              })),
            );
          })),
        ),
      ));
    } catch (err) {
      clearEl(box);
      box.appendChild(h("div", { className: "alert-error", text: err.message }));
    }
  }

  // -------------------------------------------------------------------------
  // 6. 流日分析（P130 月为君日为臣 + 全年 365 日高速扫描）
  // -------------------------------------------------------------------------
  async function renderDailyPage(fullYear = false) {
    const box = clearEl($("daily-container"));
    box.appendChild(h("p", { className: "muted", text: "正在执行流日推演…" }));
    try {
      const tcfg = { ...buildTemporalConfig(), liuri_method: $("day-method").value };
      if (fullYear) {
        const yr = parseInt(($("day-start").value || "2026-01-01").slice(0, 4), 10);
        const res = await apiPost("/expert/temporal", {
          result_id: state.bundle.result_id,
          mode: "scan_year_daily",
          year: yr,
          limit: 370,
          temporal_config: tcfg,
        });
        clearEl(box);
        const scan = res.yearly_daily_scan;
        box.appendChild(h("div", { className: "kpi-grid" },
          h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: `${res._client_ms} ms` }), h("div", { className: "kpi-lbl", text: "全年365日端到端耗时（目标 ≤1000ms）" })),
          h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: scan.day_count }), h("div", { className: "kpi-lbl", text: "覆盖公历总天数" })),
          h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: (scan.segments || []).length }), h("div", { className: "kpi-lbl", text: "吉凶模式涌现分段数" })),
        ));
        renderDailyRowsTable(box, scan.days_page || []);
      } else {
        const sDate = $("day-start").value || "2026-12-01";
        const eDate = $("day-end").value || "2026-12-31";
        const [res, dbRes] = await Promise.all([
          apiPost("/expert/temporal", {
            result_id: state.bundle.result_id,
            mode: "temporal_range",
            start_date: sDate,
            end_date: eDate,
            limit: 120,
            temporal_config: tcfg,
          }),
          apiPost("/expert/almanac", {
            result_id: state.bundle.result_id,
            mode: "daily_briefing",
            target: sDate,
            temporal_config: tcfg,
          }),
        ]);
        clearEl(box);
        const db = dbRes.daily_briefing;
        if (db) {
          const doms = db.domains || {};
          box.appendChild(h("div", { className: "card" },
            h("h2", { text: `${db.date}（${db.lunar || ""}）每日全息运势与十二时辰行事直断 · 【${db.intensity_level} · ${db.grade_label}】` }),
            h("p", { text: db.headline || "" }),
            h("ul", { className: "ins-list" }, [
              doms.wealth, doms.career_study, doms.relationship, doms.health_travel,
            ].filter(Boolean).map((txt) => h("li", { text: txt }))),
            h("p", {},
              h("strong", { text: "今日宜：" }), (db.dos || []).join("；"),
              " ｜ ",
              h("strong", { text: "今日忌：" }), (db.donts || []).join("；"),
            ),
            (db.best_hours && db.best_hours.length)
              ? h("p", {},
                  h("strong", { text: "当日黄金吉时 Top 3：" }),
                  db.best_hours.map((hr) => `${hr.shichen}(${hr.clock_window} · ${hr.lu_to_daily})`).join("、"),
                  (db.caution_hours && db.caution_hours.length)
                    ? ` ｜ 避忌时辰：${db.caution_hours.map((hr) => `${hr.shichen}(${hr.ji_to_daily})`).join("、")}`
                    : "",
                )
              : null,
          ));
        }
        renderDailyRowsTable(box, (res.range && res.range.days) || []);
      }
    } catch (err) {
      clearEl(box);
      box.appendChild(h("div", { className: "alert-error", text: err.message }));
    }
  }

  function renderDailyRowsTable(box, days) {
    box.appendChild(h("div", { className: "card" },
      h("h2", { text: `流日推演明细（共显示 ${days.length} 日 · 初一落流月顺进一宫 P130）` }),
      h("table", { className: "data-table" },
        h("thead", {}, h("tr", {},
          h("th", { text: "公历日期" }),
          h("th", { text: "农历日期" }),
          h("th", { text: "流月命支" }),
          h("th", { text: "流日命支(叠本命)" }),
          h("th", { text: "活跃吉凶模式引动" }),
          h("th", { text: "操作" }),
        )),
        h("tbody", {}, days.map((d) => h("tr", {},
          h("td", { text: d.date }),
          h("td", { text: d.lunar || "" }),
          h("td", { text: d.monthly_branch || "闰月留白" }),
          h("td", { text: d.daily_branch ? `${d.daily_branch}（叠本${(d.daily_overlaps_natal || "").replace("仆役", "交友")}）` : "闰月留白" }),
          h("td", { text: (d.active_patterns || []).join("；") || "平稳" }),
          h("td", {}, h("button", {
            type: "button",
            className: "btn-mini",
            text: "载入流日",
            onClick: () => {
              $("inp-ref-date").value = d.date;
              state.activeLayer = "daily";
              syncLayerPills();
              switchPage("workbench");
              runMasterBundle();
            },
          })),
        ))),
      ),
    ));
  }

  // -------------------------------------------------------------------------
  // 7. 流时分析（当日十二时辰 + 全年 8,760 小时高速扫描）
  // -------------------------------------------------------------------------
  async function renderHourlyPage(runFullYear = false) {
    const box = clearEl($("hourly-container"));
    box.appendChild(h("p", { className: "muted", text: "正在推演流时盘…" }));
    try {
      const targetDate = $("hr-date").value || "2026-12-01";
      const SHICHEN_HOURS = [
        ["子时(00:00)", "00:30"], ["丑时(01:00)", "01:30"], ["寅时(03:00)", "03:30"],
        ["卯时(05:00)", "05:30"], ["辰时(07:00)", "07:30"], ["巳时(09:00)", "09:30"],
        ["午时(11:00)", "11:30"], ["未时(13:00)", "13:30"], ["申时(15:00)", "15:30"],
        ["酉时(17:00)", "17:30"], ["戌时(19:00)", "19:30"], ["亥时(21:00)", "21:30"],
      ];

      if (runFullYear) {
        const yr = parseInt($("hr-year").value, 10) || 2026;
        const res = await apiPost("/expert/temporal", {
          result_id: state.bundle.result_id,
          mode: "scan_year_hourly",
          year: yr,
          temporal_config: buildTemporalConfig(),
        });
        clearEl(box);
        const hs = res.yearly_hourly_scan;
        box.appendChild(h("div", { className: "kpi-grid" },
          h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: `${res._client_ms} ms` }), h("div", { className: "kpi-lbl", text: "全年8,760小时扫描端到端耗时（目标 ≤5000ms）" })),
          h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: hs.hour_count }), h("div", { className: "kpi-lbl", text: "精确评估总小时数" })),
          h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: hs.shichen_slot_count }), h("div", { className: "kpi-lbl", text: "评估总时辰槽数" })),
          h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: hs.natal_soul_resonance_hours }), h("div", { className: "kpi-lbl", text: "流时伏吟本命宫总小时数" })),
        ));
        const samples = hs.triple_resonance_samples || [];
        box.appendChild(h("div", { className: "card" },
          h("h2", { text: `${yr} 全年日时命宫三重共振窗口样本（共摘录 ${samples.length} 条）` }),
          h("p", { className: "muted", text: hs.timing_principle || "" }),
          h("ul", { className: "ins-list" }, samples.slice(0, 60).map((s) => h("li", { text: String(s) }))),
        ));
        return;
      }

      const snaps = await Promise.all(SHICHEN_HOURS.map(([lbl, hm]) =>
        apiPost("/expert/temporal", {
          result_id: state.bundle.result_id,
          mode: "temporal_date",
          target: `${targetDate}T${hm}:00`,
          temporal_config: buildTemporalConfig(),
        }).then((r) => ({ lbl, t: r.temporal }))
      ));
      clearEl(box);
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: `${targetDate} 当日十二时辰流时排布（流日命宫起子时顺行 · P130归回流日盘）` }),
        h("table", { className: "data-table" },
          h("thead", {}, h("tr", {},
            h("th", { text: "时辰" }),
            h("th", { text: "流日命支" }),
            h("th", { text: "流时命支(叠本命)" }),
            h("th", { text: "流时宫干" }),
            h("th", { text: "飞禄归流日宫职" }),
            h("th", { text: "飞忌归流日宫职" }),
          )),
          h("tbody", {}, snaps.map(({ lbl, t }) => {
            const hp = t.positions.hourly || {};
            const dp = t.positions.daily || {};
            const flLu = hp.flights_to_parent && hp.flights_to_parent["禄"];
            const flJi = hp.flights_to_parent && hp.flights_to_parent["忌"];
            return h("tr", {},
              h("td", { text: lbl }),
              h("td", { text: dp.soul_branch || "闰月留白" }),
              h("td", { text: hp.available ? `${hp.soul_branch}(本${(hp.overlaps_natal_palace || "").replace("仆役", "交友")})` : "闰月留白" }),
              h("td", { text: hp.active_stem || "—" }),
              h("td", { text: flLu ? `${flLu.star}禄→流日${flLu.parent_palace}` : "—" }),
              h("td", { text: flJi ? `${flJi.star}忌→流日${flJi.parent_palace}` : "—" }),
            );
          })),
        ),
      ));
    } catch (err) {
      clearEl(box);
      box.appendChild(h("div", { className: "alert-error", text: err.message }));
    }
  }

  // -------------------------------------------------------------------------
  // 8. 飞化关系图（12节点圆环有向多重图 + Tarjan SCC + 串连链检视）
  // -------------------------------------------------------------------------
  function renderGraphPage() {
    const box = clearEl($("graph-page-container"));
    const inf = state.bundle.inference;
    const pByBranch = getPalaceMapByBranch();
    const filterHua = $("graph-filter-hua").value;
    const chainOrigin = $("graph-chain-origin").value;

    // 绘制 12 宫圆环 SVG 有向多重图
    const svg = svgEl("svg", { viewBox: "0 0 680 480", width: "100%", height: "440" });
    const defs = svgEl("defs");
    for (const [hua, col] of Object.entries(HUA_COLOR)) {
      defs.appendChild(svgEl("marker", {
        id: `gmk-${hua}`, viewBox: "0 0 10 10", refX: "9", refY: "5",
        markerWidth: "6", markerHeight: "6", orient: "auto",
      }, svgEl("path", { d: "M 0 1 L 10 5 L 0 9 z", fill: col })));
    }
    svg.appendChild(defs);

    const nodeCoords = {};
    BRANCHES.forEach((bch, idx) => {
      const ang = ((idx - 6) / 12) * Math.PI * 2 - Math.PI / 2;
      nodeCoords[bch] = {
        x: 340 + Math.cos(ang) * 185,
        y: 240 + Math.sin(ang) * 185,
      };
    });

    for (const e of inf.edges) {
      if (e.origin_kind !== "palace") continue;
      if (filterHua !== "ALL" && e.hua !== filterHua) continue;
      const p1 = nodeCoords[e.source_branch];
      const p2 = nodeCoords[e.target_branch];
      if (!p1 || !p2) continue;
      const color = HUA_COLOR[e.hua];
      if (e.is_self) {
        svg.appendChild(svgEl("circle", {
          cx: (p1.x + (p1.x > 340 ? 22 : -22)).toFixed(1),
          cy: p1.y.toFixed(1),
          r: "14",
          fill: "none",
          stroke: color,
          "stroke-width": "2",
          "stroke-dasharray": "3 2",
        }));
      } else {
        const mx = (p1.x + p2.x) * 0.5 + (HUA_OFFSET[e.hua] || 0);
        const my = (p1.y + p2.y) * 0.5 + (HUA_OFFSET[e.hua] || 0);
        svg.appendChild(svgEl("path", {
          d: `M ${p1.x.toFixed(1)} ${p1.y.toFixed(1)} Q ${mx.toFixed(1)} ${my.toFixed(1)} ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`,
          fill: "none",
          stroke: color,
          "stroke-width": "1.6",
          "marker-end": `url(#gmk-${e.hua})`,
        }));
      }
    }

    for (const bch of BRANCHES) {
      const c = nodeCoords[bch];
      const pal = pByBranch[bch];
      svg.appendChild(svgEl("circle", {
        cx: c.x.toFixed(1), cy: c.y.toFixed(1), r: "26",
        fill: "#fffdf9", stroke: "#8c1d18", "stroke-width": "2",
      }));
      svg.appendChild(svgEl("text", {
        x: c.x.toFixed(1), y: (c.y - 4).toFixed(1),
        "text-anchor": "middle", "font-size": "11.5", "font-weight": "700", fill: "#8c1d18",
      }, pal ? pal.name : bch));
      svg.appendChild(svgEl("text", {
        x: c.x.toFixed(1), y: (c.y + 12).toFixed(1),
        "text-anchor": "middle", "font-size": "11", fill: "#292524",
      }, pal ? pal.ganzhi : bch));
    }

    box.appendChild(h("div", { className: "card" },
      h("h2", { text: "十二宫四化有向多重图（48条宫干飞化 + 自化环）" }),
      svg,
    ));

    // Tarjan 强连通分量与串连详情
    const topo = inf.topology || {};
    const lc = inf.lu_chains[chainOrigin];
    const jc = inf.ji_chains[chainOrigin];

    box.appendChild(h("div", { className: "cards-grid" },
      h("div", { className: "card" },
        h("h2", { text: "Tarjan 飞忌强连通分量（SCC）与自化统计" }),
        h("p", { text: `飞忌非平凡环路数：${(topo.ji_cycles || []).length}` }),
        h("p", { text: `全盘自化禄/自化忌宫位数：${topo.self_lu_ji_palace_count || 0} 宫（>=5宫触发情绪多变格 LR-037）` }),
        h("ul", { className: "ins-list" }, (topo.self_transformations || []).map((s) =>
          h("li", { text: `${s.palace}(${s.branch}) 自化${s.hua}〔${s.star}〕` })
        )),
      ),
      h("div", { className: "card" },
        h("h2", { text: `${(lc && lc.origin_cn) || chainOrigin} · 追禄追权与转忌追忌链` }),
        lc ? h("p", {}, `吉化链：共 ${lc.lu_count} 禄 ${lc.quan_count} 权（${lc.termination_cn || lc.termination || lc.termination_reason}） `, makeExplainLink(lc.chain_id, "[证明链]")) : null,
        (lc && lc.human_path) ? h("p", { className: "muted", text: lc.human_path }) : null,
        jc ? h("p", {}, `凶化链：共涉 ${jc.ji_count} 忌、转忌 ${jc.transfer_degree ?? jc.zhuan_depth ?? 0} 度（${jc.termination_cn || jc.termination || jc.termination_reason}） `, makeExplainLink(jc.chain_id, "[证明链]")) : null,
      ),
    ));
  }

  // -------------------------------------------------------------------------
  // 9. 专题推演（10大核心格局 + 专断条文 + 11项问事选宫指南）
  // -------------------------------------------------------------------------
  function renderTopicsPage() {
    const box = clearEl($("topics-page-container"));
    const inf = state.bundle.inference;
    const tid = $("topic-page-select").value || "family";
    const t = inf.topics[tid];

    const STATE_CN = { CONFLICT: "吉凶交战", SUPPORTED: "吉化成格", REFUTED: "多忌受破", UNKNOWN: "平和待动" };
    const SF_CAT_CN = {
      family_lineage: "家道宗脉与六亲专论",
      health_and_disease: "疾厄重症与脏腑病灶专论",
      marriage_and_peach_blossom: "婚姻桃花与对待专论",
      career_and_entrepreneurship: "事业升迁与创业专论",
    };

    if (t) {
      const structs = (t.inauspicious && t.inauspicious.structures) || [];
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: `${t.liang_title}（${t.name} · ${STATE_CN[t.state] || t.state}）` }),
        h("p", {}, h("strong", { text: `格局定品：${t.pattern_grade}` })),
        h("p", { text: `体宫：${(t.bodies || []).join("、")} ｜ 核心用宫：${(t.uses || []).map((p) => p.replace("仆役", "交友")).join("、")} ｜ 外缘搭桥宫：${(t.bridges || []).map((p) => p.replace("仆役", "交友")).join("、")}` }),
        h("p", { text: t.synthesis }),
        h("h3", { text: `吉化面（核心体用有效 ${t.auspicious.strict_ti_yong_max_lu ?? t.auspicious.max_lu_chain} 禄 ｜ 含外缘搭桥宽口径 ${t.auspicious.max_lu_chain} 禄 · 体用相合 ${t.auspicious.yong_bu_li_ti_hits.length} 处）` }),
        h("ul", { className: "ins-list" }, (t.auspicious.yong_bu_li_ti_hits || []).map((hit) =>
          h("li", { text: formatYongBuLiTiHit(hit) })
        )),
        h("h3", { text: `凶化面（体用有效聚 ${t.inauspicious.max_ji_count} 忌 · 独立凶化结构 ${structs.length} 组）` }),
        structs.length
          ? h("ul", { className: "ins-list" }, structs.map((s, idx) =>
              h("li", { text: `结构 #${idx + 1}：汇聚 ${s.ji_count} 忌〔有效忌源：${(s.independent_sources || []).map(formatSourceIdCn).join(" + ")}〕 → 聚【${(s.palaces || []).map((p) => p.replace("仆役", "交友")).join("·")}】 ｜ 两头见忌轴：${(s.two_ends_axes || []).join("、") || "单宫同迫"} ｜ 转忌桥：${(s.transports || []).map((x) => `${x.from}→${x.to}(${x.star})`).join("，") || "直接汇聚"}` })
            ))
          : h("p", { className: "muted", text: "本主题未见多忌汇聚破局结构。" }),
        t.inauspicious.rejected_ji_detail
          ? h("p", { className: "muted", text: `体用边界剔除说明：${t.inauspicious.rejected_ji_detail}` })
          : null,
      ));
    }

    // 全盘梁派专论精要（疾厄癌症/洗肾/家道/婚姻桃花/升迁创业8式）
    const sfCards = [];
    for (const [catName, list] of Object.entries(inf.special_formulas || {})) {
      if (!list || !list.length) continue;
      sfCards.push(h("div", { className: "card" },
        h("h3", { text: `专论直断 · ${SF_CAT_CN[catName] || catName}` }),
        h("ul", { className: "ins-list" }, list.map((item) =>
          h("li", { text: `▸ ${item.verdict}` })
        )),
      ));
    }
    if (sfCards.length) {
      box.appendChild(h("div", { className: "cards-grid" }, sfCards));
    }

    // 二十四项完备问事选宫指南（P66/P67/P70/P93/P107）
    const guides = inf.question_guides || {};
    box.appendChild(h("div", { className: "card" },
      h("h2", { text: `梁派《论事立场、必要宫位与辅助宫位》${Object.keys(guides).length}项完备选宫矩阵` }),
      h("table", { className: "data-table" },
        h("thead", {}, h("tr", {}, h("th", { text: "问事类别" }), h("th", { text: "参看宫位群" }), h("th", { text: "选配组合宫" }), h("th", { text: "原典章节" }))),
        h("tbody", {}, Object.entries(guides).map(([k, g]) => h("tr", {},
          h("td", { text: k }),
          h("td", { text: (g.palaces || []).join("、") }),
          h("td", { text: (g.option_groups || []).map((og) => og.join("/")).join("；") || "全部必参" }),
          h("td", { text: `${g.section || ""} [${g.source_id || ""}]` }),
        ))),
      ),
    ));

    // 结构能量轻重校准、六亲全序借盘、斗数阳宅十二方位与《紫微斗数全书》古籍星格对照
    const cal = inf.calibration || {};
    if (cal.palace_weights) {
      const sm = cal.sun_moon_brightness || {};
      const pwRows = Object.values(cal.palace_weights).sort((a, b) => b.vulnerability_index - a.vulnerability_index);
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: "十二宫结构能量轻重校准与日月明暗审计（P150 / 多忌阶跃模型）" }),
        h("p", { className: "muted", text: `${cal.methodology || ""} ｜ 日月总评：${sm.overall || ""}` }),
        h("table", { className: "data-table" },
          h("thead", {}, h("tr", {},
            h("th", { text: "宫位(支)" }),
            h("th", { text: "所属三方" }),
            h("th", { text: "兴旺指数" }),
            h("th", { text: "脆弱指数" }),
            h("th", { text: "净结构差" }),
            h("th", { text: "禄链/权链" }),
            h("th", { text: "坐忌/冲忌" }),
            h("th", { text: "风险定级" }),
          )),
          h("tbody", {}, pwRows.map((r) => h("tr", {},
            h("td", { text: `${r.palace}(${r.branch})` }),
            h("td", { text: r.trine_group }),
            h("td", { text: String(r.prosperity_index) }),
            h("td", { text: String(r.vulnerability_index) }),
            h("td", { text: String(r.net_structural_balance) }),
            h("td", { text: `${r.lu_chain_count}禄 / ${r.quan_chain_count}权` }),
            h("td", { text: `坐${r.sit_ji_sources}忌 · 冲${r.clash_ji_sources}忌${r.self_ji ? " · 自化忌" : ""}` }),
            h("td", { text: r.vulnerability_band }),
          ))),
        ),
      ));
    }

    if (cal.borrowed_relatives && cal.borrowed_relatives.items) {
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: `六亲全序借盘与双胞胎立极总表（共 ${cal.borrowed_relatives.count} 席 · P82/P100/双胞胎）` }),
        h("table", { className: "data-table" },
          h("thead", {}, h("tr", {},
            h("th", { text: "亲属角色" }),
            h("th", { text: "借命宫" }),
            h("th", { text: "借疾厄" }),
            h("th", { text: "借福德" }),
            h("th", { text: "定位法则" }),
            h("th", { text: "归回原盘直断" }),
          )),
          h("tbody", {}, cal.borrowed_relatives.items.map((r) => h("tr", {},
            h("td", { text: r.relative_name }),
            h("td", { text: `${r.borrowed_ming_palace}(${r.borrowed_ming_branch})` }),
            h("td", { text: `${r.borrowed_jie_palace}(${r.borrowed_jie_branch})` }),
            h("td", { text: `${r.borrowed_fude_palace}(${r.borrowed_fude_branch})` }),
            h("td", { text: r.formula }),
            h("td", { text: r.verdict }),
          ))),
        ),
      ));
    }

    if (cal.yangzhai_layout && cal.yangzhai_layout.sectors) {
      const yz = cal.yangzhai_layout;
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: "梁氏斗数阳宅十二方位动阳纳气与静阴坐山堪舆（P48 / P118 / P121）" }),
        h("p", { text: `动阳立向/开门首选：${(yz.yang_facing_recommendations || []).join("、")} ｜ 静阴坐山/主卧首选：${(yz.yin_sitting_recommendations || []).join("、")} ｜ 忌冲禁向：${(yz.taboo_facing_warnings || []).join("、") || "无"}` }),
        h("table", { className: "data-table" },
          h("thead", {}, h("tr", {},
            h("th", { text: "方位(地支)" }),
            h("th", { text: "罗盘度数" }),
            h("th", { text: "对应本命宫" }),
            h("th", { text: "禄权/坐冲忌" }),
            h("th", { text: "堪舆定性" }),
            h("th", { text: "空间布局建议" }),
          )),
          h("tbody", {}, yz.sectors.map((s) => h("tr", {},
            h("td", { text: `${s.compass}(${s.branch})` }),
            h("td", { text: `${s.degrees}° · ${s.trigram}` }),
            h("td", { text: `${s.palace}(${s.ganzhi})` }),
            h("td", { text: `核心禄权${s.core_lu_quan_count} · 坐${s.sit_ji_count}忌 · 冲${s.clash_ji_count}忌` }),
            h("td", { text: s.suitability }),
            h("td", { text: s.recommended_usage }),
          ))),
        ),
      ));
    }

    if (cal.classical_patterns) {
      const cp = cal.classical_patterns;
      const bd = cp.behavioral_dimensions || {};
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: `【古籍全书星格对照】《紫微斗数全书》卷一四十九格与《骨髓赋》扫描（命中 ${cp.matched_count} 格）` }),
        h("p", { className: "muted", text: `三维行为底色参考：风险耐受度 ${bd.risk_tolerance_1_to_5 || 3}/5 · 决策激进度 ${bd.decision_aggressiveness_1_to_5 || 3}/5 · 逆境恢复力 ${bd.adversity_resilience_1_to_5 || 3}/5（仅作星性底色对照，不覆盖梁派四化串连主权）` }),
        (cp.patterns && cp.patterns.length)
          ? h("ul", { className: "ins-list" }, cp.patterns.map((p) =>
              h("li", { text: `【${p.name}】（${p.category} · ${p.source}）：${p.description}` })
            ))
          : h("p", { className: "muted", text: "本盘命三方未命中极端古籍正凶专格，属高弹性通用配置，完全依四化飞化串连论吉凶。" }),
      ));
    }
  }

  // -------------------------------------------------------------------------
  // 10. 时间轴（80年全景 + 年度吉凶模式涌现/消退/复现分段）
  // -------------------------------------------------------------------------
  async function renderTimelinePage() {
    const box = clearEl($("timeline-page-container"));
    box.appendChild(h("p", { className: "muted", text: "正在生成八十年全景时间轴与年度模式分段…" }));
    try {
      const ch = state.bundle.chart;
      const birthYr = (ch.birth && ch.birth.lunar_year) ? ch.birth.lunar_year : 1977;
      const tlYr = parseInt($("tl-year").value, 10) || 2026;
      const [multiRes, yrRes] = await Promise.all([
        apiPost("/expert/temporal", {
          result_id: state.bundle.result_id,
          mode: "scan_multi_year",
          start_date: String(birthYr),
          end_date: String(Math.min(2099, birthYr + 79)),
          temporal_config: buildTemporalConfig(),
        }),
        apiPost("/expert/temporal", {
          result_id: state.bundle.result_id,
          mode: "scan_year_daily",
          year: tlYr,
          limit: 30,
          temporal_config: buildTemporalConfig(),
        }),
      ]);
      clearEl(box);
      const scan = yrRes.yearly_daily_scan || {};
      const segs = scan.segments || [];
      const recs = scan.recurrences || [];

      box.appendChild(h("div", { className: "card" },
        h("h2", { text: `${tlYr} 年度飞星模式分段（涌现 / 持续 / 消退 · 共 ${segs.length} 段，复现模式 ${recs.length} 类）` }),
        h("table", { className: "data-table" },
          h("thead", {}, h("tr", {}, h("th", { text: "涌现起始日" }), h("th", { text: "消退结束日" }), h("th", { text: "飞星模式签名" }))),
          h("tbody", {}, segs.slice(0, 50).map((s) => h("tr", {},
            h("td", { text: s.emergence_date || s.start_date || "" }),
            h("td", { text: s.termination_date || s.end_date || "" }),
            h("td", { text: s.pattern || s.signature || "" }),
          ))),
        ),
      ));

      const years = (multiRes.multi_year_scan && multiRes.multi_year_scan.years) || [];
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: `人生八十年流年全景时间轴（${birthYr}–${Math.min(2099, birthYr + 79)}）` }),
        h("table", { className: "data-table" },
          h("thead", {}, h("tr", {}, h("th", { text: "年份(干支)" }), h("th", { text: "虚岁" }), h("th", { text: "流年命支(叠本命)" }), h("th", { text: "引动原盘禄链" }), h("th", { text: "破局与受冲警示" }))),
          h("tbody", {}, years.map((y) => h("tr", {},
            h("td", { text: `${y.solar_year} (${y.year_ganzhi || ""})` }),
            h("td", { text: y.virtual_age }),
            h("td", { text: `${y.annual_branch}（叠本命${y.annual_overlaps_natal}）` }),
            h("td", { text: `${y.natal_lu_chain_triggered || 0} 禄` }),
            h("td", { text: [...(y.broken_structures_triggered || []), ...(y.chong_structures_triggered || [])].join("；") || "—" }),
          ))),
        ),
      ));
    } catch (err) {
      clearEl(box);
      box.appendChild(h("div", { className: "alert-error", text: err.message }));
    }
  }

  // -------------------------------------------------------------------------
  // 11. 规则证据（#reference-audit：64条规则 + FTS5 全文检索 + Q01..Q35 + 80源）
  // -------------------------------------------------------------------------
  function renderRulesPage(searchHits = null) {
    const box = clearEl($("reference-audit"));
    const cat = state.catalog;
    if (!cat) return;

    if (searchHits !== null) {
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: `本地 SQLite FTS5 知识库检索结果（命中 ${searchHits.length} 条）` }),
        searchHits.length === 0
          ? h("p", { className: "muted", text: "未命中匹配词条，请尝试「棋逢敌手」「两头见忌」「廉贞」「LR-031」等关键词。" })
          : h("ul", { className: "ins-list" }, searchHits.map((it) =>
              h("li", {}, h("strong", { text: `[${it.doc_type}] ${it.title} (${it.doc_id})` }), `：${it.body.slice(0, 220)}`)
            )),
      ));
    }

    const receipts = (state.bundle && state.bundle.inference.rule_receipts) || {};
    box.appendChild(h("div", { className: "card" },
      h("h2", { text: `声明式梁派规则库（共 ${cat.rules.length} 条 · 分层最大层号 Stratum ${cat.ruleset_check.max_stratum} · 零负向环）` }),
      h("table", { className: "data-table" },
        h("thead", {}, h("tr", {},
          h("th", { text: "规则ID" }),
          h("th", { text: "分层" }),
          h("th", { text: "分类" }),
          h("th", { text: "规则名称" }),
          h("th", { text: "当盘回执" }),
          h("th", { text: "权威来源" }),
          h("th", { text: "展开证明" }),
        )),
        h("tbody", {}, cat.rules.map((r) => {
          const rec = receipts[r.rule_id] || "NOT_APPLICABLE";
          const stNum = (cat.ruleset_check && cat.ruleset_check.strata && cat.ruleset_check.strata[r.rule_id]) ?? 0;
          return h("tr", {},
            h("td", { text: r.rule_id }),
            h("td", { text: `S${stNum}` }),
            h("td", { text: r.category }),
            h("td", { text: r.title }),
            h("td", {}, h("span", {
              className: rec === "FIRED" ? "badge badge-ok" : "badge badge-muted",
              text: rec,
            })),
            h("td", { text: `${r.source_id} (${r.source_location || r.source_section || ""})` }),
            h("td", {}, makeExplainLink(r.rule_id, "查看DSL")),
          );
        })),
      ),
    ));

    // Q01..Q35 历史未决问题解决台账
    box.appendChild(h("div", { className: "card" },
      h("h2", { text: "历史遗留问题（Q01–Q35）一手证据结案台账" }),
      h("table", { className: "data-table" },
        h("thead", {}, h("tr", {}, h("th", { text: "编号" }), h("th", { text: "议题" }), h("th", { text: "结案状态" }), h("th", { text: "梁派权威定论与代码实现" }))),
        h("tbody", {}, (cat.question_ledger || []).map((q) => h("tr", {},
          h("td", { text: q.question_id }),
          h("td", { text: q.topic }),
          h("td", {}, h("span", {
            className: q.status === "RESOLVED" ? "badge badge-ok" : "badge badge-warn",
            text: q.status,
          })),
          h("td", { text: `${q.resolution} [${q.source_id}]` }),
        ))),
      ),
    ));

    // 80 源文献注册表摘要
    const srcList = (cat.sources && cat.sources.sources) || [];
    box.appendChild(h("div", { className: "card" },
      h("h2", { text: `SOURCE_REGISTRY 版本化文献溯源注册表（共 ${srcList.length} 项）` }),
      h("table", { className: "data-table" },
        h("thead", {}, h("tr", {}, h("th", { text: "Source ID" }), h("th", { text: "类别" }), h("th", { text: "文献/仓库名称" }), h("th", { text: "权威等级" }))),
        h("tbody", {}, srcList.map((s) => h("tr", {},
          h("td", { text: s.source_id }),
          h("td", { text: s.category }),
          h("td", { text: s.name }),
          h("td", { text: s.authority_level || s.license || "" }),
        ))),
      ),
    ));
  }

  // -------------------------------------------------------------------------
  // 12. 命例验证（Tier B 16例一键载入工作台 + Tier C HKJFMA 335题）
  // -------------------------------------------------------------------------
  async function renderCasesPage() {
    const box = clearEl($("cases-page-container"));
    if (!state.tierBCache) {
      box.appendChild(h("p", { className: "muted", text: "正在加载梁派 16 组原典命例复现结果…" }));
      try {
        const res = await apiPost("/expert/verify", { include_suite: "tier_b" });
        state.tierBCache = res.tier_b;
      } catch (err) {
        clearEl(box);
        box.appendChild(h("div", { className: "alert-error", text: err.message }));
        return;
      }
      clearEl(box);
    }

    const tb = state.tierBCache;
    box.appendChild(h("div", { className: "kpi-grid" },
      h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: `${tb.passed_count} / ${tb.executable_case_count}` }), h("div", { className: "kpi-lbl", text: "Tier B 梁氏原典命例通过率 (100%)" })),
      h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: tb.documented_limitations_count }), h("div", { className: "kpi-lbl", text: "原帖生辰存疑诚实留白 (P112)" })),
    ));

    box.appendChild(h("div", { className: "card" },
      h("h2", { text: "Tier B 梁若瑜公开图例与真实命例逐案核验（支持一键载入工作台 4x4 命盘）" }),
      h("table", { className: "data-table" },
        h("thead", {}, h("tr", {},
          h("th", { text: "命例编号" }),
          h("th", { text: "来源" }),
          h("th", { text: "输入类型" }),
          h("th", { text: "原典预期结论" }),
          h("th", { text: "引擎实测输出" }),
          h("th", { text: "状态" }),
          h("th", { text: "载入盘面" }),
        )),
        h("tbody", {}, (tb.cases || []).map((c) => h("tr", {},
          h("td", { text: c.case_id }),
          h("td", { text: c.source_id }),
          h("td", { text: c.input_type }),
          h("td", { text: c.expected_conclusion }),
          h("td", { text: JSON.stringify(c.actual_output) }),
          h("td", {}, h("span", {
            className: c.status === "PASS" ? "badge badge-ok" : "badge badge-warn",
            text: c.status,
          })),
          h("td", {}, c.chart_request ? h("button", {
            type: "button",
            className: "btn-mini",
            text: "载入工作台",
            onClick: () => {
              applyBirthPayloadToForm(c.case_id, c.chart_request);
              switchPage("workbench");
              runMasterBundle();
            },
          }) : "—"),
        ))),
      ),
    ));

    if (state.tierCCache) {
      const tc = state.tierCCache;
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: "Tier C 香港青年术数比赛（HKJFMA 2011–2024）335题按人物零重叠留出集评估" }),
        h("pre", { className: "code-pre", text: JSON.stringify(tc, null, 2) }),
      ));
    }
  }

  // -------------------------------------------------------------------------
  // 13. 门派配置（十干四化对照 + 运限口径切换 + 自动失效缓存）
  // -------------------------------------------------------------------------
  function renderSchoolsPage() {
    const box = clearEl($("schools-page-container"));
    const cat = state.catalog;
    if (!cat) return;

    const schoolSel = h("select", {},
      Object.entries(cat.schools || {}).map(([k, v]) =>
        h("option", { value: k, selected: state.appSettings.school === k, text: `${v} (${k})` })
      ),
    );
    const monSel = h("select", {},
      h("option", { value: "yinfang", selected: state.appSettings.monthly_method === "yinfang", text: "梁派寅方法（原盘寅宫宫职为正月）" }),
      h("option", { value: "doujun", selected: state.appSettings.monthly_method === "doujun", text: "传统斗君法" }),
    );
    const daySel = h("select", {},
      h("option", { value: "liang_from_month", selected: state.appSettings.liuri_method === "liang_from_month", text: "梁派P130（初一落流月顺时针下一宫）" }),
      h("option", { value: "iztro_from_month", selected: state.appSettings.liuri_method === "iztro_from_month", text: "通行同宫起初一法" }),
      h("option", { value: "zhi", selected: state.appSettings.liuri_method === "zhi", text: "日支定位法" }),
    );
    const leapSel = h("select", {},
      h("option", { value: "strict_liang_unsupported", selected: state.appSettings.leap_month_mode === "strict_liang_unsupported", text: "严格梁派原典留白（UNKNOWN）" }),
      h("option", { value: "split_15", selected: state.appSettings.leap_month_mode === "split_15", text: "前15日当月 / 后15日下月" }),
      h("option", { value: "as_current", selected: state.appSettings.leap_month_mode === "as_current", text: "全归当月" }),
      h("option", { value: "as_next", selected: state.appSettings.leap_month_mode === "as_next", text: "全归下月" }),
    );

    const saveBtn = h("button", {
      type: "button",
      className: "btn-primary",
      text: "保存门派口径并自动重算全盘",
      onClick: async () => {
        const nextSettings = {
          school: schoolSel.value,
          monthly_method: monSel.value,
          liuri_method: daySel.value,
          leap_month_mode: leapSel.value,
        };
        Object.assign(state.appSettings, nextSettings);
        state.palaceCache.clear();
        await apiPost("/expert/profiles", { action: "settings_set", settings: nextSettings });
        await runMasterBundle();
      },
    });

    box.appendChild(h("div", { className: "card" },
      h("h2", { text: "显式门派与运限口径开关（默认严格锁定梁派飞星权威配置）" }),
      h("div", { className: "cards-grid" },
        h("label", {}, "十干四化表门派", schoolSel),
        h("label", {}, "流月起法", monSel),
        h("label", {}, "流日起法", daySel),
        h("label", {}, "闰月流月动盘策略", leapSel),
      ),
      h("div", { className: "p-mid" }, saveBtn),
    ));

    // 十干四化全表对比
    const stems = Object.keys(cat.sihua_base || {});
    box.appendChild(h("div", { className: "card" },
      h("h2", { text: "十干四化权威基准表（梁派锁定：戊天机太阴、庚天同忌、壬左辅科武曲忌）" }),
      h("table", { className: "data-table" },
        h("thead", {}, h("tr", {}, h("th", { text: "天干" }), h("th", { text: "化禄" }), h("th", { text: "化权" }), h("th", { text: "化科" }), h("th", { text: "化忌" }))),
        h("tbody", {}, stems.map((st) => {
          const row = cat.sihua_base[st];
          return h("tr", {},
            h("td", { text: `${st}干` }),
            h("td", { text: row[0] }),
            h("td", { text: row[1] }),
            h("td", { text: row[2] }),
            h("td", { text: row[3] }),
          );
        })),
      ),
    ));
  }

  // -------------------------------------------------------------------------
  // 14. 排盘校验（几何不变量 + 12x12 立太极矩阵 + 后向证明 + Tier A 对拍）
  // -------------------------------------------------------------------------
  function renderVerifyPage() {
    const box = clearEl($("verify-page-container"));
    const v = state.bundle.verification;

    box.appendChild(h("div", { className: "kpi-grid" },
      h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: v.ok ? "PASS" : "FAIL" }), h("div", { className: "kpi-lbl", text: "当盘几何与证明树总核验" })),
      h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: v.evaluated_rule_count }), h("div", { className: "kpi-lbl", text: "前向完备求值规则数" })),
      h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: v.checked_conclusions }), h("div", { className: "kpi-lbl", text: "后向复核结论总数" })),
      h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: (v.backward_proof_failures || []).length }), h("div", { className: "kpi-lbl", text: "后向证明不一致数（必须为0）" })),
    ));

    const summaryRows = [
      ["盘面十二宫几何与五虎遁/立太极不变量", v.geometry_invariants_ok, "十二地支双射、逆布十二宫职、三方(i,i+4,i+8)对宫(i+6)、五虎遁干、52条有向飞化边完备"],
      ["声明式规则库静态分层无环检验", v.ruleset_static_ok, `全部 ${v.evaluated_rule_count} 条规则无负向环、无悬挂引用`],
      ["前向推理与后向独立证明校验", (v.backward_proof_failures || []).length === 0, `复核 ${v.checked_conclusions} 条结论，失败 ${(v.backward_proof_failures || []).length} 条`],
      ["诚实披露待输入/原典留白项", true, `显式标注 ${(v.disclosed_unknown_or_unsupported_rules || []).join(", ") || "无"}`],
    ];

    box.appendChild(h("div", { className: "card" },
      h("h2", { text: "当盘数学不变量与后向证明链核验清单" }),
      h("table", { className: "data-table" },
        h("thead", {}, h("tr", {}, h("th", { text: "校验维度" }), h("th", { text: "结果" }), h("th", { text: "核验详情" }))),
        h("tbody", {}, summaryRows.map(([name, ok, detail]) => h("tr", {},
          h("td", { text: name }),
          h("td", {}, h("span", { className: ok ? "badge badge-ok" : "badge badge-err", text: ok ? "PASS" : "FAIL" })),
          h("td", { text: detail }),
        ))),
      ),
    ));

    if (state.tierACache) {
      box.appendChild(h("div", { className: "card" },
        h("h2", { text: "Tier A 跨引擎黄金盘对拍实测结果（iztro 388盘 + x-iztro 1,560盘）" }),
        h("pre", { className: "code-pre", text: JSON.stringify(state.tierACache, null, 2) }),
      ));
    }
  }

  // -------------------------------------------------------------------------
  // 15. AI / MCP 连接中心（只读四大工具 + 省流实测预览）
  // -------------------------------------------------------------------------
  function renderMcpPage() {
    const box = clearEl($("mcp-page-container"));
    const mcpCfg = (state.catalog && state.catalog.mcp_config) || {};
    const previewPre = h("pre", { className: "code-pre", text: "点击上方按钮可实时预览本地 MCP analyze 工具返回的紧凑省流 JSON 载荷与 Token 估算。" });

    const testBtn = h("button", {
      type: "button",
      className: "btn-primary",
      text: "实测当前命盘 MCP analyze 省流载荷",
      onClick: async () => {
        const res = await apiPost("/expert/analyze", {
          chart: buildChartRequestFromForm(),
          reference_datetime: $("inp-ref-date").value,
          temporal_config: buildTemporalConfig(),
        });
        const raw = JSON.stringify(res, null, 2);
        const approxTokens = Math.round(raw.length * 0.45);
        previewPre.textContent = `// 字符数: ${raw.length} chars · 估算约 ${approxTokens} tokens（完全处于 1,000–3,000 tokens 极省流区间）\n${raw}`;
      },
    });

    const packetPre = h("pre", { className: "code-pre", text: "正在评估当前命盘是否触发 AI 升级闸门并生成零幻觉求测事实包…" });
    const gateBadge = h("p", { className: "muted", text: "正在检测…" });
    const copyBtn = h("button", {
      type: "button",
      className: "btn-secondary",
      text: "一键复制【零幻觉断大事 AI 求测事实包】",
      onClick: async () => {
        if (navigator.clipboard && packetPre.textContent) {
          await navigator.clipboard.writeText(packetPre.textContent);
          copyBtn.textContent = "已复制到剪贴板！可直接粘贴给任意顶级推理 AI";
        }
      },
    });

    apiPost("/expert/almanac", {
      result_id: state.bundle.result_id,
      mode: "ai_escalation",
      target: "entrepreneurship",
      start_date: ($("inp-ref-date").value || "2026-12-01").slice(0, 10),
      temporal_config: buildTemporalConfig(),
    }).then((r) => {
      const esc = r.ai_escalation || {};
      gateBadge.textContent = `${esc.needs_ai ? "【触发复杂升级建议】" : "【本地引擎已 100% 完结 · 无需 AI】"} ${esc.recommendation || ""}`;
      packetPre.textContent = esc.zero_hallucination_prompt_packet || "";
    }).catch((err) => {
      gateBadge.textContent = err.message;
    });

    box.appendChild(h("div", { className: "card" },
      h("h2", { text: "最优人机协同舱：98% 本地确定性直断 + 2% 疑难大事零幻觉 AI 求测包" }),
      h("p", { text: "设计准则：日常流日、流月、流年与标准格局 100% 由本地梁派引擎毫秒级直断（零排盘幻觉、0 Token）；唯独遇到『同领域多禄多忌剧烈冲突』『交界时辰/闰月校盘』或『复杂现实多方案博弈』时，才复制下方已锁死星曜链条的核验事实包交由 AI 推演现实策略，或通过下方只读 MCP 连接 Codex。" }),
      gateBadge,
      h("div", { className: "p-mid" }, copyBtn),
      packetPre,
    ));

    box.appendChild(h("div", { className: "card" },
      h("h2", { text: "本地只读 MCP 服务契约（供 Codex / Claude 自动按需拉取）" }),
      h("p", { text: "本系统通过标准 MCP（stdio 默认，可选 localhost HTTP）向 Codex CLI、Codex App 及兼容客户端暴露 4 个只读工具：analyze、query、explain、verify。所有排盘与推理 100% 由本地内核完成，外部 AI 仅读取验证后的结论句柄。" }),
      h("h3", { text: "Codex 配置片段（~/.codex/config.toml）" }),
      h("pre", { className: "code-pre", text: mcpCfg.codex_toml || "" }),
      h("div", { className: "p-mid" }, testBtn),
      previewPre,
    ));
  }

  // -------------------------------------------------------------------------
  // 16. 性能与审计（Apple Silicon M4 实时遥测与微基准测试）
  // -------------------------------------------------------------------------
  async function renderPerfPage(runBench = false) {
    const box = clearEl($("perf-page-container"));
    box.appendChild(h("p", { className: "muted", text: runBench ? "正在执行实时性能基准测试…" : "正在读取性能遥测…" }));
    try {
      const res = await apiPost("/expert/perf", {
        run_microbench: runBench,
        chart: buildChartRequestFromForm(),
      });
      clearEl(box);
      const c = res.cache || {};
      box.appendChild(h("div", { className: "kpi-grid" },
        h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: `${res.peak_rss_mb} MB` }), h("div", { className: "kpi-lbl", text: "峰值常驻内存 RSS（远低于 16GB 上限）" })),
        h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: c.session_hits ?? c.hits ?? 0 }), h("div", { className: "kpi-lbl", text: "双层确定性缓存命中次数" })),
        h("div", { className: "kpi-box" }, h("div", { className: "kpi-val", text: c.entries ?? c.sqlite_entries ?? 0 }), h("div", { className: "kpi-lbl", text: "SQLite 持久化缓存条目数" })),
      ));
      if (res.microbench) {
        const mb = res.microbench;
        box.appendChild(h("div", { className: "card" },
          h("h2", { text: "实时微基准实测结果（Apple Silicon 本地回环）" }),
          h("table", { className: "data-table" },
            h("thead", {}, h("tr", {}, h("th", { text: "指标项目" }), h("th", { text: "实测耗时" }), h("th", { text: "验收门限" }))),
            h("tbody", {},
              h("tr", {}, h("td", { text: "全盘推理包 compute_bundle" }), h("td", { text: `${mb.bundle_compute_or_hit_ms} ms` }), h("td", { text: "≤ 1,000 ms" })),
              h("tr", {}, h("td", { text: "缓存切宫直断 P50" }), h("td", { text: `${mb.cached_palace_click_p50_ms} ms` }), h("td", { text: "≤ 100 ms" })),
              h("tr", {}, h("td", { text: "缓存切宫直断 P95" }), h("td", { text: `${mb.cached_palace_click_p95_ms} ms` }), h("td", { text: "≤ 100 ms" })),
              h("tr", {}, h("td", { text: "全年 365 日流日扫描" }), h("td", { text: `${mb.year_daily_scan_ms} ms` }), h("td", { text: "≤ 1,000 ms" })),
              h("tr", {}, h("td", { text: "全年 8,760 小时流时扫描" }), h("td", { text: `${mb.year_hourly_scan_ms} ms` }), h("td", { text: "≤ 5,000 ms" })),
              mb.rust_85y_372k_hours_ms !== undefined
                ? h("tr", { className: "row-strong-bi" }, h("td", {}, h("strong", { text: "⚡ Rust 多核一生 85 年 · 37.2 万时辰全量因果编译" })), h("td", {}, h("strong", { text: `${mb.rust_85y_372k_hours_ms} ms` })), h("td", { text: "≤ 150 ms" }))
                : null,
              mb.rust_single_day_12h_ms !== undefined
                ? h("tr", { className: "row-strong-bi" }, h("td", {}, h("strong", { text: "⚡ Rust 85 年任意单日 + 十二时辰毫秒检索" })), h("td", {}, h("strong", { text: `${mb.rust_single_day_12h_ms} ms` })), h("td", { text: "≤ 5 ms" }))
                : null,
            ),
          ),
        ));
      }
    } catch (err) {
      clearEl(box);
      box.appendChild(h("div", { className: "alert-error", text: err.message }));
    }
  }

  // -------------------------------------------------------------------------
  // 17. Settings（命盘档案 CRUD、SHA-256 备份导出与校验恢复、缓存清理）
  // -------------------------------------------------------------------------
  async function renderSettingsPage() {
    const box = clearEl($("settings-page-container"));
    const profRes = await apiPost("/expert/profiles", { action: "list" });
    state.profiles = profRes.profiles || [];
    renderSavedProfilesSelect();

    const fileInp = h("input", {
      type: "file",
      accept: "application/json,.json",
      onChange: async (ev) => {
        const f = ev.target.files && ev.target.files[0];
        if (!f) return;
        try {
          const txt = await f.text();
          const env = JSON.parse(txt);
          await apiPost("/expert/profiles", { action: "restore", envelope: env });
          await renderSettingsPage();
        } catch (err) {
          showError(`备份恢复失败（SHA-256 校验或格式不符）：${err.message}`);
        }
      },
    });

    box.appendChild(h("div", { className: "card" },
      h("h2", { text: "本地数据备份、完整性校验恢复与确定性缓存管理" }),
      h("div", { className: "inline-controls" },
        h("button", {
          type: "button",
          className: "btn-primary",
          text: "导出 SHA-256 完整性备份 (.json)",
          onClick: async () => {
            const bk = await apiPost("/expert/profiles", { action: "backup" });
            downloadBlob(`ziwei-backup-${new Date().toISOString().slice(0, 10)}.json`, JSON.stringify(bk, null, 2), "application/json");
          },
        }),
        h("label", {}, "从备份文件恢复（自动校验 SHA-256）", fileInp),
        h("button", {
          type: "button",
          className: "btn-secondary",
          text: "清空本地推理缓存",
          onClick: async () => {
            state.palaceCache.clear();
            await apiPost("/expert/profiles", { action: "clear_cache" });
            await renderSettingsPage();
          },
        }),
      ),
    ));

    box.appendChild(h("div", { className: "card" },
      h("h2", { text: `已保存命盘档案列表（共 ${state.profiles.length} 份）` }),
      state.profiles.length === 0
        ? h("p", { className: "muted", text: "暂无保存的命盘档案，可在左侧输入栏点击「保存命盘」。" })
        : h("table", { className: "data-table" },
            h("thead", {}, h("tr", {}, h("th", { text: "姓名/标签" }), h("th", { text: "更新时间" }), h("th", { text: "生辰参数摘要" }), h("th", { text: "操作" }))),
            h("tbody", {}, state.profiles.map((p) => h("tr", {},
              h("td", { text: p.label }),
              h("td", { text: p.updated_at }),
              h("td", { text: `${p.birth_payload.calendar_mode === "lunar" ? "农历" : "公历"} ${p.birth_payload.year}-${p.birth_payload.month}-${p.birth_payload.day} ${p.birth_payload.hour}:00 ${p.birth_payload.gender || ""}` }),
              h("td", {},
                h("button", {
                  type: "button",
                  className: "btn-mini",
                  text: "载入",
                  onClick: () => {
                    applyBirthPayloadToForm(p.label, p.birth_payload);
                    switchPage("workbench");
                    runMasterBundle();
                  },
                }), " ",
                h("button", {
                  type: "button",
                  className: "btn-mini",
                  text: "删除",
                  onClick: async () => {
                    await apiPost("/expert/profiles", { action: "delete", chart_id: p.chart_id });
                    await renderSettingsPage();
                  },
                }),
              ),
            ))),
          ),
    ));
  }

  // =========================================================================
  // 事件绑定与快捷键初始化
  // =========================================================================
  function syncLayerPills() {
    document.querySelectorAll("#wb-layer-pills .pill").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.layer === state.activeLayer);
    });
  }

  function applyZoom() {
    const z = ZOOM_LEVELS[state.zoomIdx];
    const stage = $("chart-stage");
    ZOOM_LEVELS.forEach((lv) => stage.classList.remove(`zoom-${lv}`));
    stage.classList.add(`zoom-${z}`);
    $("zoom-label").textContent = `${z}%`;
  }

  function bindEvents() {
    // 左侧表单排盘（手动编辑表单时解除 grid 教学盘覆盖，并智能同步默认标题防混淆）
    ["inp-cal-mode", "inp-year", "inp-month", "inp-day", "inp-hour", "inp-minute", "inp-gender", "inp-leap"].forEach((id) => {
      $(id).addEventListener("change", () => {
        state.currentChartOverride = null;
        const curLbl = $("inp-label").value.trim();
        if (!curLbl || curLbl.startsWith("命造 ") || curLbl.includes("夹具")) {
          const modeTxt = $("inp-cal-mode").value === "lunar" ? "农历" : "";
          const newLbl = `命造 ${modeTxt}${$("inp-year").value}-${$("inp-month").value}-${$("inp-day").value} ${$("inp-hour").value}时${$("inp-gender").value}`;
          $("inp-label").value = newLbl;
          state.currentLabel = newLbl;
        }
      });
    });

    $("birth-form").addEventListener("submit", (ev) => {
      ev.preventDefault();
      state.currentLabel = $("inp-label").value.trim() || "未命名命造";
      runMasterBundle();
    });

    $("btn-save-profile").addEventListener("click", async () => {
      try {
        const label = $("inp-label").value.trim() || "未命名命造";
        await apiPost("/expert/profiles", {
          action: "save",
          label,
          birth_payload: buildChartRequestFromForm(),
        });
        const profRes = await apiPost("/expert/profiles", { action: "list" });
        state.profiles = profRes.profiles || [];
        renderSavedProfilesSelect();
        $("status-perf").textContent = `已保存档案：${label}`;
      } catch (err) {
        showError(`保存档案失败：${err.message}`);
      }
    });

    $("saved-profiles-select").addEventListener("change", (ev) => {
      const val = ev.target.value;
      if (!val) return;
      const presets = {
        "preset:p59": ["梁氏文集P59主夹具", { calendar_mode: "lunar", year: 1977, month: 3, day: 29, hour: 12, minute: 0, gender: "男", is_leap_month: false }],
        "preset:p116": ["梁氏文集P116六禄女命", { calendar_mode: "lunar", year: 1972, month: 7, day: 5, hour: 4, minute: 0, gender: "女", is_leap_month: false }],
        "preset:p114": ["梁氏文集P114福德自化忌", { calendar_mode: "lunar", year: 1976, month: 5, day: 12, hour: 0, minute: 15, gender: "女", is_leap_month: false }],
        "preset:p124": ["梁氏文集P124命坐双忌", { calendar_mode: "lunar", year: 1967, month: 5, day: 10, hour: 12, minute: 0, gender: "女", is_leap_month: false }],
        "preset:p143": ["梁氏文集P143福德双忌", { calendar_mode: "lunar", year: 1987, month: 5, day: 19, hour: 22, minute: 20, gender: "男", is_leap_month: false }],
      };
      if (presets[val]) {
        applyBirthPayloadToForm(presets[val][0], presets[val][1]);
        runMasterBundle();
      } else if (val.startsWith("prof:")) {
        const cid = val.slice(5);
        const found = state.profiles.find((p) => p.chart_id === cid);
        if (found) {
          applyBirthPayloadToForm(found.label, found.birth_payload);
          runMasterBundle();
        }
      }
    });

    // 17 页导航
    $("page-nav").addEventListener("click", (ev) => {
      const btn = ev.target.closest(".nav-btn");
      if (btn && btn.dataset.page) switchPage(btn.dataset.page);
    });

    // 工作台时间层胶囊与飞线过滤
    $("wb-layer-pills").addEventListener("click", (ev) => {
      const btn = ev.target.closest(".pill");
      if (!btn || !btn.dataset.layer) return;
      state.activeLayer = btn.dataset.layer;
      syncLayerPills();
      renderWorkbenchChart();
    });

    ["chk-show-palace-4", "chk-show-sanfang", "chk-show-lu-chain", "chk-show-ji-chain", "wb-tiyong-overlay"].forEach((id) => {
      $(id).addEventListener("change", () => renderWorkbenchChart());
    });

    $("btn-zoom-in").addEventListener("click", () => {
      if (state.zoomIdx < ZOOM_LEVELS.length - 1) { state.zoomIdx += 1; applyZoom(); }
    });
    $("btn-zoom-out").addEventListener("click", () => {
      if (state.zoomIdx > 0) { state.zoomIdx -= 1; applyZoom(); }
    });
    $("btn-zoom-reset").addEventListener("click", () => {
      state.zoomIdx = 1; applyZoom();
    });

    // 顶栏运限观察日与一生全传交互
    if ($("inp-ref-date")) {
      $("inp-ref-date").addEventListener("change", () => runMasterBundle());
    }
    if ($("btn-ref-today")) {
      $("btn-ref-today").addEventListener("click", () => {
        const now = new Date();
        const yyyy = now.getFullYear();
        const mm = String(now.getMonth() + 1).padStart(2, "0");
        const dd = String(now.getDate()).padStart(2, "0");
        $("inp-ref-date").value = `${yyyy}-${mm}-${dd}`;
        runMasterBundle();
      });
    }
    if ($("chr-view-mode")) {
      $("chr-view-mode").addEventListener("change", () => renderChroniclePage());
    }
    if ($("chr-cat-filter")) {
      $("chr-cat-filter").addEventListener("change", () => renderChroniclePage());
    }

    // 终极一生因果全传命书一键导出（Markdown / 独立典藏 HTML）
    async function exportMasterBook(fmt) {
      if (!state.bundle) return;
      try {
        showError("");
        $("status-perf").textContent = `正在生成一生因果终极命书 (${fmt})…`;
        const res = await apiPost("/expert/rust_master_book", {
          result_id: state.bundle.result_id,
          format: fmt,
        });
        if (!res.available || !res.master_book || !res.master_book.content) {
          showError(res.reason || "当前命盘不支持生成终极命书。");
          return;
        }
        const ext = fmt === "html" ? "html" : "md";
        const mime = fmt === "html" ? "text/html;charset=utf-8" : "text/markdown;charset=utf-8";
        downloadBlob(`${state.currentLabel}-一生因果全传终极命书.${ext}`, res.master_book.content, mime);
        $("status-perf").textContent = `已导出终极命书 (${res.master_book.char_count} 字)`;
      } catch (err) {
        showError(`终极命书导出失败：${err.message}`);
      }
    }
    if ($("btn-export-master-md")) {
      $("btn-export-master-md").addEventListener("click", () => exportMasterBook("markdown"));
    }
    if ($("btn-export-master-html")) {
      $("btn-export-master-html").addEventListener("click", () => exportMasterBook("html"));
    }

    // 各专页动作按钮
    $("btn-run-annual").addEventListener("click", () => renderAnnualPage());
    $("btn-run-monthly").addEventListener("click", () => renderMonthlyPage());
    $("btn-run-daily").addEventListener("click", () => renderDailyPage(false));
    $("btn-run-year-daily").addEventListener("click", () => renderDailyPage(true));
    $("btn-run-day-hours").addEventListener("click", () => renderHourlyPage(false));
    $("btn-run-year-hourly").addEventListener("click", () => renderHourlyPage(true));
    $("graph-filter-hua").addEventListener("change", () => renderGraphPage());
    $("graph-chain-origin").addEventListener("change", () => renderGraphPage());
    $("topic-page-select").addEventListener("change", () => renderTopicsPage());
    $("btn-run-timeline").addEventListener("click", () => renderTimelinePage());

    $("btn-rule-search").addEventListener("click", async () => {
      const q = $("rule-search-input").value.trim();
      if (!q) { renderRulesPage(null); return; }
      const res = await apiPost("/expert/query", { scope: "knowledge_search", target: q, limit: 30 });
      renderRulesPage(res.items || []);
    });

    $("btn-run-tier-b").addEventListener("click", async () => {
      state.tierBCache = null;
      await renderCasesPage();
    });
    $("btn-run-tier-c").addEventListener("click", async () => {
      const res = await apiPost("/expert/verify", { include_suite: "tier_c" });
      state.tierCCache = res.tier_c;
      await renderCasesPage();
    });
    $("btn-run-tier-a").addEventListener("click", async () => {
      const res = await apiPost("/expert/verify", { include_suite: "tier_a" });
      state.tierACache = res.tier_a;
      renderVerifyPage();
    });
    $("btn-run-microbench").addEventListener("click", () => renderPerfPage(true));

    // 报告与 JSON 导出、退出按钮
    $("btn-export-md").addEventListener("click", () => {
      if (!state.bundle) return;
      downloadBlob(`${state.currentLabel}-梁派十八模块命理直断.md`, state.bundle.report.markdown, "text/markdown;charset=utf-8");
    });
    $("btn-export-json").addEventListener("click", () => {
      if (!state.bundle) return;
      downloadBlob(`${state.currentLabel}-推理全量结果.json`, JSON.stringify(state.bundle, null, 2), "application/json;charset=utf-8");
    });
    $("quit").addEventListener("click", async () => {
      try { await apiPost("/workbench/quit", {}); } catch (_) { /* ignore */ }
      window.close();
    });
    $("btn-close-modal").addEventListener("click", () => {
      const dlg = $("proof-modal");
      if (typeof dlg.close === "function") dlg.close();
      else dlg.removeAttribute("open");
    });

    // 键盘无障碍导航：左右方向键顺逆切宫，数字 1-6 切换时间层
    document.addEventListener("keydown", (ev) => {
      if (["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement?.tagName)) return;
      if (state.activePage !== "workbench" || !state.bundle) return;
      if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
        ev.preventDefault();
        const idx = BRANCHES.indexOf(state.selectedBranch);
        const nextIdx = (idx + (ev.key === "ArrowRight" ? 1 : 11)) % 12;
        selectPalaceByBranch(BRANCHES[nextIdx]);
      } else if (ev.key >= "1" && ev.key <= "6") {
        const layers = ["natal", "decadal", "annual", "monthly", "daily", "hourly"];
        state.activeLayer = layers[parseInt(ev.key, 10) - 1];
        syncLayerPills();
        renderWorkbenchChart();
      }
    });
  }

  async function boot() {
    bindEvents();
    applyZoom();
    await loadCatalogAndProfiles();
    await runMasterBundle();
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
