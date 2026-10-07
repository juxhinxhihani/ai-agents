/* architecture-canvas layout. Shared by the engine (build.py inlines it into template.html) and by
   validate.mjs. Pure functions, no DOM: a CANVAS description in, pixel boxes and routed edges out. */
const AC = { NW: 240, NH: 56, LINE: 15, PAD: 26, HEAD: 48, GX: 110, GY: 60, RGX: 140, RGY: 100 };

function acLayout(C) {
  const warnings = [];
  const zones = {}, nodes = {};
  for (const z of C.zones || []) zones[z.id] = Object.assign({}, z, { isZone: true, kids: [], depth: 0 });
  for (const n of C.nodes || []) {
    const L = (n.lines || []).length;
    nodes[n.id] = Object.assign({}, n, { isZone: false, w: AC.NW, h: AC.NH + (L ? 8 + AC.LINE * L : 0) });
  }
  const root = { id: null, root: true, bare: true, isZone: true, kids: [] };
  const parent = (k) => (k.in != null && zones[k.in] && zones[k.in] !== k ? zones[k.in] : root);
  for (const z of Object.values(zones)) parent(z).kids.push(z);
  for (const n of Object.values(nodes)) parent(n).kids.push(n);

  /* sizes, bottom up: every container is a grid whose tracks take the size of their largest child */
  function size(z, depth, guard) {
    if (guard > 12) return;
    z.depth = depth;
    const bare = !!z.bare;
    const wide = z.root || bare;                       // containers of zones get zone-sized gaps
    const gx = wide ? AC.RGX : AC.GX, gy = wide ? AC.RGY : AC.GY;
    let next = 0;
    for (const k of z.kids) if (k.row != null) next = Math.max(next, k.row + 1);
    for (const k of z.kids) { if (k.col == null) k.col = 0; if (k.row == null) k.row = next++; }
    for (const k of z.kids) if (k.isZone) size(k, depth + (bare ? 0 : 1), guard + 1);
    const cols = [...new Set(z.kids.map((k) => k.col))].sort((a, b) => a - b);
    const rows = [...new Set(z.kids.map((k) => k.row))].sort((a, b) => a - b);
    const cw = {}, rh = {};
    for (const k of z.kids) { cw[k.col] = Math.max(cw[k.col] || 0, k.w); rh[k.row] = Math.max(rh[k.row] || 0, k.h); }
    const pad = bare ? 0 : AC.PAD, head = bare ? 0 : AC.HEAD;
    let x = pad; const cx = {};
    for (const c of cols) { cx[c] = x; x += cw[c] + gx; }
    let y = head; const ry = {};
    for (const r of rows) { ry[r] = y; y += rh[r] + gy; }
    for (const k of z.kids) {
      if (k.isZone && !k.bare) k.w = cw[k.col];        // zones stacked in a column share its width
      k.rx = cx[k.col] + (cw[k.col] - k.w) / 2; k.ry = ry[k.row];
    }
    z.w = (cols.length ? x - gx : pad) + pad;
    z.h = (rows.length ? y - gy : head) + pad;
    if (!bare) z.w = Math.max(z.w, String(z.label || '').length * 9 + pad * 2 + 30);
  }
  function place(z, ox, oy, guard) {
    if (guard > 12) return;
    for (const k of z.kids) { k.x = ox + k.rx; k.y = oy + k.ry; if (k.isZone) place(k, k.x, k.y, guard + 1); }
  }
  size(root, 0, 0);
  place(root, 0, 0, 0);

  /* edges: one per (scenario, a → b) pair, plus the standing links */
  const edges = [];
  (C.flows || []).forEach((f, fi) => {
    const byPair = new Map();
    (f.steps || []).forEach((s, i) => {
      s.n = i + 1;
      if (s.at != null || s.a == null || s.b == null || s.a === s.b) return;
      const key = JSON.stringify([s.a, s.b]);
      let e = byPair.get(key);
      if (!e) { e = { a: s.a, b: s.b, flow: f.id, fi, steps: [], label: s.label || '', kind: s.kind || '', out: s.out, into: s.into }; byPair.set(key, e); edges.push(e); }
      e.steps.push(s.n);
    });
  });
  for (const l of C.links || []) edges.push({ a: l.a, b: l.b, flow: null, fi: -1, steps: [], label: l.label || '', kind: l.kind || '', out: l.out, into: l.into, link: true });

  const all = Object.values(nodes).filter((n) => n.x != null);
  const inside = (p, r, m) => p[0] > r.x - m && p[0] < r.x + r.w + m && p[1] > r.y - m && p[1] < r.y + r.h + m;
  const mid = (n, s) => (s === 'l' ? [n.x, n.y + n.h / 2] : s === 'r' ? [n.x + n.w, n.y + n.h / 2] : s === 't' ? [n.x + n.w / 2, n.y] : [n.x + n.w / 2, n.y + n.h]);
  const NORM = { l: [-1, 0], r: [1, 0], t: [0, -1], b: [0, 1] };
  const bez = (p0, p1, p2, p3, t) => { const u = 1 - t; return [0, 1].map((i) => u * u * u * p0[i] + 3 * u * u * t * p1[i] + 3 * u * t * t * p2[i] + t * t * t * p3[i]); };
  const curve = (pa, sa, pb, sb, around) => {
    const d = Math.hypot(pb[0] - pa[0], pb[1] - pa[1]);
    const c = around ? Math.min(120, 46 + d * 0.16) : Math.max(28, Math.min(150, d * 0.42));
    return [pa, [pa[0] + NORM[sa][0] * c, pa[1] + NORM[sa][1] * c], [pb[0] + NORM[sb][0] * c, pb[1] + NORM[sb][1] * c], pb];
  };
  const behind = (pts, A, B) => {   // the boxes a curve passes behind
    const hit = new Set();
    const n = Math.max(24, Math.min(300, Math.round((Math.abs(pts[3][0] - pts[0][0]) + Math.abs(pts[3][1] - pts[0][1])) / 7)));
    for (let i = 1; i < n; i++) { const pt = bez(...pts, i / n); for (const r of all) if (r !== A && r !== B && inside(pt, r, 3)) hit.add(r.id); }
    return [...hit];
  };
  const OPP = { l: 'r', r: 'l', t: 'b', b: 't' };
  // passing behind a box of the same scenario misleads (it reads as a stop); behind an unrelated box
  // it is only untidy, because that box is dimmed while the scenario is read
  const cast = {};
  for (const f of C.flows || []) cast[f.id] = new Set((f.steps || []).flatMap((s) => [s.a, s.b, s.at]).filter((x) => x != null));
  const misleads = (e, id) => e.link || (cast[e.flow] && cast[e.flow].has(id));

  /* which side each end leaves from: the natural pair first, then the alternatives, taking the first
     curve that passes behind no other box */
  for (const e of edges) {
    const A = nodes[e.a], B = nodes[e.b];
    if (!A || !B || A.x == null || B.x == null) { e.bad = true; continue; }
    const dx = Math.max(B.x - (A.x + A.w), A.x - (B.x + B.w));   // > 0: side by side
    const dy = Math.max(B.y - (A.y + A.h), A.y - (B.y + B.h));   // > 0: one above the other
    const h = B.x > A.x ? 'r' : 'l', v = B.y > A.y ? 'b' : 't';
    const hh = [h, OPP[h]], vv = [v, OPP[v]];
    let cands;
    if (dx > 0 && dy > 0) cands = dx >= dy ? [hh, vv, [v, OPP[h]], [h, OPP[v]]] : [vv, hh, [v, OPP[h]], [h, OPP[v]]];
    else if (dx > 0) cands = [hh, ['b', 'b', true], ['t', 't', true]];      // same row: swing under or over what is between
    else if (dy > 0) cands = [vv, ['r', 'r', true], ['l', 'l', true]];      // same column: swing round it
    else cands = [['r', 'l']];
    let best = null;
    for (const [sa, sb, around] of cands) {
      const n = behind(curve(mid(A, sa), sa, mid(B, sb), sb, around), A, B).reduce((c, id) => c + (misleads(e, id) ? 10 : 1), 0);
      if (!best || n < best.n) best = { sa, sb, around: !!around, n };
      if (!n) break;
    }
    if (e.out) { best.sa = e.out; best.around = false; }
    if (e.into) { best.sb = e.into; best.around = false; }
    if (best.sa === best.sb) best.around = true;
    e.sa = best.sa; e.sb = best.sb; e.around = best.around; e.A = A; e.B = B;
  }

  /* ports: edges sharing a side of a box spread along it, ordered by where they go, so they do not cross */
  const groups = new Map();
  const add = (n, side, e, end, other) => { const k = n.id + '\u0000' + side; if (!groups.has(k)) groups.set(k, { n, side, list: [] }); groups.get(k).list.push({ e, end, other }); };
  for (const e of edges) if (!e.bad) { add(e.A, e.sa, e, 'a', e.B); add(e.B, e.sb, e, 'b', e.A); }
  for (const { n, side, list } of groups.values()) {
    const upright = side === 'l' || side === 'r';
    const key = (p) => (upright ? p.other.y + p.other.h / 2 : p.other.x + p.other.w / 2);
    // ties (request and response between the same two boxes): rightward above leftward, downward left of upward
    const dir = (p) => (upright ? (p.e.A.x <= p.e.B.x ? 0 : 1) : (p.e.A.y <= p.e.B.y ? 0 : 1));
    list.forEach((p, i) => (p.i = i));
    list.sort((p, q) => key(p) - key(q) || dir(p) - dir(q) || p.e.fi - q.e.fi || p.i - q.i);
    list.forEach((p, i) => {
      const t = (i + 1) / (list.length + 1);
      p.e[p.end === 'a' ? 'pa' : 'pb'] = side === 'l' ? [n.x, n.y + n.h * t] : side === 'r' ? [n.x + n.w, n.y + n.h * t] : side === 't' ? [n.x + n.w * t, n.y] : [n.x + n.w * t, n.y + n.h];
    });
  }

  /* curves */
  const r1 = (v) => Math.round(v * 10) / 10;
  for (const e of edges) {
    if (e.bad) continue;
    const pts = e.pts = curve(e.pa, e.sa, e.pb, e.sb, e.around);
    e.d = `M${r1(pts[0][0])},${r1(pts[0][1])} C${r1(pts[1][0])},${r1(pts[1][1])} ${r1(pts[2][0])},${r1(pts[2][1])} ${r1(pts[3][0])},${r1(pts[3][1])}`;
    const n = Math.max(12, Math.min(160, Math.round((Math.abs(pts[3][0] - pts[0][0]) + Math.abs(pts[3][1] - pts[0][1])) / 12)));
    e.samples = Array.from({ length: n + 1 }, (_, i) => bez(...pts, i / n));
    const crossed = behind(pts, e.A, e.B), through = crossed.filter((id) => misleads(e, id));
    e.crossed = crossed.length; e.len = Math.hypot(pts[3][0] - pts[0][0], pts[3][1] - pts[0][1]);
    if (through.length) { e.through = through; warnings.push(`edge ${e.a} → ${e.b}${e.flow ? ` (${e.flow})` : ''} passes behind ${through.join(', ')}, which ${e.link ? 'hides the link' : 'the same scenario also visits'}: move a box so the hop is between neighbours, or set out/into`); }
    delete e.A; delete e.B;
  }

  /* where each step badge and its label sit: a spot along the curve clear of the scenario's other
     badges, of its other arrows and of the boxes. The label goes beside the badge, across the
     direction of travel, so the arrow does not strike through it. */
  const hits = (a, b) => a[0] < b[0] + b[2] && b[0] < a[0] + a[2] && a[1] < b[1] + b[3] && b[1] < a[1] + a[3];
  const within = (pt, r) => pt[0] > r[0] && pt[0] < r[0] + r[2] && pt[1] > r[1] && pt[1] < r[1] + r[3];
  const boxes = all.map((r) => [r.x, r.y, r.w, r.h]);
  const placed = {};
  for (const e of edges) {
    if (e.bad) continue;
    const pts = e.pts, tw = (e.label || '').length * 6.3, half = Math.max(11, 5 + e.steps.join('·').length * 3.6);
    const side = (t) => {
      if (e.link) return 'center';
      if (e.around) return { r: 'right', l: 'left', b: 'below', t: 'above' }[e.sa];
      const p = bez(...pts, Math.max(0, t - 0.03)), q = bez(...pts, Math.min(1, t + 0.03)), tx = q[0] - p[0], ty = q[1] - p[1];
      return Math.abs(tx) >= Math.abs(ty) ? (tx >= 0 ? 'above' : 'below') : (ty >= 0 ? 'left' : 'right');
    };
    const rects = (p, lp) => {
      const out = [[p[0] - half - 2, p[1] - 13, half * 2 + 4, 26]];
      if (tw) out.push(lp === 'center' ? [p[0] - tw / 2, p[1] - 18, tw, 14] : lp === 'above' ? [p[0] - tw / 2, p[1] - 30, tw, 15] : lp === 'below' ? [p[0] - tw / 2, p[1] + 14, tw, 15] : lp === 'left' ? [p[0] - half - 6 - tw, p[1] - 8, tw, 15] : [p[0] + half + 6, p[1] - 8, tw, 15]);
      return out;
    };
    const key = e.flow ?? '';
    const others = placed[key] || (placed[key] = []);
    const rivals = edges.filter((o) => o !== e && !o.bad && (o.flow ?? '') === key);
    let best = null;
    for (const [i, t] of (e.around ? [0.5, 0.36, 0.64, 0.25, 0.75] : [0.42, 0.3, 0.56, 0.2, 0.68, 0.8, 0.12, 0.5, 0.88]).entries()) {
      const p = bez(...pts, t), lp = side(t), rs = rects(p, lp);
      let cost = i * 0.1;
      for (const r of rs) cost += others.filter((o) => hits(r, o)).length * 10 + rivals.filter((o) => o.samples.some((pt) => within(pt, r))).length * 4;
      cost += boxes.filter((b) => hits(rs[0], b)).length * 6;
      if (rs[1]) cost += boxes.filter((b) => hits(rs[1], b)).length * 2 + (e.samples.some((pt) => within(pt, rs[1])) ? 3 : 0);
      if (!best || cost < best.cost) best = { p, lp, rs, cost };
      if (cost < 1) break;
    }
    e.mid = best.p; e.lp = best.lp; others.push(...best.rs);
  }
  for (const e of edges) { delete e.pts; delete e.samples; }
  return { nodes, zones, edges, width: root.w, height: root.h, warnings };
}
