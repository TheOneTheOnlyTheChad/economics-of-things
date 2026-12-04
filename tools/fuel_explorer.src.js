/* Crude to pump, 2026 — explorer (preview). Self-written, no dependencies.
   Source: tools/fuel_explorer.src.js; fuel/explorer.js is this file with comments and indentation removed by the builder.
   Loaded only when the reader opens the explorer. Every value it draws is also in the static tables.
   Numbers shown are the builder's display strings (rounded once, half away from zero, from full precision);
   the only arithmetic here is on exact integers (SA bridge) or full-precision inputs rounded once (NZ bridge). */
(function () {
  'use strict';
  var VINTAGE = '@VINTAGE@', SCHEMA = '@SCHEMA@', TIMEOUT = 20000;
  var EX = document.getElementById('ex'), cache = {}, M, S = {}, RO, BODY, CTL, GEN = 0;
  var VIEWS = [['V2', 'Prices by place'], ['V5', 'Common currency'], ['V3', 'Taxes and charges'], ['V4', 'Change bridge'],
    ['V1', 'Crude'], ['V6', 'Coverage and records'], ['SD', 'SA diesel (wholesale)']];
  var DEF = ['ZA', 'UK', 'US', 'NZ'], MAXP = 8, X0 = Date.UTC(2025, 11, 1), X1 = Date.UTC(2026, 11, 7), DAY = 864e5;
  var PARTS = ['International product prices (CEF)', 'Exchange rate (CEF)', 'Rounding of over/under-recoveries', 'Pump rounding (adjustment table)',
    'State levies', 'Slate levy', 'Margins', 'Transport (zone)'];

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function t(d) { var p = d.split('-'); return Date.UTC(+p[0], +p[1] - 1, +p[2]); }
  function day(ms) { return new Date(ms).toISOString().slice(0, 10); }
  function hd(d) { var x = new Date(t(d)); return x.getUTCDate() + ' ' + 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[x.getUTCMonth()] + ' ' + x.getUTCFullYear(); }
  /* decimal half-away-from-zero rounding on the number's shortest decimal string (no binary re-rounding) */
  function rnd(x, dp) {
    var s = typeof x === 'string' ? x.replace(/[,−]/g, function (c) { return c === '−' ? '-' : ''; }) : String(x), neg = s.charAt(0) === '-';
    if (neg) s = s.slice(1);
    if (/e/i.test(s)) s = Number(s).toFixed(20);
    var p = s.split('.'), ip = p[0], fp = (p[1] || '') + '0'.repeat(dp + 1), keep = ip + fp.slice(0, dp), up = +fp.charAt(dp) >= 5, d = keep.split(''), i;
    for (i = d.length - 1; up && i >= 0; i--) { if (d[i] === '9') d[i] = '0'; else { d[i] = String(+d[i] + 1); up = false; } }
    if (up) d.unshift('1');
    var all = d.join(''), ii = all.slice(0, all.length - dp).replace(/^0+(?=\d)/, '') || '0', ff = all.slice(all.length - dp);
    var out = ii.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + (dp ? '.' + ff : '');
    return (neg && /[1-9]/.test(all) ? '−' : '') + out;
  }
  /* exact difference of two decimal strings (scaled integers), returned as a decimal string */
  function dsub(a, b) {
    function sp(s) { var n = s.charAt(0) === '-', p = (n ? s.slice(1) : s).split('.'); return [n, p[0], p[1] || '']; }
    var x = sp(a), y = sp(b), k = Math.max(x[2].length, y[2].length);
    function bi(z) { var v = BigInt(z[1] + z[2] + '0'.repeat(k - z[2].length)); return z[0] ? -v : v; }
    var r = bi(x) - bi(y), neg = r < 0n, s = (neg ? -r : r).toString().padStart(k + 1, '0');
    return (neg ? '-' : '') + (k ? s.slice(0, s.length - k) + '.' + s.slice(s.length - k) : s);
  }
  function num(s) { return parseFloat(String(s).replace(/,/g, '').replace('−', '-')); }
  function say(msg) { RO.innerHTML = msg; }
  function kb(n) { return ' (' + (Math.round(n / 100) / 10) + ' KB)'; }
  function hex(buf) { return [].map.call(new Uint8Array(buf), function (b) { return ('0' + b.toString(16)).slice(-2); }).join(''); }
  /* one deadline covers the whole request: headers and the full body; on expiry the request is aborted */
  function timed(url) {
    var c = window.AbortController ? new AbortController() : null, tm;
    var late = new Promise(function (_, no) { tm = setTimeout(function () { if (c) c.abort(); no(new Error(url + ': no response within ' + TIMEOUT / 1000 + ' s')); }, TIMEOUT); });
    var load = fetch(url, {cache: 'no-cache', signal: c ? c.signal : undefined}).then(function (r) { if (!r.ok) throw new Error(url + ': HTTP ' + r.status); return r.arrayBuffer(); });
    return Promise.race([load, late]).then(function (b) { clearTimeout(tm); return b; },
      function (e) { clearTimeout(tm); throw e.name === 'AbortError' ? new Error(url + ': no response within ' + TIMEOUT / 1000 + ' s') : e; });
  }
  /* admit a data file only if its size, SHA-256 (where the browser offers it), schema, vintage and name match meta.json */
  function get(name) {
    if (cache[name]) return cache[name];
    var f = M.files[name];
    cache[name] = timed('data/' + name).then(function (buf) {
      if (!f || buf.byteLength !== f.bytes) throw new Error(name + ': size does not match this vintage');
      var ok = window.crypto && crypto.subtle ? crypto.subtle.digest('SHA-256', buf).then(function (h) { if (hex(h) !== f.sha256) throw new Error(name + ': fingerprint does not match this vintage'); }) : Promise.resolve();
      return ok.then(function () {
        var j = JSON.parse(new TextDecoder().decode(buf));
        if (j.schema !== SCHEMA || j.vintage !== VINTAGE || j.file !== name) throw new Error(name + ': belongs to another vintage or version');
        return j.data;
      });
    });
    cache[name].catch(function () { delete cache[name]; });
    return cache[name];
  }
  function retry(msg, fn) {
    say(msg + ' The <a href="#coverage">static tables</a> remain complete. <button type="button" id="ex-retry">Retry</button>');
    var b = document.getElementById('ex-retry'); if (b) b.addEventListener('click', fn);
  }
  function ser(id) { for (var i = 0; i < M.series.length; i++) if (M.series[i].id === id) return M.series[i]; return null; }
  function sid(place, fuel) {
    for (var i = 0; i < M.series.length; i++) { var s = M.series[i]; if (s.place === place && s.fuel === fuel && !s.wholesale) return s.id; }
    return null;
  }
  function retail(fuel, agg) { return M.series.filter(function (s) { return s.fuel === fuel && !s.wholesale && (agg || !s.aggregate); }); }
  function short(s) { return s.label.split(' (')[0]; }
  function wk(i) { return M.mondays[i]; }
  function X(ms, w) { return 46 + (ms - X0) / (X1 - X0) * (w - 56); }
  function clipx(a, b, w) { return [X(Math.max(t(a), X0), w), X(Math.min(t(b) + DAY, X1), w)]; }

  /* ---------- state in the URL */
  function readState() {
    var q = new URLSearchParams(location.search);
    S.v = q.get('v') || 'V2';
    if (!VIEWS.some(function (x) { return x[0] === S.v; })) S.v = 'V2';
    S.f = q.get('f') === 'diesel' ? 'diesel' : 'petrol';
    var w = M.mondays.indexOf(q.get('w') || ''); S.w = w < 0 ? M.mondays.length - 1 : w;
    S.p = (q.get('p') || DEF.join(',')).split(',').filter(function (p) { return sid(p, 'petrol') || sid(p, 'diesel'); }).slice(0, MAXP);
    if (!S.p.length) S.p = DEF.slice();
    S.g = q.get('g') === '1';
    S.a = +(q.get('a') || 0); S.b = +(q.get('b') || 12); S.na = +(q.get('na') || -1); S.nb = +(q.get('nb') || -1); S.nf = q.get('nf') === 'diesel' ? 'diesel' : 'regular';
    return q.get('vin');
  }
  function writeState() {
    var q = new URLSearchParams({v: S.v, f: S.f, w: wk(S.w), p: S.p.join(','), vin: VINTAGE});
    if (S.g) q.set('g', '1');
    if (S.v === 'V4') { q.set('a', S.a); q.set('b', S.b); q.set('nf', S.nf); if (S.na >= 0) q.set('na', S.na); if (S.nb >= 0) q.set('nb', S.nb); }
    history.replaceState(null, '', '?' + q.toString() + '#explorer');
  }

  /* ---------- controls */
  function controls() {
    var h = '<div class="bar" role="group" aria-label="Views">' + VIEWS.map(function (x) {
      return '<button type="button" data-v="' + x[0] + '" aria-pressed="' + (S.v === x[0]) + '">' + x[0] + ' ' + x[1] + '</button>';
    }).join('') + '</div>';
    if (S.v !== 'V1' && S.v !== 'SD' && S.v !== 'V4') {
      h += '<div class="bar"><label>Fuel <select id="c-f"><option value="petrol"' + (S.f === 'petrol' ? ' selected' : '') + '>Petrol</option><option value="diesel"' +
        (S.f === 'diesel' ? ' selected' : '') + '>Diesel</option></select></label>';
      if (S.v !== 'V6') h += '<label>Week (Monday) <select id="c-w">' + M.mondays.map(function (d, i) {
        return '<option value="' + i + '"' + (i === S.w ? ' selected' : '') + '>' + hd(d) + '</option>'; }).join('') + '</select></label>';
      if (S.v === 'V5') h += '<label><input type="checkbox" id="c-g"' + (S.g ? ' checked' : '') + '> Show EU-27 weighted average (Commission aggregate)</label>';
      h += '</div>';
    }
    if (S.v === 'V2' || S.v === 'V3') {
      var places = [], seen = {};
      M.series.forEach(function (s) { if (!s.wholesale && !s.aggregate && !seen[s.place]) { seen[s.place] = 1; places.push(s); } });
      places.sort(function (a, b) { return (DEF.indexOf(b.place) >= 0) - (DEF.indexOf(a.place) >= 0) || short(a).localeCompare(short(b)); });
      h += '<fieldset><legend>Places (up to ' + MAXP + ')</legend><div class="places">' + places.map(function (s) {
        return '<label><input type="checkbox" name="pl" value="' + s.place + '"' + (S.p.indexOf(s.place) >= 0 ? ' checked' : '') + '>' + esc(short(s)) + '</label>';
      }).join('') + '</div></fieldset>';
    }
    return h;
  }
  function on(id, ev, fn) { var e = document.getElementById(id); if (e) e.addEventListener(ev, function () { fn(e); }); }
  function wire() {
    EX.querySelectorAll('[data-v]').forEach(function (b) { b.addEventListener('click', function () { S.v = b.getAttribute('data-v'); go(); }); });
    on('c-f', 'change', function (e) { S.f = e.value; go(); });
    on('c-w', 'change', function (e) { S.w = +e.value; go(); });
    on('c-g', 'change', function (e) { S.g = e.checked; go(); });
    EX.querySelectorAll('input[name=pl]').forEach(function (c) {
      c.addEventListener('change', function () {
        var sel = [].slice.call(EX.querySelectorAll('input[name=pl]:checked')).map(function (x) { return x.value; });
        if (sel.length > MAXP) { c.checked = false; say('Up to ' + MAXP + ' places at once.'); return; }
        S.p = sel; go();
      });
    });
  }
  function wireBody() {
    on('c-a', 'change', function (e) { S.a = +e.value; go(); });
    on('c-b', 'change', function (e) { S.b = +e.value; go(); });
    on('c-nf', 'change', function (e) { S.nf = e.value; S.na = S.nb = -1; go(); });
    on('c-na', 'change', function (e) { S.na = +e.value; if (S.nb <= S.na) S.nb = -1; go(); });
    on('c-nb', 'change', function (e) { S.nb = +e.value; go(); });
  }

  /* ---------- text for one week of one series: r = [local, eur|null, extras] */
  function desc(s, r, i) {
    var x = r[2] || {}, d = wk(i), out;
    if (x.i) out = 'regulated price in force on Mon ' + hd(d) + ' (effective ' + hd(x.i[0]) + ' – ' + hd(x.i[1]) + ')';
    else if (s.basis.indexOf('average') >= 0) out = 'average for the week ' + hd(d) + ' – ' + hd(day(t(d) + 6 * DAY));
    else out = 'observed ' + hd(day(t(d) + (x.o || 0) * DAY)) + (x.f === 1 ? ' (Tuesday survey)' : '');
    if (x.f === 2) out += '; bank holiday: DESNZ collects the next working morning, the file dates it Monday (conversion at that reference date)';
    if (x.s) out += '; provisional, will change';
    var eur;
    if (s.cur === 'EUR') eur = r[1] + ' EUR/l (published in EUR)';
    else if (r[1] === null) eur = 'no EUR conversion: FX stale';
    else eur = r[1] + ' EUR/l reference conversion (ECB ' + (x.n ? 'mean of ' + x.n + ' fixings in the week = ' + x.m + ' ' + s.cur + '/EUR, our calculation' :
      x.a ? 'previous fixing ' + x.r + ' ' + s.cur + '/EUR, ' + x.a + ' days before the reference date (TARGET closing day)' : 'fixing ' + x.r + ' ' + s.cur + '/EUR on the reference date') + ')';
    return r[0] + ' ' + s.unit + ', ' + out + '; ' + eur;
  }
  function gapText(s, i) { return s.gaps.indexOf(wk(i)) >= 0 ? s.gap_state : 'no value'; }

  /* ---------- V2 small multiples */
  function mini(s, rows, ints, ev, w, h) {
    var vals = rows.filter(Boolean).map(function (r) { return num(r[0]); });
    if (ints) ints.forEach(function (x) { vals.push(num(x[2])); });
    var lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals), pad = (hi - lo) * 0.08 || 1; lo -= pad; hi += pad;
    function Y(v) { return 8 + (h - 30) * (1 - (v - lo) / (hi - lo)); }
    var g = '', i, r, x, span = hi - lo, st = Math.pow(10, Math.floor(Math.log(span / 3) / Math.LN10)), tdp = Math.max(0, -Math.floor(Math.log(st) / Math.LN10));
    if (span / st > 6) st *= 2;
    for (var v = Math.ceil(lo / st) * st; v <= hi; v += st) g += '<line class="grid" x1="44" x2="' + (w - 10) + '" y1="' + Y(v) + '" y2="' + Y(v) + '"/><text class="tick" x="40" y="' + (Y(v) + 4) + '" text-anchor="end">' + rnd(v.toFixed(tdp + 2), tdp) + '</text>';
    var segs = [], cur = [];
    if (ints) ints.forEach(function (x) { var c = clipx(x[0], x[1], w); if (c[1] > c[0]) g += '<line class="seg" x1="' + c[0] + '" x2="' + c[1] + '" y1="' + Y(num(x[2])) + '" y2="' + Y(num(x[2])) + '"><title>' + esc(x[2] + ' ' + s.unit + ', in force ' + hd(x[0]) + ' – ' + hd(x[1])) + '</title></line>'; });
    for (i = 0; i < rows.length; i++) {
      r = rows[i]; if (!r) { if (cur.length) segs.push(cur); cur = []; continue; }
      x = r[2] || {};
      if (x.i) continue;
      if (s.basis.indexOf('average') >= 0) { var a = t(wk(i)); g += '<line class="seg' + (x.s ? ' prov' : '') + '" x1="' + X(a, w) + '" x2="' + X(a + 7 * DAY, w) + '" y1="' + Y(num(r[0])) + '" y2="' + Y(num(r[0])) + '"/>'; continue; }
      cur.push(X(t(wk(i)) + (x.o || 0) * DAY, w).toFixed(1) + ',' + Y(num(r[0])).toFixed(1));
    }
    if (cur.length) segs.push(cur);
    segs.forEach(function (sg) { g += sg.length > 1 ? '<polyline class="ln2" points="' + sg.join(' ') + '"/>' : '<circle class="dot" r="2" cx="' + sg[0].split(',')[0] + '" cy="' + sg[0].split(',')[1] + '"/>'; });
    ev.forEach(function (e) {
      if (e.p !== s.place && e.t !== 'external_event') return;
      var ex = X(t(e.a), w); g += '<line class="ev' + (e.t === 'external_event' ? ' x' : '') + '" x1="' + ex + '" x2="' + ex + '" y1="6" y2="' + (h - 22) + '"><title>' + esc(e.id + ' ' + e.t.replace('_', ' ') + ': ' + e.l) + '</title></line>';
    });
    var cx = X(t(wk(S.w)), w); g += '<line class="cur" x1="' + cx + '" x2="' + cx + '" y1="4" y2="' + (h - 20) + '"/>';
    ['2025-12-01', '2026-03-01', '2026-06-01', '2026-09-01', '2026-12-01'].forEach(function (d, k) { g += '<text class="tick" x="' + X(t(d), w) + '" y="' + (h - 6) + '" text-anchor="' + (k ? k === 4 ? 'end' : 'middle' : 'start') + '">' + hd(d).slice(-8) + '</text>'; });
    return '<svg class="chart" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="' + esc(s.label + ', weekly, own scale, ' + s.unit) + '">' + g + '</svg>';
  }
  function v2() {
    return Promise.all([get('prices-' + S.f + '.json'), get('events.json')]).then(function (d) {
      var P = d[0], ev = d[1], h = '<div class="minis">', ro = [];
      S.p.forEach(function (p) {
        var id = sid(p, S.f); if (!id || !P.w[id]) return; var s = ser(id), r = P.w[id][S.w];
        h += '<div class="mini"><h3><a href="t/' + id + '.html">' + esc(s.label) + '</a></h3><p class="note">' + esc(s.unit) + ' · ' + esc(s.basis) + ' · own scale</p>' + mini(s, P.w[id], P.i[id], ev, 300, 150) + '</div>';
        ro.push('<b>' + esc(short(s)) + '</b>: ' + (r ? esc(desc(s, r, S.w)) : esc(gapText(s, S.w))));
      });
      h += '</div><p class="note">Each panel has its own scale: compare shapes and timing, not heights. Regulated prices are drawn over every legal interval, clipped to 1 Dec 2025 – 6 Dec 2026 (<a href="t/ZA-intervals.html">interval table</a>); weekly averages as week-long bars (dashed if provisional); gaps are not joined. Vertical lines are dated records (dashed: external event); they are not causes.</p>';
      return [h, 'Week of ' + hd(wk(S.w)) + ' — ' + ro.join('; ')];
    });
  }

  /* ---------- V5 common-currency dot plot, with a linked table for keyboard and touch */
  function v5() {
    return get('prices-' + S.f + '.json').then(function (P) {
      var list = [], miss = [];
      retail(S.f, S.g).forEach(function (s) { var r = P.w[s.id] && P.w[s.id][S.w]; if (r && r[1] !== null) list.push([s, r]); else miss.push(short(s) + ' (' + (r ? 'FX stale' : gapText(s, S.w)) + ')'); });
      list.sort(function (a, b) { return num(a[1][1]) - num(b[1][1]) || short(a[0]).localeCompare(short(b[0])); });
      var w = 640, rh = 16, h = list.length * rh + 30, vs = list.map(function (x) { return num(x[1][1]); }), lo = Math.floor(Math.min.apply(null, vs) * 10) / 10, hi = Math.ceil(Math.max.apply(null, vs) * 10) / 10;
      function XX(v) { return 170 + (v - lo) / (hi - lo) * (w - 190); }
      var g = '', k, tb = '';
      for (k = Math.round(lo * 10); k <= Math.round(hi * 10); k++) g += '<line class="grid" x1="' + XX(k / 10) + '" x2="' + XX(k / 10) + '" y1="10" y2="' + (h - 18) + '"/><text class="tick" x="' + XX(k / 10) + '" y="' + (h - 4) + '" text-anchor="middle">' + (k / 10).toFixed(1) + '</text>';
      list.forEach(function (x, i) {
        var s = x[0], r = x[1], y = 18 + i * rh;
        g += '<text class="lab" x="164" y="' + (y + 4) + '" text-anchor="end">' + esc(short(s)) + '</text><circle class="dot' + (s.aggregate ? ' agg' : '') + '" cx="' + XX(num(r[1])) + '" cy="' + y + '" r="4"/>';
        tb += '<tr><th scope="row"><a href="t/' + s.id + '.html">' + esc(short(s)) + '</a></th><td class="n">' + r[1] + '</td><td>' + esc(desc(s, r, S.w) + '; stage: ' + s.stage) + '</td></tr>';
      });
      var h2 = '<svg class="chart" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Dot plot of ' + S.f + ' prices in EUR per litre, week of ' + hd(wk(S.w)) + '; details in the table below">' + g + '</svg>' +
        '<p class="note">EUR per litre, ordered by value for reading only: stages, grades, bases and taxes differ, so this is not a league table. Non-euro values are reference conversions with ECB rates; non-euro EU members are the Commission\'s published EUR values.' +
        (miss.length ? ' No value this week: ' + esc(miss.join(', ')) + '.' : '') + '</p><div class="scroll" tabindex="0" role="region" aria-label="Dot plot values"><table><caption>Every dot, same order, with its labels</caption><thead><tr><th scope="col">Place</th><th scope="col" class="n">EUR/l</th><th scope="col">Value, basis, conversion</th></tr></thead><tbody>' + tb + '</tbody></table></div>';
      return [h2, list.length + ' places, week of ' + hd(wk(S.w)) + ' (' + S.f + '): range ' + list[0][1][1] + ' to ' + list[list.length - 1][1][1] + ' EUR/l; not like-for-like (see labels).'];
    });
  }

  /* ---------- V3 taxes and charges included in this price (values and shares precomputed by the builder) */
  function v3() {
    return Promise.all([get('prices-' + S.f + '.json'), get('taxes-' + S.f + '.json')]).then(function (d) {
      var P = d[0], T = {}, w = 640, h = '', ro = [], k;
      /* each week is one string: the component values, then their shares (%), each rounded once by the builder */
      for (k in d[1]) T[k] = {n: d[1][k].n, w: d[1][k].w.map(function (x) { if (!x) return 0; var p = x.split(' '), n = p.length / 2; return [p.slice(0, n), p.slice(n)]; })};
      h += '<svg width="0" height="0" aria-hidden="true"><defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path class="hatch" d="M0 0V6" stroke="#7f8da3"/></pattern></defs></svg>';
      S.p.forEach(function (p) {
        var id = sid(p, S.f); if (!id) return; var s = ser(id), r = P.w[id] && P.w[id][S.w], c = T[id] && T[id].w[S.w];
        if (!r) { ro.push('<b>' + esc(short(s)) + '</b>: ' + esc(gapText(s, S.w))); return; }
        var names = c ? T[id].n : [], g = '', x = 0;
        if (c) names.forEach(function (n, i) { var wd = Math.max(0, num(c[1][i])) / 100 * (w - 20); g += '<rect class="c' + (i % 7) + '" x="' + (10 + x) + '" y="6" width="' + wd + '" height="22"><title>' + esc(n + ': ' + c[0][i] + ' ' + s.unit) + '</title></rect>'; x += wd; });
        else g = '<rect class="unsplit" x="10" y="6" width="' + (w - 20) + '" height="22"/>';
        var excl = id === 'NZ-diesel' ? ' Excludes road-user charges (paid outside the pump price).' : '';
        h += '<div class="mini"><h3>' + esc(s.label) + ': taxes and charges included in this price</h3><svg class="chart" viewBox="0 0 ' + w + ' 34" role="img" aria-label="' + esc(s.label + ' price split') + '">' + g + '</svg><p class="note">' +
          (c ? names.map(function (n, i) { return '<span class="swatch c' + (i % 7) + '" aria-hidden="true"></span>' + esc(n) + ' ' + c[0][i] + ' (' + c[1][i] + '%)'; }).join(' · ')
            : 'Unsplit (hatched): the source publishes no split' + (p === 'JP' ? '; whether diesel includes the diesel transaction tax is not stated' : '') + (p === 'ZA' ? '; no composition retained for this interval' : '') + '.') + excl + '</p></div>';
        ro.push('<b>' + esc(short(s)) + '</b>: ' + r[0] + ' ' + esc(s.unit) + (c ? ', of which ' + names.map(function (n, i) { return esc(n) + ' ' + c[1][i] + '%'; }).join(', ') : ', unsplit'));
      });
      h += '<p class="note">Splits only as each source publishes or permits: EU taxes = with-tax minus ex-tax price; UK VAT from the published rate; NZ and SA components as published; US and Japan unsplit. Shares are our calculation, each rounded once.</p>';
      return [h, 'Week of ' + hd(wk(S.w)) + ' — ' + ro.join('; ')];
    });
  }

  /* ---------- V4 change bridge (source-attributed only; tables) */
  function v4() {
    return get('bridge.json').then(function (B) {
      var dates = B.sa_dates, i, k;
      S.a = Math.max(0, Math.min(S.a, 11)); S.b = Math.max(S.a + 1, Math.min(S.b, 12));
      function sel(id, v, lo) { return '<select id="' + id + '">' + dates.map(function (d, i) { return i < lo ? '' : '<option value="' + i + '"' + (i === v ? ' selected' : '') + '>' + hd(d) + '</option>'; }).join('') + '</select>'; }
      var sum = PARTS.map(function () { return 0; }), from = B.sa_price[S.a], to = B.sa_price[S.b];
      for (i = S.a; i < S.b; i++) for (k = 0; k < PARTS.length; k++) sum[k] += B.sa_parts[i][k];
      function m3(v) { return rnd((v / 1000).toFixed(3), 3); }
      var h = '<h3>South Africa, Petrol 95 (Gauteng): CEF\'s own attribution between two adjustment dates</h3><div class="bar"><label>From ' + sel('c-a', S.a, 0) + '</label><label>To ' + sel('c-b', S.b, 1) + '</label></div>' +
        '<table><caption>Sum of CEF\'s published per-adjustment attributions, c/l (exact). CEF accounting, not an explanation of causes.</caption><tbody>';
      PARTS.forEach(function (p, k) { h += '<tr><th scope="row">' + p + '</th><td class="n">' + m3(sum[k]) + '</td></tr>'; });
      h += '<tr class="total"><th scope="row">Change in the regulated price</th><td class="n">' + m3(to - from) + '</td></tr></tbody></table>';
      var nid = 'NZ-' + S.nf, nz = B.nz[nid], nzn = B.nz_names, idx = [];
      nz.forEach(function (r, j) { if (r) idx.push(j); });
      if (idx.indexOf(S.na) < 0) S.na = idx[0];
      if (idx.indexOf(S.nb) < 0 || S.nb <= S.na) S.nb = idx[idx.length - 1];
      var a = S.na, b = S.nb, ra = nz[a], rb = nz[b];
      function nsel(id, v) { return '<select id="' + id + '">' + idx.map(function (j) { return '<option value="' + j + '"' + (j === v ? ' selected' : '') + '>' + hd(wk(j)) + '</option>'; }).join('') + '</select>'; }
      function df(j) { return rnd(dsub(rb[j + 1], ra[j + 1]), 1); }
      h += '<h3>New Zealand: MBIE\'s published components between two weeks</h3><div class="bar"><label>Fuel <select id="c-nf"><option value="regular"' + (S.nf === 'regular' ? ' selected' : '') + '>Regular petrol</option><option value="diesel"' + (S.nf === 'diesel' ? ' selected' : '') + '>Diesel</option></select></label><label>From week ' + nsel('c-na', a) + '</label><label>To week ' + nsel('c-nb', b) + '</label></div>' +
        '<table><caption>NZ c/l, weekly averages. ' + (ra[0] === 'P' || rb[0] === 'P' ? 'Provisional — will change.' : '') + (S.nf === 'diesel' ? ' Diesel excludes road-user charges.' : '') + '</caption><thead><tr><th scope="col">Component</th><th scope="col" class="n">' + hd(wk(a)) + '</th><th scope="col" class="n">' + hd(wk(b)) + '</th><th scope="col" class="n">Change</th></tr></thead><tbody>';
      nzn.forEach(function (n, j) { h += '<tr><th scope="row">' + esc(n) + '</th><td class="n">' + rnd(ra[j + 1], 1) + '</td><td class="n">' + rnd(rb[j + 1], 1) + '</td><td class="n">' + df(j) + '</td></tr>'; });
      h += '</tbody></table><p class="note">Only source-published splits at matching endpoints, from one file vintage. Shown as tables (no waterfall chart in this slice). Full weekly components: <a href="t/' + nid + '.html">NZ table</a>.</p>';
      return [h, 'SA Petrol 95 from ' + hd(dates[S.a]) + ' to ' + hd(dates[S.b]) + ': ' + m3(from) + ' to ' + m3(to) + ' c/l (' + m3(to - from) + '), CEF attribution: ' +
        PARTS.map(function (p, k) { return p + ' ' + m3(sum[k]); }).join('; ') + '. NZ ' + S.nf + ', ' + hd(wk(a)) + ' to ' + hd(wk(b)) + ': ' + nzn.map(function (n, j) { return n + ' ' + df(j); }).join(', ') + ' c/l' + (ra[0] === 'P' || rb[0] === 'P' ? ' (provisional)' : '') + '.'];
    });
  }

  /* ---------- V1 crude */
  function v1() {
    return Promise.all([get('upstream.json'), get('events.json')]).then(function (d) {
      var U = d[0].brent, ev = d[1], w = 640, h = 220, hi = Math.ceil(Math.max.apply(null, U.map(function (x) { return num(x.v); })) / 20) * 20;
      function Y(v) { return 10 + (h - 40) * (1 - v / hi); }
      var g = '', bw = (w - 60) / 12;
      for (var k = 0; k <= hi; k += 20) g += '<line class="grid" x1="40" x2="' + (w - 10) + '" y1="' + Y(k) + '" y2="' + Y(k) + '"/><text class="tick" x="36" y="' + (Y(k) + 4) + '" text-anchor="end">' + k + '</text>';
      U.forEach(function (x, i) { g += '<rect class="bar" x="' + (44 + i * bw) + '" y="' + Y(num(x.v)) + '" width="' + (bw - 6) + '" height="' + (Y(0) - Y(num(x.v))) + '"><title>' + x.m + ': ' + x.v + ' USD/bbl</title></rect><text class="tick" x="' + (44 + i * bw + bw / 2 - 3) + '" y="' + (h - 14) + '" text-anchor="middle">' + x.m.slice(2) + '</text>'; });
      ev.filter(function (e) { return e.t === 'external_event'; }).forEach(function (e) {
        var m = e.a.slice(0, 7), i = U.map(function (x) { return x.m; }).indexOf(m), len = new Date(Date.UTC(+m.slice(0, 4), +m.slice(5, 7), 0)).getUTCDate(), xx = 44 + (i + (+e.a.slice(8) - 1) / len) * bw;
        g += '<line class="ev x" x1="' + xx + '" x2="' + xx + '" y1="8" y2="' + Y(0) + '"><title>' + esc(e.id + ': ' + e.l) + '</title></line><text class="tick" x="' + (xx + 4) + '" y="20">' + esc(e.id) + '</text>';
      });
      var h2 = '<svg class="chart" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Brent crude monthly average, USD per barrel, Dec 2025 to Nov 2026">' + g + '</svg><p class="note">The World Bank: Commodity Prices – History and Projections: Bloomberg Finance L.P.; EIG; OPEC; World Bank (CC BY 4.0). Monthly averages; each bar spans its calendar month and the dashed line sits at its date within the month. ' + esc(d[0].held) + ' The dashed line is a dated external event, not a cause.</p>';
      var mx = U.reduce(function (a, b) { return num(b.v) > num(a.v) ? b : a; }), mn = U.reduce(function (a, b) { return num(b.v) < num(a.v) ? b : a; });
      return [h2, 'Brent monthly average: lowest ' + mn.m + ' ' + mn.v + ', highest ' + mx.m + ' ' + mx.v + ' USD/bbl.'];
    });
  }

  /* ---------- V6 coverage and records */
  function v6() {
    return get('events.json').then(function (ev) {
      var list = M.series.filter(function (s) { return s.fuel === S.f || (S.f === 'diesel' && s.wholesale); }), w = 640, rh = 9, h = list.length * rh + 20, cw = (w - 170) / 53;
      var g = '';
      list.forEach(function (s, i) {
        var y = 6 + i * rh;
        g += '<text class="tick" x="166" y="' + (y + 7) + '" text-anchor="end">' + esc(short(s) + (s.aggregate ? ' (EU-27 avg)' : s.wholesale ? ' (' + s.id.slice(-4) + ' wholesale)' : '')) + '</text>';
        M.mondays.forEach(function (d, j) {
          var gap = s.gaps.indexOf(d) >= 0, pv = s.prov.indexOf(d) >= 0;
          g += '<rect class="cell' + (gap ? ' gap' : pv ? ' prov' : '') + '" x="' + (170 + j * cw) + '" y="' + y + '" width="' + (cw - 1) + '" height="' + (rh - 2) + '">' + (gap || pv ? '<title>' + esc(s.label + ', ' + hd(d) + ': ' + (gap ? s.gap_state : 'provisional, will change')) + '</title>' : '') + '</rect>';
        });
      });
      var h2 = '<svg class="chart" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Coverage grid, ' + S.f + ': filled cells have a value; hatched cells are provisional; outlined cells are gaps">' + g + '</svg>' +
        '<p class="note">Filled: value present. Lighter: provisional (will change). Outlined: gap, with its state (absent in this vintage, no survey this week, not yet published). Held series (daily Brent, euro-area average) are listed in the coverage table.</p>';
      var types = {};
      ev.forEach(function (e) { types[e.t] = (types[e.t] || 0) + 1; });
      h2 += '<table><caption>Dated records by type (all ' + ev.length + ' in the <a href="events.html">record pages</a>)</caption><tbody>' + Object.keys(types).sort().map(function (k) { return '<tr><th scope="row">' + k.replace('_', ' ') + '</th><td class="n">' + types[k] + '</td></tr>'; }).join('') + '</tbody></table>';
      var gaps = list.filter(function (s) { return s.gaps.length || s.prov.length; });
      return [h2, list.length + ' series (' + S.f + '); with gaps or provisional weeks: ' + gaps.map(function (s) { return esc(short(s)) + ' ' + s.gaps.length + ' gap(s), ' + s.prov.length + ' provisional'; }).join('; ') + '. ' + ev.length + ' dated records.'];
    });
  }

  /* ---------- SA diesel wholesale panel: every legal interval */
  function sd() {
    return get('sa-diesel.json').then(function (D2) {
      var w = 640, h = 200, all = [], k, ro = [], c = 0;
      for (k in D2) D2[k].forEach(function (r) { all.push(num(r[2])); });
      var lo = Math.floor(Math.min.apply(null, all) / 500) * 500, hi = Math.ceil(Math.max.apply(null, all) / 500) * 500;
      function Y(v) { return 10 + (h - 40) * (1 - (v - lo) / (hi - lo)); }
      var g = '';
      for (k = lo; k <= hi; k += 500) g += '<line class="grid" x1="40" x2="' + (w - 10) + '" y1="' + Y(k) + '" y2="' + Y(k) + '"/><text class="tick" x="36" y="' + (Y(k) + 4) + '" text-anchor="end">' + k + '</text>';
      for (k in D2) {
        var nm = k === 'ZA-diesel005' ? '0.05% S' : '0.005% S';
        D2[k].forEach(function (r) { var cl = clipx(r[0], r[1], w); if (cl[1] > cl[0]) g += '<line class="seg' + (c ? ' prov' : '') + '" x1="' + cl[0] + '" x2="' + cl[1] + '" y1="' + Y(num(r[2])) + '" y2="' + Y(num(r[2])) + '"><title>' + esc(nm + ': ' + r[2] + ' c/l, ' + hd(r[0]) + ' – ' + hd(r[1])) + '</title></line>'; });
        var last = D2[k][D2[k].length - 1]; ro.push(nm + ' ' + last[2] + ' c/l in force from ' + hd(last[0]) + ' (shown to 6 Dec 2026)'); c++;
      }
      return ['<svg class="chart" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="South African diesel regulated wholesale list prices, Gauteng, two grades">' + g + '</svg><p class="note">Regulated <b>wholesale</b> list prices (solid: 0.05% S; dashed: 0.005% S), Gauteng, c/l, over every legal interval clipped to 1 Dec 2025 – 6 Dec 2026 (<a href="t/ZA-intervals.html">interval table</a>). Not pump prices: diesel retail is not regulated. Kept out of the retail comparisons. 0.005% S has no retained value for 5 Nov – 2 Dec 2025.</p>',
        'SA diesel wholesale, latest interval: ' + ro.join('; ') + '.'];
    });
  }

  var R = {V1: v1, V2: v2, V3: v3, V4: v4, V5: v5, V6: v6, SD: sd};
  /* each call gets a generation number; a late answer for an earlier state is discarded */
  function go() {
    var my = ++GEN;
    writeState();
    CTL.innerHTML = controls();
    wire();
    BODY.setAttribute('aria-busy', 'true');
    BODY.innerHTML = '<p class="note">Loading ' + esc(S.v) + '…</p>';
    var names = {V2: ['prices-' + S.f + '.json', 'events.json'], V1: ['upstream.json', 'events.json'], V3: ['prices-' + S.f + '.json', 'taxes-' + S.f + '.json'], V4: ['bridge.json'], V5: ['prices-' + S.f + '.json'], V6: ['events.json'], SD: ['sa-diesel.json']}[S.v];
    say('Loading ' + names.filter(function (n) { return !cache[n]; }).map(function (n) { return esc(n) + kb(M.files[n].bytes); }).join(', ') + '…');
    var runs = S.v === 'V2' ? [v2, v5] : [R[S.v]];
    Promise.all(runs.map(function (f) { return f(); })).then(function (res) {
      if (my !== GEN) return;
      BODY.innerHTML = res.map(function (x) { return '<div>' + x[0] + '</div>'; }).join('');
      BODY.removeAttribute('aria-busy');
      say(res.map(function (x) { return x[1]; }).join(' '));
      wireBody();
    }).catch(function (e) {
      if (my !== GEN) return;
      BODY.innerHTML = ''; BODY.removeAttribute('aria-busy');
      retry('Data file failed to load: ' + esc(e.message) + '.', go);
    });
  }

  function start() {
    say('Loading meta.json…');
    timed('data/meta.json').then(function (buf) { return JSON.parse(new TextDecoder().decode(buf)); }).then(function (m) {
      if (m.vintage !== VINTAGE || m.schema !== SCHEMA) { say('Incompatible file version: data ' + esc(m.vintage) + ', script ' + VINTAGE + '. Use the static tables.'); return; }
      M = m;
      window.EOT_FUEL_READY = 1;
      var vin = readState();
      if (vin && vin !== VINTAGE) {
        say('This link asks for vintage <b>' + esc(vin) + '</b>, which this page does not hold (it holds ' + VINTAGE + '). Nothing is shown for that vintage. <button type="button" id="ex-cur">Open the same view in ' + VINTAGE + '</button>');
        on('ex-cur', 'click', function () { go(); });
        return;
      }
      go();
    }).catch(function (e) { retry('The explorer could not start: ' + esc(e.message) + '.', start); });
  }

  EX.className = 'ex';
  EX.removeAttribute('aria-live');
  EX.innerHTML = '<p class="readout" id="ro" aria-live="polite"></p><div class="ctl"></div><div class="body"></div>';
  RO = document.getElementById('ro'); CTL = EX.querySelector('.ctl'); BODY = EX.querySelector('.body');
  window.EOT_FUEL_LOADED = 1;
  var btn = document.getElementById('ex-open'); if (btn) btn.hidden = true;
  start();
})();
