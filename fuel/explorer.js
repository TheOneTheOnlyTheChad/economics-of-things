/* Crude to pump, 2026 — explorer (preview). Self-written, no dependencies.
   Loaded only when the reader opens the explorer. Every value it draws is also in the static tables. */
(function () {
  'use strict';
  var VINTAGE = 'FUEL-2026-12-04-A', EX = document.getElementById('ex'), cache = {}, M, S = {}, RO;
  var VIEWS = [['V2', 'Prices by place'], ['V5', 'Common currency'], ['V3', 'Taxes and charges'], ['V4', 'Change bridge'],
    ['V1', 'Crude'], ['V6', 'Coverage and records'], ['SD', 'SA diesel (wholesale)']];
  var DEF = ['ZA', 'UK', 'US', 'NZ'], MAXP = 8, X0 = Date.UTC(2025, 11, 1), X1 = Date.UTC(2026, 11, 7);
  var PARTS = {cef_product_prices: 'International product prices (CEF)', cef_exchange_rate: 'Exchange rate (CEF)',
    rounding_to_cent: 'Rounding of over/under-recoveries', cef_pump_rounding: 'Pump rounding (adjustment table)',
    delta_state_levies: 'State levies', delta_slate_levy: 'Slate levy', delta_margins: 'Margins', delta_transport_zone: 'Transport (zone)'};

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function t(d) { var p = d.split('-'); return Date.UTC(+p[0], +p[1] - 1, +p[2]); }
  function day(ms) { return new Date(ms).toISOString().slice(0, 10); }
  function hd(d) { var x = new Date(t(d)); return x.getUTCDate() + ' ' + 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[x.getUTCMonth()] + ' ' + x.getUTCFullYear(); }
  function nf(v, dp) {
    var s = (Math.round(Math.abs(v) * Math.pow(10, dp) + 1e-9) / Math.pow(10, dp)).toFixed(dp).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    return (v < 0 && +s.replace(/,/g, '') !== 0 ? '−' : '') + s;
  }
  function say(msg) { RO.innerHTML = msg; }
  function kb(n) { return n ? ' (' + (Math.round(n / 100) / 10) + ' KB)' : ''; }
  function get(name) {
    if (cache[name]) return cache[name];
    say('Loading ' + esc(name) + kb(M && M.files[name]) + '…');
    cache[name] = fetch('data/' + name, {cache: 'no-cache'}).then(function (r) {
      if (!r.ok) throw new Error(name + ': HTTP ' + r.status);
      return r.json();
    });
    cache[name].catch(function () { delete cache[name]; });
    return cache[name];
  }
  function fail(e) {
    say('Data file failed to load (' + esc(e.message) + '). The <a href="#coverage">static tables</a> remain complete.');
  }
  function ser(id) { for (var i = 0; i < M.series.length; i++) if (M.series[i].id === id) return M.series[i]; return null; }
  function sid(place, fuel) {
    for (var i = 0; i < M.series.length; i++) { var s = M.series[i]; if (s.place === place && s.fuel === fuel && !s.wholesale) return s.id; }
    return null;
  }
  function retail(fuel, agg) {
    return M.series.filter(function (s) { return s.fuel === fuel && !s.wholesale && (agg || !s.aggregate); });
  }
  function short(s) { return s.label.split(' (')[0]; }
  function wk(i) { return M.mondays[i]; }
  function X(ms, w) { return 46 + (ms - X0) / (X1 - X0) * (w - 56); }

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
    S.a = +(q.get('a') || 0); S.b = +(q.get('b') || 12); S.na = +(q.get('na') || -1); S.nb = +(q.get('nb') || -1);
    var vin = q.get('vin');
    if (vin && vin !== VINTAGE) say('This link names vintage ' + esc(vin) + '; this page shows ' + VINTAGE + '. Values may differ.');
  }
  function writeState() {
    var q = new URLSearchParams({v: S.v, f: S.f, w: wk(S.w), p: S.p.join(','), vin: VINTAGE});
    if (S.g) q.set('g', '1');
    if (S.v === 'V4') { q.set('a', S.a); q.set('b', S.b); if (S.na >= 0) q.set('na', S.na); if (S.nb >= 0) q.set('nb', S.nb); }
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
  function wire() {
    EX.querySelectorAll('[data-v]').forEach(function (b) { b.addEventListener('click', function () { S.v = b.getAttribute('data-v'); go(); }); });
    var f = document.getElementById('c-f'); if (f) f.addEventListener('change', function () { S.f = f.value; go(); });
    var w = document.getElementById('c-w'); if (w) w.addEventListener('change', function () { S.w = +w.value; go(); });
    var g = document.getElementById('c-g'); if (g) g.addEventListener('change', function () { S.g = g.checked; go(); });
    EX.querySelectorAll('input[name=pl]').forEach(function (c) {
      c.addEventListener('change', function () {
        var on = [].slice.call(EX.querySelectorAll('input[name=pl]:checked')).map(function (x) { return x.value; });
        if (on.length > MAXP) { c.checked = false; say('Up to ' + MAXP + ' places at once.'); return; }
        S.p = on; go();
      });
    });
    var a = document.getElementById('c-a'), b = document.getElementById('c-b');
    if (a) a.addEventListener('change', function () { S.a = +a.value; go(); });
    if (b) b.addEventListener('change', function () { S.b = +b.value; go(); });
  }

  /* ---------- text for one week of one series */
  function desc(s, r, i) {
    var x = r[2] || {}, d = wk(i), out;
    if (x.i) out = 'regulated price in force on Mon ' + hd(d) + ' (effective ' + hd(x.i[0]) + ' – ' + hd(x.i[1]) + ')';
    else if (s.basis.indexOf('average') >= 0) out = 'average for the week ' + hd(d) + ' – ' + hd(day(t(d) + 6 * 864e5));
    else out = 'observed ' + hd(day(t(d) + (x.o || 0) * 864e5)) + (x.f === 1 ? ' (Tuesday survey)' : '');
    if (x.f === 2) out += '; bank holiday: DESNZ collects the next working morning, the file dates it Monday';
    if (x.s) out += '; provisional, will change';
    var eur;
    if (s.cur === 'EUR') eur = nf(r[1], 3) + ' EUR/l (published in EUR)';
    else if (x.x === 0) eur = 'no EUR conversion: FX stale';
    else eur = nf(r[1], 3) + ' EUR/l reference conversion (ECB ' + (x.n ? 'mean of ' + x.n + ' fixings in the week' :
      x.a ? 'previous fixing, ' + x.a + ' days before the reference date (TARGET closing day)' : 'fixing on the reference date') + ')';
    return nf(r[0], s.dp) + ' ' + s.unit + ', ' + out + '; ' + eur;
  }
  function gapText(s, i) { return s.gaps.indexOf(wk(i)) >= 0 ? s.gap_state : 'no value'; }

  /* ---------- V2 small multiples */
  function mini(s, rows, ev, w, h) {
    var vals = rows.filter(Boolean).map(function (r) { return r[0]; });
    var lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals), pad = (hi - lo) * 0.08 || 1; lo -= pad; hi += pad;
    function Y(v) { return 8 + (h - 30) * (1 - (v - lo) / (hi - lo)); }
    var g = '', i, r, x;
    var span = hi - lo, st = Math.pow(10, Math.floor(Math.log(span / 3) / Math.LN10)), tdp = Math.max(0, -Math.floor(Math.log(st) / Math.LN10));
    if (span / st > 6) st *= 2;
    for (var v = Math.ceil(lo / st) * st; v <= hi; v += st) g += '<line class="grid" x1="44" x2="' + (w - 10) + '" y1="' + Y(v) + '" y2="' + Y(v) + '"/><text class="tick" x="40" y="' + (Y(v) + 4) + '" text-anchor="end">' + nf(v, tdp) + '</text>';
    var segs = [], cur = [];
    for (i = 0; i < rows.length; i++) {
      r = rows[i]; if (!r) { if (cur.length) segs.push(cur); cur = []; continue; }
      x = r[2] || {};
      if (x.i) { g += '<line class="seg" x1="' + X(Math.max(t(x.i[0]), X0), w) + '" x2="' + X(Math.min(t(x.i[1]) + 864e5, X1), w) + '" y1="' + Y(r[0]) + '" y2="' + Y(r[0]) + '"/>'; continue; }
      if (s.basis.indexOf('average') >= 0) { var a = t(wk(i)); g += '<line class="seg' + (x.s ? ' prov' : '') + '" x1="' + X(a, w) + '" x2="' + X(a + 7 * 864e5, w) + '" y1="' + Y(r[0]) + '" y2="' + Y(r[0]) + '"/>'; continue; }
      cur.push(X(t(wk(i)) + (x.o || 0) * 864e5, w).toFixed(1) + ',' + Y(r[0]).toFixed(1));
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
        var id = sid(p, S.f); if (!id || !P[id]) return; var s = ser(id), r = P[id][S.w];
        h += '<div class="mini"><h3><a href="t/' + id + '.html">' + esc(s.label) + '</a></h3><p class="note">' + esc(s.unit) + ' · ' + esc(s.basis) + ' · own scale</p>' + mini(s, P[id], ev, 300, 150) + '</div>';
        ro.push('<b>' + esc(short(s)) + '</b>: ' + (r ? esc(desc(s, r, S.w)) : esc(gapText(s, S.w))));
      });
      h += '</div><p class="note">Each panel has its own scale: compare shapes and timing, not heights. Regulated prices are drawn over their legal interval; weekly averages as week-long bars (dashed if provisional); gaps are not joined. Vertical lines are dated records (dashed: external event); they are not causes.</p>';
      return [h, 'Week of ' + hd(wk(S.w)) + ' — ' + ro.join('; ')];
    });
  }

  /* ---------- V5 common-currency dot plot */
  function v5() {
    return get('prices-' + S.f + '.json').then(function (P) {
      var list = [], miss = [];
      retail(S.f, S.g).forEach(function (s) { var r = P[s.id] && P[s.id][S.w]; if (r && r[1] != null && !(r[2] && r[2].x === 0)) list.push([s, r]); else miss.push(short(s) + ' (' + (r ? 'FX stale' : gapText(s, S.w)) + ')'); });
      list.sort(function (a, b) { return a[1][1] - b[1][1]; });
      var w = 640, rh = 16, h = list.length * rh + 30, lo = Math.min.apply(null, list.map(function (x) { return x[1][1]; })), hi = Math.max.apply(null, list.map(function (x) { return x[1][1]; }));
      lo = Math.floor(lo * 10) / 10; hi = Math.ceil(hi * 10) / 10;
      function XX(v) { return 170 + (v - lo) / (hi - lo) * (w - 190); }
      var g = '', k;
      for (k = lo; k <= hi + 1e-9; k += 0.1) g += '<line class="grid" x1="' + XX(k) + '" x2="' + XX(k) + '" y1="10" y2="' + (h - 18) + '"/><text class="tick" x="' + XX(k) + '" y="' + (h - 4) + '" text-anchor="middle">' + k.toFixed(1) + '</text>';
      list.forEach(function (x, i) {
        var s = x[0], r = x[1], y = 18 + i * rh;
        g += '<text class="lab" x="164" y="' + (y + 4) + '" text-anchor="end">' + esc(short(s)) + '</text><circle class="dot' + (s.aggregate ? ' agg' : '') + '" cx="' + XX(r[1]) + '" cy="' + y + '" r="4"><title>' + esc(s.label + ': ' + desc(s, r, S.w) + '; stage: ' + s.stage) + '</title></circle>';
      });
      var h2 = '<svg class="chart" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Dot plot of ' + S.f + ' prices in EUR per litre, week of ' + hd(wk(S.w)) + '">' + g + '</svg>' +
        '<p class="note">EUR per litre. Non-euro values are reference conversions with ECB rates; non-euro EU members are the Commission\'s published EUR values (no local-currency view in slice 1). Stages, grades, bases and taxes differ: hover or open each table for the labels.' +
        (miss.length ? ' No value this week: ' + esc(miss.join(', ')) + '.' : '') + '</p>';
      var top = list[list.length - 1], bot = list[0];
      return [h2, list.length + ' places, week of ' + hd(wk(S.w)) + ' (' + S.f + '): highest ' + esc(short(top[0])) + ' ' + nf(top[1][1], 3) + ' EUR/l, lowest ' + esc(short(bot[0])) + ' ' + nf(bot[1][1], 3) + ' EUR/l.'];
    });
  }

  /* ---------- V3 taxes and charges included in this price */
  function v3() {
    return Promise.all([get('prices-' + S.f + '.json'), get('taxes.json')]).then(function (d) {
      var P = d[0], T = d[1], w = 640, h = '', ro = [];
      h += '<svg width="0" height="0" aria-hidden="true"><defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path class="hatch" d="M0 0V6" stroke="#7f8da3"/></pattern></defs></svg>';
      S.p.forEach(function (p) {
        var id = sid(p, S.f); if (!id) return; var s = ser(id), r = P[id] && P[id][S.w], c = T[id] && T[id].w[S.w];
        if (!r) { ro.push('<b>' + esc(short(s)) + '</b>: ' + esc(gapText(s, S.w))); return; }
        var parts = [];
        if (c) {
          var names = T[id].n;
          if (id.indexOf('EU-') === 0) parts = [['price excluding taxes', c[0]], ['taxes and charges included (our calculation)', r[0] - c[0]]];
          else parts = names.map(function (n, i) { return [n, c[i]]; });
        }
        var g = '', x = 0, tot = r[0];
        if (parts.length) parts.forEach(function (pt, i) { var wd = Math.max(0, pt[1]) / tot * (w - 20); g += '<rect class="c' + (i % 7) + '" x="' + (10 + x) + '" y="6" width="' + wd + '" height="22"><title>' + esc(pt[0] + ': ' + nf(pt[1], s.dp) + ' ' + s.unit) + '</title></rect>'; x += wd; });
        else g = '<rect class="unsplit" x="10" y="6" width="' + (w - 20) + '" height="22"/>';
        var excl = id === 'NZ-diesel' ? ' Excludes road-user charges (paid outside the pump price).' : '';
        h += '<div class="mini"><h3>' + esc(s.label) + ': taxes and charges included in this price</h3><svg class="chart" viewBox="0 0 ' + w + ' 34" role="img" aria-label="' + esc(s.label + ' price split') + '">' + g + '</svg><p class="note">' +
          (parts.length ? parts.map(function (pt, i) { return '<span class="swatch c' + (i % 7) + '" aria-hidden="true"></span>' + esc(pt[0]) + ' ' + nf(pt[1], s.dp) + ' (' + nf(pt[1] / tot * 100, 1) + '%)'; }).join(' · ')
            : 'Unsplit (hatched): the source publishes no split' + (p === 'JP' ? '; whether diesel includes the diesel transaction tax is not stated' : '') + (p === 'ZA' ? '; no composition retained for this interval' : '') + '.') + excl + '</p></div>';
        ro.push('<b>' + esc(short(s)) + '</b>: ' + nf(tot, s.dp) + ' ' + esc(s.unit) + (parts.length ? ', of which ' + parts.map(function (pt) { return esc(pt[0]) + ' ' + nf(pt[1] / tot * 100, 1) + '%'; }).join(', ') : ', unsplit'));
      });
      h += '<p class="note">Splits only as each source publishes or permits: EU taxes = with-tax minus ex-tax price; UK VAT from the published rate; NZ and SA components as published; US and Japan unsplit. Shares are our calculation.</p>';
      return [h, 'Week of ' + hd(wk(S.w)) + ' — ' + ro.join('; ')];
    });
  }

  /* ---------- V4 change bridge (source-attributed only) */
  function v4() {
    return get('bridge.json').then(function (B) {
      var dates = ['2025-12-03'].concat(B.sa.map(function (a) { var e = a.effective; return e.slice(6, 10) + '-' + e.slice(3, 5) + '-' + e.slice(0, 2); }));
      S.a = Math.max(0, Math.min(S.a, 11)); S.b = Math.max(S.a + 1, Math.min(S.b, 12));
      function sel(id, v, lo) { return '<select id="' + id + '">' + dates.map(function (d, i) { return i < lo ? '' : '<option value="' + i + '"' + (i === v ? ' selected' : '') + '>' + hd(d) + '</option>'; }).join('') + '</select>'; }
      var sum = {}, k, i, from = B.sa[S.a] ? B.sa[S.a].from : 0, to = B.sa[S.b - 1].to;
      from = S.a === 0 ? B.sa[0].from : B.sa[S.a - 1].to;
      for (k in PARTS) sum[k] = 0;
      for (i = S.a; i < S.b; i++) for (k in PARTS) sum[k] += B.sa[i].parts[k];
      var h = '<h3>South Africa, Petrol 95 (Gauteng): CEF\'s own attribution between two adjustment dates</h3><div class="bar"><label>From ' + sel('c-a', S.a, 0) + '</label><label>To ' + sel('c-b', S.b, 1) + '</label></div>' +
        '<table><caption>Sum of CEF\'s published per-adjustment attributions, c/l. CEF accounting, not an explanation of causes.</caption><tbody>';
      for (k in PARTS) h += '<tr><th scope="row">' + PARTS[k] + '</th><td class="n">' + nf(sum[k], 3) + '</td></tr>';
      h += '<tr class="total"><th scope="row">Change in the regulated price</th><td class="n">' + nf(to - from, 3) + '</td></tr></tbody></table>';
      var nzr = B.nz['NZ-regular'], nzn = B.nz_names, idx = [];
      nzr.forEach(function (r, j) { if (r) idx.push(j); });
      if (idx.indexOf(S.na) < 0) S.na = idx[0];
      if (idx.indexOf(S.nb) < 0 || S.nb <= S.na) S.nb = idx[idx.length - 1];
      var a = S.na, b = S.nb, ra = nzr[a], rb = nzr[b];
      function nsel(id, v) { return '<select id="' + id + '">' + idx.map(function (j) { return '<option value="' + j + '"' + (j === v ? ' selected' : '') + '>' + hd(wk(j)) + '</option>'; }).join('') + '</select>'; }
      h += '<h3>New Zealand, regular petrol: MBIE\'s published components between two weeks</h3><div class="bar"><label>From week ' + nsel('c-na', a) + '</label><label>To week ' + nsel('c-nb', b) + '</label></div><table><caption>NZ c/l, weekly averages. ' + (ra[0] === 'P' || rb[0] === 'P' ? 'Provisional — will change.' : '') + '</caption><thead><tr><th scope="col">Component</th><th scope="col" class="n">' + hd(wk(a)) + '</th><th scope="col" class="n">' + hd(wk(b)) + '</th><th scope="col" class="n">Change</th></tr></thead><tbody>';
      nzn.forEach(function (n, j) { h += '<tr><th scope="row">' + esc(n) + '</th><td class="n">' + nf(ra[j + 1], 1) + '</td><td class="n">' + nf(rb[j + 1], 1) + '</td><td class="n">' + nf(rb[j + 1] - ra[j + 1], 1) + '</td></tr>'; });
      h += '</tbody></table><p class="note">Only source-published splits at matching endpoints, from one file vintage. Full weekly components: <a href="t/NZ-regular.html">NZ table</a>.</p>';
      var nzro = ' NZ regular petrol, ' + hd(wk(a)) + ' to ' + hd(wk(b)) + ': ' + nzn.map(function (n, j) { return n + ' ' + nf(rb[j + 1] - ra[j + 1], 1); }).join(', ') + ' c/l' + (ra[0] === 'P' || rb[0] === 'P' ? ' (provisional)' : '') + '.';
      return [h, 'SA Petrol 95 from ' + hd(dates[S.a]) + ' to ' + hd(dates[S.b]) + ': ' + nf(from, 2) + ' to ' + nf(to, 2) + ' c/l (' + nf(to - from, 3) + '), CEF attribution: ' +
        Object.keys(PARTS).map(function (k) { return PARTS[k] + ' ' + nf(sum[k], 3); }).join('; ') + '.' + nzro];
    });
  }

  /* ---------- V1 crude */
  function v1() {
    return Promise.all([get('upstream.json'), get('events.json')]).then(function (d) {
      var U = d[0].brent, ev = d[1], w = 640, h = 220, hi = Math.ceil(Math.max.apply(null, U.map(function (x) { return x.v; })) / 20) * 20;
      function Y(v) { return 10 + (h - 40) * (1 - v / hi); }
      var g = '', bw = (w - 60) / 12;
      for (var k = 0; k <= hi; k += 20) g += '<line class="grid" x1="40" x2="' + (w - 10) + '" y1="' + Y(k) + '" y2="' + Y(k) + '"/><text class="tick" x="36" y="' + (Y(k) + 4) + '" text-anchor="end">' + k + '</text>';
      U.forEach(function (x, i) { g += '<rect class="bar" x="' + (44 + i * bw) + '" y="' + Y(x.v) + '" width="' + (bw - 6) + '" height="' + (Y(0) - Y(x.v)) + '"><title>' + x.m + ': ' + nf(x.v, 1) + ' USD/bbl</title></rect><text class="tick" x="' + (44 + i * bw + bw / 2 - 3) + '" y="' + (h - 14) + '" text-anchor="middle">' + x.m.slice(2) + '</text>'; });
      ev.filter(function (e) { return e.t === 'external_event'; }).forEach(function (e) {
        var m = e.a.slice(0, 7), i = U.map(function (x) { return x.m; }).indexOf(m), dd = +e.a.slice(8), xx = 44 + (i + dd / 31) * bw;
        g += '<line class="ev x" x1="' + xx + '" x2="' + xx + '" y1="8" y2="' + Y(0) + '"><title>' + esc(e.id + ': ' + e.l) + '</title></line><text class="tick" x="' + (xx + 4) + '" y="20">' + esc(e.id) + '</text>';
      });
      var h2 = '<svg class="chart" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Brent crude monthly average, USD per barrel, Dec 2025 to Nov 2026">' + g + '</svg><p class="note">The World Bank: Commodity Prices – History and Projections: Bloomberg Finance L.P.; EIG; OPEC; World Bank (CC BY 4.0). Monthly averages. ' + esc(d[0].held) + ' The dashed line is a dated external event, not a cause.</p>';
      var mx = U.reduce(function (a, b) { return b.v > a.v ? b : a; }), mn = U.reduce(function (a, b) { return b.v < a.v ? b : a; });
      return [h2, 'Brent monthly average: lowest ' + mn.m + ' ' + nf(mn.v, 1) + ', highest ' + mx.m + ' ' + nf(mx.v, 1) + ' USD/bbl.'];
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
        M.mondays.forEach(function (d, j) { var gap = s.gaps.indexOf(d) >= 0; g += '<rect class="cell' + (gap ? ' gap' : '') + '" x="' + (170 + j * cw) + '" y="' + y + '" width="' + (cw - 1) + '" height="' + (rh - 2) + '">' + (gap ? '<title>' + esc(s.label + ', ' + hd(d) + ': ' + s.gap_state) + '</title>' : '') + '</rect>'; });
      });
      var h2 = '<svg class="chart" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Coverage grid, ' + S.f + ': filled cells have a value; outlined cells are gaps">' + g + '</svg>' +
        '<p class="note">Filled: value present. Outlined: gap, with its state (absent in this vintage, no survey this week, not yet published). Held series (daily Brent, euro-area average) are listed in the coverage table.</p>';
      var types = {};
      ev.forEach(function (e) { types[e.t] = (types[e.t] || 0) + 1; });
      h2 += '<table><caption>Dated records by type (all ' + ev.length + ' in the <a href="events.html">record pages</a>)</caption><tbody>' + Object.keys(types).sort().map(function (k) { return '<tr><th scope="row">' + k.replace('_', ' ') + '</th><td class="n">' + types[k] + '</td></tr>'; }).join('') + '</tbody></table>';
      var gaps = list.filter(function (s) { return s.gaps.length; });
      return [h2, list.length + ' series (' + S.f + '); ' + gaps.length + ' with gaps: ' + gaps.map(function (s) { return esc(short(s)) + ' ' + s.gaps.length; }).join(', ') + '. ' + ev.length + ' dated records.'];
    });
  }

  /* ---------- SA diesel wholesale panel */
  function sd() {
    return get('sa-diesel.json').then(function (D2) {
      var w = 640, h = 200, all = [], k;
      for (k in D2) D2[k].forEach(function (r) { if (r) all.push(r[0]); });
      var lo = Math.floor(Math.min.apply(null, all) / 500) * 500, hi = Math.ceil(Math.max.apply(null, all) / 500) * 500;
      function Y(v) { return 10 + (h - 40) * (1 - (v - lo) / (hi - lo)); }
      var g = '', c = 0, ro = [];
      for (k = lo; k <= hi; k += 500) g += '<line class="grid" x1="40" x2="' + (w - 10) + '" y1="' + Y(k) + '" y2="' + Y(k) + '"/><text class="tick" x="36" y="' + (Y(k) + 4) + '" text-anchor="end">' + k + '</text>';
      for (k in D2) {
        var seen = {};
        D2[k].forEach(function (r) { if (!r || seen[r[1]]) return; seen[r[1]] = 1; g += '<line class="seg' + (c ? ' prov' : '') + '" x1="' + X(Math.max(t(r[1]), X0), w) + '" x2="' + X(Math.min(t(r[2]) + 864e5, X1), w) + '" y1="' + Y(r[0]) + '" y2="' + Y(r[0]) + '"><title>' + esc((k === 'ZA-diesel005' ? '0.05% S' : '0.005% S') + ': ' + nf(r[0], 3) + ' c/l, ' + hd(r[1]) + ' – ' + hd(r[2])) + '</title></line>'; });
        var last = D2[k][D2[k].length - 1]; ro.push((k === 'ZA-diesel005' ? '0.05% S ' : '0.005% S ') + nf(last[0], 3) + ' c/l in force ' + hd(last[1]) + ' – ' + hd(last[2])); c++;
      }
      return ['<svg class="chart" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="South African diesel regulated wholesale list prices, Gauteng, two grades">' + g + '</svg><p class="note">Regulated <b>wholesale</b> list prices (solid: 0.05% S; dashed: 0.005% S), Gauteng, c/l. Not pump prices: diesel retail is not regulated. Kept out of the retail comparisons. 0.005% S has no retained value for 5 Nov – 2 Dec 2025.</p>',
        'SA diesel wholesale, latest interval: ' + ro.join('; ') + '.'];
    });
  }

  var R = {V1: v1, V2: v2, V3: v3, V4: v4, V5: v5, V6: v6, SD: sd};
  function go() {
    writeState();
    var body = EX.querySelector('.body');
    EX.querySelector('.ctl').innerHTML = controls();
    wire();
    var runs = S.v === 'V2' ? [v2, v5] : [R[S.v]];
    Promise.all(runs.map(function (f) { return f(); })).then(function (res) {
      body.innerHTML = res.map(function (x) { return '<div>' + x[0] + '</div>'; }).join('');
      say(res.map(function (x) { return x[1]; }).join(' '));
      var a = document.getElementById('c-a'), b = document.getElementById('c-b');
      if (a) a.addEventListener('change', function () { S.a = +a.value; go(); });
      if (b) b.addEventListener('change', function () { S.b = +b.value; go(); });
      var na = document.getElementById('c-na'), nb = document.getElementById('c-nb');
      if (na) na.addEventListener('change', function () { S.na = +na.value; if (S.nb <= S.na) S.nb = -1; go(); });
      if (nb) nb.addEventListener('change', function () { S.nb = +nb.value; go(); });
    }).catch(fail);
  }

  EX.className = 'ex';
  EX.removeAttribute('aria-live');
  EX.innerHTML = '<p class="readout" id="ro" aria-live="polite"></p><div class="ctl"></div><div class="body"></div>';
  RO = document.getElementById('ro');
  fetch('data/meta.json', {cache: 'no-cache'}).then(function (r) { if (!r.ok) throw new Error('meta.json: HTTP ' + r.status); return r.json(); }).then(function (m) {
    if (m.vintage !== VINTAGE) { say('Incompatible file version: data ' + esc(m.vintage) + ', script ' + VINTAGE + '. Use the static tables.'); return; }
    M = m; readState(); go();
    var btn = document.getElementById('ex-open'); if (btn) btn.hidden = true;
  }).catch(fail);
})();
