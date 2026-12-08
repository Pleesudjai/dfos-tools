/* viewer3d.js, the generic DFOS 3D viewer of the dfos-digital-twin skill (built by scripts/dfos_viewer3d.py).
 *
 * Reads window.MANIFEST (slabs, segment table, record list) and loads one record file at a time through a script tag,
 * data/rec_NNN.js calling DFOS_REC(id, {files}), so the page works from a double click with no server.
 * World frame, X and Y in plan (m), Z up, depth drawn with an exaggeration factor. Placement goes through
 * StrainCore.mapPath, the same linear map as the DuckDB macro sensor_point. Syntax check with node --check after edits.
 */
(function () {
  'use strict';
  const M = window.MANIFEST, SC = window.StrainCore, T = window.THREE;
  const $ = id => document.getElementById(id);
  const cache = {}, waiting = {};
  window.DFOS_REC = function (id, obj) { cache[id] = obj; (waiting[id] || []).forEach(f => f(obj)); delete waiting[id]; };
  function loadRec(id) {
    if (cache[id]) return Promise.resolve(cache[id]);
    return new Promise((res, rej) => {
      (waiting[id] = waiting[id] || []).push(res);
      if (waiting[id].length > 1) return;
      const s = document.createElement('script');
      s.src = 'data/' + id + '.js';
      s.onerror = () => rej(new Error('could not load data/' + id + '.js'));
      document.body.appendChild(s);
    });
  }

  // ---------------------------------------------------------------- state
  const S = { test: 0, step: 0, values: 'clean', version: M.versions[0], dir: 'all', face: 'both', hscale: 40, clim: 50,
              climAuto: true, zx: 10, flipb: false, slab: true, path: true, lbl: true, node: true, nlbl: true, grid: true, drag: 'rotate', chartCable: null, hover: null };
  const hasClean = !!M.clean;
  if (!hasClean) S.values = 'raw';

  // ---------------------------------------------------------------- extent
  let xmin = Infinity, xmax = -Infinity, ymin = Infinity, ymax = -Infinity, tmax = 0;
  M.slabs.forEach(sl => { sl.outline.forEach(([x, y]) => { xmin = Math.min(xmin, x); xmax = Math.max(xmax, x); ymin = Math.min(ymin, y); ymax = Math.max(ymax, y); }); tmax = Math.max(tmax, sl.thickness); });
  const span = Math.max(xmax - xmin, ymax - ymin, 1), cx = (xmin + xmax) / 2, cy = (ymin + ymax) / 2;

  // ---------------------------------------------------------------- scene
  const host = $('c3d');
  const renderer = new T.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(window.devicePixelRatio || 1);
  renderer.setClearColor(0xffffff, 1);
  host.appendChild(renderer.domElement);
  const lblR = new T.CSS2DRenderer();
  lblR.domElement.style.position = 'absolute'; lblR.domElement.style.top = '0'; lblR.domElement.style.zIndex = '1';
  lblR.domElement.style.pointerEvents = 'none';
  $('labels').appendChild(lblR.domElement);
  const scene = new T.Scene();
  scene.background = new T.Color(0xffffff);
  const camera = new T.PerspectiveCamera(40, 1, span / 500, span * 50);
  camera.up.set(0, 0, 1);
  const controls = new T.OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  scene.add(new T.AmbientLight(0xffffff, 0.9));
  const groups = { slab: new T.Group(), grid: new T.Group(), path: new T.Group(), node: new T.Group(), nlbl: new T.Group(),
                   strain: new T.Group(), lbl: new T.Group() };
  Object.values(groups).forEach(g => scene.add(g));

  function resize() {
    const w = host.clientWidth, h = host.clientHeight;
    renderer.setSize(w, h); lblR.setSize(w, h);
    camera.aspect = w / Math.max(h, 1); camera.updateProjectionMatrix();
  }
  window.addEventListener('resize', resize);

  function view(kind) {
    const zc = tmax * S.zx / 2, d = span * 1.25;
    controls.target.set(cx, cy, zc);
    if (kind === 'plan') camera.position.set(cx, cy - 0.001, zc + d * 1.2);
    else if (kind === 'x') camera.position.set(cx, cy - d * 1.3, zc + d * 0.05);
    else if (kind === 'y') camera.position.set(cx - d * 1.3, cy, zc + d * 0.05);
    else camera.position.set(cx - d * 0.55, cy - d * 0.95, zc + d * 0.65);
    controls.update();
  }

  function label(text, x, y, z, cls) {
    const el = document.createElement('div');
    el.className = 'lbl' + (cls ? ' ' + cls : '');
    el.textContent = text;
    const o = new T.CSS2DObject(el); o.position.set(x, y, z);
    return o;
  }
  function clear(g) {
    while (g.children.length) {
      const o = g.children.pop();
      if (o.geometry) o.geometry.dispose();
      if (o.material) o.material.dispose();
      if (o.element && o.element.parentNode) o.element.parentNode.removeChild(o.element);
    }
  }

  // ---------------------------------------------------------------- slab and fiber path
  function drawSlab() {
    clear(groups.slab);
    M.slabs.forEach(sl => {
      const shape = new T.Shape(sl.outline.map(([x, y]) => new T.Vector2(x, y)));
      const geo = new T.ExtrudeGeometry(shape, { depth: sl.thickness * S.zx, bevelEnabled: false });
      const mesh = new T.Mesh(geo, new T.MeshBasicMaterial({ color: 0xb9c2cf, transparent: true, opacity: 0.13, depthWrite: false, side: T.DoubleSide }));
      groups.slab.add(mesh);
      groups.slab.add(new T.LineSegments(new T.EdgesGeometry(geo), new T.LineBasicMaterial({ color: 0x8a94a6 })));
      const [x0, y0] = sl.outline[0];
      groups.slab.add(label(sl.slab + ', ' + Math.round(sl.thickness * 1000) + ' mm', x0, y0, sl.thickness * S.zx * 1.6));
    });
    const L = span * 0.08, z = 0;
    const ax = new T.BufferGeometry().setFromPoints([new T.Vector3(xmin, ymin, z), new T.Vector3(xmin + L, ymin, z), new T.Vector3(xmin, ymin, z), new T.Vector3(xmin, ymin + L, z)]);
    groups.slab.add(new T.LineSegments(ax, new T.LineBasicMaterial({ color: 0x1d2433 })));
    groups.slab.add(label('x', xmin + L * 1.15, ymin, z, 'axis'));
    groups.slab.add(label('y', xmin, ymin + L * 1.15, z, 'axis'));
    groups.slab.visible = S.slab;
    drawGrid();
  }

  // Grid lines of the optional grid.csv, on the bottom and the top face of each slab, inside the slab box.
  function drawGrid() {
    clear(groups.grid);
    const G = M.grid || [];
    M.slabs.forEach(sl => {
      let a = Infinity, b = -Infinity, c = Infinity, d = -Infinity;
      sl.outline.forEach(([x, y]) => { a = Math.min(a, x); b = Math.max(b, x); c = Math.min(c, y); d = Math.max(d, y); });
      const pts = [], zt = sl.thickness * S.zx;
      G.filter(g => !g.slab || g.slab === sl.slab).forEach(g => {
        [0, zt].forEach(z => {
          if (g.axis === 'x') { if (g.pos >= a && g.pos <= b) pts.push(g.pos, c, z, g.pos, d, z); }
          else if (g.pos >= c && g.pos <= d) pts.push(a, g.pos, z, b, g.pos, z);
        });
        const lx = g.axis === 'x' ? g.pos : a - span * 0.015, ly = g.axis === 'x' ? c - span * 0.015 : g.pos;
        if ((g.axis === 'x' && g.pos >= a && g.pos <= b) || (g.axis === 'y' && g.pos >= c && g.pos <= d))
          groups.grid.add(label(g.name, lx, ly, 0, 'axis'));
      });
      if (pts.length) {
        const geo = new T.BufferGeometry(); geo.setAttribute('position', new T.Float32BufferAttribute(pts, 3));
        groups.grid.add(new T.LineSegments(geo, new T.LineBasicMaterial({ color: 0xc9ced6, transparent: true, opacity: 0.8 })));
      }
    });
    groups.grid.visible = S.grid;
  }

  function segVisible(r) {
    if (r.dir === 'turn') return false;
    if (S.dir !== 'all' && r.dir !== S.dir) return false;
    if (S.face !== 'both' && r.face !== S.face) return false;
    return true;
  }

  function drawPath() {
    clear(groups.path); clear(groups.lbl); clear(groups.node); clear(groups.nlbl);
    const segs = M.segs.filter(r => r.v === S.version);
    const named = {}, nodes = {};
    const rN = span * 0.0045, cone = new T.ConeGeometry(span * 0.006, span * 0.02, 12), ball = new T.SphereGeometry(rN, 12, 8);
    const nodeMat = new T.MeshBasicMaterial({ color: 0x1f6f8b }), arrowMat = new T.MeshBasicMaterial({ color: 0x1f6f8b });
    segs.forEach(r => {
      const vis = segVisible(r);
      const pts = [new T.Vector3(r.X0, r.Y0, r.Z0 * S.zx), new T.Vector3(r.X1, r.Y1, r.Z1 * S.zx)];
      const geo = new T.BufferGeometry().setFromPoints(pts);
      const turn = r.dir === 'turn';
      const col = turn ? 0x9fb3bd : (r.face === 'bottom' ? 0x1f6f8b : 0x5fa3bb);
      const mat = turn ? new T.LineDashedMaterial({ color: col, dashSize: span / 200, gapSize: span / 300 })
                       : new T.LineBasicMaterial({ color: col, transparent: !vis, opacity: vis ? 1 : 0.18 });
      const line = new T.Line(geo, mat);
      if (turn) line.computeLineDistances();
      line.userData = { cable: r.c, seg: r };
      groups.path.add(line);
      if (!turn && !named[r.c]) { named[r.c] = 1; groups.lbl.add(label(r.c, r.X0, r.Y0, r.Z0 * S.zx + tmax * S.zx * 0.8)); }
      if (turn) return;
      // node dots and labels at both ends, one per label and position
      [[r.a, r.X0, r.Y0, r.Z0], [r.b, r.X1, r.Y1, r.Z1]].forEach(([name, x, y, z]) => {
        const key = (name || '') + '|' + x.toFixed(3) + '|' + y.toFixed(3) + '|' + z.toFixed(3);
        if (nodes[key]) return; nodes[key] = 1;
        const m = new T.Mesh(ball, nodeMat); m.position.set(x, y, z * S.zx); groups.node.add(m);
        if (name) groups.nlbl.add(label(name, x, y, z * S.zx + span * 0.012, 'node'));
      });
      // a direction arrow at the middle of the run, pointing the way the sensor length grows
      const dir = new T.Vector3(r.X1 - r.X0, r.Y1 - r.Y0, (r.Z1 - r.Z0) * S.zx);
      if (dir.length() > 1e-9) {
        const a = new T.Mesh(cone, arrowMat);
        a.position.set((r.X0 + r.X1) / 2, (r.Y0 + r.Y1) / 2, (r.Z0 + r.Z1) / 2 * S.zx);
        a.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), dir.normalize());
        groups.node.add(a);
      }
    });
    groups.path.visible = S.path; groups.lbl.visible = S.lbl;
    groups.node.visible = S.path && S.node; groups.nlbl.visible = S.path && S.nlbl;
  }

  // ---------------------------------------------------------------- strain
  let drawn = [];   // per placed gage, {p: Vector3 of the line top, file, i, v, seg}
  function stepArrays(f, k) {
    const st = f.steps[Math.min(k, f.steps.length - 1)];
    const raw = SC.decodeF32(st.r);
    const clean = st.c ? SC.decodeF32(st.c) : null;
    return { st, raw, clean, use: S.values === 'clean' && clean ? clean : raw };
  }

  function autoClim(rec) {
    const vals = [];
    rec.files.forEach(f => {
      if (!f.placed) return;
      const { use } = stepArrays(f, S.step);
      for (let i = 0; i < use.length; i += 3) if (isFinite(use[i])) vals.push(Math.abs(use[i]));
    });
    if (!vals.length) return 50;
    vals.sort((a, b) => a - b);
    const q = vals[Math.floor(0.98 * (vals.length - 1))];
    return Math.max(5, Math.ceil(q / 5) * 5);
  }

  function drawStrain(rec) {
    clear(groups.strain); drawn = [];
    if (!rec) return;
    if (S.climAuto) { S.clim = autoClim(rec); $('clim').value = S.clim; }
    const unit = (span * 0.10) * (S.hscale / 40) / S.clim;
    const pos = [], col = [], tpos = [], tcol = [];
    let total = 0;
    rec.files.forEach(f => { if (f.placed) total += f.n; });
    const stride = Math.max(1, Math.ceil(total / 40000));
    rec.files.forEach((f, fi) => {
      if (!f.placed) return;
      const segs = SC.pathSegments(M.segs, f.cable, S.version);
      const xs = SC.gageX(f);
      const mp = SC.mapPath(segs, xs);
      const { use } = stepArrays(f, S.step);
      let prev = null;
      for (let i = 0; i < f.n; i++) {
        const k = mp.seg[i];
        if (k < 0 || !segVisible(segs[k]) || !isFinite(use[i])) { prev = null; continue; }
        const sgn = (S.flipb && segs[k].face === 'bottom') ? -1 : 1;
        const bx = mp.X[i], by = mp.Y[i], bz = mp.Z[i] * S.zx, tz = bz + sgn * use[i] * unit;
        const c = SC.strainColor(use[i], S.clim);
        if (i % stride === 0) { pos.push(bx, by, bz, bx, by, tz); col.push(c[0], c[1], c[2], c[0], c[1], c[2]); }
        const cur = { p: new T.Vector3(bx, by, tz), file: fi, i, v: use[i], seg: segs[k], x: xs[i], c };
        if (prev && prev.seg === cur.seg && xs[i] - prev.x < 3 * f.dx) {
          tpos.push(prev.p.x, prev.p.y, prev.p.z, bx, by, tz);
          tcol.push(prev.c[0], prev.c[1], prev.c[2], c[0], c[1], c[2]);
        }
        prev = cur;
        drawn.push(cur);
      }
    });
    const mk = (p, c, op) => {
      const g = new T.BufferGeometry();
      g.setAttribute('position', new T.Float32BufferAttribute(p, 3));
      g.setAttribute('color', new T.Float32BufferAttribute(c, 3));
      return new T.LineSegments(g, new T.LineBasicMaterial({ vertexColors: true, transparent: op < 1, opacity: op }));
    };
    groups.strain.add(mk(pos, col, 0.55));
    groups.strain.add(mk(tpos, tcol, 1));
    legend();
  }

  function legend() {
    const cv = $('cbar'), g = cv.getContext('2d');
    for (let x = 0; x < cv.width; x++) {
      const c = SC.strainColor(((x / (cv.width - 1)) * 2 - 1) * S.clim, S.clim);
      g.fillStyle = 'rgb(' + c.map(v => Math.round(v * 255)).join(',') + ')';
      g.fillRect(x, 0, 1, cv.height);
    }
    $('lmin').textContent = '-' + S.clim; $('lmax').textContent = '+' + S.clim;
  }

  // ---------------------------------------------------------------- chart of one cable
  function drawChart() {
    const box = $('chart');
    const rec = cache[M.tests[S.test].id];
    if (!S.chartCable || !rec) { box.style.display = 'none'; return; }
    const f = rec.files.find(q => q.cable === S.chartCable);
    box.style.display = 'block';
    const cv = $('chartc'), dpr = window.devicePixelRatio || 1;
    cv.width = cv.clientWidth * dpr; cv.height = cv.clientHeight * dpr;
    const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
    const W = cv.clientWidth, H = cv.clientHeight, L = 62, R = 14, Tp = 26, B = 30;
    g.clearRect(0, 0, W, H); g.font = '12px system-ui, sans-serif'; g.fillStyle = '#1d2433';
    if (!f) { g.fillText('Cable ' + S.chartCable + ' has no file in this record.', L, 40); return; }
    const xs = SC.gageX(f), { st, raw, clean } = stepArrays(f, S.step);
    const scaleOn = clean || raw, vals = [];
    for (let i = 0; i < f.n; i++) if (isFinite(scaleOn[i])) vals.push(scaleOn[i]);
    vals.sort((a, b) => a - b);
    let lo = vals.length ? vals[Math.floor(0.005 * (vals.length - 1))] : -1, hi = vals.length ? vals[Math.floor(0.995 * (vals.length - 1))] : 1;
    const pad = Math.max(5, (hi - lo) * 0.12); lo -= pad; hi += pad;
    const x0 = xs[0], x1 = xs[f.n - 1];
    const px = x => L + (x - x0) / (x1 - x0) * (W - L - R), py = v => Tp + (hi - v) / (hi - lo) * (H - Tp - B);
    const segs = SC.pathSegments(M.segs, f.cable, S.version);
    segs.forEach(r => {
      g.fillStyle = r.dir === 'turn' ? 'rgba(150,150,150,.18)' : (r.face === 'bottom' ? 'rgba(59,66,82,.05)' : 'rgba(31,95,191,.05)');
      g.fillRect(px(r.s0), Tp, px(r.s1) - px(r.s0), H - Tp - B);
      if (r.dir !== 'turn' && px(r.s1) - px(r.s0) > 46) { g.fillStyle = '#5b6474'; g.fillText(r.face + ' ' + r.dir, px(r.s0) + 3, Tp + 12); }
    });
    g.strokeStyle = '#c3c8d0'; g.lineWidth = 1; g.beginPath(); g.moveTo(L, py(0)); g.lineTo(W - R, py(0)); g.stroke();
    const line = (a, color, w) => {
      g.strokeStyle = color; g.lineWidth = w; g.beginPath(); let on = false;
      for (let i = 0; i < f.n; i++) {
        if (!isFinite(a[i])) { on = false; continue; }
        const y = Math.max(Tp, Math.min(H - B, py(a[i])));
        if (on) g.lineTo(px(xs[i]), y); else { g.moveTo(px(xs[i]), y); on = true; }
      }
      g.stroke();
    };
    line(raw, 'rgba(120,120,120,.55)', 1);
    if (clean) line(clean, '#1d2433', 1.6);
    if (S.hover && rec.files[S.hover.file] === f) {
      g.strokeStyle = '#d97706'; g.beginPath(); g.moveTo(px(S.hover.x), Tp); g.lineTo(px(S.hover.x), H - B); g.stroke();
    }
    g.fillStyle = '#1d2433';
    g.fillText(f.cable + ', ' + M.tests[S.test].name + ', ' + st.label + ', ' + st.t + ', tare ' + (f.tare_name || f.tare) + (clean ? ', grey raw, black clean' : ', raw'), L, 16);
    g.fillStyle = '#5b6474';
    g.textAlign = 'right';
    for (let k = 0; k <= 4; k++) { const v = lo + (hi - lo) * k / 4; g.fillText(v.toFixed(0), L - 6, py(v) + 4); }
    g.textAlign = 'center';
    for (let k = 0; k <= 5; k++) { const x = x0 + (x1 - x0) * k / 6; g.fillText(x.toFixed(2), px(x), H - 12); }
    g.textAlign = 'right'; g.fillText('sensor length, m', W - R, H - 12); g.textAlign = 'left';
    g.save(); g.translate(12, (Tp + H - B) / 2 + 30); g.rotate(-Math.PI / 2); g.fillText('strain, με', 0, 0); g.restore();
  }

  // ---------------------------------------------------------------- hover and click
  const mouse = new T.Vector2(), ray = new T.Raycaster();
  ray.params.Line = { threshold: span * 0.006 };
  let pending = false, lastEvt = null;
  renderer.domElement.addEventListener('pointermove', e => { lastEvt = e; if (!pending) { pending = true; requestAnimationFrame(hover); } });
  function hover() {
    pending = false;
    const e = lastEvt, rect = renderer.domElement.getBoundingClientRect();
    const mx = e.clientX - rect.left, my = e.clientY - rect.top;
    let best = null, bd = 64;
    const v = new T.Vector3();
    for (let k = 0; k < drawn.length; k++) {
      v.copy(drawn[k].p).project(camera);
      if (v.z > 1) continue;
      const sx = (v.x + 1) / 2 * rect.width, sy = (1 - v.y) / 2 * rect.height;
      const d = (sx - mx) * (sx - mx) + (sy - my) * (sy - my);
      if (d < bd) { bd = d; best = drawn[k]; }
    }
    S.hover = best;
    const rec = cache[M.tests[S.test].id];
    if (best && rec) {
      const f = rec.files[best.file], r = best.seg;
      $('readout').textContent = f.cable + '  ' + best.v.toFixed(1) + ' με (' + S.values + ')  at ' + best.x.toFixed(3) + ' m,  ' + r.face + ' ' + r.dir +
        (r.a || r.b ? ', ' + r.a + ' to ' + r.b : '') + ',  X ' + best.p.x.toFixed(2) + ' Y ' + best.p.y.toFixed(2) + ' (' + S.version + ')';
      if (S.chartCable === f.cable) drawChart();
    }
  }
  renderer.domElement.addEventListener('click', e => {
    const rect = renderer.domElement.getBoundingClientRect();
    mouse.set(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
    ray.setFromCamera(mouse, camera);
    const hit = ray.intersectObjects(groups.path.children, false)[0];
    const cable = hit ? hit.object.userData.cable : (S.hover ? cache[M.tests[S.test].id].files[S.hover.file].cable : null);
    if (cable) { S.chartCable = cable; drawChart(); }
  });
  $('chartx').onclick = () => { S.chartCable = null; drawChart(); };

  // ---------------------------------------------------------------- controls
  function seg(id, key) {
    const el = $(id);
    el.querySelectorAll('button').forEach(b => {
      b.classList.toggle('on', b.dataset.v === S[key]);
      b.onclick = () => { S[key] = b.dataset.v; el.querySelectorAll('button').forEach(q => q.classList.toggle('on', q === b)); refresh(); };
    });
  }
  M.tests.forEach((t, k) => { const o = document.createElement('option'); o.value = k; o.textContent = t.name + '  (' + t.files.length + ' file' + (t.files.length > 1 ? 's' : '') + ')'; $('test').appendChild(o); });
  M.versions.forEach(v => { const o = document.createElement('option'); o.value = v; o.textContent = v; $('version').appendChild(o); });
  $('test').onchange = e => { S.test = +e.target.value; S.step = 0; refresh(true); };
  $('step').oninput = e => { S.step = +e.target.value; refresh(); };
  $('version').onchange = e => { S.version = e.target.value; drawPath(); refresh(); };
  $('hscale').oninput = e => { S.hscale = +e.target.value; refresh(); };
  $('clim').onchange = e => { S.clim = Math.max(1, +e.target.value || 50); S.climAuto = false; refresh(); };
  $('cauto').onclick = () => { S.climAuto = true; refresh(); };
  $('zx').oninput = e => { S.zx = +e.target.value; drawSlab(); drawPath(); refresh(); axcard(); };
  $('flipb').onchange = e => { S.flipb = e.target.checked; refresh(); };
  $('showslab').onchange = e => { S.slab = groups.slab.visible = e.target.checked; };
  $('showpath').onchange = e => { S.path = groups.path.visible = e.target.checked; groups.node.visible = S.path && S.node; groups.nlbl.visible = S.path && S.nlbl; };
  $('showlbl').onchange = e => { S.lbl = groups.lbl.visible = e.target.checked; };
  $('shownode').onchange = e => { S.node = e.target.checked; groups.node.visible = S.path && S.node; };
  $('shownlbl').onchange = e => { S.nlbl = e.target.checked; groups.nlbl.visible = S.path && S.nlbl; };
  $('showgrid').onchange = e => { S.grid = groups.grid.visible = e.target.checked; };
  $('drag').querySelectorAll('button').forEach(b => b.onclick = () => {
    S.drag = b.dataset.v;
    $('drag').querySelectorAll('button').forEach(q => q.classList.toggle('on', q === b));
    controls.mouseButtons.LEFT = S.drag === 'rotate' ? T.MOUSE.ROTATE : T.MOUSE.PAN;
    controls.mouseButtons.RIGHT = S.drag === 'rotate' ? T.MOUSE.PAN : T.MOUSE.ROTATE;
  });
  $('v3d').onclick = () => view('3d'); $('vplan').onclick = () => view('plan'); $('vx').onclick = () => view('x'); $('vy').onclick = () => view('y');
  seg('values', 'values'); seg('dir', 'dir'); seg('face', 'face');
  if (!hasClean) $('values').querySelector('[data-v=clean]').disabled = true;

  $('meta').textContent = M.tests.length + ' records, ' + new Set(M.segs.map(r => r.c)).size + ' cables, built ' + M.built;
  $('cleaninfo').textContent = hasClean ? 'Clean ' + M.clean_name + ', cutoff ' + (M.clean.values.cutoff_m * 1000).toFixed(0) + ' mm, spike rule ' + M.clean.values.spike_rule + '. ' + (Object.values(M.clean.rulings).every(r => r === 'not ruled') ? 'Settings NOT RULED by the author.' : 'Some settings ruled, see the build record.') : 'No clean version was built.';
  $('slabinfo').textContent = M.slabs.map(s => s.slab + ' outline from ' + s.basis).join('. ');
  if (M.skipped.length) $('skipped').textContent = 'Skipped ' + M.skipped.length + ' file(s): ' + M.skipped.map(s => s.file.split(/[\\/]/).pop() + ' (' + s.why + ')').join('; ');

  function axcard() {
    const G = M.grid || [], txt = ax => {
      const g = G.filter(q => q.axis === ax).sort((p, q) => p.pos - q.pos);
      return g.length ? ', ' + (g[0].kind || 'line') + ' ' + g[0].name + ' to ' + g[g.length - 1].name : '';
    };
    $('axcard').innerHTML = '<b>x</b>' + txt('x') + '<br><b>y</b>' + txt('y') + '<br><span class="m">depth exaggeration ×' + S.zx + ', lengths in m</span>';
  }
  axcard();

  let busy = 0;
  function refresh(newTest) {
    const t = M.tests[S.test];
    if (!t) { $('stepinfo').textContent = 'No record.'; return; }
    const my = ++busy;
    loadRec(t.id).then(rec => {
      if (my !== busy) return;
      $('step').max = Math.max(0, t.nsteps - 1);
      if (newTest) $('step').value = 0;
      const f0 = rec.files[0], st = f0.steps[Math.min(S.step, f0.steps.length - 1)];
      const unplaced = rec.files.filter(f => !f.placed).map(f => f.cable);
      $('stepinfo').textContent = 'Step ' + (S.step + 1) + ' of ' + t.nsteps + ', ' + st.label + ', ' + st.t +
        (unplaced.length ? '. Not placed, no segment rows: ' + unplaced.join(', ') : '');
      drawStrain(rec); drawChart();
    }).catch(err => { $('stepinfo').textContent = String(err); });
  }

  function loop() { requestAnimationFrame(loop); controls.update(); renderer.render(scene, camera); lblR.render(scene, camera); }
  resize(); drawSlab(); drawPath(); view('3d'); refresh(true); loop();
})();
