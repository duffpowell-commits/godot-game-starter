# pull_assets.py R2 evidence (PR #43)

Library: Foxboard `main` @ `9081cca15dba5ee14fc73d29cdea3e358eb0a62e` (PR #25 merge, `library/` live on main).
Run by Claude on Dec 20, 2026 in a cloud session with Godot 4.8.stable.official.6b1d9928d, headless. The game was a
scratch copy of this branch (`git archive`). The pulled assets are not committed to the starter.
Round 1 answers Codex's fresh-eyes FAIL at `ae5eb7c` (PR review 6430746749).

## Clean pull, verify, wrong-ref verify, Godot import (tool at this PR's head)

`assets/library.pin` contained `9081cca15dba5ee14fc73d29cdea3e358eb0a62e`.

```
$ python3 tools/pull_assets.py --library https://github.com/duffpowell-commits/foxboard --ref 9081cca15dba5ee14fc73d29cdea3e358eb0a62e --pin assets/library.pin --ids prop.food.apple,prop.furniture.chair_cushion --dest assets/lib --allow-placeholder
PULL PASS: 3 assets (2 asked, 1 deps) from https://github.com/duffpowell-commits/foxboard @ 9081cca15dba -> assets/lib
exit 0
$ python3 tools/pull_assets.py --verify --dest assets/lib --pin assets/library.pin
ASSETS VERIFY PASS: 3 assets, 0 bad, commit 9081cca15dba5ee14fc73d29cdea3e358eb0a62e
exit 0
$ python3 tools/pull_assets.py --verify --dest assets/lib --ref 8bb987bd817bf6172fff92732aaa62de98d85de9   # PR #25 head, valid but not the pin
FAIL lock was pulled at 9081cca15dba5ee14fc73d29cdea3e358eb0a62e but --ref expects 8bb987bd817bf6172fff92732aaa62de98d85de9
ASSETS VERIFY FAIL: 3 assets, 0 bad, commit 9081cca15dba5ee14fc73d29cdea3e358eb0a62e (does not match the expected pin)
exit 1
$ godot --headless --path . --import
exit 0  (errors: 0; .import files: 3)
$ godot --headless --path . --script res://load_check.gd
ok res://assets/lib/3d/props/food/apple.glb meshes=1 tris=136 textured=true
ok res://assets/lib/3d/props/furniture/chairCushion.glb meshes=1 tris=198 textured=true
GODOT IMPORT PASS
```

## Resulting ASSETS.lock

```
{
 "assets": {
  "prop.food.apple": {
   "bytes": 14376,
   "license": "CC0-1.0",
   "path": "3d/props/food/apple.glb",
   "sha256": "2a80ab65d5bc2cb4f2bca1e8176cbb591849a288596d4b2e76e411338761a526",
   "source": "sources/kenney-food-kit.md",
   "status": "placeholder",
   "tris_play": 136
  },
  "prop.furniture.chair_cushion": {
   "bytes": 12588,
   "license": "CC0-1.0",
   "path": "3d/props/furniture/chairCushion.glb",
   "sha256": "33544228984857f2cb502b58452fed72157335f9b1caf29e96da5c9094c53fdc",
   "source": "sources/kenney-furniture-kit.md",
   "status": "placeholder",
   "tris_play": 198
  },
  "tex.kenney_food_kit.colormap": {
   "bytes": 10715,
   "license": "CC0-1.0",
   "path": "3d/props/food/Textures/colormap.png",
   "sha256": "75baf74d9483a0fc56ac21ceba346fbe16fc24a2a1bf0524c53e6bbe802e1153",
   "source": "sources/kenney-food-kit.md",
   "status": "placeholder",
   "tris_play": 0
  }
 },
 "commit": "9081cca15dba5ee14fc73d29cdea3e358eb0a62e",
 "library": "https://github.com/duffpowell-commits/foxboard",
 "ref": "9081cca15dba5ee14fc73d29cdea3e358eb0a62e"
}
```

Independent check: `sha256sum` of each pulled file against a separate Foxboard clone at `9081cca` gave 3 of 3 MATCH
(apple.glb `2a80ab65…a526`, chairCushion.glb `33544228…3fdc`, Textures/colormap.png `75baf74d…1153`).

## The two defects, before and after

1. **Expected pin ignored.** The lock was pulled at `9081cca`; `--verify --ref 8bb987bd817bf6172fff92732aaa62de98d85de9`
   (PR #25 head, a valid commit that isn't the pin):
   - tool at `ae5eb7c`: `ASSETS VERIFY PASS: 3 assets, 0 bad` (exit 0)
   - this head: `ASSETS VERIFY FAIL: 3 assets, 0 bad, commit 9081cca… (does not match the expected pin)` (exit 1)
   - this head, pull with `--ref claude/library-seed-day0 --pin assets/library.pin`: `REFUSED: --ref claude/library-seed-day0
     resolves to 8bb987bd…, not the pinned 9081cca…`. sha256 of every file under `assets/lib/` was the same before and after.
2. **Kept entries re-labelled on a pin change.** Covered by fixture tests in `tools/test_pull_assets.py`: a kept entry that
   is dropped from the new manifest, has a new hash, or is retired at the new commit makes the pull refuse with
   `assets/lib/` byte-identical. A pin change whose kept entries all still hold goes through, and `--verify --ref <new>` passes.

## Regression tests seen failing first (tool at ae5eb7c, new tests)

Defect 1, full test file:
```
  File "/home/claude/godot-game-starter/tools/test_pull_assets.py", line 123, in <module>
    assert run("--verify", "--dest", dest, "--ref", B) == 1
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError
```
Defect 2, test file with the defect-1 block removed (so it runs on its own):
```
  File "/tmp/red2/test_pull_assets.py", line 127, in <module>
    assert run("--library", url, "--ref", C, "--ids", "prop.furniture.chair", "--dest", dest) == 1
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError
```
With the fix: `python3 tools/test_pull_assets.py` printed 16 `ok` lines, then `PULL ASSETS PASS`.

## Not checked

- Defect 2 against the real library: no Foxboard commit drops or changes a pulled row yet, so this case is fixture-only.
- Every library row on main is `placeholder`, so real pulls need `--allow-placeholder`. The refusal without that
  flag is covered by the self-test only.
- `tools/autoplay.sh`: no game code changed.
