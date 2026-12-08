/* The Economics of Things: rand explorer, slice 1. No dependencies; loads only its own data files. AGPL-3.0. */
(function () {
  "use strict";
  if (window.EOT_RAND_LOADED) return;
  window.EOT_RAND_LOADED = true;
  var ex = document.getElementById("ex"), btn = document.getElementById("ex-open");
  var V = "202612081", D = {}, ST = {};
  var MN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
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
  function get(u) {
    return fetch(u + "?v=" + V, { credentials: "omit" }).then(function (r) {
      if (!r.ok) throw new Error(u + " HTTP " + r.status); return r.json();
    });
  }
  ex.textContent = "Loading data…";
  Promise.all([get("data/series.json"), get("data/flags.json"), get("data/sources.json"), get("data/meta.json")]).then(function (a) {
    D.series = a[0].months; D.flags = a[1].flags; D.sources = a[2].sources; D.meta = a[3];
    D.idx = {}; D.series.forEach(function (r, i) { D.idx[r.month] = i; });
    if (btn) btn.hidden = true;
    init();
  }).catch(function (e) {
    window.EOT_RAND_LOADED = false;
    if (btn) { btn.disabled = false; btn.textContent = "Retry loading the explorer"; }
    ex.textContent = "The explorer's data did not load (" + e.message + "). The tables below are complete.";
  });

  /* ---------- values (same rules as the builder) ---------- */
  function corr(m, s) {
    for (var i = 0; i < D.flags.length; i++) { var f = D.flags[i]; if (f.kind === "confirmed-correction" && f.month === m && f.series === s) return +f.corrected; }
    return null;
  }
  function rec(m) { return D.series[D.idx[m]]; }
  function petrol(m, g) { var o = rec(m)[g]; if (o.status !== "complete") return null; var c = corr(m, g); return c !== null ? c : +o.published; }
  function cpi(m) { var o = rec(m).cpi; return o.status === "complete" ? +o.published : null; }
  function usdzar(m) { var o = rec(m).usdzar; return o.mean !== null && o.mean !== undefined ? +o.mean : null; }
  function goldUsd(m) { var o = rec(m).gold; return o.usd !== null && o.usd !== undefined ? +o.usd : null; }
  function goldZar(m) { var u = goldUsd(m), r = usdzar(m); return u === null || r === null ? null : u * r; }
  function complete(m, s) {
    var r = rec(m);
    if (s === "p93" || s === "p95") return r[s].status === "complete";
    if (s === "cpi") return r.cpi.status === "complete";
    if (s === "usdzar") return r.usdzar.status === "complete";
    if (s === "gold") return r.gold.status === "complete";
    if (s === "goldzar") return r.gold.status === "complete" && r.usdzar.status === "complete";
    return false;
  }
  var SER = {
    petrol: { name: function () { return "Petrol " + (ST.grade === "p95" ? "95" : "93") + ", inland"; }, unit: "c/l", dp: 2, v: function (m) { return petrol(m, ST.grade); }, need: function () { return [ST.grade]; }, real: true },
    goldzar: { name: function () { return "Gold in rand (proxy)"; }, unit: "R/oz", dp: 0, v: goldZar, need: function () { return ["gold", "usdzar"]; }, real: true },
    usdzar: { name: function () { return "Rand per US dollar"; }, unit: "ZAR/USD", dp: 4, v: usdzar, need: function () { return ["usdzar"]; }, real: false },
    golddollar: { name: function () { return "Gold in US dollars"; }, unit: "USD/oz", dp: 0, v: goldUsd, need: function () { return ["gold"]; }, real: false },
    cpi: { name: function () { return "CPI (Dec 2024 = 100)"; }, unit: "index", dp: 1, v: cpi, need: function () { return ["cpi"]; }, real: false }
  };
  function inWin(m) { return m >= D.meta.common_window[0] && m <= D.meta.common_window[1]; }
  function val(key, m) {
    var s = SER[key], x = s.v(m);
    if (x === null) return null;
    if (ST.mode === "real" && s.real) { var cb = cpi(ST.base), cm = cpi(m); if (cb === null || cm === null) return null; x = x * cb / cm; }
    return x;
  }
  /* every input series a view uses, so derived values inherit every flag (spec 02 s7) */
  function inputsOf(k) {
    var n = k === "petrol" ? [ST.grade] : k === "litres" ? [ST.grade, "gold", "usdzar"] : SER[k].need();
    if (ST.mode === "real" && k !== "litres" && SER[k] && SER[k].real) n = n.concat(["cpi"]);
    return n;
  }
  function flagsFor(keys, a, b) {
    var ser = {};
    keys.forEach(function (k) { inputsOf(k).forEach(function (n) { ser[n] = 1; }); });
    return D.flags.filter(function (f) { return ser[f.series] && f.month >= a && f.month <= b; });
  }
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
    return { pct: best[0] * 100, peak: pts[best[2]][0], trough: pts[best[1]][0], rec: rc === null ? null : pts[rc][0] };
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

  /* ---------- controls ---------- */
  function months(a, b) { var o = []; D.series.forEach(function (r) { if (r.month >= a && r.month <= b) o.push(r.month); }); return o; }
  function init() {
    var q = new URLSearchParams(location.search);
    var W = D.meta.common_window;
    ST = { view: q.get("view") || "compare", mode: q.get("mode") === "real" ? "real" : "nominal", grade: q.get("grade") === "p95" ? "p95" : "p93",
           start: q.get("start") || W[0], end: W[1], base: q.get("base") || D.meta.base_default,
           show: (q.get("show") || "petrol,goldzar,usdzar,cpi").split(",").filter(function (k) { return SER[k]; }) };
    if (["compare", "single", "litres"].indexOf(ST.view) < 0) ST.view = "compare";
    if (!/^\d{4}-\d\d$/.test(ST.start) || !inWin(ST.start) || ST.start === W[1]) ST.start = W[0];
    if (!/^\d{4}-\d\d$/.test(ST.base) || !inWin(ST.base)) ST.base = D.meta.base_default;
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
    ["petrol", "goldzar", "usdzar", "golddollar", "cpi"].forEach(function (k, n) {
      var i = el("input", { type: "checkbox", value: k }); i.checked = ST.show.indexOf(k) >= 0;
      i.addEventListener("change", function () { ST.show = Array.prototype.filter.call(f3.querySelectorAll("input"), function (x) { return x.checked; }).map(function (x) { return x.value; }); sync(); });
      f3.appendChild(el("label", { "data-k": k }, [i, el("span", { "class": "swatch k" + n }), k === "petrol" ? "Petrol" : SER[k].name()]));
    });
    ex.appendChild(f3);
    var f4 = el("fieldset", {}, [el("legend", { text: "Start month" })]);
    var ss = el("select", { id: "ex-start", "aria-label": "Start month" });
    months("1999-01", W[1]).forEach(function (m) { var o = el("option", { value: m, text: lab(m) }); if (m === ST.start) o.selected = true; ss.appendChild(o); });
    ss.addEventListener("change", function () { ST.start = ss.value; sync(); });
    f4.appendChild(ss); f4.appendChild(el("span", { "class": "note", text: " to " + lab(W[1]) + " (latest month with all four series)." }));
    ex.appendChild(f4);
    ex.appendChild(el("div", { id: "ex-warn", "class": "warn", hidden: "" }));
    ex.appendChild(el("figure", { id: "ex-fig" }));
    ex.appendChild(el("div", { id: "ex-read", "class": "readout", "aria-live": "polite" }));
    ex.appendChild(el("div", { id: "ex-stats" }));
    ex.appendChild(el("p", { id: "ex-flags", "class": "note" }));
    ex.appendChild(el("p", { "class": "note" }, ["Hover or use the arrow keys on the chart to read a month. ", el("a", { id: "ex-link", href: "#" , text: "Link to this view" })]));
    sync();
  }
  function sync() {
    Array.prototype.forEach.call(ex.querySelectorAll("[data-v]"), function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-v") === ST.view)); });
    document.getElementById("ex-show").hidden = ST.view === "litres";
    var p = new URLSearchParams({ view: ST.view, mode: ST.mode, grade: ST.grade, start: ST.start, base: ST.base, show: ST.show.join(",") });
    document.getElementById("ex-link").href = "?" + p.toString() + "#explorer";
    try { history.replaceState(null, "", "?" + p.toString() + location.hash); } catch (e) { /* no-op */ }
    render();
  }

  /* ---------- chart ---------- */
  var P95MSG = function () { return "Petrol 95 is unavailable before " + lab(D.meta.p95_start) + " (no 95 series in the selected source tables)."; };
  function lines() {
    var a = ST.start, b = ST.end, warn = [], na = [];
    var p95gap = ST.grade === "p95" && a < D.meta.p95_start;
    var out = [];
    if (ST.view === "litres") {
      if (p95gap) { na.push(P95MSG()); return { out: out, warn: warn, na: na, indexed: false }; }
      var pts = months(a, b).map(function (m) { var g = goldZar(m), pp = petrol(m, ST.grade); return [m, g === null || pp === null ? null : g / (pp / 100)]; }).filter(function (x) { return x[1] !== null; });
      out.push({ k: "litres", name: "Litres of " + (ST.grade === "p95" ? "95" : "93") + " per troy ounce of gold", unit: "L/oz", dp: 0, pts: pts, raw: pts, cls: 0 });
      if (ST.mode === "real") warn.push("Litres per ounce is a ratio of two rand prices in the same month, so inflation adjustment cancels: it is shown in nominal terms.");
      return { out: out, warn: warn, na: na, indexed: false };
    }
    var keys = ST.view === "single" ? ST.show.slice(0, 1) : ST.show;
    keys.forEach(function (k) {
      if (k === "petrol" && p95gap) { na.push(P95MSG() + " The other lines keep your start of " + lab(a) + "."); return; }
      var miss = [];
      [a].concat(ST.mode === "real" && SER[k].real ? [ST.base] : []).forEach(function (m) { inputsOf(k).forEach(function (n) { if (!complete(m, n)) miss.push(n + " " + rec(m)[n].status + " at " + lab(m)); }); });
      if (miss.length) { na.push(SER[k].name() + " unavailable: " + miss.join(", ") + "."); return; }
      var raw = months(a, b).map(function (m) { return [m, val(k, m)]; }).filter(function (x) { return x[1] !== null; });
      if (!raw.length) return;
      var pts = ST.view === "compare" ? raw.map(function (x) { return [x[0], 100 * x[1] / raw[0][1]]; }) : raw;
      if (ST.mode === "real" && !SER[k].real && k !== "cpi") warn.push(SER[k].name() + " is not a rand price, so it is not adjusted with South African CPI; it is shown as published.");
      out.push({ k: k, name: SER[k].name() + (ST.mode === "real" && SER[k].real ? " (in " + lab(ST.base) + " rand)" : ""), unit: SER[k].unit, dp: SER[k].dp, pts: pts, raw: raw, cls: ["petrol", "goldzar", "usdzar", "golddollar", "cpi"].indexOf(k) });
    });
    return { out: out, warn: warn, na: na, indexed: ST.view === "compare" };
  }
  var NS = "http://www.w3.org/2000/svg";
  function sv(t, a) { var n = document.createElementNS(NS, t); for (var k in a) n.setAttribute(k, a[k]); return n; }
  var rt; window.addEventListener("resize", function () { clearTimeout(rt); rt = setTimeout(function () { if (document.getElementById("ex-fig")) render(); }, 200); });
  function render() {
    var L = lines(), fig = document.getElementById("ex-fig"), wb = document.getElementById("ex-warn");
    wb.textContent = ""; wb.hidden = !(L.warn.length || L.na.length);
    if (L.na.length) {
      wb.appendChild(el("span", { text: L.na.join(" ") + " " }));
      if (ST.grade === "p95" && ST.start < D.meta.p95_start) {
        var mv = el("button", { type: "button", text: "Move start to " + lab(D.meta.p95_start) });
        mv.addEventListener("click", function () { ST.start = D.meta.p95_start; document.getElementById("ex-start").value = ST.start; sync(); });
        wb.appendChild(mv);
      }
    }
    if (L.warn.length) wb.appendChild(el("span", { text: " " + L.warn.join(" ") }));
    fig.textContent = "";
    if (!L.out.length) { fig.appendChild(el("p", { text: "Choose at least one line." })); document.getElementById("ex-stats").textContent = ""; document.getElementById("ex-read").textContent = ""; return; }
    var all = months(ST.start, ST.end), W = Math.max(340, Math.min(900, fig.clientWidth || 900)), H = W < 600 ? 300 : 380, ml = W < 600 ? 46 : 64, mr = 10, mt = 14, mb = 30;
    var ys = []; L.out.forEach(function (o) { o.pts.forEach(function (p) { ys.push(p[1]); }); });
    var lo = Math.min.apply(null, ys), hi = Math.max.apply(null, ys);
    var log = L.indexed && hi / Math.max(lo, 1e-9) > 8;
    var tf = function (y) { return log ? Math.log(y) : y; };
    var y0 = tf(lo), y1 = tf(hi); if (y0 === y1) { y0 -= 1; y1 += 1; } var pad = (y1 - y0) * 0.05; y0 -= pad; y1 += pad;
    var X = function (m) { return ml + (W - ml - mr) * (all.indexOf(m) / Math.max(all.length - 1, 1)); };
    var Y = function (y) { return mt + (H - mt - mb) * (1 - (tf(y) - y0) / (y1 - y0)); };
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, "class": "chart", role: "img", tabindex: "0", width: "100%",
      "aria-label": (L.indexed ? "Indexed lines, start month = 100" : L.out[0].name) + ", " + lab(ST.start) + " to " + lab(ST.end) + ". Use left and right arrow keys to read values." });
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
    var fl = flagsFor(L.out.map(function (o) { return o.k; }), ST.start, ST.end);
    fl.forEach(function (f) {
      if (f.kind === "definition-break" || f.kind === "product-transition") svg.appendChild(sv("line", { "class": "brk", x1: X(f.month), x2: X(f.month), y1: mt, y2: H - mb }));
    });
    L.out.forEach(function (o) {
      var d = "", gap = true;
      all.forEach(function (m) { var p = o.pts.find(function (q) { return q[0] === m; }); if (!p) { gap = true; return; } d += (gap ? "M" : "L") + X(m).toFixed(1) + "," + Y(p[1]).toFixed(1); gap = false; });
      svg.appendChild(sv("path", { d: d, "class": "ln k" + o.cls }));
      fl.forEach(function (f) {
        if (f.kind !== "confirmed-correction" && f.kind !== "suspected-source-error") return;
        if (!(o.k === "petrol" || o.k === "litres") || f.series !== ST.grade) return;
        var p = o.pts.find(function (q) { return q[0] === f.month; }); if (!p) return;
        var c = sv("circle", { cx: X(f.month), cy: Y(p[1]), r: 4.5, "class": f.kind === "confirmed-correction" ? "corr" : "susp" });
        c.appendChild(sv("title", {})).textContent = f.id + ": " + f.note; svg.appendChild(c);
      });
    });
    var cur = sv("line", { "class": "cur", x1: 0, x2: 0, y1: mt, y2: H - mb, visibility: "hidden" }); svg.appendChild(cur);
    fig.appendChild(svg);
    var leg = el("figcaption", { "class": "note" });
    L.out.forEach(function (o) { leg.appendChild(el("span", {}, [el("span", { "class": "swatch k" + o.cls }), o.name + (L.indexed ? " (" + lab(o.raw[0][0]) + " = 100)" : " (" + o.unit + ")") + "  "])); });
    if (log) leg.appendChild(el("span", { text: " Logarithmic scale: equal steps are equal percentage changes." }));
    if (fl.some(function (f) { return f.kind === "definition-break" || f.kind === "product-transition"; })) leg.appendChild(el("span", { text: " Dashed verticals mark definition or product breaks." }));
    if (fl.some(function (f) { return f.kind === "confirmed-correction"; })) leg.appendChild(el("span", { text: " Ringed point: confirmed correction used." }));
    if (fl.some(function (f) { return f.kind === "suspected-source-error"; })) leg.appendChild(el("span", { text: " Solid dot: unconfirmed anomaly, shown as published." }));
    fig.appendChild(leg);
    var ix = all.length - 1;
    function show(i) {
      ix = Math.max(0, Math.min(all.length - 1, i)); var m = all[ix];
      cur.setAttribute("x1", X(m)); cur.setAttribute("x2", X(m)); cur.setAttribute("visibility", "visible");
      var rd = document.getElementById("ex-read"); rd.textContent = "";
      rd.appendChild(el("b", { text: lab(m) + ": " }));
      L.out.forEach(function (o) {
        var r = o.raw.find(function (q) { return q[0] === m; }), p = o.pts.find(function (q) { return q[0] === m; });
        rd.appendChild(el("span", { text: o.name + " " + (r ? fx(r[1], o.dp) + " " + o.unit + (L.indexed ? " (index " + fx(p[1], 1) + ")" : "") : "not available") + ". " }));
      });
      var mf = D.flags.filter(function (f) { return f.month === m; });
      if (mf.length) rd.appendChild(el("span", { text: " Flags this month: " + mf.map(function (f) { return f.id; }).join(", ") + "." }));
      stats(L, m);
    }
    svg.addEventListener("mousemove", function (ev) { var bb = svg.getBoundingClientRect(); var x = (ev.clientX - bb.left) * W / bb.width; show(Math.round((x - ml) / (W - ml - mr) * (all.length - 1))); });
    svg.addEventListener("keydown", function (ev) {
      var step = { ArrowLeft: -1, ArrowRight: 1, PageUp: -12, PageDown: 12, Home: -1e6, End: 1e6 }[ev.key];
      if (step !== undefined) { ev.preventDefault(); show(ix + step); }
    });
    show(ix);
  }
  function seg(o, a, b) { return o.raw.filter(function (q) { return q[0] >= a && q[0] <= b; }); }
  function statRow(name, o, pts, cur) {
    if (pts.length < 1) return el("tr", {}, [el("th", { scope: "row", text: name }), el("td", { colspan: "4", text: "no observations in this segment up to " + lab(cur) })]);
    var a = pts[0], b = pts[pts.length - 1], ch = (b[1] / a[1] - 1) * 100, dd = drawdown(pts);
    var fall = dd ? fx(dd.pct, 1) + "% (" + lab(dd.peak) + " → " + lab(dd.trough) + ", " + (dd.rec ? "recovered " + lab(dd.rec) : "not recovered as of " + lab(b[0])) + ")" : "No decline from a running peak";
    var cells = [el("th", { scope: "row", text: name }), el("td", { "class": "n", text: lab(a[0]) + " " + fx(a[1], o.dp) }), el("td", { "class": "n", text: lab(b[0]) + " " + fx(b[1], o.dp) }), el("td", { "class": "n", text: pc(ch) })];
    if (o.k === "petrol" || o.k === "cpi") {
      var rs = rise(pts);
      cells.push(el("td", { text: "Largest rise: " + (rs ? pc(rs.pct) + " (" + lab(rs.from) + " → " + lab(rs.to) + ")" : "none") + ". Largest fall: " + fall }));
    } else cells.push(el("td", { text: fall }));
    return el("tr", {}, cells);
  }
  function stats(L, cur) {
    var box = document.getElementById("ex-stats"); box.textContent = "";
    var rows = [];
    L.out.forEach(function (o) {
      var pts = seg(o, ST.start, cur);
      rows.push(statRow(o.name, o, pts, cur));
      if ((o.k === "goldzar" || o.k === "golddollar" || o.k === "litres") && ST.start < "2025-06" && cur >= "2025-06") {
        rows.push(statRow("  London PM fixing segment (to May 2025)", o, seg(o, ST.start, "2025-05"), cur));
        rows.push(statRow("  Spot-average segment (from Jun 2025)", o, seg(o, "2025-06", cur), cur));
      }
    });
    var t = el("table", {}, [el("caption", { text: (ST.mode === "real" && ST.view !== "litres" ? "Inflation-adjusted to " + lab(ST.base) + " rand where the series is in rand. " : "Nominal. ") + lab(ST.start) + " to the cursor, " + lab(cur) + ". Monthly observations; falls are from the running peak, not intramonth lows." }),
      el("thead", {}, [el("tr", {}, ["Series", "Start", "At cursor", "Change", "Path"].map(function (h, i) { return el("th", { scope: "col", "class": i && i < 4 ? "n" : "", text: h }); }))]),
      el("tbody", {}, rows)]);
    box.appendChild(el("div", { "class": "scroll", tabindex: "0", role: "region", "aria-label": "Statistics for this view" }, [t]));
    var fl = flagsFor(L.out.map(function (o) { return o.k; }), ST.start, cur);
    document.getElementById("ex-flags").textContent = (fl.length ? "Flags carried by these figures: " + fl.map(function (f) { return f.id + " (" + f.month + ", " + f.kind.replace(/-/g, " ") + ")"; }).join("; ") + ". Details in the flags table below. " : "No flags in this window. ") + NOTES[ST.view];
  }
  var NOTES = {
    compare: "Petrol is a regulated price set on a date; gold and the exchange rate are monthly averages. Petrol 93 is a linked product history (leaded to Apr 2000). Gold in rand is an approximation (product of monthly means).",
    single: "Falls are of monthly observations, not intramonth extremes. Published pump prices and CPI keep the taxes built into them; no other costs are modelled.",
    litres: "A calculated scenario from a regulated petrol price and monthly-average gold and exchange rates, not a transaction quote. From Jun 2025 the World Bank does not name the gold price provider."
  };
})();
