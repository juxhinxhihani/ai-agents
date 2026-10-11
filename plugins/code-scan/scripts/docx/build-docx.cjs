#!/usr/bin/env node
// Turn one Markdown source into a Word document with cover, version history, framework table,
// contents, "Based on ..." statements, tables, code and diagrams.
// Usage: node build-docx.cjs <source.md> <output.docx>
//
// Source format
//   Front matter between --- lines: title, subtitle, docId, version, date, classification, audience,
//   owner, summary, numbering (true|false), and history rows:
//     history:
//       - 1.0 | 2026-10-11 | Engineering | First edition
//   Body: # / ## / ### headings, paragraphs, - and 1. lists, pipe tables, ``` code fences,
//   ```mermaid fences (rendered with mmdc when installed), ![caption](file.png) images,
//   "> Based on: osint, sp800115 | how the framework is applied" lines (keys from frameworks.json),
//   other "> " quotes become a note box, and <!-- pagebreak --> forces a new page.
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, Table, TableRow, TableCell, WidthType,
  ShadingType, BorderStyle, LevelFormat, PageBreak, Header, Footer, PageNumber, ImageRun, TabStopType,
  Bookmark, InternalHyperlink,
} = require('docx');

const FRAMEWORKS = JSON.parse(fs.readFileSync(path.join(__dirname, 'frameworks.json'), 'utf8'));
const FONT = 'Calibri';
const MONO = 'Consolas';
const NAVY = '1F3A5F';
const TEAL = '0E7C86';
const GREY = '5B6770';
const HEAD_FILL = 'E8EEF5';
const BORDER = 'C9D1DB';
const PAGE_W = 11906; // A4
const PAGE_H = 16838;
const MARGIN = 1134;
const CONTENT_W = PAGE_W - 2 * MARGIN;
const CONTENT_PX = 640;

// ---------- parsing ----------
function frontMatter(md) {
  const m = md.match(/^---\n([\s\S]*?)\n---\n/);
  const meta = { history: [], numbering: true };
  if (!m) return { meta, body: md };
  let inHistory = false;
  for (const line of m[1].split('\n')) {
    if (/^history:\s*$/.test(line)) { inHistory = true; continue; }
    const h = line.match(/^\s+-\s+(.*)$/);
    if (inHistory && h) { meta.history.push(h[1].split('|').map((s) => s.trim())); continue; }
    inHistory = false;
    const kv = line.match(/^(\w+):\s*(.*)$/);
    if (kv) meta[kv[1]] = kv[2].replace(/^"(.*)"$/, '$1');
  }
  meta.numbering = String(meta.numbering) !== 'false';
  return { meta, body: md.slice(m[0].length) };
}

const splitRow = (l) => l.trim().replace(/^\|/, '').replace(/\|$/, '').split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, '|'));

function parse(body) {
  const lines = body.replace(/\r/g, '').split('\n');
  const blocks = [];
  let para = [];
  const flush = () => { if (para.length) { blocks.push({ type: 'p', text: para.join(' ') }); para = []; } };
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    const fence = line.match(/^```\s*(\S+)?\s*$/);
    if (fence) {
      flush();
      const buf = [];
      for (i += 1; i < lines.length && !/^```\s*$/.test(lines[i]); i += 1) buf.push(lines[i]);
      blocks.push({ type: fence[1] === 'mermaid' ? 'mermaid' : 'code', text: buf.join('\n') });
      continue;
    }
    if (/^<!--\s*pagebreak\s*-->/.test(line)) { flush(); blocks.push({ type: 'pagebreak' }); continue; }
    const h = line.match(/^(#{1,4})\s+(.*)$/);
    if (h) { flush(); blocks.push({ type: 'h', level: h[1].length, text: h[2].trim() }); continue; }
    const basis = line.match(/^>\s*Based on:\s*([^|]+)\|\s*(.*)$/i);
    if (basis) { flush(); blocks.push({ type: 'basis', keys: basis[1].split(',').map((k) => k.trim()).filter(Boolean), note: basis[2].trim() }); continue; }
    if (/^>\s?/.test(line)) {
      flush();
      const buf = [];
      for (; i < lines.length && /^>\s?/.test(lines[i]); i += 1) buf.push(lines[i].replace(/^>\s?/, ''));
      i -= 1;
      blocks.push({ type: 'note', text: buf.join(' ') });
      continue;
    }
    const img = line.match(/^!\[([^\]]*)\]\(([^)]+)\)\s*$/);
    if (img) { flush(); blocks.push({ type: 'image', caption: img[1], file: img[2] }); continue; }
    if (/^\s*\|/.test(line) && i + 1 < lines.length && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1])) {
      flush();
      const head = splitRow(line);
      const rows = [];
      for (i += 2; i < lines.length && /^\s*\|/.test(lines[i]); i += 1) rows.push(splitRow(lines[i]));
      i -= 1;
      blocks.push({ type: 'table', head, rows });
      continue;
    }
    const li = line.match(/^(\s*)([-*]|\d+[.)])\s+(.*)$/);
    if (li) {
      flush();
      const ordered = /\d/.test(li[2]);
      const items = [];
      for (; i < lines.length; i += 1) {
        const m = lines[i].match(/^(\s*)([-*]|\d+[.)])\s+(.*)$/);
        if (!m) break;
        items.push({ level: Math.min(2, Math.floor(m[1].length / 2)), text: m[3] });
      }
      i -= 1;
      blocks.push({ type: ordered ? 'ol' : 'ul', items });
      continue;
    }
    if (/^\s*(---|\*\*\*)\s*$/.test(line)) { flush(); continue; }
    if (!line.trim()) { flush(); continue; }
    para.push(line.trim());
  }
  flush();
  return blocks;
}

// **bold**, `code` and [text](url) inside a line
function runs(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))/g;
  let last = 0;
  let m;
  const plain = (t) => t && out.push(new TextRun({ font: FONT, size: 21, ...base, text: t }));
  while ((m = re.exec(text))) {
    plain(text.slice(last, m.index));
    const t = m[0];
    if (t.startsWith('**')) out.push(new TextRun({ font: FONT, size: 21, ...base, bold: true, text: t.slice(2, -2) }));
    else if (t.startsWith('`')) out.push(new TextRun({ font: MONO, size: 18, ...base, text: t.slice(1, -1) }));
    else { const l = t.match(/\[([^\]]+)\]\(([^)]+)\)/); plain(`${l[1]} (${l[2]})`); }
    last = m.index + t.length;
  }
  plain(text.slice(last));
  return out.length ? out : [new TextRun({ font: FONT, size: 21, ...base, text: '' })];
}

// ---------- numbering and framework collection ----------
const stripNum = (t) => t.replace(/^(\d+(\.\d+)*\.?)\s+/, '');
function number(blocks, enabled) {
  let a = 0; let b = 0; let c = 0;
  for (const blk of blocks) {
    if (blk.type !== 'h') continue;
    const t = stripNum(blk.text);
    if (blk.level === 1) { a += 1; b = 0; c = 0; blk.num = `${a}`; blk.text = enabled ? `${a}. ${t}` : t; }
    if (blk.level === 2) { b += 1; c = 0; blk.num = `${a}.${b}`; blk.text = enabled ? `${a}.${b} ${t}` : t; }
    if (blk.level === 3) { c += 1; blk.num = `${a}.${b}.${c}`; blk.text = enabled ? `${a}.${b}.${c} ${t}` : t; }
  }
}

function collectFrameworks(blocks) {
  const used = new Map();
  let section = '';
  for (const blk of blocks) {
    if (blk.type === 'h' && blk.level <= 2) section = blk.num;
    if (blk.type !== 'basis') continue;
    for (const k of blk.keys) {
      if (!FRAMEWORKS[k]) throw new Error(`Unknown framework key "${k}". Valid keys: ${Object.keys(FRAMEWORKS).join(', ')}`);
      if (!used.has(k)) used.set(k, []);
      if (section && !used.get(k).includes(section)) used.get(k).push(section);
    }
  }
  return [...used.entries()].map(([k, s]) => ({ ...FRAMEWORKS[k], sections: s }));
}

// ---------- rendering ----------
const cellBorder = { style: BorderStyle.SINGLE, size: 4, color: BORDER };
const borders = { top: cellBorder, bottom: cellBorder, left: cellBorder, right: cellBorder };

function table(head, rows, widthsIn) {
  const cols = head.length;
  const lens = head.map((h, i) => Math.max(h.length, ...rows.map((r) => String(r[i] || '').length)));
  const weights = widthsIn || lens.map((l) => Math.min(Math.max(l, 6), 60));
  const sum = weights.reduce((x, y) => x + y, 0);
  const widths = weights.map((w) => Math.floor((w / sum) * CONTENT_W));
  widths[cols - 1] += CONTENT_W - widths.reduce((x, y) => x + y, 0);
  const cell = (text, w, isHead) => new TableCell({
    width: { size: w, type: WidthType.DXA }, borders,
    shading: isHead ? { type: ShadingType.CLEAR, color: 'auto', fill: HEAD_FILL } : undefined,
    margins: { top: 50, bottom: 50, left: 80, right: 80 },
    children: String(text || '').split(/<br\s*\/?>/i).map((part) => new Paragraph({ spacing: { after: 0 }, children: runs(part, { size: 18, bold: isHead || undefined, color: isHead ? NAVY : undefined }) })),
  });
  return [
    new Table({
      width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: widths,
      rows: [
        new TableRow({ tableHeader: true, cantSplit: true, children: head.map((h, i) => cell(h, widths[i], true)) }),
        ...rows.map((r) => new TableRow({ cantSplit: true, children: head.map((_, i) => cell(r[i], widths[i], false)) })),
      ],
    }),
    new Paragraph({ spacing: { after: 120 }, children: [] }),
  ];
}

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}

function imageBlock(file, caption) {
  const { w, h } = pngSize(file);
  const width = Math.min(CONTENT_PX, w);
  const out = [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 60 }, children: [new ImageRun({ type: 'png', data: fs.readFileSync(file), transformation: { width, height: Math.round((h * width) / w) } })] })];
  if (caption) out.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 160 }, children: [new TextRun({ font: FONT, text: caption, italics: true, size: 18, color: GREY })] }));
  return out;
}

const hasMmdc = (() => { try { execFileSync('mmdc', ['--version'], { stdio: 'ignore' }); return true; } catch { return false; } })();
let diagramCount = 0;
function mermaid(src, srcDir) {
  diagramCount += 1;
  const caption = `Figure ${diagramCount}`;
  if (hasMmdc) {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'mmd-'));
    const inFile = path.join(dir, 'd.mmd');
    const outFile = path.join(dir, 'd.png');
    fs.writeFileSync(inFile, src);
    try {
      execFileSync('mmdc', ['-i', inFile, '-o', outFile, '-w', '1600', '-b', 'white', '-q'], { stdio: 'ignore', cwd: srcDir });
      return imageBlock(outFile, caption);
    } catch { /* fall back to source */ }
  }
  return [...code(src), new Paragraph({ spacing: { after: 160 }, children: [new TextRun({ font: FONT, text: `${caption} (diagram source; install mmdc to render it as an image)`, italics: true, size: 18, color: GREY })] })];
}

function code(text) {
  return text.split('\n').map((l, i, all) => new Paragraph({
    spacing: { after: i === all.length - 1 ? 160 : 0, line: 240 },
    shading: { type: ShadingType.CLEAR, color: 'auto', fill: 'F4F6F8' },
    children: [new TextRun({ font: MONO, size: 17, text: l || ' ' })],
  }));
}

function basisParagraph(blk) {
  const names = blk.keys.map((k) => FRAMEWORKS[k].name);
  const joined = names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`;
  return new Paragraph({
    spacing: { after: 160, line: 252 }, indent: { left: 120 }, keepNext: true,
    border: { left: { style: BorderStyle.SINGLE, size: 18, color: TEAL, space: 8 } },
    shading: { type: ShadingType.CLEAR, color: 'auto', fill: 'EEF7F7' },
    children: [
      new TextRun({ font: FONT, text: 'Based on ', bold: true, color: TEAL, size: 19 }),
      new TextRun({ font: FONT, text: joined, bold: true, color: NAVY, size: 19 }),
      new TextRun({ font: FONT, text: `: ${blk.note}`, color: GREY, size: 19 }),
    ],
  });
}

function body(blocks, srcDir) {
  const out = [];
  let h1 = 0;
  let anchor = 0;
  for (const b of blocks) {
    if (b.type === 'h') {
      const level = [HeadingLevel.HEADING_1, HeadingLevel.HEADING_2, HeadingLevel.HEADING_3, HeadingLevel.HEADING_4][b.level - 1];
      if (b.level === 1) h1 += 1;
      const text = b.text.replace(/`/g, '');
      const child = b.level <= 2 ? new Bookmark({ id: (b.anchor = `S${(anchor += 1)}`), children: [new TextRun({ text })] }) : new TextRun({ text });
      out.push(new Paragraph({ heading: level, pageBreakBefore: b.level === 1 && h1 > 1, children: [child] }));
    } else if (b.type === 'p') out.push(new Paragraph({ spacing: { after: 120, line: 276 }, children: runs(b.text) }));
    else if (b.type === 'basis') out.push(basisParagraph(b));
    else if (b.type === 'note') out.push(new Paragraph({ spacing: { after: 160 }, indent: { left: 120 }, border: { left: { style: BorderStyle.SINGLE, size: 18, color: '2F6DB5', space: 8 } }, shading: { type: ShadingType.CLEAR, color: 'auto', fill: 'E8F1FA' }, children: runs(b.text, { size: 20 }) }));
    else if (b.type === 'ul' || b.type === 'ol') {
      for (const it of b.items) out.push(new Paragraph({ numbering: { reference: b.type === 'ul' ? 'bullets' : 'numbers', level: it.level, instance: b.type === 'ol' ? blocks.indexOf(b) : undefined }, spacing: { after: 60, line: 264 }, children: runs(it.text) }));
      out.push(new Paragraph({ spacing: { after: 60 }, children: [] }));
    } else if (b.type === 'table') out.push(...table(b.head, b.rows));
    else if (b.type === 'code') out.push(...code(b.text));
    else if (b.type === 'mermaid') out.push(...mermaid(b.text, srcDir));
    else if (b.type === 'image') {
      const f = path.resolve(srcDir, b.file);
      if (fs.existsSync(f) && /\.png$/i.test(f)) out.push(...imageBlock(f, b.caption));
      else out.push(new Paragraph({ children: [new TextRun({ font: FONT, text: `[image not found: ${b.file}]`, color: 'B91C1C' })] }));
    } else if (b.type === 'pagebreak') out.push(new Paragraph({ children: [new PageBreak()] }));
  }
  return out;
}

function cover(meta, frameworks, blocks) {
  const out = [];
  out.push(new Paragraph({ spacing: { before: 1200, after: 120 }, border: { bottom: { style: BorderStyle.SINGLE, size: 18, color: NAVY, space: 12 } }, children: [new TextRun({ font: FONT, text: meta.title || 'Document', bold: true, color: NAVY, size: 60 })] }));
  if (meta.subtitle) out.push(new Paragraph({ spacing: { before: 160, after: 300 }, children: [new TextRun({ font: FONT, text: meta.subtitle, color: GREY, size: 28 })] }));
  if (meta.summary) out.push(new Paragraph({ spacing: { after: 360, line: 300 }, children: runs(meta.summary, { size: 22 }) }));
  const rows = [['Document ID', meta.docId], ['Version', meta.version || '1.0'], ['Date', meta.date], ['Owner', meta.owner], ['Audience', meta.audience], ['Classification', meta.classification || 'Internal']].filter((r) => r[1]);
  out.push(...table(['Item', 'Value'], rows, [2.2, 7.8]));
  if (meta.history.length) {
    out.push(new Paragraph({ spacing: { before: 120, after: 80 }, keepNext: true, children: [new TextRun({ font: FONT, text: 'Version history', bold: true, color: NAVY, size: 22 })] }));
    out.push(...table(['Version', 'Date', 'Author', 'Change'], meta.history, [1.2, 1.6, 2.2, 5.0]));
  }
  if (frameworks.length) {
    out.push(new Paragraph({ spacing: { before: 120, after: 80 }, keepNext: true, children: [new TextRun({ font: FONT, text: 'Frameworks and standards this document is based on', bold: true, color: NAVY, size: 22 })] }));
    out.push(...table(['Framework', 'Edition / source', 'Sections'], frameworks.map((f) => [f.name, `${f.ref} (${f.url})`, f.sections.join(', ')]), [2.6, 5.2, 2.2]));
  }
  out.push(new Paragraph({ children: [new PageBreak()] }));
  out.push(new Paragraph({ spacing: { after: 160 }, children: [new TextRun({ font: FONT, text: 'Contents', bold: true, color: NAVY, size: 30 })] }));
  for (const b of blocks.filter((x) => x.type === 'h' && x.level <= 2)) {
    b.anchor = b.anchor || '';
    out.push(new Paragraph({ indent: { left: b.level === 2 ? 440 : 0 }, spacing: { after: b.level === 1 ? 40 : 0 }, children: [new InternalHyperlink({ anchor: `S${blocks.filter((x) => x.type === 'h' && x.level <= 2).indexOf(b) + 1}`, children: [new TextRun({ font: FONT, text: b.text.replace(/`/g, ''), size: b.level === 1 ? 21 : 19, bold: b.level === 1, color: b.level === 1 ? NAVY : '333333' })] })] }));
  }
  return out;
}

async function main() {
  const [src, outFile] = process.argv.slice(2);
  if (!src || !outFile) { console.error('Usage: node build-docx.cjs <source.md> <output.docx>'); process.exit(2); }
  const { meta, body: md } = frontMatter(fs.readFileSync(src, 'utf8'));
  const blocks = parse(md);
  number(blocks, meta.numbering);
  const frameworks = collectFrameworks(blocks);
  const content = body(blocks, path.dirname(path.resolve(src)));
  const head = new Header({ children: [new Paragraph({ tabStops: [{ type: TabStopType.RIGHT, position: CONTENT_W }], border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: BORDER, space: 6 } }, children: [new TextRun({ font: FONT, text: meta.title || '', size: 17, color: GREY }), new TextRun({ font: FONT, text: `\t${meta.docId || ''}  |  v${meta.version || '1.0'}`, size: 17, color: GREY })] })] });
  const foot = new Footer({ children: [new Paragraph({ tabStops: [{ type: TabStopType.RIGHT, position: CONTENT_W }], children: [new TextRun({ font: FONT, text: `${meta.classification || 'Internal'}  |  ${meta.date || ''}`, size: 17, color: GREY }), new TextRun({ font: FONT, size: 17, color: GREY, children: ['\tPage ', PageNumber.CURRENT, ' of ', PageNumber.TOTAL_PAGES] })] })] });
  const doc = new Document({
    creator: meta.owner || 'Engineering', title: meta.title, description: meta.subtitle || meta.title,
    styles: {
      default: {
        document: { run: { font: FONT, size: 21 }, paragraph: { spacing: { after: 120, line: 276 } } },
        heading1: { run: { font: FONT, size: 34, bold: true, color: NAVY }, paragraph: { spacing: { before: 120, after: 200 }, keepNext: true } },
        heading2: { run: { font: FONT, size: 27, bold: true, color: NAVY }, paragraph: { spacing: { before: 300, after: 140 }, keepNext: true } },
        heading3: { run: { font: FONT, size: 23, bold: true, color: TEAL }, paragraph: { spacing: { before: 220, after: 100 }, keepNext: true } },
        heading4: { run: { font: FONT, size: 21, bold: true, color: NAVY }, paragraph: { spacing: { before: 160, after: 80 }, keepNext: true } },
      },
    },
    numbering: { config: [
      { reference: 'bullets', levels: [0, 1, 2].map((l) => ({ level: l, format: LevelFormat.BULLET, text: ['•', '–', '◦'][l], alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500 + l * 440, hanging: 280 } } } })) },
      { reference: 'numbers', levels: [0, 1, 2].map((l) => ({ level: l, format: [LevelFormat.DECIMAL, LevelFormat.LOWER_LETTER, LevelFormat.LOWER_ROMAN][l], text: `%${l + 1}.`, alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 560 + l * 440, hanging: 400 } } } })) },
    ] },
    sections: [{
      properties: { page: { size: { width: PAGE_W, height: PAGE_H }, margin: { top: 1300, bottom: 1200, left: MARGIN, right: MARGIN, header: 560, footer: 500 } }, titlePage: true },
      headers: { default: head, first: new Header({ children: [new Paragraph({ children: [] })] }) },
      footers: { default: foot, first: new Footer({ children: [new Paragraph({ children: [] })] }) },
      children: [...cover(meta, frameworks, blocks), ...content],
    }],
  });
  fs.mkdirSync(path.dirname(path.resolve(outFile)), { recursive: true });
  fs.writeFileSync(outFile, await Packer.toBuffer(doc));
  console.log(`${outFile}: ${blocks.filter((b) => b.type === 'h').length} headings, ${blocks.filter((b) => b.type === 'basis').length} "Based on" statements, ${frameworks.length} frameworks, ${diagramCount} diagrams${hasMmdc ? '' : ' (mmdc not installed: diagrams kept as source)'}`);
}

main().catch((e) => { console.error(e.message); process.exit(1); });
