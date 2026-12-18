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

## Using it in a game
1. Copy the folders you need from `addons/` (keep each LICENSE), plus their `addons/SOURCES.md` rows.
2. Maaack: enabling the plugin in the editor starts its setup wizard, which copies example scenes and
   can change the main scene and project theme. On a phone, prefer instancing the example scenes
   directly. Its layouts are landscape-first (1280x720); check them at 540x960 before shipping.
3. Credits: Maaack's bundled Godot and Git logos are CC BY; keep `ATTRIBUTION.md` credits if shipped.
4. APK size: gohud is ~53 MB (mostly the `arcade_light`/`retro_light` sprite presets and icons).
   A game that ships only one preset should drop the rest or exclude them in its export filter.

## Checks
- `tools/test.sh` runs `test_menu_toolkit` (licenses, SOURCES.md rows, every demo loads and runs).
- Screenshots: `xvfb-run -a -s "-screen 0 1080x1920x24" godot --path . --rendering-driver opengl3
  --resolution 540x960 --script tools/capture_toolkit.gd -- <demo>` writes
  `docs/renders/toolkit/<demo>.png`. Demo names: `scenes/toolkit_demos/demos.gd`.
