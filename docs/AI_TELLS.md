# AI tells: the maintained list

Duff, Dec 18 2026: "Audit the harness for usual AI indicators and make it a rule and hook it that we
avoid anything flagged as AI. Meaning Claude loves lanterns."

Two halves:
- **Census (deterministic):** `tools/ai_tell_census.py`, word lists and thresholds in
  `tools/ai_tells.json`, self-test `tools/test_ai_tells.sh`, CI `.github/workflows/ai_tells.yml`.
  Numbers per unit, posted on every PR. Any flag not in `AI_TELL_BASELINE.txt` fails the `ai-tell` check.
- **Charter (judgement):** what a census can't see. It's a reviewer checklist item for the fresh-eyes
  charter (`docs/FRESH_EYES.md`, a rule-locked file, so it goes in its own PR).

A "unit" is each `.tscn`/`.tres`, each `.gd` (most of our games build scenes in code, so the script is
the scene), each declared level file, plus `(asset files)` and `project.godot`. Only shipped paths
count: `docs/ tools/ tests/ grok_art/ marketing/ page_kit/ ...` are skipped (`not_shipped` in the JSON).
`export_presets.cfg` decides the rest: a file that EVERY preset's `exclude_filter` matches never ships,
so it isn't counted (a file excluded from Android but not Web still ships, and still counts).

## The list

| id | indicator | how it's detected | flags at |
|---|---|---|---|
| M | **Motif props**, the lantern class: atmosphere props a builder reaches for by default. Classes: light_props (lantern, lamp, candle, torch, brazier, sconce, chandelier), carrion_birds, bones, cobwebs, moons, glow_crystals (crystal, rune, orb), glow_fungi, motes (firefly, ember, wisp), cogs, shackles | Word tokens (camelCase and digits split: `Lantern3` -> lantern) in res:// file names, node names (`[node name=]`, `.name = ""`), string literals (`text` = has a space, player-facing; `key` = no space), asset file names, and level glyphs from the game's declared legend (`placed`). Engine identifiers (`fog_density`) are never read. | 6 undeclared hits in one unit, or 4 placements in one level |
| D1 | Stock Godot icon | `config/icon` file or `icon.svg` contains Godot blue `#478cbf` | any |
| D2 | Godot boot splash | `project.godot` has no `boot_splash/image` and no `boot_splash/show_image=false` | any |
| D3 | Engine default font | no `.ttf/.otf/.woff/.fnt` shipped and no custom font set | any |
| D4 | Engine default UI theme | no Theme, `.theme`, `Theme.new()` or `StyleBoxFlat` anywhere | any |
| D5 | Default sky | `ProceduralSkyMaterial` with no `sky_top_color`/`sky_horizon_color` in the same unit | any |
| D6 | Capsule stand-in | `CapsuleMesh` in a scene or `CapsuleMesh.new()` in shipped code | any |
| D7 | Default node names | nodes still named after their type (`Label`, `Node3D2`) in a `.tscn` | 5 in one scene |
| D8 | Template project name | `config/name` missing, "New Game Project" or "Starter Game" | any |
| P1 | Magenta texture | image with >= 5% near-#FF00FF pixels (missing texture, or a chroma key never removed) | any |
| P2 | Flat fill | image >= 16 px, at least half opaque, whose top 2 RGBA colours are >= 98% of it (names with bg/background/mask exempt) | any |
| P3 | Placeholder file name | art/model name tokens: placeholder, temp, tmp, dummy, untitled, wip, todo, test, copy, new | any |
| P4 | Filler text | player-facing string with lorem ipsum, placeholder, TODO, TBD, "Player 1", "press any key"... | any |
| F | Free pack shipped raw | pack marker (kenney, quaternius, kaykit, mixamo, synty, opengameart, poly pizza) in a shipped art/model path, or in the first 4 MB of a model's bytes | any |
| T | Stock AI prose | player-facing string with: tapestry, testament to, whispers of, echoes of, delve, embark on, a journey awaits, in the heart of, unleash, ancient evil, shadows dance, a sense of, realm of, beckons, palpable, ever-shifting, symphony of | any |
| L1 | Mirror layout | declared level grid >= 92% left-right or top-bottom mirror-symmetric (border ignored) | any |
| L2 | Copied rows | >= 50% of a level grid's inner rows are duplicates | any |
| L3 | Prop grid | >= 8 copies of one instanced scene under one parent in a `.tscn` | any |

Every art/model flag also says **"unreferenced, ships unused"** when no scene, script, resource or
config names the file: dead generated art still goes into the APK.

## Declaring a motif (when the motif IS the design)

`ai_tells.declared.json` at the game's root:

```json
{"motifs": {"light_props": {"source": "docs/design/first_person_design.md",
                            "words": ["lantern"],
                            "units": ["scripts/fp_view.gd", "assets/models/hand_lantern.glb"]}},
 "levels": [{"glob": "rooms/*.txt", "legend": {"L": "light_props"}}]}
```

A declaration covers only the words it lists, in the files it lists. `units` are exact paths, no
patterns; an art or model file is named by its own path. Those hits are still counted and printed on
every run as `DECLARED`; they just don't count toward a flag. Everything else does: another scene full
of lanterns, or candles in the same file as the approved lantern, still flags. Level placements (`placed`)
carry no word, so a declaration never covers them: a level that means to hold 4 or more goes through the
baseline, where Duff sees it.

A declaration without `words` and `units`, or whose `source` isn't a file in this repo (a folder, an
absolute path or an outside path doesn't count), is ignored and flagged (`declared-no-scope`, `declared-no-source`). So is any
malformed entry (`declared-malformed`). A `levels` glob adds the grid checks to the files it matches; a scene
or script it matches still gets every other check. A legend maps one character to one motif name from
`tools/ai_tells.json`. When globs overlap their legends add up; a character given two motifs is flagged
(`level-conflict`) and counts as both. Declaring a motif is a design call, so it's Duff's: agents
propose it in a PR, they don't decide it.

## Baseline

`python3 tools/ai_tell_census.py --write-baseline` writes every current flag id to
`AI_TELL_BASELINE.txt`. Baselined flags print as `AI-TELL BASELINED` on every run, never hidden.
Removing a line is always fine. Adding one is a choice Duff sees in the diff.

## Known limits (what the census can't count)

- Props placed by code loops with computed positions (no node name, no res path, no level glyph) are
  invisible unless their asset path or name carries the motif word.
- Word lists mean word-sense misses: "gear" (equipment) and "chain" (combo) were cut for that reason;
  "orb" or "rune" can still be a legit mechanic. Thresholds and declarations are the release valve.
- PNG app icons aren't checked for the Godot logo, only SVG colours.
- Whether art "looks AI" (style drift, generic fantasy sheen, same-y faces): charter, not census.

## Adding an indicator

Add the word, phrase or threshold to `tools/ai_tells.json`, add a line to the tells fixture in
`tools/test_ai_tells.sh` that proves it fires (see it fail once without the JSON change), and add a
row above.
