# Open questions and decisions

Questions that came up during unattended batch runs. **Needs you** lists what only the owner can
do. **Decisions** lists what a session chose on its own so it could keep going: the question,
the choice, why, the step, and how to undo it.

## Needs you

### S142 (batch Q2): desktop auto-update needs a signing key and release settings

The Tauri updater only installs an update whose signature matches a public key built into the
app. None of that exists yet, and a session should not create it, because whoever holds the
private key can push code to every installed copy.

What is needed from you:
1. **A key pair.** Run `npx tauri signer generate -w ~/.tauri/labkit.key` on your own machine and
   keep the private key and its password somewhere safe (a password manager). Losing it means
   installed copies can never update again without a manual reinstall.
2. **Two repository secrets** (GitHub → Settings → Secrets and variables → Actions):
   `TAURI_SIGNING_PRIVATE_KEY` (the file's content) and `TAURI_SIGNING_PRIVATE_KEY_PASSWORD`.
3. **The public key** (the `.pub` file's content) committed into `src-tauri/tauri.conf.json`
   under `plugins.updater.pubkey`. It is public, so a session can paste it in once you give it.
4. **A choice of update source.** The plain option is GitHub Releases with a `latest.json`
   (endpoint `https://github.com/svgbml/labkit_public/releases/latest/download/latest.json`);
   `release.yml` would then upload the signed `.exe` plus its `.sig` and that `latest.json`.
5. **A yes to changing `release.yml`.** `CLAUDE.md` says sessions never change release
   settings, so the workflow change needs your go-ahead.

Once 1–5 are there, S142 is about one session's work: add `tauri-plugin-updater` (Cargo and
npm), the `updater` capability, `createUpdaterArtifacts` in the bundle settings, a check on
start-up in the desktop build only (with an *Update installeren* prompt), and the release
workflow change.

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
