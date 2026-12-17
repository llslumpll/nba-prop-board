/* Player chart (Dec 17): every game this season and last, minutes under each bar, back-from-absence markers,
   and a multi-select "without" filter (games where ALL picked teammates were out). Data: #pcdata on the page. */
(function () {
  var el = document.getElementById('pcdata'); if (!el) return;
  var D = JSON.parse(el.textContent), G = D.games || [], range = 'l15', wo = [];
  var GREEN = '#3dff8f', RED = '#ff3d57', GOLD = '#ffd23f', AXIS = '#b9adb0', GRID = 'rgba(255,255,255,0.07)', TXT = '#fff';
  var F = 'font-family="VT323, ui-monospace, monospace"';
  var name = {}; (D.mates || []).forEach(function (m) { name[m.id] = m.n; });
  function esc(x) { return String(x).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function fmt(v) { return (Math.round(v * 10) / 10).toString(); }
  function avg(a) { return a.length ? a.reduce(function (s, x) { return s + x; }, 0) / a.length : null; }
  function pool() {
    var g = G;
    if (range === 'season') g = G.filter(function (x) { return x.y === D.season; });
    else if (range === 'l15' && !wo.length) g = G.slice(-15);
    if (wo.length) g = g.filter(function (x) { return wo.every(function (q) { return x.out.indexOf(q) >= 0; }); });
    return g;
  }
  function svg(stat, g) {
    var ln = (D.lines[stat] || {}), line = ln.line, ref = line != null ? line : ln.proj;
    var slot = 34, padL = 34, padR = 10, padT = 22, padB = 40, h = 230;
    var w = Math.max(640, padL + padR + slot * g.length), pw = w - padL - padR, ph = h - padT - padB;
    var vals = g.map(function (x) { return x[stat]; }); if (line != null) vals.push(line);
    var ymax = Math.max(1, Math.max.apply(null, vals.concat([1])) * 1.18);
    function Y(v) { v = Math.max(0, Math.min(ymax, v)); return padT + ph - ph * v / ymax; }
    var gap = pw / Math.max(1, g.length), bw = Math.min(26, gap * 0.62), o = [];
    o.push('<svg viewBox="0 0 ' + w + ' ' + h + '" xmlns="http://www.w3.org/2000/svg" style="display:block;max-width:none;height:auto;width:' + (w > 640 ? (w * 1.3) + 'px' : '100%') + '">');
    [0, 0.5, 1].forEach(function (f) { var v = ymax * f, y = Y(v);
      o.push('<line x1="' + padL + '" y1="' + y + '" x2="' + (w - padR) + '" y2="' + y + '" stroke="' + GRID + '"/>');
      o.push('<text x="' + (padL - 5) + '" y="' + (y + 4) + '" text-anchor="end" font-size="13" fill="' + AXIS + '" ' + F + '>' + fmt(v) + '</text>'); });
    var a = avg(vals.slice(0, g.length));
    if (a != null) { var ay = Y(a); o.push('<line x1="' + padL + '" y1="' + ay + '" x2="' + (w - padR) + '" y2="' + ay + '" stroke="#fff" stroke-dasharray="2,4" opacity="0.7"/>'); }
    if (line != null) { var ly = Y(line); o.push('<line x1="' + padL + '" y1="' + ly + '" x2="' + (w - padR) + '" y2="' + ly + '" stroke="' + GOLD + '" stroke-width="1.5" stroke-dasharray="6,4"/>'); }
    g.forEach(function (x, i) {
      var cx = padL + gap * i + gap / 2, v = x[stat], top = Y(v), bh = Math.max(padT + ph - top, 1.5);
      var col = ref == null ? AXIS : v > ref ? GREEN : v < ref ? RED : AXIS;
      var tip = x.d + ' ' + (x.h ? 'vs ' : '@ ') + x.o + ': ' + v + ' in ' + x.m + ' min' + (x.miss ? ' (back after missing ' + x.miss + ' game' + (x.miss > 1 ? 's' : '') + (x.days ? ', ' + x.days + ' days' : '') + ')' : '') +
        (x.out.length ? ' | out: ' + x.out.map(function (q) { return name[q] || q; }).join(', ') : '');
      o.push('<g><title>' + esc(tip) + '</title><rect x="' + (cx - bw / 2) + '" y="' + top + '" width="' + bw + '" height="' + bh + '" fill="' + col + '" opacity="0.85"/></g>');
      o.push('<text x="' + cx + '" y="' + (top - 4) + '" text-anchor="middle" font-size="13" fill="' + TXT + '" ' + F + '>' + fmt(v) + '</text>');
      if (x.miss >= 2) {
        o.push('<text x="' + cx + '" y="' + (top - 17) + '" text-anchor="middle" font-size="12" fill="' + GOLD + '" ' + F + '>&#8617;' + x.miss + '</text>');
      }
      o.push('<text x="' + cx + '" y="' + (h - 22) + '" text-anchor="middle" font-size="12" fill="' + AXIS + '" ' + F + '>' + x.d + '</text>');
      o.push('<text x="' + cx + '" y="' + (h - 7) + '" text-anchor="middle" font-size="12" fill="' + (x.m < 20 ? RED : TXT) + '" ' + F + '>' + x.m + 'm</text>');
    });
    o.push('</svg>'); return o.join('');
  }
  function summary(stat, g) {
    var ln = (D.lines[stat] || {}), line = ln.line;
    if (!g.length) return '<p class="sub">No games ' + (wo.length ? 'with all of ' + esc(wo.map(function (q) { return name[q]; }).join(' + ')) + ' out' : '') + ' in this range.</p>';
    var a = avg(g.map(function (x) { return x[stat]; })), mn = avg(g.map(function (x) { return x.m; }));
    var s = '<b>' + g.length + '</b> game' + (g.length > 1 ? 's' : '') + ' &middot; avg <b>' + fmt(a) + '</b> &middot; <b>' + fmt(mn) + '</b> min';
    if (line != null) { var ov = g.filter(function (x) { return x[stat] > line; }).length; s += ' &middot; over ' + line + ' in <b>' + ov + ' of ' + g.length + '</b>'; }
    if (wo.length) {
      var base = range === 'season' ? G.filter(function (x) { return x.y === D.season; }) : G;
      var w = base.filter(function (x) { return wo.every(function (q) { return x.out.indexOf(q) < 0; }); });
      if (w.length) s += '<br>With ' + esc(wo.map(function (q) { return name[q]; }).join(' + ')) + ' playing: avg <b>' + fmt(avg(w.map(function (x) { return x[stat]; }))) + '</b> in ' + fmt(avg(w.map(function (x) { return x.m; }))) + ' min (' + w.length + ' games)';
    }
    var back = g.filter(function (x) { return x.miss >= 2; });
    if (back.length) s += '<br>&#8617; Back after missing 2+ games: ' + back.map(function (x) { return x.d + ' (missed ' + x.miss + (x.days ? ', ' + x.days + 'd' : '') + ': ' + x[stat] + ' in ' + x.m + 'm)'; }).join(' &middot; ');
    return '<p class="sub pcx-s">' + s + '</p>';
  }
  function draw() {
    var g = pool();
    document.querySelectorAll('.pcx').forEach(function (c) { c.innerHTML = svg(c.getAttribute('data-stat'), g); c.style.overflowX = 'auto'; c.scrollLeft = c.scrollWidth; });
    document.querySelectorAll('.pcx-sum').forEach(function (c) { c.innerHTML = summary(c.getAttribute('data-stat'), g); });
    document.querySelectorAll('.chart-panel h3').forEach(function (h) {
      h.textContent = (wo.length ? 'Without ' + wo.map(function (q) { return name[q]; }).join(' + ') + ': ' : '') +
        (range === 'l15' && !wo.length ? 'Last ' + g.length + ' games' : range === 'season' ? 'This season (' + g.length + ' games)' : (wo.length ? g.length + ' games' : 'This + last season (' + g.length + ' games)'));
    });
  }
  var ms = document.getElementById('pcx-mates');
  (D.mates || []).forEach(function (m) {
    var b = document.createElement('button'); b.textContent = m.n; b.title = m.m + ' min a game this season';
    b.onclick = function () { var i = wo.indexOf(m.id); if (i >= 0) wo.splice(i, 1); else wo.push(m.id); b.classList.toggle('on', i < 0); draw(); };
    ms.appendChild(b);
  });
  document.querySelectorAll('#pcx-ctl [data-r]').forEach(function (b) {
    b.onclick = function () { range = b.getAttribute('data-r'); document.querySelectorAll('#pcx-ctl [data-r]').forEach(function (x) { x.classList.toggle('on', x === b); }); draw(); };
  });
  document.querySelector('#pcx-ctl [data-clear]').onclick = function () { wo = []; ms.querySelectorAll('button').forEach(function (x) { x.classList.remove('on'); }); draw(); };
  document.querySelectorAll('.chart-panel .sub').forEach(function (p) { if (!p.classList.contains('pcx-s')) p.style.display = 'none'; });
  draw();
})();
