---
name: architecture-canvas
description: Recover the overview of a codebase that has drifted. Reads the code as it is today and draws ONE pan-and-zoom canvas (one self-contained HTML file) of where everything runs and what actually happens, hop by hop, in the scenarios the user names, with each of their beliefs and confusions checked against the code and pinned as right, wrong, partly, left over or unknown. Use whenever the user says they have lost the overview, "a lot has changed", "I don't understand how X works any more", "map out / visualise what happens when…", "trace the flow from A to B", "how do the database, storage, queue, workers and payments fit together", "is X still used?", or asks for a canvas or a zoomable map of how the architecture really works, even if they never say "diagram". For a presentable multi-view explainer for onboarding other people, use system-views instead. Output is a local HTML file, not an Artifact, unless the user asks for one.
---

# Architecture canvas

The person asking built or owns the system and has lost track of it. They do not want the architecture
as documented; they want it **as the code runs today**, including the parts that surprise them. They
usually give you three things, often tangled together in one paragraph:

- **scenarios**: "what happens when a user signs up, pays, gets a guest pass, uploads a file";
- **beliefs and confusions**: "we still create a project, but chats are independent, I believe", "one
  worker with several apps, I don't really understand how that works";
- **the platforms involved**: a database, object storage, a worker platform, a payment provider.

The deliverable answers all three on one canvas: zones for where code runs and data lives, boxes for the
real functions, tables and buckets, one coloured path per scenario that can be stepped through, and a
verdict pinned next to each belief. One file, `<name>.canvas.js`, describes it; the engine draws it.
The engine is finished and tested: **your job is the investigation and the description.** Don't edit
`assets/` per system.

```
~/.claude/skills/architecture-canvas/
├── SKILL.md                          this file
├── build.py                          <name>.canvas.js → one HTML file, and screenshots (--shots)
├── validate.mjs                      dangling ids, text too long, hops without evidence, misleading edges,
│                                     and with --root <repo>: code paths and line numbers that do not exist
├── arrange.mjs                       suggests (or --write applies) a tidier arrangement of boxes inside zones
├── assets/template.html, layout.js   the engine: layout, routing, zoom/pan, scenarios, search, deep links
└── examples/paperlane.canvas.js      worked example (a fictional app): 8 zones, 30 boxes, 5 scenarios, 5 findings
```

## Workflow

1. **Take the ask apart.** Write down, in the user's own words: each scenario, each belief ("X is
   independent of Y"), each admitted gap ("no idea how Z works"). These become `flows` and `findings`;
   nothing the user said should go unanswered. If they named no scenarios, pick the three to five that
   carry the product (how someone gets in, how they get access or pay, the core action, what runs in
   the background afterwards) and say which you picked. Don't stop to ask unless the repo gives no clue.

2. **Find where code runs.** Deploy and platform config tells you the zones: package and app
   manifests, Dockerfiles, compose and gitops files, serverless and worker definitions, cron and queue
   config, env var names holding URLs and keys. Each place code runs or data lives is a zone. When one
   platform hosts several separately deployed units (two worker apps, three services in one cluster),
   draw them as zones nested in the platform's zone: "how many things do we actually deploy?" is
   usually one of the questions.

3. **Trace each scenario from its trigger, through the code.** Start at the thing the person touches
   (the button's handler, the route, the CLI command) and follow the calls. Keep going across every
   process boundary: when the code enqueues a job, signs an upload URL, registers a webhook or calls
   another service, search for the consumer (the queue name, the route path, the function name passed
   as a string, the bucket key prefix, the env var holding the URL) and continue there. A trace that
   ends at "then a worker does something" has stopped exactly where the user's understanding stopped.
   Record every hop as: who calls whom, what moves, what gets written, and `file:line`.
   - Read the code, not the README, the architecture doc or your memory of how such apps usually work.
     When docs and code disagree, draw the code and make the disagreement a finding.
   - "A lot has changed" means leftovers. Look for rows still written but never read, routes with no
     caller, flags that are always on, two paths doing one job. `git log -S` and `git log --since` on
     the files involved tell you what moved and when. These are often the most valuable things on the
     canvas.
   - For a large repo, hand each scenario to its own Explore agent, asking for the hop list with
     `file:line`; then open the hops that surprise you yourself before drawing them.

4. **Rule on every belief and answer every question.** For each one, find the code that settles it
   and choose a verdict: `right`, `wrong` or `partly` for something they believed; `answer` for
   something they asked without guessing ("where does X end up?"); `legacy` (still there, nothing uses
   it); `surprise` (they did not ask, but would want to know); `unknown` (the repo cannot say: name
   what would, such as a dashboard setting or a production env var). `unknown` is an honest answer; a
   guess drawn as a fact is not. Only call something a belief if the user stated it: when you chose
   the scenarios yourself, the findings are answers and surprises.

5. **Write the description** in the scratchpad as `<name>.canvas.js`, copying the shape of
   `examples/paperlane.canvas.js`.

6. **Validate:** `node ~/.claude/skills/architecture-canvas/validate.mjs <name>.canvas.js --root <repo>`.
   Fix every ERROR: with `--root`, a `code` path that does not exist or a line past the end of its
   file is one, because the evidence is the product. Fix the warnings too unless deliberate; "passes
   behind … which the same scenario also visits" means an arrow looks as if it stops at a box it only
   crosses. For those, `node …/arrange.mjs <name>.canvas.js` tries swapping boxes inside each zone and
   prints the moves that help (`--write` applies them). It only tidies within zones; which zone sits
   where is yours to decide, and it is the bigger lever.

7. **Build and look:**
   `python3 ~/.claude/skills/architecture-canvas/build.py <name>.canvas.js [out.html] --shots <scratchpad>/shots`
   (default output `~/Desktop/<name>.html`). Read the PNGs:
   - `all.png`: are the zones in a sensible order, does the whole read left to right? Ignore the
     tangle of arrows here; nobody reads arrows in this view.
   - `flow-<id>.png`: the shape of each scenario. One that zigzags across the canvas wants its zones
     or boxes moved. `flow-<id>-<n>.png` are the same scenario at reading size: check labels over
     labels, a label struck through by an arrow, an arrow through a box.
   - `zone-<id>.png`: text past the edge of a box, a zone `sub` running under a badge.
   A large canvas produces dozens of PNGs. Read `all.png`, every `flow-<id>.png` and every zone; of
   the tiles, the ones whose scenario looked crowded. Rearrange and rebuild. Never report it done
   without having looked.

8. **Report.** Lead with the answers, in the chat, in a few lines: each belief and its verdict, then
   the surprises. Then where the file is and how to move around it. Offer to keep `<name>.canvas.js`
   in the repo (for example `docs/architecture.canvas.js`) so the canvas can be rebuilt when the code
   changes.

## The description

```js
const CANVAS = {
  title: 'Tab title',  eyebrow: 'repo · read at commit abc1234 · 2026-10-01',  heading: 'H1',  lede: 'One or two sentences.',
  zones:    [{ id, label, sub, col, row, in, external, bare }],
  nodes:    [{ id, in, col, row, type, label, sub, mono, lines, code, desc, legacy }],
  flows:    [{ id, label, trigger, outcome, steps: [{ a, b, label, text, code, kind, note } | { at, text, code }] }],
  links:    [{ a, b, label }],
  findings: [{ id, at, verdict, q, a, code }],
};
```

Put the commit and the date in `eyebrow`: the canvas is a snapshot, and its reader should know of when.

**Zone**: a place where code runs or data lives. `in: '<zoneId>'` nests it, to any depth; a zone may
hold boxes and zones side by side. `external: true` (dashed) marks someone else's platform.
`bare: true` makes an invisible container whose only job is to stack zones in one column of its parent
(see `mid` in the example). Keep `sub` short; the validator says when it outgrows the zone.

**The grid.** Every container (the canvas itself, each zone) is a grid, and each thing in it names
its cell with `col`, `row`. A box without `in` sits in the top-level grid among the zones (the person
in the example). A column is as wide as its widest member and a row as tall as its tallest; zones
sharing a column are stretched to the same width. Empty rows and columns collapse, so a skipped number
leaves no gap: to push something away, put something between.

**Box**: one real thing, in its zone's grid at `col`, `row`.
- `label` ≤ 24 characters, `sub` ≤ 38 (≤ 33 with `mono: true` for paths and commands), `lines`: up to
  six short facts under a rule (fields, statuses, what it inserts), ≤ 33 characters each.
- `code`: `path`, `path:line` or `path:from-to`, relative to the repo root, or a list of them. Every
  box except people and third parties has one; the validator asks "where does it live?" otherwise.
  `desc`: the side panel's paragraph.
- `legacy: true` draws it dashed and faded: still in the code, no longer part of how things work.
  `dormant: true` looks the same but is tagged NOT LIVE: configured or written, not reached yet (a
  login provider behind a flag, a route nothing is allowed to call).

| type | colour | use for |
|---|---|---|
| `actor` | white | a person, a page, a screen, a CLI someone types |
| `harness` | grey | an API route, a server function, a handler, glue |
| `proc` | light grey | a step or piece of logic inside something else |
| `store` | yellow | a table, a bucket or prefix, a file, a cache |
| `bg` | green | a worker function, a queue, a scheduled job |
| `llm` | blue | a model call, an agent |
| `svc` | lilac | a third-party service |
| `guard` | mint | an auth check, a paywall, a validation gate |
| `risk` | red | a failure path, a known problem |

**Scenario** (`flows`): `trigger` is what starts it, `outcome` what is true when it ends. Each step is
one hop `a → b` between two boxes, or something that happens `at` one box.
- `label`: what moves, ≤ 20 characters ("presign PUT", "plan = pro"). It sits on the arrow.
- `text`: one sentence for the side panel, in plain words. `code`: the line that proves the hop.
- `kind: 'async'` (dashed) when the caller does not wait for the result: a queue, a scheduler, a
  webhook, a spawned job, and anything that happens later in time (built now, run at container
  start). A callback the caller awaits is a plain call. This is the single most useful distinction on
  the canvas; get it right.
- The arrow points from the caller to the callee, also for reads ("GET bytes" goes worker → bucket).
- The same `a → b` twice in one scenario is drawn as one arrow carrying both step numbers and the
  first label. When the second pass matters, give it its own sentence as an `at` step on `b`.
- Something every request passes through (a proxy, a gateway, a middleware) is drawn in the one
  scenario where it decides something, usually logging in; elsewhere a clause in `text` is enough.
- Past about 16 steps, split the scenario where the person stops waiting ("Upload a file" ends when
  the job is queued; "Processing" starts when it fires). Up to eight scenarios; each gets a colour.

**Link**: a standing relationship no scenario walks, such as a foreign key between two tables.

**Finding**: `q` is the belief or question in the user's words, `a` is what the code does, in two or
three sentences, `code` is the evidence, `at` is the box or zone it is pinned to.

## Arranging it

The engine lays out the grid and routes the arrows; you choose who sits next to whom.

- Read left to right in the order things happen: person, screens, backend, data; background work and
  storage below. Lay the top level out as a grid of zones (`col`, `row`), with a `bare` zone where two
  zones should share a column.
- A caller and what it calls belong in neighbouring cells with nothing between them. Inside a zone,
  put the boxes that are called from the left in the left column, and the ones called from inside or
  from the right in the right column. Line a page up with the function it calls.
- The table or bucket most scenarios touch goes nearest to the functions that touch it.
- At most ~12 boxes per zone and ~50 on the canvas. Past that, leave out what no scenario and no
  finding touches: this is a map of what the user asked about, not an inventory.
- When an arrow still crosses a box of its own scenario, move one of the boxes (or let `arrange.mjs`
  find the swap). `out` / `into` (`'l' | 'r' | 't' | 'b'`) on a step choose the sides the arrow leaves
  and enters by: use them when moving boxes cannot help, and to pull apart two arrows from the same
  box that strike through each other's labels.

## Verify

`--shots` renders the views listed in step 7. Zoomed out below 65% the engine hides arrow labels and
box details, which is why a scenario that does not fit at reading size also comes in tiles. For one
more view, add `--view '<fragment>'` (repeatable): `flow=<id>&step=<n>`, `node=<id>`, `zone=<id>`,
`flow=<id>&zone=<id>`, or any of them with `&theme=light` (headless Chrome follows the system,
usually dark). `node=<id>` on the box where two paths meet is often the picture that answers "is this
the same code path?".

## What the user gets (tell them)

One page: scroll to zoom, drag to pan, `0` fits. Zoomed out it shows zones and box names; zoom in for
fields, paths and arrow labels. The scenario chips (or `1`–`9`) light up one path and dim the rest;
`←` `→` walk it step by step, with the sentence and the code line for each hop in the side panel.
Click a box for what it is, where its code lives, which scenarios pass through it and what it connects
to. The round badges are the answers to their questions; the full list is in the side panel. `/`
searches boxes, paths and findings. The URL keeps the view, so a link opens the same scenario and step.
