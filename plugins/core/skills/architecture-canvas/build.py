#!/usr/bin/env python3
"""Build an architecture-canvas HTML from a canvas description, and optionally screenshot it.

    python3 ~/.claude/skills/architecture-canvas/build.py <name.canvas.js> [out.html] [--shots DIR] [--view FRAGMENT ...]

The data file defines exactly `const CANVAS = {...}` (see examples/). This script injects it and the
layout code into the engine (assets/template.html). Output is one self-contained HTML file: open it in
a browser, no server. Default output: ~/Desktop/<name>.html (the working directory if there is no Desktop).

--shots DIR  screenshot it with headless Chrome so the result can be looked at before it is reported done:
             all.png (the whole canvas), flow-<id>.png (each scenario, whole), flow-<id>-<n>.png (the same
             scenario in tiles at reading size, when the whole does not fit at reading size), and
             zone-<id>.png (each zone small enough to read, for the text inside the boxes).
--view FRAG  one more screenshot of the view a link fragment names, e.g. --view 'flow=upload&step=3'
             (needs --shots; may be repeated).
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent
CHROMES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge",
]


VIEW_W, VIEW_H = 1330, 950          # the canvas area of a 1700 x 1050 window
READ_K = 0.72                        # below 0.65 the engine hides arrow labels and box details

FACTS_JS = r"""
const lay = acLayout(structuredClone(CANVAS));
const W = %d, H = %d, K = %f;
const views = [{ name: 'all', frag: '' }];
for (const f of CANVAS.flows || []) {
  views.push({ name: 'flow-' + f.id, frag: 'flow=' + f.id });
  const ns = [...new Set((f.steps || []).flatMap((s) => [s.a, s.b, s.at]))].map((id) => lay.nodes[id]).filter((n) => n && n.x != null);
  if (!ns.length) continue;
  const x0 = Math.min(...ns.map((n) => n.x)) - 60, y0 = Math.min(...ns.map((n) => n.y)) - 70;
  const x1 = Math.max(...ns.map((n) => n.x + n.w)) + 60, y1 = Math.max(...ns.map((n) => n.y + n.h)) + 60;
  if (Math.min((W - 180) / (x1 - x0), (H - 180) / (y1 - y0)) >= 0.66) continue;   // the whole is readable
  const tw = W / K, th = H / K, nx = Math.ceil((x1 - x0) / (tw * 0.9)), ny = Math.ceil((y1 - y0) / (th * 0.9));
  let i = 0;
  for (let r = 0; r < ny; r++) for (let c = 0; c < nx; c++) {
    const cx = nx === 1 ? (x0 + x1) / 2 : x0 + tw / 2 + (c * (x1 - x0 - tw)) / (nx - 1);
    const cy = ny === 1 ? (y0 + y1) / 2 : y0 + th / 2 + (r * (y1 - y0 - th)) / (ny - 1);
    if (!ns.some((n) => n.x + n.w > cx - tw / 2 && n.x < cx + tw / 2 && n.y + n.h > cy - th / 2 && n.y < cy + th / 2)) continue;
    views.push({ name: 'flow-' + f.id + '-' + ++i, frag: 'flow=' + f.id + '&cam=' + Math.round(cx) + ',' + Math.round(cy) + ',' + K });
  }
}
const kids = (id) => Object.values(lay.zones).filter((z) => (z.in ?? null) === id && z.x != null);
const pick = (z) => {
  const inner = kids(z.id);
  if (z.bare) return inner.forEach(pick);
  const fits = Math.min((W - 100) / z.w, (H - 100) / z.h) >= 0.66;
  if (fits || !inner.length) views.push({ name: 'zone-' + z.id, frag: 'zone=' + z.id });
  if (!fits) inner.forEach(pick);
};
kids(null).forEach(pick);
process.stdout.write(JSON.stringify({ t: CANVAS.title || CANVAS.heading || 'Architecture canvas', views }));
""" % (VIEW_W, VIEW_H, READ_K)


def facts_of(data_path: Path) -> dict:
    js = (SKILL / "assets" / "layout.js").read_text() + "\n" + data_path.read_text() + "\n" + FACTS_JS
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    if out.returncode:
        sys.exit(f"could not evaluate CANVAS: {out.stderr.strip()}")
    return json.loads(out.stdout)


def chrome() -> str | None:
    for c in CHROMES:
        if Path(c).exists():
            return c
        found = shutil.which(c)
        if found:
            return found
    return None


def shots(out_path: Path, facts: dict, shot_dir: Path, extra: list[str]) -> None:
    exe = chrome()
    if not exe:
        print("no Chrome or Chromium found: open the file in a browser and look at it yourself")
        return
    shot_dir.mkdir(parents=True, exist_ok=True)
    views = [(v["name"], v["frag"]) for v in facts["views"]]
    views += [("view-" + "".join(ch if ch.isalnum() else "-" for ch in frag.lstrip("#")), frag.lstrip("#")) for frag in extra]
    for name, frag in views:
        png = shot_dir / f"{name}.png"
        url = out_path.resolve().as_uri() + (f"#{frag}" if frag else "")
        subprocess.run(
            [exe, "--headless=new", "--disable-gpu", "--force-prefers-reduced-motion", "--hide-scrollbars",
             "--window-size=1700,1050", "--virtual-time-budget=3000", f"--screenshot={png}", url],
            capture_output=True, text=True, timeout=90,
        )
        print(f"shot  {png}" if png.exists() else f"FAILED {name}")


def main() -> None:
    args = sys.argv[1:]
    shot_dir = None
    extra = []
    while "--view" in args:
        i = args.index("--view")
        if i + 1 >= len(args):
            sys.exit(__doc__)
        extra.append(args[i + 1])
        del args[i:i + 2]
    if "--shots" in args:
        i = args.index("--shots")
        if i + 1 >= len(args):
            sys.exit(__doc__)
        shot_dir = Path(args[i + 1]).expanduser()
        del args[i:i + 2]
    if len(args) not in (1, 2):
        sys.exit(__doc__)
    data_path = Path(args[0]).expanduser()
    name = data_path.name.split(".")[0]
    desktop = Path.home() / "Desktop"
    out_path = Path(args[1]).expanduser() if len(args) == 2 else (desktop if desktop.is_dir() else Path.cwd()) / f"{name}.html"
    facts = facts_of(data_path)
    html = (SKILL / "assets" / "template.html").read_text()
    esc = facts["t"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    html = html.replace("{{TITLE}}", esc, 1)
    html = html.replace("/*__LAYOUT__*/", (SKILL / "assets" / "layout.js").read_text(), 1)
    html = html.replace("/*__CANVAS__*/", data_path.read_text().replace("</script", "<\\/script"), 1)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html)
    print(f"wrote {out_path} ({len(html) // 1024} KB)")
    if shot_dir:
        shots(out_path, facts, shot_dir, extra)


if __name__ == "__main__":
    main()
