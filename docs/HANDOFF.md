# HANDOFF: where this repo stands and how to pick it up

Plain handoff for any coding AI (Claude, Grok, Codex, ChatGPT...) or person. Duff, Nov 26, 2026:
"keep logs for another ai to build where you stop". **Update this file in every PR.** Rules and
commands: AGENTS.md. Why things are the way they are: docs/DECISIONS.md.

A game made from this template keeps its own copy of this file (rename the sections to the game):
current state, live links, open PRs, the 8.5 plan + review scores, next steps, build/test, gotchas,
and a newest-first log.

## Current state (2026-11-26, main `77354bb`)
- This is the **starter template**, not a game. Godot 4.8 (4.8.x only; CI fails on drift),
  GDScript, widescreen 960x540 base (sensor landscape), Compatibility renderer, Android APK + web zip.
- Milestone 0 (foundation) is done: items 1-19 in docs/MILESTONE0.md. A new game starts at Milestone 1.
- Recent merges: #22-#24 Eyes (a cloud session drives the running game, docs/EYES.md), #25 Godot
  4.7-only CI gate, #26 Web export + itch-ready zip (`<repo>_web.zip` on the `dev` release), #27
  studio mascot rule (docs/MASCOT.md).
- Open PRs: none.
- Live: no Pages site (a template has nothing to play). APK + web zip: Releases -> `dev`.

## Standing rules every new game inherits (Duff, Nov 26)
- **8.5 rule:** before a round of work, write what it takes to reach an 8.5/10 blind first-time
  player review, get Duff's OK on one card, then build it in one pass. Blind reviews only when Duff
  asks (he cancelled them on Nov 26).
- **Widescreen** (Duff, Dec 22, 2026): every game opens sideways unless he says otherwise. `tools/check_orientation.py`
  checks the project, and with `--apk` the launch screen of a finished APK. How a game goes upright: docs/NEW_GAME.md.
- **Handoff log:** keep `docs/HANDOFF.md` current in every PR (this file is the template).
- **Mascot:** the three-eyed fox is a rare cameo in every game, never a pal, never game-ruining. Duff
  OKs the art on a card first. docs/MASCOT.md.
- Anything green merges itself (game repos), after the fresh-eyes gate (docs/FRESH_EYES.md).

## Waiting on Duff
- Settings -> Template repository (tick it). Duff's `KEYSTONE_PASS` secret unlocks the encrypted
  keystone committed to the repository. If the secret is missing or wrong, the Android build fails
  with no fallback key (docs/SIGNING.md).
- First real audio upload from his phone through `assets/audio/inbox/` (docs/AUDIO.md) proves the intake.

## Next steps, in order
1. Start a game from the template: docs/NEW_GAME.md. Milestone 1 = its core loop.
2. Copy Eyes (tools/eyes, docs/EYES.md) and the web export job into the game repos that lack them
   (Lethemoor and Rush already have Eyes).
3. Ideas waiting in QUEUE.md (Nov 22): installed-APK smoke test, bug-report replay, save migration test.

## Build and test (cloud sandbox)
- Gate C checks PR milestones against commit subjects and changed paths. Run
  `sh tools/test_gate_c.sh` for fixtures. See `standards/12-testing.md` for comparison rules.
- Godot 4.8-stable Linux zip from GitHub releases -> `/usr/local/bin/godot`; fresh clone:
  `godot --headless --path . --import`. Once per clone: `git config core.hooksPath .githooks`.
- Before every push: `tools/test.sh` -> `TESTS PASS`, then `tools/autoplay.sh` -> `AUTOPLAY PASS`.
- Eyes: `tools/eyes/setup.sh` once, then
  `xvfb-run -a -s "-screen 0 1920x1080x24" node tools/eyes/eyes.mjs tools/eyes/smoke.json` -> `EYES PASS`.
- CI: `gh api repos/duffpowell-commits/godot-game-starter/actions/runs?per_page=3` (GraphQL is blocked).

## Gotchas
- Docs-only pushes skip the test gate; any `.gd/.tscn/.tres/.cfg/.json/.txt` change needs a fresh
  `tools/test.sh` on that exact tree or the push guard blocks it.
- Rule-locked files (AGENTS.md, standards/, .claude/, .githooks/, CLAUDE.md top + rules sections)
  get a RULE CHANGE `rule-lock` status (the `duff-ok` label was retired Dec 17). Put rule changes in
  their own PR; the fresh-eyes reviewer names each rule file; Torque makes the merge call.
- Commit and push in separate commands. Never force push or push to main.
- After an engine upgrade delete `.godot/imported/` (stale cache = T-pose).

## Log (newest first)
- 2026-12-24 Claude: menu + UI toolkit, PR #40 (draft, not merged). `addons/`: Maaack's Menus Template 1.8.1,
  gohud 1.3.0 (`medieval_dark`), Juicee 2.0.1, Post Effect Stack 0.2.3, each with its LICENSE and an
  `addons/SOURCES.md` row. Opt-in: nothing enabled or autoloaded, and both export presets leave it all
  out (`test_toolkit_stays_out_of_exports`), because shipping fonts/logos needs their notices packed too.
  Adoption recipe (un-exclude + `include_filter` notices, proven for gohud): `docs/MENU_TOOLKIT.md`.
  Blocked, not vendored: Theme Assist (store.godotengine.org) and Kenney's UI Theme (itch.io), both
  refused by the cloud sandbox proxy (HTTP 403); needs the hosts allowed or the zips uploaded.
  Brand lint allows "logo" images only at exact paths in `addons/THIRD_PARTY_LOGOS.txt`.
- 2026-12-22 Claude: widescreen is the template's default (docs/DECISIONS.md). Base 960x540, sensor landscape, every
  starter screen laid out wide, `test_wide_screens_fit` + `WIDE PASS` + `THUMB SCROLL PASS` + `SHEET TOUCH PASS`,
  `tools/check_orientation.py` in the repo doctor (its self-test: `tools/test_orientation.py`). A finger drag that starts on a button now scrolls its list; before, only the gaps did. Open: a
  web build held upright in a phone browser still draws, but small (WRR PR #53 has a turn-your-phone screen to port).
- 2026-12-20 Claude: re-pinned the pull source to Foxboard main @ 9081cca (PR #25 merge; `library/` on main) and merged starter main into the branch.
- 2026-12-18 Claude: `tools/pull_assets.py` (+ self-test, `docs/ASSET_LIBRARY.md`) pulls pinned, hash-checked assets from the Foxboard library into `assets/lib/` with `ASSETS.lock`; budget and triangle tallies; `--verify` for game CI. Foxboard lane Day 0.
- 2026-12-17 Codex, starter cleanup from 9de28363. Repo doctor checks the game icon, Android identity, signing files and export presets. Save.read_profile() and Save.write_profile() keep unlocks separate from the run. Master volume persists and UI clicks follow SFX. Claude reviews the pinned PR head.
- 2026-11-26 19:55 UTC Claude: wrote this file (handoff refresh across every project).

- 2026-12-07 Codex, T-045. Test, web and Android build jobs use a read-only repository token. Main publication jobs consume the same run's artifacts and keep the existing dev release names and APK-before-manifest ordering. Run `python3 tools/test_build_permissions.py` from the root to check the permission and publication boundaries. Independent review pending.
