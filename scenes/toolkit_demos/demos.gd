## Menu toolkit demo list, shared by tests/run_tests.gd (test_menu_toolkit) and
## tools/capture_toolkit.gd (screenshots in docs/renders/toolkit/). See addons/SOURCES.md.
const DEMOS := {
	"maaack_main_menu": "res://addons/maaacks_menus_template/examples/scenes/menus/main_menu/main_menu.tscn",
	"maaack_options": "res://addons/maaacks_menus_template/examples/scenes/menus/options_menu/master_options_menu_with_tabs.tscn",
	"maaack_pause": "res://addons/maaacks_menus_template/examples/scenes/windows/pause_menu.tscn",
	"maaack_credits": "res://addons/maaacks_menus_template/examples/scenes/credits/scrolling_credits.tscn",
	"gohud_medieval_dark": "res://addons/gohud/examples/medieval/medieval.tscn",
	"juicee": "res://scenes/toolkit_demos/juicee_demo.tscn",
	"post_effect_stack": "res://scenes/toolkit_demos/post_effect_demo.tscn",
}

## Every vendored folder: it must keep its upstream LICENSE and have a row in addons/SOURCES.md.
const VENDORED := {
	"maaacks_menus_template": "LICENSE.txt",
	"plugin_updater": "LICENSE.txt",
	"clean_copy_examples": "LICENSE.txt",
	"gohud": "LICENSE",
	"juicee": "LICENSE.md",
	"post_effect_stack": "LICENSE",
	"post_effect_stack_effects": "LICENSE",
}
