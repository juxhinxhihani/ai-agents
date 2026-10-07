#!/usr/bin/env node
// Suggest a better arrangement of the boxes inside their zones: fewer arrows passing behind boxes,
// shorter hops. It only swaps boxes within a zone (or moves one to a free cell of that zone's grid);
// which zone a box is in, and where the zones sit, stays your decision.
//   node ~/.claude/skills/architecture-canvas/arrange.mjs <name.canvas.js> [zoneId ...] [--write]
// Without zone ids it tries every zone. --write edits the col/row numbers in the file.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const args = process.argv.slice(2);
const write = args.includes('--write');
const [file, ...only] = args.filter((a) => a !== '--write');
if (!file) { console.error('usage: arrange.mjs <name.canvas.js> [zoneId ...] [--write]'); process.exit(2); }
const here = path.dirname(fileURLToPath(import.meta.url));
const acLayout = new Function(fs.readFileSync(path.join(here, 'assets', 'layout.js'), 'utf8') + '\nreturn acLayout;')();
const src = fs.readFileSync(file, 'utf8');
const CANVAS = new Function(src + '\nreturn CANVAS;')();

const nodes = CANVAS.nodes || [];
const start = Object.fromEntries(nodes.map((n) => [n.id, [n.col, n.row]]));
const score = (pos) => {
  const C = structuredClone(CANVAS);
  for (const n of C.nodes) [n.col, n.row] = pos[n.id];
  const lay = acLayout(C);
  let bad = 0, other = 0, len = 0;
  for (const e of lay.edges) if (e.d) { bad += (e.through || []).length; other += e.crossed - (e.through || []).length; len += e.len; }
  return { bad, other, len, cross: bad * 1000 + other * 40, cost: bad * 1000 + other * 40 + len / 100 };
};
const zonesOf = [...new Set(nodes.map((n) => n.in ?? ''))].filter((z) => !only.length || only.includes(z));
for (const n of nodes) if (n.col == null || n.row == null) { console.error(`box ${n.id} has no col/row: give every box a position first`); process.exit(1); }

let pos = structuredClone(start), cur = score(pos);
const before = cur;
for (let round = 0; round < 40; round++) {
  let best = null;
  for (const z of zonesOf) {
    const kids = nodes.filter((n) => (n.in ?? '') === z).map((n) => n.id);
    // cells of this zone's grid that zones (not boxes) occupy are off limits
    const taken = new Set((CANVAS.zones || []).filter((k) => (k.in ?? '') === z).map((k) => `${k.col},${k.row}`));
    const cols = Math.max(...kids.map((id) => pos[id][0])), rows = Math.max(...kids.map((id) => pos[id][1]));
    const used = new Map(kids.map((id) => [pos[id].join(','), id]));
    const free = [];
    for (let c = 0; c <= cols; c++) for (let r = 0; r <= rows; r++) if (!used.has(`${c},${r}`) && !taken.has(`${c},${r}`)) free.push([c, r]);
    const tries = [];
    for (let i = 0; i < kids.length; i++) {
      for (let j = i + 1; j < kids.length; j++) tries.push({ [kids[i]]: pos[kids[j]], [kids[j]]: pos[kids[i]] });
      for (const f of free) tries.push({ [kids[i]]: f });
    }
    for (const t of tries) {
      const s = score({ ...pos, ...t });
      // a move must remove a crossing; shorter arrows only break ties, or it would reshuffle a layout that reads well
      if (s.cross < cur.cross && (!best || s.cost < best.s.cost)) best = { t, s };
    }
  }
  if (!best) break;
  pos = { ...pos, ...best.t }; cur = best.s;
  process.stderr.write(`round ${round + 1}: ${cur.bad} misleading, ${cur.other} other crossings\n`);
}

const moved = nodes.filter((n) => pos[n.id][0] !== start[n.id][0] || pos[n.id][1] !== start[n.id][1]);
console.log(`before: ${before.bad} misleading crossings, ${before.other} other crossings, ${Math.round(before.len)} px of arrows`);
console.log(`after:  ${cur.bad} misleading crossings, ${cur.other} other crossings, ${Math.round(cur.len)} px of arrows`);
if (!moved.length) { console.log(before.cross ? 'nothing to move: no swap inside a zone removes a crossing. Try moving a box to another zone, moving a zone, or out/into.' : 'nothing to move: no arrow passes behind a box.'); process.exit(0); }
for (const n of moved) console.log(`  ${n.id} (${n.in ?? 'top level'}): col ${start[n.id][0]}, row ${start[n.id][1]} → col ${pos[n.id][0]}, row ${pos[n.id][1]}`);
if (!write) { console.log('\nrun again with --write to apply, then look at the screenshots: tidy is not the same as readable.'); process.exit(0); }

let out = src; const failed = [];
for (const n of moved) {
  const m = new RegExp(`id:\\s*['"\`]${n.id.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}['"\`]`).exec(out);
  if (!m) { failed.push(n.id); continue; }
  const rest = out.slice(m.index + m[0].length), stop = rest.search(/\bid:\s*['"`]/);
  let body = stop < 0 ? rest : rest.slice(0, stop);
  if (!/\bcol:\s*-?[\d.]+/.test(body) || !/\brow:\s*-?[\d.]+/.test(body)) { failed.push(n.id); continue; }
  body = body.replace(/\bcol:\s*-?[\d.]+/, `col: ${pos[n.id][0]}`).replace(/\brow:\s*-?[\d.]+/, `row: ${pos[n.id][1]}`);
  out = out.slice(0, m.index + m[0].length) + body + (stop < 0 ? '' : rest.slice(stop));
}
fs.writeFileSync(file, out);
console.log(`\nwrote ${file}` + (failed.length ? `; could not find col/row for ${failed.join(', ')}: edit those by hand` : ''));
