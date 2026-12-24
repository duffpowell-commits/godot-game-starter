# Menu + UI toolkit (addons/)

Free, opt-in menu and UI stack for every game made from this starter. Sources, licenses and versions:
`addons/SOURCES.md`. The starter's own title/settings flow (`scenes/title.tscn`, `scripts/ui.gd`) is
unchanged: nothing in `addons/` is enabled, autoloaded or set as main scene by default.

## What is in it
- **Maaack's Menus Template** (`addons/maaacks_menus_template/`): main, options (controls/audio/video
  tabs), pause, credits and loading screens, theme-driven. Menus-only variant: no game template, no
  level manager. Example scenes live in `examples/scenes/`.
- **gohud** (`addons/gohud/`): HUD/menu widget kit, 14 presets. `GoUi.use_preset(GoThemePresets.MEDIEVAL_DARK)`.
  Works without enabling the plugin.
- **Juicee** (`addons/juicee/`): screen shake, hit-stop, squash, sparkles, damage numbers. Enabling
  the plugin registers a `Juicee` autoload; without it, make an instance of `core/juicee.gd` (see
  `scenes/toolkit_demos/juicee_demo.gd`).
- **Post Effect Stack** (`addons/post_effect_stack/` + `addons/post_effect_stack_effects/`): stacked
  post effects. The starter is Compatibility-renderer, so use the **canvas** path (`CanvasPostEffect`
  layer); the compute path is Forward+ only.

## Not in default exports
Both export presets (`export_presets.cfg`, Android + Web) leave out every toolkit folder and
`scenes/toolkit_demos/` (`exclude_filter`), so the starter's APK and web zip ship none of it. That
matters for licensing: the fonts (OFL), the Godot and Git logos (CC BY) and the MIT code need their
notice files shipped with them, and `.md`/`.txt` notices are not resources, so Godot skips them
unless `include_filter` names them. `test_toolkit_stays_out_of_exports` fails if a preset stops
leaving a toolkit folder out.

## Using it in a game
1. Keep the folders you use (and their LICENSE files and `addons/SOURCES.md` rows). Delete the rest.
2. In **both** presets of `export_presets.cfg`, remove the folder's pattern from `exclude_filter` and
   add its notices to `include_filter`. Proven recipe for gohud (Web pack checked, Dec 24):
   `addons/gohud/LICENSE, addons/gohud/THIRD_PARTY_NOTICES.md, addons/gohud/assets/fonts/*/OFL.txt`.
   Others: `addons/juicee/LICENSE.md`; `addons/post_effect_stack/LICENSE` (+ `_effects/LICENSE`);
   Maaack `addons/maaacks_menus_template/LICENSE.txt, addons/maaacks_menus_template/ATTRIBUTION.md,
   addons/maaacks_menus_template/**/LICENSE.txt, addons/maaacks_menus_template/**/License.txt`.
   Then check the exported file list (`godot --headless --export-pack "Web" /tmp/web.zip`, unzip -l).
   Remove that folder from `VENDORED` in `scenes/toolkit_demos/demos.gd` too, or the export test fails.
3. Maaack: enabling the plugin in the editor starts its setup wizard, which copies example scenes and
   can change the main scene and project theme. Prefer instancing the example scenes directly. Its
   layouts are landscape-first (1280x720), which suits the starter's 960x540 widescreen default.
4. Credits: the Godot and Git logos are CC BY; put their credits (Maaack `ATTRIBUTION.md`) in-game.
5. Size: gohud is ~53 MB in the repo (mostly the `arcade_light`/`retro_light` sprites and icons).
   A game that ships one preset should delete the others before un-excluding it.
6. Brand lint: third-party images whose names contain "logo" are allowed only when listed by exact
   path in `addons/THIRD_PARTY_LOGOS.txt`. Delete a line when its file goes.

## Checks
- `tools/test.sh` runs `test_menu_toolkit` (licenses, SOURCES.md rows, every demo loads and runs,
  post-effect overlays let taps through) and `test_toolkit_stays_out_of_exports`.
- Screenshots: `xvfb-run -a -s "-screen 0 1920x1080x24" godot --path . --rendering-driver opengl3
  --resolution 960x540 --script tools/capture_toolkit.gd -- <demo>` writes
  `docs/renders/toolkit/<demo>.png`. Demo names: `scenes/toolkit_demos/demos.gd`.
