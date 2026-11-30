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
- **Why:** the batch row itself says lazy mounting may solve most of it; a second registry next to
  `mountLazy()` would be two ways to do one thing. It also tackles the memory peak in *Known bugs*.
- **Undo:** `git revert` the commit `docs: F1a fase 10 opnieuw gepland`; the old rows come back.

### S126: how a run finds the tool of a field that is not on the page
- **Question:** `toolOf()` in `src/engines/projects.js` finds the tool a saved field belongs to
  through the page. A tool that waits to be mounted has no fields there. Keep a static map from
  field id to tool, or wake the tools?
- **Chosen:** wake all waiting tools once, the first time `toolOf()` misses an id.
- **Why:** it only runs when a run starts, stops or switches, and each of those reloads the page,
  so start-up stays lazy. A static map would have to be kept in step with every tool's ids by hand.
- **Undo:** in `toolOf()`, drop the `allWoken` branch; then build an id → tool map (for example at
  build time from `src/shell/sections/` and the components) if run operations need to stay lazy.
