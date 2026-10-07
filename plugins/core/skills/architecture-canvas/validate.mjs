#!/usr/bin/env node
// Validate a canvas description before building.
//   node ~/.claude/skills/architecture-canvas/validate.mjs <name.canvas.js> [--root <repo>]
// --root <repo>: also check that every `code` path exists there and every line number is inside the file.
// ERRORS (exit 1): no CANVAS, duplicate ids, `in` naming a missing zone or a zone inside itself, two
//   things in one grid cell, an unknown type or verdict, a step or link to a missing box, a step with
//   neither a → b nor at, a finding pinned to nothing.
// warnings: text too long for its box, a hop or a finding without a code path, a step without a sentence,
//   a box nothing reaches, an edge that passes behind another box, a crowded zone, too many scenarios.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const argv = process.argv.slice(2);
const ri = argv.indexOf('--root');
const root = ri >= 0 ? argv[ri + 1] : null;
if (ri >= 0) argv.splice(ri, 2);
const file = argv[0];
if (!file) { console.error('usage: validate.mjs <name.canvas.js> [--root <repo>]'); process.exit(2); }
const here = path.dirname(fileURLToPath(import.meta.url));
let CANVAS, acLayout;
try {
  acLayout = new Function(fs.readFileSync(path.join(here, 'assets', 'layout.js'), 'utf8') + '\nreturn acLayout;')();
  CANVAS = new Function(fs.readFileSync(file, 'utf8') + '\nreturn CANVAS;')();
} catch (e) { console.error('DATA ERROR:', e.message); process.exit(1); }

const TYPES = new Set(['actor', 'llm', 'harness', 'proc', 'store', 'bg', 'svc', 'guard', 'risk']);
const VERDICTS = new Set(['answer', 'right', 'wrong', 'partly', 'legacy', 'surprise', 'unknown']);
const SIDES = new Set(['l', 'r', 't', 'b']);
let errors = 0, warnings = 0;
const err = (...a) => { errors++; console.log('ERROR  ', ...a); };
const warn = (...a) => { warnings++; console.log('warn   ', ...a); };

const zones = CANVAS.zones || [], nodes = CANVAS.nodes || [], flows = CANVAS.flows || [], links = CANVAS.links || [], findings = CANVAS.findings || [];
const zid = new Map(), nid = new Map();
for (const z of zones) { if (zid.has(z.id)) err('duplicate zone id', z.id); zid.set(z.id, z); if (!z.bare && !z.label) warn('zone', z.id, 'has no label'); }
for (const n of nodes) {
  if (nid.has(n.id) || zid.has(n.id)) err('duplicate id', n.id); nid.set(n.id, n);
  if (!TYPES.has(n.type)) err('box', n.id, 'unknown type', n.type);
  if (!n.label) err('box', n.id, 'has no label');
  if (n.label && n.label.length > 24) warn('box', n.id, `label over 24 characters (${n.label.length}):`, n.label);
  const subMax = n.mono ? 33 : 38;
  if (n.sub && n.sub.length > subMax) warn('box', n.id, `sub over ${subMax} characters (${n.sub.length}):`, n.sub);
  for (const ln of n.lines || []) if (ln.length > 33) warn('box', n.id, `line over 33 characters (${ln.length}):`, ln);
  if ((n.lines || []).length > 6) warn('box', n.id, 'more than 6 lines: say it in desc instead');
  if (!n.code && n.type !== 'actor' && n.type !== 'svc') warn('box', n.id, 'has no code path: where does it live?');
}
for (const k of [...zones, ...nodes]) {
  if (k.in != null && !zid.has(k.in)) err(k.id, 'is in a missing zone', k.in);
  if (k.in != null && nid.has(k.in)) err(k.id, 'is in a box, not a zone', k.in);
}
for (const z of zones) { let p = z, hops = 0; while (p && p.in != null && hops++ < 20) p = zid.get(p.in); if (hops >= 20) err('zone', z.id, 'is inside itself'); }
const cells = new Map();
for (const k of [...zones, ...nodes]) {
  if (k.col == null || k.row == null) { warn(k.id, 'has no col/row: it is stacked at the bottom of its zone'); continue; }
  const key = `${k.in ?? ''}@${k.col},${k.row}`;
  if (cells.has(key)) err(k.id, 'and', cells.get(key), 'share one cell', key); cells.set(key, k.id);
}
const perZone = {};
for (const n of nodes) perZone[n.in ?? ''] = (perZone[n.in ?? ''] || 0) + 1;
for (const [z, c] of Object.entries(perZone)) if (c > 12) warn('zone', z || '(top level)', `holds ${c} boxes: group some into a nested zone`);
for (const z of zones) if (!nodes.some((n) => n.in === z.id) && !zones.some((c) => c.in === z.id)) warn('zone', z.id, 'is empty');

const touched = new Set(), fids = new Set();
if (!flows.length) warn('no scenarios: the canvas will show boxes and links only');
if (flows.length > 8) warn(`${flows.length} scenarios: more than 8 share colours; merge or drop the minor ones`);
let steps = 0;
for (const f of flows) {
  if (fids.has(f.id)) err('duplicate scenario id', f.id); fids.add(f.id);
  if (!f.label) err('scenario', f.id, 'has no label');
  if (!f.trigger) warn('scenario', f.id, 'has no trigger: what starts it?');
  if (!(f.steps || []).length) err('scenario', f.id, 'has no steps');
  (f.steps || []).forEach((s, i) => {
    steps++;
    const at = `${f.id} step ${i + 1}`;
    if (s.at != null) { if (!nid.has(s.at)) err(at, 'is at a missing box', s.at); else touched.add(s.at); }
    else if (s.a != null && s.b != null) {
      for (const id of [s.a, s.b]) { if (!nid.has(id)) err(at, 'names a missing box', id); else touched.add(id); }
      if (s.a === s.b) err(at, 'goes from a box to itself: use at');
    } else err(at, 'needs a → b or at');
    if (!s.text) warn(at, 'has no sentence (text): what happens here?');
    if (!s.code) warn(at, 'has no code path: what proves this hop?');
    if (s.label && s.label.length > 20) warn(at, `label over 20 characters (${s.label.length}):`, s.label);
    for (const k of ['out', 'into']) if (s[k] && !SIDES.has(s[k])) err(at, k, 'must be l, r, t or b');
  });
  if ((f.steps || []).length > 16) warn('scenario', f.id, `has ${f.steps.length} steps: split it where the user waits`);
}
for (const l of links) {
  for (const id of [l.a, l.b]) { if (!nid.has(id)) err('link names a missing box', id); else touched.add(id); }
  if (l.label && l.label.length > 20) warn('link', l.a, '→', l.b, 'label over 20 characters');
}
for (const n of nodes) if (!touched.has(n.id)) warn('box', n.id, 'is in no scenario and no link: nothing reaches it');
const fset = new Set();
for (const f of findings) {
  if (fset.has(f.id)) err('duplicate finding id', f.id); fset.add(f.id);
  if (!VERDICTS.has(f.verdict)) err('finding', f.id, 'unknown verdict', f.verdict);
  if (!nid.has(f.at) && !(zid.has(f.at) && !zid.get(f.at).bare)) err('finding', f.id, 'is pinned to nothing:', f.at);
  if (!f.q || !f.a) err('finding', f.id, 'needs q (the belief or question) and a (what the code does)');
  if (!f.code && f.verdict !== 'unknown') warn('finding', f.id, 'has no code path: what proves it?');
}

// evidence: a code path that does not exist proves nothing
if (root) {
  const lines = new Map();
  const check = (where, code) => {
    for (const c of Array.isArray(code) ? code : code ? [code] : []) {
      if (/\s/.test(c)) continue;                                  // a command, not a path
      const m = /^(.*?)(?::(\d+)(?:-(\d+))?)?$/.exec(c), p = path.join(root, m[1]);
      if (!fs.existsSync(p)) { err(where, 'code path does not exist under --root:', c); continue; }
      if (!m[2] || fs.statSync(p).isDirectory()) continue;
      if (!lines.has(p)) lines.set(p, fs.readFileSync(p, 'utf8').split('\n').length);
      if (+(m[3] || m[2]) > lines.get(p)) err(where, `line is past the end of the file (${lines.get(p)} lines):`, c);
    }
  };
  for (const n of nodes) check(`box ${n.id}`, n.code);
  for (const f of flows) (f.steps || []).forEach((s, i) => check(`${f.id} step ${i + 1}`, s.code));
  for (const f of findings) check(`finding ${f.id}`, f.code);
}

if (!errors) {
  const lay = acLayout(CANVAS);
  for (const w of lay.warnings) warn(w);
  for (const z of Object.values(lay.zones)) {
    if (z.bare || z.x == null) continue;
    const room = z.w - 52 - 26 * findings.filter((f) => f.at === z.id).length;
    if (z.sub && z.sub.length * 6.1 > room) warn('zone', z.id, `sub is too long for the zone's width (${z.sub.length} characters, room for ${Math.floor(room / 6.1)}):`, z.sub);
  }
  console.log(`\ncanvas ${Math.round(lay.width)} × ${Math.round(lay.height)} px`);
}
console.log(`${zones.filter((z) => !z.bare).length} zones · ${nodes.length} boxes · ${flows.length} scenarios · ${steps} steps · ${links.length} links · ${findings.length} findings`);
console.log(`${errors} errors · ${warnings} warnings`);
process.exit(errors ? 1 : 0);
