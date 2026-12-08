(function () {
  'use strict';

  const D = window.ATLAS;
  if (!D) return;
  const NODES = D.nodes;
  const LINKS = D.links;
  const N = NODES.length;
  const TYPE_COLOR = {};
  const TYPE_ORDER = D.types.map(function (t) { return t.key; });
  D.types.forEach(function (t) { TYPE_COLOR[t.key] = t.color; });

  const neighbors = new Array(N);
  const incident = new Array(N);
  for (let i = 0; i < N; i++) { neighbors[i] = []; incident[i] = []; }
  LINKS.forEach(function (l, i) {
    neighbors[l.s].push(l.t);
    neighbors[l.t].push(l.s);
    incident[l.s].push(i);
    incident[l.t].push(i);
  });

  const FOLDER = { '人物': 'persons', '机构': 'institutions', '地点': 'places',
    '作品': 'works', '出版物': 'publications', '术语': 'terms', '观念': 'concepts',
    '事件': 'events' };
  const CHAPTERS = D.chapters || [];

  const searchKey = NODES.map(function (n) {
    return (n.n + ' ' + (n.e || '')).toLowerCase();
  });

  const state = { type: null, q: '', sel: -1, hover: -1 };
  const view = { zoom: 1, tx: 0, ty: 0 };

  const base = document.getElementById('base');
  const overlay = document.getElementById('overlay');
  const bctx = base.getContext('2d');
  const octx = overlay.getContext('2d');
  let W = 0, H = 0, DPR = 1, FIT = 1, CX = 0, CY = 0;

  // ---------- glow sprites ----------
  const sprites = {};
  function sprite(type) {
    if (sprites[type]) return sprites[type];
    const s = 28;
    const c = document.createElement('canvas');
    c.width = c.height = s;
    const g = c.getContext('2d');
    const grd = g.createRadialGradient(s / 2, s / 2, 0, s / 2, s / 2, s / 2);
    const col = mix(TYPE_COLOR[type] || '#9fc2ea', '#ffffff', 0.55);
    grd.addColorStop(0, hexA(col, 0.26));
    grd.addColorStop(0.28, hexA(col, 0.12));
    grd.addColorStop(0.6, hexA(col, 0.035));
    grd.addColorStop(1, hexA(col, 0));
    g.fillStyle = grd;
    g.fillRect(0, 0, s, s);
    sprites[type] = c;
    return c;
  }
  function mix(a, b, t) {
    function rgb(h) {
      const v = parseInt(h.slice(1), 16);
      return [(v >> 16) & 255, (v >> 8) & 255, v & 255];
    }
    const x = rgb(a), y = rgb(b);
    return 'rgb(' + Math.round(x[0] + (y[0] - x[0]) * t) + ',' +
      Math.round(x[1] + (y[1] - x[1]) * t) + ',' +
      Math.round(x[2] + (y[2] - x[2]) * t) + ')';
  }

  function hexA(hex, a) {
    if (hex[0] !== '#') {
      const m = hex.match(/\d+/g);
      return 'rgba(' + m[0] + ',' + m[1] + ',' + m[2] + ',' + a + ')';
    }
    const v = parseInt(hex.slice(1), 16);
    return 'rgba(' + ((v >> 16) & 255) + ',' + ((v >> 8) & 255) + ',' + (v & 255) + ',' + a + ')';
  }

  // ---------- layout ----------
  function resize() {
    const rect = base.parentElement.getBoundingClientRect();
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    W = Math.max(1, Math.round(rect.width));
    H = Math.max(1, Math.round(rect.height));
    [base, overlay].forEach(function (c) {
      c.width = Math.round(W * DPR);
      c.height = Math.round(H * DPR);
    });
    FIT = Math.min(W, H) * 0.58;
    CX = W / 2;
    CY = H / 2;
    drawBase();
    drawOverlay();
  }

  function sx(n) { return CX + n.x * FIT * view.zoom + view.tx; }
  function sy(n) { return CY + n.y * FIT * view.zoom + view.ty; }

  // ---------- filtering ----------
  function measure() {
    const q = state.q;
    let count = 0;
    const vis = new Uint8Array(N);
    for (let i = 0; i < N; i++) {
      const n = NODES[i];
      let ok = (!state.type || n.t === state.type);
      if (ok && q) ok = searchKey[i].indexOf(q) >= 0;
      if (ok) { vis[i] = 1; count++; }
    }
    return { vis: vis, count: count };
  }

  // ---------- draw ----------
  let visCache = null;

  function drawBase() {
    const m = measure();
    visCache = m.vis;
    bctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    bctx.clearRect(0, 0, W, H);

    const bg = bctx.createRadialGradient(CX, CY, 0, CX, CY, Math.max(W, H) * 0.72);
    bg.addColorStop(0, '#071019');
    bg.addColorStop(0.55, '#050a11');
    bg.addColorStop(1, '#04070c');
    bctx.fillStyle = bg;
    bctx.fillRect(0, 0, W, H);

    const filtered = (state.type || state.q);
    const solid = new Path2D();
    const dashed = new Path2D();
    for (let i = 0; i < LINKS.length; i++) {
      const l = LINKS[i];
      const a = NODES[l.s], b = NODES[l.t];
      if (filtered && !(visCache[l.s] || visCache[l.t])) continue;
      const x1 = sx(a), y1 = sy(a), x2 = sx(b), y2 = sy(b);
      if ((x1 < -60 && x2 < -60) || (x1 > W + 60 && x2 > W + 60)) continue;
      if ((y1 < -60 && y2 < -60) || (y1 > H + 60 && y2 > H + 60)) continue;
      const p = l.k === 1 ? solid : dashed;
      p.moveTo(x1, y1);
      p.lineTo(x2, y2);
    }

    bctx.lineWidth = 0.55;
    bctx.strokeStyle = 'rgba(126, 166, 216, 0.30)';
    bctx.stroke(solid);
    bctx.save();
    bctx.setLineDash([2, 3]);
    bctx.lineWidth = 0.5;
    bctx.strokeStyle = 'rgba(108, 148, 202, 0.17)';
    bctx.stroke(dashed);
    bctx.restore();

    // nodes
    const size = 1.5;
    for (let i = 0; i < N; i++) {
      if (filtered && !visCache[i]) continue;
      const n = NODES[i];
      const x = sx(n), y = sy(n);
      if (x < -14 || x > W + 14 || y < -14 || y > H + 14) continue;
      const r = n.d >= 24 ? size * 1.55 : (n.d >= 8 ? size * 1.22 : size);
      bctx.globalAlpha = 0.85;
      bctx.drawImage(sprite(n.t), x - r * 2.7, y - r * 2.7, r * 5.4, r * 5.4);
      bctx.globalAlpha = 1;
      bctx.fillStyle = '#f4f9ff';
      bctx.beginPath();
      bctx.arc(x, y, Math.max(0.7, r * 0.58), 0, 6.2832);
      bctx.fill();
    }
    bctx.globalAlpha = 1;
  }

  function drawOverlay() {
    octx.setTransform(DPR, 0, 0, DPR, 0, 0);
    octx.clearRect(0, 0, W, H);
    const focus = state.hover >= 0 ? state.hover : state.sel;
    if (focus < 0) return;
    const n = NODES[focus];
    const x = sx(n), y = sy(n);

    const ids = incident[focus];
    const path = new Path2D();
    for (let k = 0; k < ids.length; k++) {
      const l = LINKS[ids[k]];
      const other = NODES[l.s === focus ? l.t : l.s];
      const ox = sx(other), oy = sy(other);
      octx.globalAlpha = 0.55;
      octx.strokeStyle = 'rgba(226, 240, 255, 0.9)';
      octx.lineWidth = l.k === 1 ? 1.5 : 1.1;
      octx.save();
      octx.setLineDash(l.k === 1 ? [] : [3, 3]);
      octx.beginPath();
      octx.moveTo(x, y);
      octx.lineTo(ox, oy);
      octx.stroke();
      octx.restore();
      octx.globalAlpha = 1;
      octx.fillStyle = hexA(TYPE_COLOR[other.t] || '#9fc2ea', 0.95);
      octx.beginPath();
      octx.arc(ox, oy, 2.2, 0, 6.2832);
      octx.fill();
    }
    octx.globalAlpha = 1;
    octx.strokeStyle = 'rgba(240, 248, 255, 0.95)';
    octx.lineWidth = 1.4;
    octx.beginPath();
    octx.arc(x, y, 4.2, 0, 6.2832);
    octx.stroke();
    octx.fillStyle = '#ffffff';
    octx.beginPath();
    octx.arc(x, y, 2.1, 0, 6.2832);
    octx.fill();
  }

  // ---------- hit test ----------
  function hit(px, py) {
    let best = -1, bestD = 81;
    for (let i = 0; i < N; i++) {
      if (visCache && !visCache[i]) continue;
      const n = NODES[i];
      const dx = sx(n) - px, dy = sy(n) - py;
      const d = dx * dx + dy * dy;
      if (d < bestD) { bestD = d; best = i; }
    }
    return best;
  }

  // ---------- sidebar ----------
  const typeList = document.getElementById('types');
  function renderTypes() {
    const frag = document.createDocumentFragment();
    const rows = [{ key: null, label: '全部', count: N }].concat(D.types);
    rows.forEach(function (t) {
      const li = document.createElement('li');
      li.dataset.key = t.key === null ? '' : t.key;
      if (t.key === null) li.classList.add('ring');
      if (state.type === t.key) li.classList.add('on');
      const dot = document.createElement('span');
      dot.className = 'dot';
      if (t.key) dot.style.background = t.color;
      const name = document.createElement('span');
      name.className = 'name';
      name.textContent = t.key === null ? '全部' : t.key;
      const num = document.createElement('span');
      num.className = 'num';
      num.textContent = t.count.toLocaleString('en-US');
      li.append(dot, name, num);
      li.addEventListener('click', function () {
        state.type = t.key;
        state.sel = -1;
        renderTypes();
        updateCard();
        drawBase();
        drawOverlay();
      });
      frag.appendChild(li);
    });
    typeList.replaceChildren(frag);
  }

  function updateSummary() {
    const m = state.type || state.q ? measure() : { count: N };
    const base = '全部类型：' + N.toLocaleString('en-US') + ' 个节点，' +
      LINKS.length.toLocaleString('en-US') + ' 条关系。';
    const el = document.getElementById('summary');
    if (state.type || state.q) {
      el.textContent = base + ' 当前筛选命中 ' + m.count.toLocaleString('en-US') + ' 个。';
    } else {
      el.textContent = base;
    }
  }

  // ---------- detail card ----------
  const card = document.getElementById('card');
  function updateCard() {
    if (state.sel < 0) { card.hidden = true; return; }
    const n = NODES[state.sel];
    card.hidden = false;
    document.getElementById('card-dot').style.background = TYPE_COLOR[n.t] || '#9fc2ea';
    document.getElementById('card-name').textContent = n.n;
    document.getElementById('card-en').textContent = n.e || '';
    const chapter = CHAPTERS[n.ch] || '';
    const where = chapter ? (chapter + (n.pg ? ' · p.' + n.pg : '')) : ('p.' + (n.pg || '—'));
    document.getElementById('card-meta').textContent =
      n.t + ' · ' + where + ' · ' + n.d + ' 条关系';
    const q = document.getElementById('card-quote');
    q.textContent = n.q ? '“' + n.q + '”' : '（本条暂无可回访原句，详见九列证据表）';

    const rels = incident[state.sel].map(function (id) {
      const l = LINKS[id];
      const other = NODES[l.s === state.sel ? l.t : l.s];
      return { l: l, o: other };
    }).sort(function (a, b) { return (a.l.k - b.l.k) || (b.o.d - a.o.d); });

    const box = document.getElementById('card-rels');
    box.replaceChildren();
    const head = document.createElement('h4');
    head.textContent = '关系（' + rels.length + '）';
    box.appendChild(head);
    rels.slice(0, 8).forEach(function (r) {
      const a = document.createElement('a');
      a.href = '#';
      const i = document.createElement('i');
      i.textContent = r.l.p;
      a.appendChild(i);
      a.appendChild(document.createTextNode(r.o.n));
      a.addEventListener('click', function (ev) {
        ev.preventDefault();
        select(NODES.indexOf(r.o), true);
      });
      box.appendChild(a);
    });
    // 部署在 GitHub Pages 时 .md 会以原始文本返回，指向仓库 blob 页才能真正渲染
    const rel = '03-knowledge/units/' + (FOLDER[n.t] || 'terms') + '/' + n.id + '.md';
    document.getElementById('card-link').href =
      /\.github\.io$/.test(location.hostname) && location.pathname.split('/').filter(Boolean)[0]
        ? 'https://github.com/' + location.hostname.replace(/\.github\.io$/, '') + '/' +
          location.pathname.split('/').filter(Boolean)[0] + '/blob/main/' + rel
        : rel;
  }

  function select(i, center) {
    state.sel = i;
    if (center && i >= 0) {
      const n = NODES[i];
      view.tx = -n.x * FIT * view.zoom;
      view.ty = -n.y * FIT * view.zoom;
      drawBase();
    }
    updateCard();
    drawOverlay();
  }

  // ---------- events ----------
  const tip = document.getElementById('tip');
  let dragging = false, moved = false, lastX = 0, lastY = 0;

  base.addEventListener('mousemove', function (e) {
    const rect = base.getBoundingClientRect();
    const px = e.clientX - rect.left, py = e.clientY - rect.top;
    if (dragging) {
      view.tx += e.clientX - lastX;
      view.ty += e.clientY - lastY;
      lastX = e.clientX;
      lastY = e.clientY;
      moved = true;
      drawBase();
      drawOverlay();
      return;
    }
    const id = hit(px, py);
    if (id !== state.hover) {
      state.hover = id;
      drawOverlay();
      base.style.cursor = id >= 0 ? 'pointer' : 'grab';
    }
    if (id >= 0) {
      const n = NODES[id];
      tip.hidden = false;
      tip.innerHTML = '';
      tip.appendChild(document.createTextNode(n.n));
      const i = document.createElement('i');
      i.textContent = n.t;
      tip.appendChild(i);
      tip.style.left = (e.clientX + 12) + 'px';
      tip.style.top = (e.clientY + 14) + 'px';
    } else {
      tip.hidden = true;
    }
  });

  base.addEventListener('mouseleave', function () {
    state.hover = -1;
    tip.hidden = true;
    drawOverlay();
  });

  base.addEventListener('mousedown', function (e) {
    dragging = true; moved = false;
    lastX = e.clientX; lastY = e.clientY;
    base.style.cursor = 'grabbing';
  });

  window.addEventListener('mouseup', function (e) {
    if (!dragging) return;
    dragging = false;
    base.style.cursor = 'grab';
    if (!moved) {
      const rect = base.getBoundingClientRect();
      const id = hit(e.clientX - rect.left, e.clientY - rect.top);
      select(id, false);
    }
  });

  base.addEventListener('wheel', function (e) {
    e.preventDefault();
    const rect = base.getBoundingClientRect();
    const px = e.clientX - rect.left, py = e.clientY - rect.top;
    const wx = (px - CX - view.tx) / (FIT * view.zoom);
    const wy = (py - CY - view.ty) / (FIT * view.zoom);
    const factor = e.deltaY < 0 ? 1.12 : 1 / 1.12;
    view.zoom = Math.min(9, Math.max(0.35, view.zoom * factor));
    view.tx = px - CX - wx * FIT * view.zoom;
    view.ty = py - CY - wy * FIT * view.zoom;
    drawBase();
    drawOverlay();
  }, { passive: false });

  base.addEventListener('dblclick', function () { resetView(); });

  document.querySelectorAll('[data-zoom]').forEach(function (b) {
    b.addEventListener('click', function () {
      const kind = b.dataset.zoom;
      if (kind === 'reset') return resetView();
      const factor = kind === 'in' ? 1.22 : 1 / 1.22;
      view.zoom = Math.min(9, Math.max(0.35, view.zoom * factor));
      drawBase();
      drawOverlay();
    });
  });

  function resetView() {
    view.zoom = 1; view.tx = 0; view.ty = 0;
    drawBase();
    drawOverlay();
  }

  const input = document.getElementById('q');
  let timer = null;
  input.addEventListener('input', function () {
    clearTimeout(timer);
    timer = setTimeout(function () {
      state.q = input.value.trim().toLowerCase();
      state.sel = -1;
      updateCard();
      updateSummary();
      drawBase();
      drawOverlay();
    }, 120);
  });
  input.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter') return;
    const q = input.value.trim().toLowerCase();
    if (!q) return;
    for (let i = 0; i < N; i++) {
      if (searchKey[i].indexOf(q) >= 0 && (!state.type || NODES[i].t === state.type)) {
        select(i, true);
        break;
      }
    }
  });

  document.getElementById('clear').addEventListener('click', function () {
    state.type = null; state.q = ''; state.sel = -1;
    input.value = '';
    renderTypes();
    updateSummary();
    updateCard();
    resetView();
  });

  document.getElementById('card-close').addEventListener('click', function () {
    select(-1, false);
  });

  window.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') select(-1, false);
  });

  window.addEventListener('resize', resize);

  // ---------- boot ----------
  document.getElementById('stat-nodes').textContent = N.toLocaleString('en-US');
  document.getElementById('stat-links').textContent = LINKS.length.toLocaleString('en-US');
  document.getElementById('stat-types').textContent = String(D.types.length);
  renderTypes();
  updateSummary();
  resize();
  setTimeout(function () {
    const h = document.getElementById('hint');
    if (h) h.style.opacity = '0';
  }, 7000);
})();
