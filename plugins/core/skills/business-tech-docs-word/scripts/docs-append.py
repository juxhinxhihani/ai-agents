#!/usr/bin/env python3
"""
Append a change record (docs/changes/*.md) to the two living Word documents:

  docs/word/Business-Documentation.docx   <- section "1. Business context"
  docs/word/Technical-Documentation.docx  <- sections 2-7 (+ frontend screenshots)

Rules
- APPEND-ONLY: earlier entries are never edited or removed. A correction is a new entry.
- Idempotent: an entry whose source file is already in the doc is skipped.
- The docs are created on first run from the framework templates (BABOK / arc42).

Usage
  python3 scripts/docs-append.py                       # every staged docs/changes/*.md
  python3 scripts/docs-append.py docs/changes/2026-10-02-login.md
Requires: pip install python-docx
"""
import datetime as dt
import os
import re
import subprocess
import sys

try:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor
except ImportError:
    sys.exit("python-docx missing: pip install python-docx")

ROOT = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip() or os.getcwd()
os.chdir(ROOT)
WORD_DIR = "docs/word"
BUSINESS = f"{WORD_DIR}/Business-Documentation.docx"
TECH = f"{WORD_DIR}/Technical-Documentation.docx"
HISTORY = "Change History (append-only)"
MARK = "Source record:"

BUSINESS_SECTIONS = [
    ("1. Business Need & Objectives", "SMART objectives, problem statement (BABOK: Strategy Analysis)."),
    ("2. Stakeholders & RACI", "Who is Responsible, Accountable, Consulted, Informed."),
    ("3. Scope", "In scope / out of scope."),
    ("4. Business Model", "Business Model Canvas / Lean Canvas summary."),
    ("5. Business Processes", "BPMN as-is and to-be process flows."),
    ("6. Requirements", "User stories (INVEST), MoSCoW priority, acceptance criteria (Gherkin)."),
    ("7. Non-Functional Requirements", "ISO/IEC 25010 quality attributes."),
    ("8. Assumptions, Constraints & Risks", ""),
    ("9. KPIs & Success Metrics", ""),
]
TECH_SECTIONS = [  # arc42
    ("1. Introduction & Goals", "Quality goals, stakeholders."),
    ("2. Constraints", "Technical, organizational, legal."),
    ("3. Context & Scope", "C4 Level 1 — System Context."),
    ("4. Solution Strategy", ""),
    ("5. Building Block View", "C4 Level 2/3 — Containers and Components."),
    ("6. Runtime View", "Key scenarios / sequence diagrams."),
    ("7. Deployment View", "Environments, infrastructure."),
    ("8. Crosscutting Concepts", "Security (OWASP ASVS), logging & observability (OpenTelemetry, Grafana), error handling."),
    ("9. Architecture Decisions", "See ADRs in docs/technical/adr/."),
    ("10. Quality Requirements", ""),
    ("11. Risks & Technical Debt", ""),
    ("12. Glossary", ""),
]


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout.strip()


def set_cell_bg(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def new_doc(path, title, framework, sections):
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)
    doc.add_heading(title, level=0)
    p = doc.add_paragraph(f"Framework: {framework}")
    p.runs[0].italic = True
    doc.add_paragraph(f"Repository: {os.path.basename(ROOT)}  ·  Created: {dt.date.today().isoformat()}")

    doc.add_heading("Document Control", level=1)
    t = doc.add_table(rows=1, cols=5)
    t.style = "Table Grid"
    for i, h in enumerate(["Version", "Date", "Author", "Change", "Source record"]):
        c = t.rows[0].cells[i]
        c.text = h
        c.paragraphs[0].runs[0].bold = True
        set_cell_bg(c, "D9E2F3")
    doc.add_paragraph("")
    for h, hint in sections:
        doc.add_heading(h, level=1)
        doc.add_paragraph(hint or "To be completed.").runs[0].italic = True
    doc.add_page_break()
    doc.add_heading(HISTORY, level=1)
    doc.add_paragraph("Each commit appends one dated entry below. Earlier entries are never modified; "
                      "corrections are made by appending a new entry.").runs[0].italic = True
    os.makedirs(os.path.dirname(path), exist_ok=True)
    doc.save(path)


def parse_record(md):
    title = re.search(r"^#\s+(.+)$", md, re.M)
    title = re.sub(r"^Change Record\s*[-\u2014]\s*", "", title.group(1)).strip() if title else "Change"
    meta = dict(re.findall(r"^\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|$", md.split("## ", 1)[0], re.M))
    meta = {k: v for k, v in meta.items() if k not in ("Field",) and not set(k) <= set("-: ")}
    parts = re.split(r"^##\s+", md, flags=re.M)[1:]
    sections = []
    for part in parts:
        head, _, body = part.partition("\n")
        sections.append((head.strip(), body.strip()))
    return title, meta, sections


def add_inline(par, text):
    # **bold** and `code`
    for tok in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text):
        if not tok:
            continue
        if tok.startswith("**"):
            par.add_run(tok[2:-2]).bold = True
        elif tok.startswith("`"):
            r = par.add_run(tok[1:-1])
            r.font.name = "Consolas"
            r.font.color.rgb = RGBColor(0x8B, 0x00, 0x00)
        else:
            par.add_run(tok)


def add_markdown(doc, body):
    lines = body.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("```"):
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            for c in code:
                r = doc.add_paragraph().add_run(c)
                r.font.name = "Consolas"
                r.font.size = Pt(9)
        elif s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in cells):
                    rows.append(cells)
                i += 1
            i -= 1
            if rows:
                ncol = max(len(r) for r in rows)
                t = doc.add_table(rows=0, cols=ncol)
                t.style = "Table Grid"
                for ri, r in enumerate(rows):
                    cells = t.add_row().cells
                    for ci in range(ncol):
                        cells[ci].text = (r[ci] if ci < len(r) else "").replace("`", "").replace("**", "")
                        if ri == 0:
                            cells[ci].paragraphs[0].runs and setattr(cells[ci].paragraphs[0].runs[0], "bold", True)
                            set_cell_bg(cells[ci], "F2F2F2")
        elif s.startswith("### "):
            doc.add_heading(s[4:], level=4)
        elif re.match(r"^[-*]\s+", s):
            add_inline(doc.add_paragraph(style="List Bullet"), re.sub(r"^[-*]\s+(\[.\]\s+)?", "", s))
        elif re.match(r"^\d+\.\s+", s):
            add_inline(doc.add_paragraph(style="List Number"), re.sub(r"^\d+\.\s+", "", s))
        elif s:
            add_inline(doc.add_paragraph(), s)
        i += 1


def already_has(doc, src):
    return any(MARK in p.text and src in p.text for p in doc.paragraphs)


def bump_version(doc, date, author, change, src):
    t = doc.tables[0]
    last = t.rows[-1].cells[0].text if len(t.rows) > 1 else "0.0"
    try:
        major, minor = last.split(".")
        ver = f"{major}.{int(minor) + 1}"
    except ValueError:
        ver = "0.1"
    cells = t.add_row().cells
    for c, v in zip(cells, [ver, date, author, change, src]):
        c.text = v
    return ver


def append(path, src, title, meta, sections, screenshots=None):
    doc = Document(path)
    if already_has(doc, src):
        print(f"  = {os.path.basename(path)}: already contains {src}, skipped")
        return False
    date = dt.date.today().isoformat()
    author = git("config", "user.name") or os.environ.get("USER", "unknown")
    ver = bump_version(doc, date, author, title, src)

    doc.add_heading(f"{date} · v{ver} · {title}", level=2)
    t = doc.add_table(rows=0, cols=2)
    t.style = "Table Grid"
    info = {k: v.replace("`", "") for k, v in meta.items() if v}
    info.update({"Author": author, "Branch": git("branch", "--show-current"),
                 "Base commit": git("rev-parse", "--short", "HEAD") or "(initial)"})  # real values win
    for k, v in info.items():
        r = t.add_row().cells
        r[0].text, r[1].text = k, v
        r[0].paragraphs[0].runs[0].bold = True
        set_cell_bg(r[0], "F2F2F2")
    for head, body in sections:
        doc.add_heading(head, level=3)
        add_markdown(doc, body)
    seen = {p.text for p in doc.paragraphs}
    screenshots = [x for x in (screenshots or []) if os.path.relpath(x, ROOT) not in seen]  # embed each PNG once
    if screenshots:
        doc.add_heading("Frontend evidence (Playwright MCP)", level=3)
        for png in screenshots:
            try:
                doc.add_picture(png, width=Inches(6))
                cap = doc.add_paragraph(os.path.relpath(png, ROOT))
                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cap.runs[0].italic = True
            except Exception as e:  # corrupt/empty PNG should not block docs
                doc.add_paragraph(f"(could not embed {png}: {e})")
    p = doc.add_paragraph(f"{MARK} {src}")
    p.runs[0].font.size = Pt(8)
    p.runs[0].font.color.rgb = RGBColor(0x80, 0x80, 0x80)
    doc.save(path)
    print(f"  + {os.path.basename(path)}: appended v{ver} — {title}")
    return True


def screenshots_for_branch(limit=12):
    env = {}
    if os.path.exists(".qualitykit.env"):
        for ln in open(".qualitykit.env"):
            m = re.match(r'^(\w+)="?(.*?)"?$', ln.strip())
            if m:
                env[m.group(1)] = m.group(2)
    d = env.get("SCREENSHOT_DIR")
    if not d:
        return []
    br = git("branch", "--show-current").replace("/", "-")
    base = os.path.join(d, br)
    pngs = []
    for r, _, fs in os.walk(base):
        pngs += [os.path.join(r, f) for f in fs if f.lower().endswith(".png") and os.path.getsize(os.path.join(r, f)) > 0]
    return sorted(pngs)[-limit:]


def main():
    records = sys.argv[1:] or [f for f in git("diff", "--cached", "--name-only").splitlines()
                               if re.match(r"^docs/changes/[^_].*\.md$", f)]
    if not records:
        sys.exit("No change record given or staged (docs/changes/*.md).")
    if not os.path.exists(BUSINESS):
        new_doc(BUSINESS, "Business Documentation", "BABOK v3 · Business Model Canvas · BPMN 2.0 · RACI · Gherkin", BUSINESS_SECTIONS)
    if not os.path.exists(TECH):
        new_doc(TECH, "Technical Documentation", "arc42 · C4 model · ADR (MADR) · OWASP ASVS · OpenTelemetry", TECH_SECTIONS)
    shots = screenshots_for_branch()
    changed = False
    for src in records:
        md = open(src, encoding="utf-8").read()
        title, meta, sections = parse_record(md)
        biz = [s for s in sections if s[0].lower().startswith("1.") or "business" in s[0].lower()]
        tech = [s for s in sections if s not in biz]
        print(f"▶ {src}")
        changed |= append(BUSINESS, src, title, meta, biz or [("Business context", "No business impact (technical change).")])
        changed |= append(TECH, src, title, meta, tech, shots)
    if changed and git("rev-parse", "--is-inside-work-tree") == "true":
        subprocess.run(["git", "add", BUSINESS, TECH])
        print("✔ Word docs updated and staged")


if __name__ == "__main__":
    main()
