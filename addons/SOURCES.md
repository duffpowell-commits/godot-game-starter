# addons/ sources (menu + UI toolkit)

Added Dec 17, 2026 (Torque's menu-design research, at Duff's direction). Every folder below is an
upstream copy with its LICENSE kept inside it. Nothing here is enabled or autoloaded by the starter,
and both export presets leave every folder out: a game opts in per addon (docs/MENU_TOOLKIT.md). `tests/run_tests.gd` `test_menu_toolkit` fails if a
folder loses its LICENSE or its row here, or if a demo scene stops loading.

| Folder | Name | Source | License | Version (commit) | Local changes |
|---|---|---|---|---|---|
| `addons/maaacks_menus_template/` | Maaack's Menus Template (addon) | https://github.com/Maaack/Godot-Menus-Template | MIT (`LICENSE.txt`); bundled Godot logo CC BY 4.0, Git logo CC BY 3.0 (see `ATTRIBUTION.md`) | 1.8.1 (`102f37cbb572b8679d65181d0e86ef6067ac685d`, tag v1.8.1) | None |
| `addons/plugin_updater/` | Plugin Updater (ships with Maaack's addon; its installer needs it to parse) | https://github.com/Maaack/Godot-Menus-Template (`addons/plugin_updater/`) | MIT (`LICENSE.txt`) | 0.5.1 (same commit) | None |
| `addons/clean_copy_examples/` | Clean Copy Examples (ships with Maaack's addon; its installer needs it to parse) | https://github.com/Maaack/Godot-Menus-Template (`addons/clean_copy_examples/`) | MIT (`LICENSE.txt`) | same commit | None |
| `addons/gohud/` | gohud (GUI/HUD kit, 14 presets incl. `medieval_dark`) | https://github.com/thruthesky/gohud | MIT (`LICENSE`); fonts SIL OFL 1.1, icons MIT (`THIRD_PARTY_NOTICES.md`) | 1.3.0 + unreleased (`cf3cd17ea4be12d3e1a7705f012bd7a6d18c9d2a`) | Upstream store-package layout (their `tools/package.sh` excludes: `www/`, `docs/`, `tests/`, `skills/`, `tools/`, `examples/usage/`, `examples/youtube/`). Also dropped `examples/demo/`: it is a separate Godot project (own `project.godot` + `.gdignore`) whose scripts fail our parse check inside this project. |
| `addons/juicee/` | Juicee (game-feel effects) | https://github.com/Kelpekk/Juicee | MIT (`LICENSE.md`) | 2.0.1 per plugin.cfg (`22f576b192b0ec4aa1bdd1f6437f8f75574bda84`) | None |
| `addons/post_effect_stack/` | Post Effect Stack (engine part) | https://github.com/HotSpudLab/godot-post-effect-stack | MIT (`LICENSE`, copied from repo root) | 0.2.3 (`2dc81aa8d04f57cfbc6d4cb9dbaaf8d307619d60`) | `canvas_post_effect.gd`: overlay `ColorRect` set to `MOUSE_FILTER_IGNORE` so it doesn't block taps on menus/HUD beneath it (Codex review, PR #40). Upstream left the default `STOP`. |
| `addons/post_effect_stack_effects/` | Post Effect Stack bundled effects (upstream `effects/`) | same repo, `effects/` | MIT (`LICENSE`, copied from repo root) | same commit | Moved from `res://effects/` into its own folder; every `res://effects/` path rewritten to `res://addons/post_effect_stack_effects/` (mechanical, no logic change). |

## Not vendored (blocked, not dropped)

| Name | Source | License | Why it is not here |
|---|---|---|---|
| Theme Assist | https://store.godotengine.org/asset/undiscovered-entertainment/theme-assist/ (v2.5.0-stable; no public git repo) | MIT (Barlow fonts OFL) | The only download is the Godot Asset Store, and this build sandbox's network policy refuses `store.godotengine.org` (proxy: `connect_rejected, HTTP 403`). Not imported, so 4.8 compatibility is unproven. |
| Kenney's UI Theme for Godot | https://azagaya.itch.io/kenneys-ui-theme (Godot 4.x download, no version number; no git repo) | CC0 | The only download is itch.io, refused by the same policy (`azagaya.itch.io: connect_rejected, HTTP 403`). Not imported, so 4.8 compatibility is unproven. |
