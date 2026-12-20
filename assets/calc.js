/* StackFee Pricing Radar — shared helpers for the 9 calculator pages.
   Pure functions are also loaded by the quickjs test suite (no DOM needed). */
(function () {
  'use strict';

  var SR = {};

  /* ---------- formatting ---------- */
  SR.escapeHtml = function (s) {
    return String(s === null || s === undefined ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  };
  SR.commas = function (intStr) {
    return String(intStr).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  };
  SR.fmtInt = function (n) {
    if (n === null || n === undefined || !isFinite(n)) return '—';
    var neg = n < 0; n = Math.abs(Math.round(n));
    return (neg ? '-' : '') + SR.commas(String(n));
  };
  SR.trimZeros = function (s) {
    if (s.indexOf('.') < 0) return s;
    return s.replace(/0+$/, '').replace(/\.$/, '');
  };
  SR.fmtNum = function (n, digits) {
    if (n === null || n === undefined || !isFinite(n)) return '—';
    digits = (digits === undefined) ? 2 : digits;
    var neg = n < 0; n = Math.abs(n);
    var out = n.toFixed(digits);
    var p = out.split('.');
    p[0] = SR.commas(p[0]);
    return (neg ? '-' : '') + p.join('.');
  };
  /* USD money: under $1 keeps up to 4 decimals; otherwise 2 decimals with commas. */
  SR.fmtUSD = function (v) {
    if (v === null || v === undefined || !isFinite(v)) return '—';
    var neg = v < 0; v = Math.abs(v);
    var out;
    if (v === 0) {
      out = '0.00';
    } else if (v < 1) {
      out = SR.trimZeros(v.toFixed(4));
      var parts = out.split('.');
      if (parts.length < 2 || parts[1].length < 2) out = v.toFixed(2);
    } else {
      out = v.toFixed(2);
    }
    var p = out.split('.');
    p[0] = SR.commas(p[0]);
    return (neg ? '-' : '') + '$' + p.join('.');
  };
  SR.fmtEUR = function (v) {
    if (v === null || v === undefined || !isFinite(v)) return '—';
    var neg = v < 0; v = Math.abs(v);
    var out = v < 1 ? SR.trimZeros(v.toFixed(4)) : v.toFixed(2);
    var p = out.split('.');
    p[0] = SR.commas(p[0]);
    return (neg ? '-' : '') + '€' + p.join('.');
  };
  SR.fmtCompact = function (n) {
    if (n === null || n === undefined || !isFinite(n)) return '—';
    var neg = n < 0; n = Math.abs(n);
    var out;
    if (n >= 1000000000) out = SR.trimZeros((n / 1000000000).toFixed(n >= 10000000000 ? 0 : 1)) + 'B';
    else if (n >= 1000000) out = SR.trimZeros((n / 1000000).toFixed(n >= 10000000 ? 0 : 1)) + 'M';
    else if (n >= 1000) out = SR.trimZeros((n / 1000).toFixed(n >= 100000 ? 0 : (n >= 10000 ? 0 : 1))) + 'K';
    else out = String(Math.round(n));
    return (neg ? '-' : '') + out;
  };
  SR.fmtAxisUSD = function (v) {
    if (v === null || v === undefined || !isFinite(v)) return '—';
    var neg = v < 0; v = Math.abs(v);
    var out;
    if (v >= 1000000) out = SR.trimZeros((v / 1000000).toFixed(v >= 10000000 ? 0 : 1)) + 'M';
    else if (v >= 1000) out = SR.trimZeros((v / 1000).toFixed(v >= 10000 ? 0 : 1)) + 'K';
    else if (v >= 10) out = String(Math.round(v));
    else if (v >= 1) out = SR.trimZeros(v.toFixed(1));
    else out = SR.trimZeros(v.toFixed(2));
    return (neg ? '-$' : '$') + out;
  };
  SR.fmtPct = function (ratio, digits) {
    if (ratio === null || ratio === undefined || !isFinite(ratio)) return '—';
    digits = (digits === undefined) ? 1 : digits;
    return (ratio * 100).toFixed(digits) + '%';
  };
  SR.fmtDate = function (iso) {
    if (!iso) return '—';
    var months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    var d = String(iso).slice(0, 10).split('-');
    if (d.length !== 3) return String(iso);
    return months[Number(d[1]) - 1] + ' ' + Number(d[2]) + ', ' + d[0];
  };
  SR.fmtDateTimeUTC = function (iso) {
    if (!iso) return '—';
    var s = String(iso);
    var day = SR.fmtDate(s);
    var m = s.match(/T(\d{2}:\d{2})/);
    return day + (m ? ' · ' + m[1] + ' UTC' : '');
  };
  SR.clamp = function (v, min, max, fallback) {
    var n = Number(v);
    if (!isFinite(n)) n = (fallback === undefined ? min : fallback);
    if (min !== undefined && n < min) n = min;
    if (max !== undefined && n > max) n = max;
    return n;
  };

  /* ---------- pricing data helpers ---------- */
  SR.extract = function (raw, ids) {
    var map = {};
    (raw && raw.platforms ? raw.platforms : []).forEach(function (p) {
      if (ids.indexOf(p.id) >= 0) map[p.id] = p;
    });
    return {
      verified_date: raw ? raw.verified_date : null,
      last_checked_utc: raw ? raw.last_checked_utc : null,
      fx: (raw && raw.fx) ? raw.fx : { eur_usd: 1 },
      platforms: map
    };
  };

  /* Cheapest published ladder row that covers `units`.
     billing: 'monthly' | 'annual'. fxRate converts the ladder's currency to USD
     (pass 1 for USD ladders, fx.eur_usd for n8n's EUR ladder). */
  SR.pickPlan = function (ladder, units, billing, fxRate) {
    units = Number(units);
    if (!isFinite(units) || units < 0) units = 0;
    billing = (billing === 'annual') ? 'annual' : 'monthly';
    var rate = (Number(fxRate) > 0) ? Number(fxRate) : 1;
    var best = null, next = null;
    (ladder || []).forEach(function (t) {
      if (t.self_hosted_only) return;
      var mo = Number(t.monthly);
      if (!isFinite(mo)) return;
      var an = (t.annual === null || t.annual === undefined) ? null : Number(t.annual);
      if (an !== null && !isFinite(an)) an = null;
      if (Number(t.ops) < units) return;
      var price = (billing === 'annual' && an !== null) ? an : mo;
      if (best === null || price < best.price || (price === best.price && Number(t.ops) < best.ops)) {
        best = {
          plan: t.plan, ops: Number(t.ops), price: price, monthly: mo, annual: an,
          usedMonthlyFallback: (billing === 'annual' && an === null)
        };
      }
    });
    if (best === null) return { found: false, units: units, billing: billing };
    (ladder || []).forEach(function (t) {
      if (t.self_hosted_only) return;
      var mo = Number(t.monthly);
      if (!isFinite(mo)) return;
      if (Number(t.ops) <= best.ops) return;
      var an = (t.annual === null || t.annual === undefined) ? null : Number(t.annual);
      if (an !== null && !isFinite(an)) an = null;
      var price = (billing === 'annual' && an !== null) ? an : mo;
      if (next === null || Number(t.ops) < next.ops || (Number(t.ops) === next.ops && price < next.price)) {
        next = { plan: t.plan, ops: Number(t.ops), price: price };
      }
    });
    best.found = true;
    best.units = units;
    best.billing = billing;
    best.fxRate = rate;
    best.usd = best.price * rate;
    best.next = next;
    return best;
  };

  /* All token-priced models flattened, optionally filtered by platform ids. */
  SR.allModels = function (data, ids) {
    var out = [];
    var map = (data && data.platforms) ? data.platforms : data;
    (ids || Object.keys(map)).forEach(function (id) {
      var p = map[id];
      if (!p) return;
      (p.models || []).forEach(function (m) {
        out.push({
          platformId: id, platformName: p.name, id: m.id, name: m.name, role: m.role || '',
          input: m.input, output: m.output,
          cached: (m.cached_input === undefined ? null : m.cached_input),
          context: m.context || '', notes: m.notes || '', raw: m, platform: p
        });
      });
    });
    return out;
  };

  SR.modelCost = function (m, inM, outM) { return inM * m.input + outM * m.output; };

  /* ---------- SVG line chart (returns HTML string) ---------- */
  SR.lineChart = function (cfg) {
    var series = cfg.series || [];
    var labels = cfg.xLabels || [];
    var n = labels.length || (series[0] ? series[0].values.length : 0);
    if (!n || !series.length) return '';
    var all = [];
    series.forEach(function (s) {
      (s.values || []).forEach(function (v) { if (isFinite(v)) all.push(v); });
    });
    if (!all.length) return '';
    var yMin = Math.min.apply(null, all.concat([0]));
    var yMax = Math.max.apply(null, all.concat([0]));
    if (yMax === yMin) yMax = yMin + 1;
    var span = yMax - yMin;
    yMax += span * 0.07;
    if (yMin < 0) yMin -= span * 0.07;
    var W = 640, H = 230, L = 56, R = 16, T = 14, B = 28;
    var pw = W - L - R, ph = H - T - B;
    function X(i) { return L + (n <= 1 ? 0 : (i / (n - 1)) * pw); }
    function Y(v) { return T + (1 - (v - yMin) / (yMax - yMin)) * ph; }
    var fmt = cfg.yFormat || SR.fmtAxisUSD;
    var svg = '<svg class="line-chart" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + SR.escapeHtml(cfg.ariaLabel || 'Line chart') + '">';
    for (var g = 0; g <= 4; g++) {
      var gv = yMin + (yMax - yMin) * g / 4;
      var gy = Y(gv);
      svg += '<line class="grid-line" x1="' + L + '" y1="' + gy.toFixed(1) + '" x2="' + (W - R) + '" y2="' + gy.toFixed(1) + '"></line>';
      svg += '<text x="' + (L - 6) + '" y="' + (gy + 3).toFixed(1) + '" text-anchor="end">' + SR.escapeHtml(fmt(gv)) + '</text>';
    }
    var zero = Math.max(yMin, Math.min(0, yMax));
    svg += '<line class="axis-line" x1="' + L + '" y1="' + Y(zero).toFixed(1) + '" x2="' + (W - R) + '" y2="' + Y(zero).toFixed(1) + '"></line>';
    var step = Math.max(1, Math.ceil(n / 6));
    for (var i = 0; i < n; i += step) {
      svg += '<text x="' + X(i).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle">' + SR.escapeHtml(labels[i] || '') + '</text>';
    }
    if ((n - 1) % step !== 0) {
      svg += '<text x="' + X(n - 1).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="end">' + SR.escapeHtml(labels[n - 1] || '') + '</text>';
    }
    series.forEach(function (s) {
      var pts = (s.values || []).map(function (v, j) { return X(j).toFixed(1) + ',' + Y(v).toFixed(1); }).join(' ');
      svg += '<polyline class="series-line" style="stroke:' + s.color + '" points="' + pts + '"></polyline>';
      var li = (s.values || []).length - 1;
      if (li >= 0) svg += '<circle class="series-dot" cx="' + X(li).toFixed(1) + '" cy="' + Y(s.values[li]).toFixed(1) + '" r="4.5" style="fill:' + s.color + '"></circle>';
    });
    svg += '</svg>';
    var legend = '<div class="legend line-chart-legend">' + series.map(function (s) {
      return '<span><i style="background:' + s.color + '"></i>' + SR.escapeHtml(s.name) + '</span>';
    }).join('') + '</div>';
    return svg + legend;
  };

  if (typeof window !== 'undefined') window.SR = SR;
  if (typeof document === 'undefined') return;

  /* ============================================================
     DOM helpers (browser only)
     ============================================================ */
  SR.$ = function (id) { return document.getElementById(id); };

  SR.saveState = function (key, state) {
    try { window.localStorage.setItem(key, JSON.stringify(state)); } catch (e) { /* ignore */ }
  };
  SR.loadState = function (key) {
    try {
      var raw = window.localStorage.getItem(key);
      if (!raw) return null;
      var s = JSON.parse(raw);
      return (s && typeof s === 'object') ? s : null;
    } catch (e) { return null; }
  };
  SR.clearState = function (key) {
    try { window.localStorage.removeItem(key); } catch (e) { /* ignore */ }
  };

  SR.paintRange = function (range) {
    if (!range) return;
    var mn = Number(range.min), mx = Number(range.max), v = Number(range.value);
    var p = mx > mn ? ((v - mn) / (mx - mn)) * 100 : 0;
    range.style.setProperty('--p', p.toFixed(1) + '%');
  };

  /* Wire number + range pairs to state. Returns { sync, load, set }. */
  SR.wire = function (state, specs, onChange, storageKey) {
    function clampFor(spec, raw) {
      var n = Number(raw);
      if (!isFinite(n)) n = spec.def;
      if (spec.int) n = Math.round(n);
      if (spec.min !== undefined && n < spec.min) n = spec.min;
      if (spec.max !== undefined && n > spec.max) n = spec.max;
      return n;
    }
    var items = specs.map(function (spec) {
      return {
        spec: spec,
        num: spec.num ? document.getElementById(spec.num) : null,
        range: spec.range ? document.getElementById(spec.range) : null
      };
    });
    function niceRound(v) {
      if (!(v > 0)) return 0;
      var p = Math.pow(10, Math.floor(Math.log(v) / Math.LN10) - 1);
      return Math.max(1, Math.round(v / p) * p);
    }
    function setRangeVal(spec, range, v) {
      if (!range) return;
      if (spec.log) {
        var lo = Math.max(1, spec.min), hi = spec.max;
        var r = (v > lo && hi > lo) ? 100 * Math.log(v / lo) / Math.log(hi / lo) : 0;
        range.value = Math.min(100, Math.max(0, r));
      } else {
        var mn = Number(range.min), mx = Number(range.max);
        range.value = Math.min(mx, Math.max(mn, v));
      }
      SR.paintRange(range);
    }
    function sync() {
      items.forEach(function (it) {
        var v = state[it.spec.key];
        if (it.num) it.num.value = v;
        if (it.range) setRangeVal(it.spec, it.range, v);
      });
    }
    function commit(spec, v, from) {
      state[spec.key] = v;
      items.forEach(function (it) {
        if (it.spec.key !== spec.key) return;
        if (from !== 'num' && it.num) it.num.value = v;
        if (it.range) setRangeVal(it.spec, it.range, v);
      });
      if (storageKey) SR.saveState(storageKey, state);
      onChange();
    }
    items.forEach(function (it) {
      var spec = it.spec;
      if (it.num) {
        it.num.addEventListener('input', function () {
          var raw = it.num.value;
          if (raw === '' || raw === '-' || raw === '.') return;
          var v = clampFor(spec, raw);
          state[spec.key] = v;
          if (it.range) setRangeVal(spec, it.range, v);
          if (storageKey) SR.saveState(storageKey, state);
          onChange();
        });
        it.num.addEventListener('blur', function () {
          var v = clampFor(spec, it.num.value);
          it.num.value = v;
          commit(spec, v, 'num');
        });
      }
      if (it.range) {
        it.range.addEventListener('input', function () {
          if (spec.log) {
            var lo = Math.max(1, spec.min);
            var rv = Number(it.range.value);
            if (spec.min === 0 && rv <= 0.5) { commit(spec, 0, 'range'); return; }
            var raw = lo * Math.pow(spec.max / lo, rv / 100);
            var nv = niceRound(raw);
            if (spec.max && nv > spec.max) nv = spec.max;
            commit(spec, clampFor(spec, nv), 'range');
          } else {
            commit(spec, clampFor(spec, it.range.value), 'range');
          }
        });
      }
    });
    return {
      sync: sync,
      load: function () {
        if (!storageKey) return;
        var saved = SR.loadState(storageKey);
        if (!saved) return;
        items.forEach(function (it) {
          if (saved[it.spec.key] !== undefined && saved[it.spec.key] !== null) {
            state[it.spec.key] = clampFor(it.spec, saved[it.spec.key]);
          }
        });
      },
      set: function (key, v) {
        for (var i = 0; i < items.length; i++) {
          if (items[i].spec.key === key) { commit(items[i].spec, clampFor(items[i].spec, v), 'api'); return; }
        }
      },
      clampFor: function (key, v) {
        for (var i = 0; i < items.length; i++) {
          if (items[i].spec.key === key) return clampFor(items[i].spec, v);
        }
        return Number(v) || 0;
      }
    };
  };

  SR.setSeg = function (attr, value) {
    Array.prototype.forEach.call(document.querySelectorAll('[data-' + attr + ']'), function (btn) {
      var on = btn.getAttribute('data-' + attr) === String(value);
      btn.classList.toggle('is-on', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  };
  SR.bindSeg = function (attr, onPick) {
    Array.prototype.forEach.call(document.querySelectorAll('[data-' + attr + ']'), function (btn) {
      btn.addEventListener('click', function () { onPick(btn.getAttribute('data-' + attr)); });
    });
  };
  SR.bindChips = function (attr, onPick) {
    Array.prototype.forEach.call(document.querySelectorAll('[data-' + attr + ']'), function (btn) {
      btn.addEventListener('click', function () { onPick(btn.getAttribute('data-' + attr)); });
    });
  };

  /* Load live data/pricing.json, falling back to the inline JSON on the page. */
  SR.loadPricing = function (ids) {
    function fallback() {
      var el = document.getElementById('pricingFallback');
      if (!el) throw new Error('no inline fallback data');
      return { data: SR.extract(JSON.parse(el.textContent), ids), live: false };
    }
    if (typeof fetch !== 'function') {
      try { return Promise.resolve(fallback()); } catch (e) { return Promise.resolve({ data: null, live: false, error: e }); }
    }
    return fetch('data/pricing.json', { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (raw) { return { data: SR.extract(raw, ids), live: true }; })
      .catch(function (err) {
        try { var f = fallback(); f.error = err; return f; }
        catch (e2) { return { data: null, live: false, error: e2 }; }
      });
  };

  SR.setDataBadge = function (res) {
    var el = document.getElementById('dataSource');
    if (!el || !res || !res.data) return;
    var day = SR.fmtDate(res.data.verified_date);
    if (res.live) {
      el.textContent = 'Live rates from data/pricing.json · verified ' + day;
    } else {
      el.textContent = 'Offline fallback rates · verified ' + day;
      el.classList.add('is-warn');
    }
  };

  SR.curveLabels = function () {
    var out = [];
    for (var i = 1; i <= 12; i++) out.push('M' + i);
    return out;
  };
})();
