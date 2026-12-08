/* The Economics of Things: rand explorer, slice 1. No dependencies; loads only its own data files. AGPL-3.0. */
(function () {
  "use strict";
  if (window.EOT_RAND_LOADED) return;
  window.EOT_RAND_LOADED = true;
  var ex = document.getElementById("ex"), btn = document.getElementById("ex-open");
  var V = "202612083", D = {}, ST = {}, CUR = null, PLAY = null, INSP = false;
  var MN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var KEYS = ["petrol", "goldzar", "usdzar", "golddollar", "cpi"];
  function lab(m) { return MN[+m.slice(5) - 1] + " " + m.slice(0, 4); }
  function el(t, a, kids) {
    var n = document.createElement(t);
    if (a) for (var k in a) { if (k === "text") n.textContent = a[k]; else n.setAttribute(k, a[k]); }
    (kids || []).forEach(function (c) { n.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return n;
  }
  /* display rounding: half away from zero */
  function fx(x, k) {
    if (x === null || x === undefined || !isFinite(x)) return "—";
    var p = Math.pow(10, k), a = Math.round(Math.abs(x) * p + 1e-9) / p;
    var s = a.toFixed(k), i = s.indexOf("."), ip = i < 0 ? s : s.slice(0, i), fp = i < 0 ? "" : s.slice(i);
    s = ip.replace(/\B(?=(\d{3})+(?!\d))/g, ",") + fp;
    return (x < 0 && a !== 0 ? "-" : "") + s;
  }
  function pc(x) { return x === null ? "—" : (x > 0 ? "+" : "") + fx(x, 1) + "%"; }
  function mo(n) { return n + (n === 1 ? " month" : " months"); }
  function get(u) {
    return fetch(u + "?v=" + V, { credentials: "omit" }).then(function (r) {
      if (!r.ok) throw new Error(u + " HTTP " + r.status); return r.json();
    });
  }
  ex.textContent = "Loading data…";
  Promise.all([get("data/series.json"), get("data/flags.json"), get("data/sources.json"), get("data/meta.json")]).then(function (a) {
    D.series = a[0].months; D.flags = a[1].flags; D.meta = a[3];
    D.src = {}; a[2].sources.forEach(function (s) { D.src[s.id] = s; });
    D.idx = {}; D.series.forEach(function (r, i) { D.idx[r.month] = i; });
    if (btn) btn.hidden = true;
    init();
  }).catch(function (e) {
    window.EOT_RAND_LOADED = false;
    if (btn) { btn.disabled = false; btn.textContent = "Retry loading the explorer"; }
    ex.textContent = "The explorer's data did not load (" + e.message + "). The tables below are complete.";
  });

  /* ---------- values (same rules as the builder) ---------- */
  function corrFlag(m, s) {
    for (var i = 0; i < D.flags.length; i++) { var f = D.flags[i]; if (f.kind === "confirmed-correction" && f.month === m && f.series === s) return f; }
    return null;
  }
  function rec(m) { return D.series[D.idx[m]]; }
  function petrol(m, g) { var o = rec(m)[g]; if (o.status !== "complete") return null; var c = corrFlag(m, g); return c ? +c.corrected : +o.published; }
  function cpi(m) { var o = rec(m).cpi; return o.status === "complete" ? +o.published : null; }
  function usdzar(m) { var o = rec(m).usdzar; return o.mean !== null && o.mean !== undefined ? +o.mean : null; }
  function goldUsd(m) { var o = rec(m).gold; return o.usd !== null && o.usd !== undefined ? +o.usd : null; }
  function goldZar(m) { var u = goldUsd(m), r = usdzar(m); return u === null || r === null ? null : u * r; }
  function complete(m, s) { return rec(m)[s].status === "complete"; }
  var SER = {
    petrol: { name: function () { return "Petrol " + (ST.grade === "p95" ? "95" : "93") + ", inland"; }, unit: "c/l", dp: 2, v: function (m) { return petrol(m, ST.grade); }, need: function () { return [ST.grade]; }, real: true },
    goldzar: { name: function () { return "Gold in rand (proxy)"; }, unit: "R/oz", dp: 0, v: goldZar, need: function () { return ["gold", "usdzar"]; }, real: true },
    usdzar: { name: function () { return "Rand per US dollar"; }, unit: "ZAR/USD", dp: 4, v: usdzar, need: function () { return ["usdzar"]; }, real: false },
    golddollar: { name: function () { return "Gold in US dollars"; }, unit: "USD/oz", dp: 0, v: goldUsd, need: function () { return ["gold"]; }, real: false },
    cpi: { name: function () { return "CPI (Dec 2024 = 100)"; }, unit: "index", dp: 1, v: cpi, need: function () { return ["cpi"]; }, real: false },
    litres: { name: function () { return "Litres of " + (ST.grade === "p95" ? "95" : "93") + " per troy ounce of gold"; }, unit: "L/oz", dp: 0,
      v: function (m) { var g = goldZar(m), p = petrol(m, ST.grade); return g === null || p === null ? null : g / (p / 100); }, need: function () { return [ST.grade, "gold", "usdzar"]; }, real: false }
  };
  function deflated(k) { return ST.mode === "real" && SER[k].real; }
  function inWin(m) { return m >= D.meta.common_window[0] && m <= D.meta.common_window[1]; }
  function months(a, b) { var o = []; D.series.forEach(function (r) { if (r.month >= a && r.month <= b) o.push(r.month); }); return o; }
  /* the first input of line k that is not complete at month m, or null */
  function missing(k, m) {
    var n = SER[k].need().slice(); if (deflated(k)) n.push("cpi");
    for (var i = 0; i < n.length; i++) if (!complete(m, n[i])) return n[i] + " " + rec(m)[n[i]].status + " at " + lab(m);
    if (deflated(k) && !complete(ST.base, "cpi")) return "cpi " + rec(ST.base).cpi.status + " at base " + lab(ST.base);
    return null;
  }
  function val(k, m) {
    if (missing(k, m)) return null;
    var x = SER[k].v(m);
    if (x === null) return null;
    if (deflated(k)) x = x * cpi(ST.base) / cpi(m);
    return x;
  }

  /* ---------- flags: dependency rule shared with the builder (deps_flags) ---------- */
  function inputsOf(k) { var n = SER[k].need().slice(); if (deflated(k)) n.push("cpi"); return n; }
  function isBreak(f) { return f.kind === "definition-break" || f.kind === "product-transition"; }
  /* flags of line k over [a, b], with roles: observation in window; base-month input; break crossed between base and window */
  function windowFlags(k, a, b) {
    var ser = {}, out = [], seen = {};
    inputsOf(k).forEach(function (n) { ser[n] = 1; });
    function add(f, role) { if (!seen[f.id]) { seen[f.id] = 1; out.push({ f: f, role: role }); } }
    D.flags.forEach(function (f) { if (ser[f.series] && f.month >= a && f.month <= b) add(f, "in window"); });
    if (deflated(k)) {
      var lo = ST.base < a ? ST.base : a, hi = ST.base > b ? ST.base : b;
      D.flags.forEach(function (f) {
        if (f.series !== "cpi") return;
        if (f.month === ST.base) add(f, "base-month input (" + lab(ST.base) + ")");
        else if (isBreak(f) && f.month > lo && f.month <= hi) add(f, "crossed between base " + lab(ST.base) + " and the window");
      });
    }
    return out;
  }
  /* flags of one plotted point: each input month it uses (month m; start month if indexed; base month if deflated) and breaks between them */
  function pointInputs(k, m) {
    var ins = [], n = SER[k].need();
    n.forEach(function (s) { ins.push({ s: s, m: m, role: "this month" }); });
    if (deflated(k)) { ins.push({ s: "cpi", m: m, role: "deflator, this month" }); ins.push({ s: "cpi", m: ST.base, role: "deflator, base month" }); }
    if (ST.view === "compare" && m !== ST.start) {
      n.forEach(function (s) { ins.push({ s: s, m: ST.start, role: "index start" }); });
      if (deflated(k)) ins.push({ s: "cpi", m: ST.start, role: "deflator, index start" });
    }
    return ins;
  }
  function pointFlags(k, m, ins) {
    var out = [], seen = {};
    D.flags.forEach(function (f) {
      var hit = ins.some(function (i) { return i.s === f.series && i.m === f.month; });
      if (!hit && isBreak(f)) {
        hit = ins.some(function (i) { return ins.some(function (j) { return i.s === f.series && j.s === f.series && i.m < f.month && f.month <= j.m; }); });
      }
      if (hit && !seen[f.id]) { seen[f.id] = 1; out.push(f); }
    });
    return out;
  }

  /* ---------- D1 (addendum 01.2) with its three durations ---------- */
  function drawdown(pts) {
    var best = null, pk = 0;
    for (var i = 0; i < pts.length; i++) {
      if (pts[i][1] > pts[pk][1]) pk = i;
      var d = pts[i][1] / pts[pk][1] - 1;
      if (best === null || d < best[0]) best = [d, i, pk];
    }
    if (!best || best[0] === 0) return null;
    var rc = null;
    for (var j = best[1] + 1; j < pts.length; j++) if (pts[j][1] >= pts[best[2]][1]) { rc = j; break; }
    var P = pts[best[2]][0], T = pts[best[1]][0], R = rc === null ? null : pts[rc][0];
    return { pct: best[0] * 100, peak: P, trough: T, rec: R, pt: D.idx[T] - D.idx[P],
             tr: R === null ? null : D.idx[R] - D.idx[T], pr: R === null ? null : D.idx[R] - D.idx[P] };
  }
  function rise(pts) {
    var best = null, lo = 0;
    for (var i = 0; i < pts.length; i++) {
      if (pts[i][1] < pts[lo][1]) lo = i;
      var g = pts[i][1] / pts[lo][1] - 1;
      if (best === null || g > best[0]) best = [g, i, lo];
    }
    return !best || best[0] === 0 ? null : { pct: best[0] * 100, from: pts[best[2]][0], to: pts[best[1]][0] };
  }
  function ddText(dd, end) {
    if (!dd) return "No decline from a running peak";
    var s = fx(dd.pct, 1) + "% (peak " + lab(dd.peak) + ", trough " + lab(dd.trough) + "). Peak to trough " + mo(dd.pt) + "; ";
    return s + (dd.rec ? "trough to recovery " + mo(dd.tr) + " (" + lab(dd.rec) + "); peak to recovery " + mo(dd.pr) + "."
                       : "trough to recovery: not recovered as of " + lab(end) + "; peak to recovery: not recovered.");
  }

  /* ---------- controls ---------- */
  function init() {
    var q = new URLSearchParams(location.search), W = D.meta.common_window;
    ST = { view: q.get("view") || "compare", mode: q.get("mode") === "real" ? "real" : "nominal", grade: q.get("grade") === "p95" ? "p95" : "p93",
           start: q.get("start") || W[0], end: W[1], base: q.get("base") || D.meta.base_default, strip: q.get("strip") === "yoy" ? "yoy" : "index",
           show: (q.get("show") || "petrol,goldzar,usdzar,cpi").split(",").filter(function (k) { return KEYS.indexOf(k) >= 0; }) };
    if (["compare", "single", "litres"].indexOf(ST.view) < 0) ST.view = "compare";
    if (!/^\d{4}-\d\d$/.test(ST.start) || !inWin(ST.start) || ST.start === W[1]) ST.start = W[0];
    if (!/^\d{4}-\d\d$/.test(ST.base) || !inWin(ST.base)) ST.base = D.meta.base_default;
    var c0 = q.get("at"); CUR = c0 && /^\d{4}-\d\d$/.test(c0) && c0 >= ST.start && c0 <= ST.end ? c0 : ST.end;
    ex.textContent = ""; ex.className = "ex";
    var bar = el("div", { "class": "bar", role: "group", "aria-label": "View" });
    [["compare", "Compare from a start month"], ["single", "One series"], ["litres", "Litres of petrol per ounce of gold"]].forEach(function (v) {
      var b = el("button", { type: "button", "aria-pressed": String(ST.view === v[0]), "data-v": v[0], text: v[1] });
      b.addEventListener("click", function () { ST.view = v[0]; sync(); }); bar.appendChild(b);
    });
    ex.appendChild(bar);
    var f1 = el("fieldset", {}, [el("legend", { text: "Prices" })]);
    [["nominal", "Nominal rand"], ["real", "Inflation-adjusted"]].forEach(function (v) {
      var i = el("input", { type: "radio", name: "mode", value: v[0] }); i.checked = ST.mode === v[0];
      i.addEventListener("change", function () { ST.mode = v[0]; sync(); }); f1.appendChild(el("label", {}, [i, v[1]]));
    });
    var bs = el("select", { id: "ex-base", "aria-label": "Base month for inflation adjustment" });
    months(W[0], W[1]).slice().reverse().forEach(function (m) { var o = el("option", { value: m, text: lab(m) }); if (m === ST.base) o.selected = true; bs.appendChild(o); });
    bs.addEventListener("change", function () { ST.base = bs.value; sync(); });
    f1.appendChild(el("label", {}, ["in rand of ", bs]));
    ex.appendChild(f1);
    var f2 = el("fieldset", {}, [el("legend", { text: "Petrol grade" })]);
    [["p93", "93 octane (from 1999)"], ["p95", "95 octane (from 2006)"]].forEach(function (v) {
      var i = el("input", { type: "radio", name: "grade", value: v[0] }); i.checked = ST.grade === v[0];
      i.addEventListener("change", function () { ST.grade = v[0]; sync(); }); f2.appendChild(el("label", {}, [i, v[1]]));
    });
    ex.appendChild(f2);
    var f3 = el("fieldset", { id: "ex-show" }, [el("legend", { text: "Lines" })]);
    KEYS.forEach(function (k, n) {
      var i = el("input", { type: "checkbox", value: k }); i.checked = ST.show.indexOf(k) >= 0;
      i.addEventListener("change", function () { ST.show = Array.prototype.filter.call(f3.querySelectorAll("input"), function (x) { return x.checked; }).map(function (x) { return x.value; }); sync(); });
      f3.appendChild(el("label", { "data-k": k }, [i, el("span", { "class": "swatch k" + n }), k === "petrol" ? "Petrol" : SER[k].name()]));
    });
    f3.appendChild(el("p", { id: "ex-cpinote", "class": "note", hidden: "", text: "In inflation-adjusted mode the CPI is shown in its own strip below the chart, not as a line." }));
    ex.appendChild(f3);
    var f4 = el("fieldset", {}, [el("legend", { text: "Start month" })]);
    var ss = el("select", { id: "ex-start", "aria-label": "Start month" });
    months("1999-01", W[1]).forEach(function (m) { var o = el("option", { value: m, text: lab(m) }); if (m === ST.start) o.selected = true; ss.appendChild(o); });
    ss.addEventListener("change", function () { ST.start = ss.value; if (CUR < ST.start) CUR = ST.end; sync(); });
    f4.appendChild(ss); f4.appendChild(el("span", { "class": "note", text: " to " + lab(W[1]) + " (latest month with all four series)." }));
    ex.appendChild(f4);
    /* time controls: cursor month, step, play/pause */
    var tb = el("div", { "class": "bar", role: "group", "aria-label": "Time" });
    var bk = el("button", { type: "button", id: "ex-back", "aria-label": "Step back one month", text: "◀ Month" });
    var pl = el("button", { type: "button", id: "ex-play", "aria-pressed": "false", text: "Play" });
    var fw = el("button", { type: "button", id: "ex-fwd", "aria-label": "Step forward one month", text: "Month ▶" });
    var cs = el("select", { id: "ex-cur", "aria-label": "Cursor month" });
    bk.addEventListener("click", function () { stop(); move(-1); });
    fw.addEventListener("click", function () { stop(); move(1); });
    pl.addEventListener("click", function () { if (PLAY) stop(); else play(); });
    cs.addEventListener("change", function () { stop(); CUR = cs.value; place(); });
    tb.appendChild(bk); tb.appendChild(pl); tb.appendChild(fw); tb.appendChild(el("label", {}, ["Cursor ", cs]));
    ex.appendChild(tb);
    ex.appendChild(el("div", { id: "ex-warn", "class": "warn", hidden: "" }));
    ex.appendChild(el("figure", { id: "ex-fig" }));
    ex.appendChild(el("div", { id: "ex-strip" }));
    ex.appendChild(el("div", { id: "ex-read", "class": "readout", "aria-live": "polite" }));
    var ip = el("div", { id: "ex-insp", "class": "insp", hidden: "", tabindex: "-1", "aria-label": "Point inspector" });
    ip.addEventListener("keydown", function (ev) {
      if (ev.key !== "Escape") return;
      ev.preventDefault(); INSP = false; place();
      var s = document.getElementById("ex-svg"); if (s) s.focus();
    });
    ex.appendChild(ip);
    ex.appendChild(el("div", { id: "ex-stats" }));
    ex.appendChild(el("p", { id: "ex-flags", "class": "note" }));
    ex.appendChild(el("p", { "class": "note" }, ["Move over the chart, or focus it and use the arrow keys, to move the cursor. Click or tap a point, or press Enter, to open its sources. ",
      el("a", { id: "ex-link", href: "#", text: "Link to this view" })]));
    sync();
  }
  function move(d) { var a = months(ST.start, ST.end), i = a.indexOf(CUR); CUR = a[Math.max(0, Math.min(a.length - 1, (i < 0 ? a.length - 1 : i) + d))]; place(); }
  /* cursor-only update: moves the cursor line and refreshes the readout, inspector, statistics and strip without rebuilding the chart */
  var PLACE = null;
  function place() { if (PLACE) PLACE(); else render(); }
  function play() {
    var a = months(ST.start, ST.end);
    if (CUR >= ST.end) CUR = a[0];
    var b = document.getElementById("ex-play"); b.textContent = "Pause"; b.setAttribute("aria-pressed", "true");
    PLAY = setInterval(function () { if (CUR >= ST.end) { stop(); return; } move(1); }, 220);
    place();
  }
  function stop() {
    if (!PLAY) return; clearInterval(PLAY); PLAY = null;
    var b = document.getElementById("ex-play"); if (b) { b.textContent = "Play"; b.setAttribute("aria-pressed", "false"); }
  }
  function sync() {
    stop();
    Array.prototype.forEach.call(ex.querySelectorAll("[data-v]"), function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-v") === ST.view)); });
    document.getElementById("ex-show").hidden = ST.view === "litres";
    document.getElementById("ex-cpinote").hidden = ST.mode !== "real";
    if (CUR < ST.start || CUR > ST.end) CUR = ST.end;
    var cs = document.getElementById("ex-cur"); cs.textContent = "";
    months(ST.start, ST.end).forEach(function (m) { cs.appendChild(el("option", { value: m, text: lab(m) })); });
    render();
  }
  function link() {
    var p = new URLSearchParams({ view: ST.view, mode: ST.mode, grade: ST.grade, start: ST.start, base: ST.base, show: ST.show.join(","), strip: ST.strip, at: CUR });
    document.getElementById("ex-link").href = "?" + p.toString() + "#explorer";
    try { history.replaceState(null, "", "?" + p.toString() + location.hash); } catch (e) { /* no-op */ }
  }

  /* ---------- lines: every month in the window, with gaps kept as null ---------- */
  var P95MSG = function () { return "Petrol 95 is unavailable before " + lab(D.meta.p95_start) + " (no 95 series in the selected source tables)."; };
  function lines() {
    var a = ST.start, b = ST.end, warn = [], na = [], out = [];
    var p95gap = ST.grade === "p95" && a < D.meta.p95_start;
    var keys = ST.view === "litres" ? ["litres"] : (ST.view === "single" ? ST.show.slice(0, 1) : ST.show.slice());
    if (ST.mode === "real" && ST.view !== "litres") keys = keys.filter(function (k) { return k !== "cpi"; });
    keys.forEach(function (k) {
      if ((k === "petrol" || k === "litres") && p95gap) { na.push(P95MSG() + (k === "petrol" ? " The other lines keep your start of " + lab(a) + "." : "")); return; }
      var m0 = missing(k, a);
      if (m0) { na.push(SER[k].name() + " unavailable: " + m0 + "."); return; }
      var raw = months(a, b).map(function (m) { return [m, val(k, m)]; });
      var pts = ST.view === "compare" ? raw.map(function (x) { return [x[0], x[1] === null ? null : 100 * x[1] / raw[0][1]]; }) : raw;
      out.push({ k: k, name: SER[k].name() + (deflated(k) ? " (in " + lab(ST.base) + " rand)" : ""), unit: SER[k].unit, dp: SER[k].dp, pts: pts, raw: raw, cls: k === "litres" ? 0 : KEYS.indexOf(k) });
    });
    if (ST.mode === "real") {
      if (ST.view === "litres") warn.push("Litres per ounce is a ratio of two rand prices in the same month, so inflation adjustment cancels: it is shown in nominal terms.");
      keys.forEach(function (k) { if (!SER[k].real && k !== "litres") warn.push(SER[k].name() + " is not a rand price, so it is not adjusted with South African CPI; it is shown as published."); });
    }
    return { out: out, warn: warn, na: na, indexed: ST.view === "compare" };
  }
  var NS = "http://www.w3.org/2000/svg";
  function sv(t, a) { var n = document.createElementNS(NS, t); for (var k in a) n.setAttribute(k, a[k]); return n; }
  var LAST = null;
  function render() {
    var L = lines(), fig = document.getElementById("ex-fig"), wb = document.getElementById("ex-warn");
    LAST = L; PLACE = null;
    wb.textContent = ""; wb.hidden = !(L.warn.length || L.na.length);
    if (L.na.length) {
      wb.appendChild(el("span", { text: L.na.join(" ") + " " }));
      if (ST.grade === "p95" && ST.start < D.meta.p95_start) {
        var mv = el("button", { type: "button", id: "ex-move95", text: "Move start to " + lab(D.meta.p95_start) });
        mv.addEventListener("click", function () { ST.start = D.meta.p95_start; document.getElementById("ex-start").value = ST.start; sync(); });
        wb.appendChild(mv);
      }
    }
    if (L.warn.length) wb.appendChild(el("span", { text: " " + L.warn.join(" ") }));
    fig.textContent = "";
    if (!L.out.length) {
      link(); document.getElementById("ex-cur").value = CUR; strip();
      fig.appendChild(el("p", { text: "No line to draw for these choices." }));
      document.getElementById("ex-stats").textContent = ""; document.getElementById("ex-read").textContent = ""; document.getElementById("ex-flags").textContent = "";
      document.getElementById("ex-insp").hidden = true; return;
    }
    var all = months(ST.start, ST.end), W = Math.max(340, Math.min(900, fig.clientWidth || 900)), H = W < 600 ? 300 : 380, ml = W < 600 ? 46 : 64, mr = 10, mt = 14, mb = 30;
    var ys = []; L.out.forEach(function (o) { o.pts.forEach(function (p) { if (p[1] !== null) ys.push(p[1]); }); });
    var lo = Math.min.apply(null, ys), hi = Math.max.apply(null, ys);
    var log = L.indexed && hi / Math.max(lo, 1e-9) > 8;
    var tf = function (y) { return log ? Math.log(y) : y; };
    var y0 = tf(lo), y1 = tf(hi); if (y0 === y1) { y0 -= 1; y1 += 1; } var pad = (y1 - y0) * 0.05; y0 -= pad; y1 += pad;
    var X = function (m) { return ml + (W - ml - mr) * (all.indexOf(m) / Math.max(all.length - 1, 1)); };
    var Y = function (y) { return mt + (H - mt - mb) * (1 - (tf(y) - y0) / (y1 - y0)); };
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, "class": "chart", role: "img", tabindex: "0", width: "100%", id: "ex-svg",
      "aria-label": (L.indexed ? "Indexed lines, start month = 100" : L.out[0].name) + ", " + lab(ST.start) + " to " + lab(ST.end) + ". Left and right arrow keys move the cursor; Enter opens the sources of the cursor month." });
    var ticks = [];
    if (log) { for (var e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++) [1, 2, 5].forEach(function (k) { var t = k * Math.pow(10, e); if (t >= Math.exp(y0) && t <= Math.exp(y1)) ticks.push(t); }); }
    else { var st = Math.pow(10, Math.floor(Math.log10((hi - lo) / 4 || 1))); var r = (hi - lo) / st; st *= r > 20 ? 5 : r > 8 ? 2 : 1; for (var t = Math.ceil(lo / st) * st; t <= hi; t += st) ticks.push(t); }
    ticks.forEach(function (t) {
      svg.appendChild(sv("line", { x1: ml, x2: W - mr, y1: Y(t), y2: Y(t), stroke: "currentColor", "stroke-opacity": ".12" }));
      var tx = sv("text", { x: ml - 6, y: Y(t) + 4, "text-anchor": "end", "font-size": "11", fill: "currentColor", "fill-opacity": ".7" }); tx.textContent = fx(t, t < 10 ? 1 : 0); svg.appendChild(tx);
    });
    all.forEach(function (m) {
      if (m.slice(5) === "01" && (+m.slice(0, 4)) % (all.length > 120 ? (W < 600 ? 10 : 5) : (W < 600 ? 2 : 1)) === 0) {
        var tx = sv("text", { x: X(m), y: H - 12, "text-anchor": "middle", "font-size": "11", fill: "currentColor", "fill-opacity": ".7" }); tx.textContent = m.slice(0, 4); svg.appendChild(tx);
      }
    });
    var fl = [];
    L.out.forEach(function (o) { windowFlags(o.k, ST.start, ST.end).forEach(function (x) { if (!fl.some(function (y) { return y.f.id === x.f.id; })) fl.push(x); }); });
    fl.forEach(function (x) { if (isBreak(x.f) && x.f.month >= ST.start && x.f.month <= ST.end) svg.appendChild(sv("line", { "class": "brk", x1: X(x.f.month), x2: X(x.f.month), y1: mt, y2: H - mb })); });
    L.out.forEach(function (o) {
      var d = "", gap = true;
      o.pts.forEach(function (p) { if (p[1] === null) { gap = true; return; } d += (gap ? "M" : "L") + X(p[0]).toFixed(1) + "," + Y(p[1]).toFixed(1); gap = false; });
      svg.appendChild(sv("path", { d: d, "class": "ln k" + o.cls }));
      fl.forEach(function (x) {
        var f = x.f;
        if (f.kind !== "confirmed-correction" && f.kind !== "suspected-source-error") return;
        if (!(o.k === "petrol" || o.k === "litres") || f.series !== ST.grade) return;
        var p = o.pts.find(function (q) { return q[0] === f.month && q[1] !== null; }); if (!p) return;
        var c = sv("circle", { cx: X(f.month), cy: Y(p[1]), r: 4.5, "class": f.kind === "confirmed-correction" ? "corr" : "susp" });
        c.appendChild(sv("title", {})).textContent = f.id + ": " + f.note; svg.appendChild(c);
      });
    });
    var cur = sv("line", { "class": "cur", x1: X(CUR), x2: X(CUR), y1: mt, y2: H - mb }); svg.appendChild(cur);
    PLACE = function () {
      cur.setAttribute("x1", X(CUR)); cur.setAttribute("x2", X(CUR));
      link(); document.getElementById("ex-cur").value = CUR;
      strip(); readout(L); inspector(L); stats(L);
    };
    fig.appendChild(svg);
    var leg = el("figcaption", { "class": "note" });
    L.out.forEach(function (o) { leg.appendChild(el("span", {}, [el("span", { "class": "swatch k" + o.cls }), o.name + (L.indexed ? " (" + lab(ST.start) + " = 100)" : " (" + o.unit + ")") + "  "])); });
    if (log) leg.appendChild(el("span", { text: " Logarithmic scale: equal steps are equal percentage changes." }));
    if (fl.some(function (x) { return isBreak(x.f) && x.f.month >= ST.start; })) leg.appendChild(el("span", { text: " Dashed verticals mark definition or product breaks." }));
    if (fl.some(function (x) { return x.f.kind === "confirmed-correction"; })) leg.appendChild(el("span", { text: " Ringed point: confirmed correction used." }));
    if (fl.some(function (x) { return x.f.kind === "suspected-source-error"; })) leg.appendChild(el("span", { text: " Solid dot: unconfirmed anomaly, shown as published." }));
    fig.appendChild(leg);
    function at(ev) { var bb = svg.getBoundingClientRect(); var x = (ev.clientX - bb.left) * W / bb.width; return all[Math.max(0, Math.min(all.length - 1, Math.round((x - ml) / (W - ml - mr) * (all.length - 1))))]; }
    svg.addEventListener("mousemove", function (ev) { if (PLAY) return; var m = at(ev); if (m !== CUR) { CUR = m; place(); } });
    svg.addEventListener("click", function (ev) { stop(); CUR = at(ev); INSP = true; place(); document.getElementById("ex-insp").focus({ preventScroll: true }); });
    svg.addEventListener("keydown", function (ev) {
      var step = { ArrowLeft: -1, ArrowRight: 1, PageUp: -12, PageDown: 12, Home: -1e6, End: 1e6 }[ev.key];
      if (step !== undefined) { ev.preventDefault(); stop(); move(step); }
      else if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); stop(); INSP = true; place(); document.getElementById("ex-insp").focus(); }
      else if (ev.key === "Escape") { INSP = false; place(); document.getElementById("ex-svg").focus(); }
    });
    PLACE();
  }
  function readout(L) {
    var rd = document.getElementById("ex-read"), m = CUR; rd.textContent = "";
    rd.appendChild(el("b", { text: lab(m) + ": " }));
    L.out.forEach(function (o) {
      var r = o.raw.find(function (q) { return q[0] === m; }), p = o.pts.find(function (q) { return q[0] === m; });
      rd.appendChild(el("span", { text: o.name + " " + (r && r[1] !== null ? fx(r[1], o.dp) + " " + o.unit + (L.indexed ? " (index " + fx(p[1], 1) + ")" : "") : "unavailable (" + (missing(o.k, m) || "no value") + ")") + ". " }));
    });
    var ib = el("button", { type: "button", id: "ex-insp-open", text: INSP ? "Hide sources" : "Sources for " + lab(m) });
    ib.addEventListener("click", function () { INSP = !INSP; place(); if (INSP) document.getElementById("ex-insp").focus(); });
    rd.appendChild(ib);
  }

  /* ---------- point inspector: every input of every plotted value at the cursor month ---------- */
  function srcBlock(sid) {
    var s = D.src[sid]; if (!s) return el("span", { text: sid });
    var kids = [el("a", { href: "provenance.html#" + sid, text: sid }), ": " + s.publisher + ", "];
    kids.push(s.url ? el("a", { href: s.url, rel: "noopener", text: s.title }) : s.title);
    var dates = [];
    if (s.release_date) dates.push("released " + s.release_date);
    if (s.effective_from) dates.push("effective " + s.effective_from + (s.effective_to ? " to " + s.effective_to : ""));
    if (dates.length) kids.push(" (" + dates.join(", ") + ")");
    kids.push(". SHA-256 "); kids.push(el("code", { text: s.sha256 }));
    if (s.terms_url) { kids.push(" · "); kids.push(el("a", { href: s.terms_url, rel: "noopener", text: "terms" })); }
    return el("span", {}, kids);
  }
  function inputRow(i) {
    var r = rec(i.m), o = r[i.s], lines = [];
    var head = { p93: "Petrol 93, inland", p95: "Petrol 95, inland", cpi: "CPI (Table B1)", usdzar: "ZAR per USD", gold: "Gold, USD per troy ounce" }[i.s] + ", " + lab(i.m) + " (" + i.role + ")";
    if (o.status !== "complete" && o.status !== "incomplete") return el("li", {}, [el("b", { text: head + ": " }), "unavailable: " + o.status]);
    if (i.s === "p93" || i.s === "p95") {
      var c = corrFlag(i.m, i.s);
      lines.push("Published " + o.published + " c/l" + (o.lexeme ? " (printed as “" + o.lexeme + "”)" : "") + "; " + (c ? "confirmed correction " + c.corrected + " (" + c.id + "); used " + c.corrected : "no correction; used = published") + ". Evidence: " + (c ? "published value with a confirmed correction" : "published") + ".");
      lines.push("Printed column “" + o.printed_label + "”; harmonised product " + o.product + (o.effective_from ? "; effective " + o.effective_from : "") + (o.release_date ? "; released " + o.release_date : "") + ".");
    } else if (i.s === "cpi") {
      lines.push("Published " + o.published + " (printed “" + o.lexeme + "”), index Dec 2024 = 100; no correction; used = published. Geography " + o.geography + ". Evidence: published.");
    } else if (i.s === "usdzar") {
      lines.push("Monthly mean " + o.mean + " (8 dp, half-even) of " + o.days + " daily cross rates ZAR per EUR ÷ USD per EUR; last " + o.last + " on " + o.last_date + (o.missing_dates.length ? "; dates with a rate missing: " + o.missing_dates.join(", ") : "") + ". Evidence: our calculation from published daily rates. Status " + o.status + ".");
    } else if (i.s === "gold") {
      lines.push("Published " + o.usd + " USD/oz; no correction; used = published. Definition segment " + o.segment + ". Evidence: published.");
    }
    var kids = [el("b", { text: head + ": " }), lines.join(" "), el("br"), "Where: " + o.locator + ". Source ", srcBlock(o.source), "."];
    var cf = (i.s === "p93" || i.s === "p95") ? corrFlag(i.m, i.s) : null;
    if (cf) {
      /* the source that establishes the corrected amount (flags.json evidence other than the table that printed the error) */
      cf.evidence.filter(function (id) { return id !== o.source; }).forEach(function (id) {
        var loc = cf.evidence_locators && cf.evidence_locators[id];
        kids.push(el("br"));
        kids.push(el("span", { "class": "corr-ev", "data-flag": cf.id }, [el("b", { text: "Correction evidence (" + cf.id + "): " }), (loc ? "Where: " + loc + ". " : ""), "Source ", srcBlock(id), "."]));
      });
    }
    return el("li", {}, kids);
  }
  function transformText(k) {
    var t = { petrol: "used petrol price", goldzar: "gold USD × ZAR/USD mean (unrounded product; our approximation)", usdzar: "ZAR/USD mean as calculated",
              golddollar: "gold USD as published", cpi: "CPI as published", litres: "(gold USD × ZAR/USD mean) ÷ (petrol c/l ÷ 100), nominal" }[k];
    if (deflated(k)) t += " × CPI(" + lab(ST.base) + ") ÷ CPI(month)";
    if (ST.view === "compare") t = "100 × [" + t + "](month) ÷ [same](" + lab(ST.start) + ")";
    return t + "; rounded only for display.";
  }
  function inspector(L) {
    var box = document.getElementById("ex-insp"), m = CUR;
    box.hidden = !INSP; box.textContent = "";
    if (!INSP) return;
    var cl = el("button", { type: "button", "class": "close", text: "Close" });
    cl.addEventListener("click", function () { INSP = false; place(); var s = document.getElementById("ex-svg"); if (s) s.focus(); });
    box.appendChild(el("h3", { text: "Sources for " + lab(m) }));
    box.appendChild(cl);
    L.out.forEach(function (o) {
      var r = o.raw.find(function (q) { return q[0] === m; }), p = o.pts.find(function (q) { return q[0] === m; });
      var ins = pointInputs(o.k, m), fs = pointFlags(o.k, m, ins);
      var sec = el("section", {}, [el("h4", { text: o.name })]);
      sec.appendChild(el("p", { text: (r && r[1] !== null ? "Value " + fx(r[1], o.dp) + " " + o.unit + (L.indexed ? ", index " + fx(p[1], 1) : "") : "Unavailable: " + (missing(o.k, m) || "no value")) + ". Calculation: " + transformText(o.k) }));
      var ul = el("ul", { "class": "notes" }); ins.forEach(function (i) { ul.appendChild(inputRow(i)); }); sec.appendChild(ul);
      sec.appendChild(el("p", { "class": "note", text: fs.length ? "Flags carried by this value: " + fs.map(function (f) { return f.id + " (" + f.kind.replace(/-/g, " ") + ", " + lab(f.month) + "): " + f.note; }).join(" ") : "No flags on this value's inputs." }));
      box.appendChild(sec);
    });
  }

  /* ---------- real-mode CPI reference strip (index or year-on-year) ---------- */
  function strip() {
    var box = document.getElementById("ex-strip"); box.textContent = "";
    if (ST.mode !== "real") return;
    var all = months(ST.start, ST.end), W = Math.max(340, Math.min(900, box.clientWidth || 900)), H = 90, ml = W < 600 ? 46 : 64, mr = 10;
    var fs = el("fieldset", { "class": "strip" }, [el("legend", { text: "CPI reference (the deflator)" })]);
    [["index", "Index (Dec 2024 = 100)"], ["yoy", "Year on year, % (our calculation from B1)"]].forEach(function (v) {
      var i = el("input", { type: "radio", name: "strip", value: v[0] }); i.checked = ST.strip === v[0];
      i.addEventListener("change", function () { ST.strip = v[0]; place(); }); fs.appendChild(el("label", {}, [i, v[1]]));
    });
    var pts = all.map(function (m) {
      var c = cpi(m); if (c === null) return [m, null];
      if (ST.strip === "index") return [m, c];
      var y = (+m.slice(0, 4) - 1) + m.slice(4), p = D.idx[y] !== undefined ? cpi(y) : null;
      return [m, p === null ? null : (c / p - 1) * 100];
    });
    var v = pts.filter(function (p) { return p[1] !== null; }).map(function (p) { return p[1]; });
    var lo = Math.min.apply(null, v), hi = Math.max.apply(null, v); if (lo === hi) { lo -= 1; hi += 1; }
    var X = function (m) { return ml + (W - ml - mr) * (all.indexOf(m) / Math.max(all.length - 1, 1)); }, Y = function (y) { return 8 + (H - 16) * (1 - (y - lo) / (hi - lo)); };
    var cur = pts.find(function (p) { return p[0] === CUR; });
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, width: "100%", "class": "chart", role: "img", id: "ex-strip-svg",
      "aria-label": "CPI " + (ST.strip === "index" ? "index" : "year-on-year rate") + ", " + lab(ST.start) + " to " + lab(ST.end) + "; at " + lab(CUR) + ": " + (cur && cur[1] !== null ? fx(cur[1], 1) + (ST.strip === "yoy" ? "%" : "") : "unavailable") });
    var d = "", gap = true;
    pts.forEach(function (p) { if (p[1] === null) { gap = true; return; } d += (gap ? "M" : "L") + X(p[0]).toFixed(1) + "," + Y(p[1]).toFixed(1); gap = false; });
    svg.appendChild(sv("path", { d: d, "class": "ln k4" }));
    [lo, hi].forEach(function (t) { var tx = sv("text", { x: ml - 6, y: Y(t) + 4, "text-anchor": "end", "font-size": "11", fill: "currentColor", "fill-opacity": ".7" }); tx.textContent = fx(t, 1); svg.appendChild(tx); });
    svg.appendChild(sv("line", { "class": "cur", x1: X(CUR), x2: X(CUR), y1: 4, y2: H - 4 }));
    D.flags.forEach(function (f) { if (f.series === "cpi" && isBreak(f) && f.month >= ST.start && f.month <= ST.end) svg.appendChild(sv("line", { "class": "brk", x1: X(f.month), x2: X(f.month), y1: 4, y2: H - 4 })); });
    fs.appendChild(svg);
    fs.appendChild(el("p", { "class": "note", id: "ex-strip-read", text: lab(CUR) + ": " + (cur && cur[1] !== null ? fx(cur[1], 1) + (ST.strip === "yoy" ? "% year on year" : " (index)") : "unavailable") +
      ". Base month for adjustment: " + lab(ST.base) + " (CPI " + fx(cpi(ST.base), 1) + "). Primary urban areas to Dec 2008, all urban from Jan 2009 (F2)." + (ST.strip === "yoy" ? " Official rates are Stats SA Table B2; rounding differences possible." : "") }));
    box.appendChild(fs);
  }

  /* ---------- window statistics from the start to the cursor; never across a gap ---------- */
  function seg(o, a, b) { return o.raw.filter(function (q) { return q[0] >= a && q[0] <= b; }); }
  function statRow(name, o, pts, cur) {
    var cells = [el("th", { scope: "row", text: name })];
    if (!pts.length) return el("tr", {}, cells.concat([el("td", { colspan: "4", text: "no observations in this segment up to " + lab(cur) })]));
    var gap = pts.find(function (q) { return q[1] === null; });
    if (gap) return el("tr", { "data-gap": gap[0] }, cells.concat([el("td", { colspan: "4", text: "Unavailable: " + (missing(o.k, gap[0]) || "no value at " + lab(gap[0])) + ". Statistics are not calculated across a missing month." })]));
    var a = pts[0], b = pts[pts.length - 1], ch = (b[1] / a[1] - 1) * 100, dd = drawdown(pts);
    cells.push(el("td", { "class": "n", text: lab(a[0]) + " " + fx(a[1], o.dp) }), el("td", { "class": "n", text: lab(b[0]) + " " + fx(b[1], o.dp) }), el("td", { "class": "n", text: pc(ch) }));
    if (o.k === "petrol" || o.k === "cpi") {
      var rs = rise(pts);
      cells.push(el("td", { text: "Largest rise: " + (rs ? pc(rs.pct) + " (" + lab(rs.from) + " → " + lab(rs.to) + ")" : "none") + ". Largest fall: " + ddText(dd, b[0]) }));
    } else cells.push(el("td", { text: "Largest fall: " + ddText(dd, b[0]) }));
    return el("tr", {}, cells);
  }
  function stats(L) {
    var box = document.getElementById("ex-stats"), cur = CUR; box.textContent = "";
    var rows = [];
    L.out.forEach(function (o) {
      rows.push(statRow(o.name, o, seg(o, ST.start, cur), cur));
      if ((o.k === "goldzar" || o.k === "golddollar" || o.k === "litres") && ST.start < "2025-06" && cur >= "2025-06") {
        rows.push(statRow("  London PM fixing segment (to May 2025)", o, seg(o, ST.start, "2025-05"), cur));
        rows.push(statRow("  Spot-average segment (from Jun 2025)", o, seg(o, "2025-06", cur), cur));
      }
    });
    var t = el("table", {}, [el("caption", { text: (ST.mode === "real" && ST.view !== "litres" ? "Inflation-adjusted to " + lab(ST.base) + " rand where the series is in rand. " : "Nominal. ") + lab(ST.start) + " to the cursor, " + lab(cur) + ". Monthly observations; falls are from the running peak, not intramonth lows." }),
      el("thead", {}, [el("tr", {}, ["Series", "Start", "At cursor", "Change", "Path"].map(function (h, i) { return el("th", { scope: "col", "class": i && i < 4 ? "n" : "", text: h }); }))]),
      el("tbody", {}, rows)]);
    box.appendChild(el("div", { "class": "scroll", tabindex: "0", role: "region", "aria-label": "Statistics for this view" }, [t]));
    var fl = [];
    L.out.forEach(function (o) { windowFlags(o.k, ST.start, cur).forEach(function (x) { if (!fl.some(function (y) { return y.f.id === x.f.id; })) fl.push(x); }); });
    document.getElementById("ex-flags").textContent = (fl.length ? "Flags carried by these figures: " + fl.map(function (x) { return x.f.id + " (" + x.f.month + ", " + x.f.kind.replace(/-/g, " ") + "; " + x.role + ")"; }).join("; ") + ". Details in the flags table below. " : "No flags on these figures' inputs. ") + NOTES[ST.view];
  }
  var NOTES = {
    compare: "Petrol is a regulated price set on a date; gold and the exchange rate are monthly averages. Petrol 93 is a linked product history (leaded to Apr 2000). Gold in rand is an approximation (product of monthly means).",
    single: "Falls are of monthly observations, not intramonth extremes. Published pump prices and CPI keep the taxes built into them; no other costs are modelled.",
    litres: "A calculated scenario from a regulated petrol price and monthly-average gold and exchange rates, not a transaction quote. From Jun 2025 the World Bank does not name the gold price provider."
  };
  var rt; window.addEventListener("resize", function () { clearTimeout(rt); rt = setTimeout(function () { if (document.getElementById("ex-fig")) render(); }, 200); });
  /* test hook (read-only): lets the acceptance tests call the same functions the page uses */
  window.EOT_RAND = { drawdown: drawdown, rise: rise, windowFlags: windowFlags, pointInputs: pointInputs, pointFlags: pointFlags, state: function () { return ST; }, cursor: function () { return CUR; } };
})();
