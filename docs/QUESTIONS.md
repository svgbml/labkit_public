# Open questions and decisions

Questions that came up during unattended batch runs. **Needs you** lists what only the owner can
do. **Decisions** lists what a session chose on its own so it could keep going: the question,
the choice, why, the step, and how to undo it.

## Needs you

Nothing at the moment.

## Done with the owner

### S142 (batch Q2): desktop auto-update
On 2026-12-01 the owner made the signing key pair on their own machine, stored the private key and
its password as the repository secrets `TAURI_SIGNING_PRIVATE_KEY` and
`TAURI_SIGNING_PRIVATE_KEY_PASSWORD`, gave the public key, chose GitHub Releases as the update
source and approved the change to `release.yml`. The private key stays with the owner: whoever
holds it can push code to every installed copy, and losing it means installed copies can never
update again without a manual reinstall. A local `npm run dist` now needs both variables set.

## Decisions

### F1a: how to re-plan phase 10 (before S125)
- **Question:** the roadmap asked for an init registry and for templating hidden tools. Build
  those as planned, or reuse what phase 16 and S163 already made?
- **Chosen:** reuse. `mountLazy()` from S163 becomes the registry; "templates" shrink to the gel
  editor and whatever the measurement still shows as large (S127). S122–S124 keep their ideas
  but now come after the lazy steps, because they measure the start-up that is left. The new
  rows are in the *Phase 10* section of the roadmap.
- **Why:** the batch row itself says lazy mounting may solve most of it, and a second registry
  next to `mountLazy()` would be two ways to do one thing. It also lowers the memory peak in
  *Known bugs*.
- **Undo:** `git revert` the commit `docs: F1a fase 10 opnieuw gepland`; the old rows come back.

### S123: a splash screen in the desktop app
- **Question:** build a splash for the Windows app while the page loads?
- **Chosen:** no.
- **Why:** after F1a the page reaches DOMContentLoaded in about 84 ms, so a splash would only
  flash. A Tauri build also can't be tested in these sessions (`tauri-check.yml` only compiles it).
- **Undo / later:** if the installed app turns out slow to show its window, set the window's
  `backgroundColor` in `src-tauri/tauri.conf.json` to the theme's background first (no white
  flash), and build a splash only if that is not enough.

### S126: how a run finds the tool of a field that is not on the page
- **Question:** `toolOf()` in `src/engines/projects.js` finds the tool a saved field belongs to
  through the page. A tool that waits to be mounted has no fields there. Keep a static map from
  field id to tool, or wake the tools?
- **Chosen:** wake all waiting tools once, the first time `toolOf()` misses an id.
- **Why:** it only runs when a run starts, stops or switches, and each of those reloads the page,
  so start-up stays lazy. A static map would have to be kept in step with every tool's ids by hand.
- **Undo:** in `toolOf()`, drop the `allWoken` branch, then build a map from field id to tool (for
  example at build time from `src/shell/sections/` and the components) if run operations need to
  stay lazy.

### S127: templates for hidden tools
- **Question:** the old plan moved hidden tools into `<template>`. After lazy mounting, is that
  still worth building?
- **Chosen:** no. Only qPCR-plaatindeling is above the ~200-node line from the re-plan (224 nodes,
  its plate designer), and all hidden tools together hold 3 084 of the 4 435 nodes at load.
- **Why:** what is left per tool is its heading and source line, which the start-up translation
  and the search read. Moving those into templates would save a few thousand cheap nodes and add a
  second way to render a tool. The memory and start-up gains came from lazy mounting.
- **Undo / later:** if a future measurement wants fewer nodes, build qPCR's plate designer in
  `calc.qplate` on first open instead of at module load (`src/legacy/nt/46_qplate.js`).

### S129: carry on after a step that is only partly done
- **Question:** `CLAUDE.md` says to stop after marking a step 🔨. S129 (the gel worker) turned out
  far bigger than 30 minutes. Stop batch F1c there, or go on?
- **Chosen:** mark S129 🔨 with a handoff note, skip S130 and S133 (they need S129), and do S131 and
  S132, which only need S125.
- **Why:** your brief says to stop a batch only when continuing needs you. S131 and S132 do not
  depend on the worker.
- **Undo:** nothing to undo; S129's row lists what is left.

### S131, S132: speed-ups the measurements did not ask for
- **Question:** build the planned fit worker, visible-only chart redraws, rAF batching, a canvas
  text cache, diff undo, virtual tables, throttled saves and an IndexedDB move anyway?
- **Chosen:** no. Only the one slow spot the measurements found was fixed (the exact HWE test,
  S131). The numbers are in the S131 and S132 rows.
- **Why:** phase 10 says no speed-up without a before and after number. Every other measurement
  was already well inside budget, and virtual tables would break the code that reads tables from
  the page (paste, `tblSnap`, the report and the validation cases).
- **Undo / later:** reopen a row when a measurement crosses a budget, for example typing in a
  table of more than ~1 500 rows (`perf_budget.py` `INP_MS`), or `localStorage` nearing its quota.

### S166: the id column for IrisPlex
- **Question:** the HIrisPlex-S and HIrisPlex templates of the webtool use `sampleid` in
  lowercase. The IrisPlex template link (`/examples/irisplex.csv`) returns 404. Which spelling for
  IrisPlex?
- **Chosen:** `sampleid` for all three panels (`ID_COL` in `src/lib/hiris.js`).
- **Why:** both templates that could be read use it, and the webtool is one program for all three
  systems.
- **Undo:** if the IrisPlex template turns out different, give `csvHeader()` a per-panel id column.

### S185: how large a job the own alignment engine takes
- **Question:** the first limits (20 sequences of 2 000 letters each) allowed a job that takes
  40 s, even in the worker. Lower the per-sequence limits, or cap the total work?
- **Chosen:** keep 20 and 2 000 as outer limits and cap the sum over all pairs of length × length
  at 3·10⁷ (`MSA_MAX_CELLS` in `src/lib/progressive.js`, about 1.5 s). The note in the panel now
  gives "ten of five hundred letters" as the example.
- **Why:** the cost grows with the number of pairs times both lengths, so a cap on that sum lets
  many short or a few longer sequences through and stops only the slow mixes. Anything larger
  belongs at EBI anyway.
- **Undo:** change `MSA_MAX_CELLS`; the unit test `grenzen` checks both sides of it.

### S130: two stacked canvases for the gel editor
- **Question:** the plan asked for a layered gel canvas: the photo on one canvas and the lanes,
  bands and labels on a second one on top. Build that?
- **Chosen:** no. Only the part the measurement pointed at was fixed: the on-screen canvas is no
  longer recreated on every render (45 → 3 style recalculations while dragging a lane).
- **Why:** what is left per frame is rasterizing a full-size canvas. A transparent overlay canvas
  of the same size would still be repainted at that size every frame, and `gfRender()` works out
  the margins from the labels, so the photo's position changes with them. Splitting it touches the
  whole figure renderer for a gain the measurement does not show.
- **Undo / later:** if dragging feels slow on a real machine, measure there (with GPU) first. The
  split would be an overlay canvas over `#gf-cv` with `pointer-events: none`, drawn by the part of
  `gfRender()` after `x.drawImage(P.c, Lm, T)`.

### S133: WebAssembly for the gel editor
- **Question:** build WebAssembly for the heaviest image steps?
- **Chosen:** no, marked ✖. The step's own condition was "only if S129 isn't enough".
- **Why:** after S129 every gel measurement is inside its budget (a 2400 px photo loads with a
  longest task of 106–156 ms against 250 ms). WebAssembly would need a compiler toolchain that
  neither this project nor its CI has, and a second copy of code behind the validation cases.
- **Undo / later:** reopen S133 when a real photo crosses a budget in `tests/perf_budget.py`.
  Start with *Automatisch rechtzetten* (225 ms on a 2400 px photo), which could also go through the
  gel worker like the load path.

