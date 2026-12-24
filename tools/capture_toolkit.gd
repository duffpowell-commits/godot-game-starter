extends SceneTree
## Screenshots every menu-toolkit demo (scenes/toolkit_demos/demos.gd) at the starter's phone size (960x540 landscape since Dec 22).
## Needs a real renderer, not --headless:
##   xvfb-run -a -s "-screen 0 1080x1920x24" godot --path . --rendering-driver opengl3 \
##     --resolution 960x540 --script tools/capture_toolkit.gd -- <name>
## One demo per process, so each demo's engine errors land in its own log.
## Prints "CAPTURE OK <name> <png>" or "CAPTURE FAIL <name> <why>".

const Demos = preload("res://scenes/toolkit_demos/demos.gd")
const OUT := "res://docs/renders/toolkit/"


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var name: String = args[0] if args.size() > 0 else ""
	if not Demos.DEMOS.has(name):
		print("CAPTURE FAIL %s unknown demo" % name)
		quit(1)
		return
	var packed: PackedScene = load(Demos.DEMOS[name])
	if packed == null:
		print("CAPTURE FAIL %s scene did not load" % name)
		quit(1)
		return
	var node := packed.instantiate()
	root.add_child(node)
	for i in 45:
		await process_frame
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT))
	var png := OUT + name + ".png"
	var err := img.save_png(ProjectSettings.globalize_path(png))
	print(("CAPTURE OK %s %s %dx%d" % [name, png, img.get_width(), img.get_height()]) if err == OK else "CAPTURE FAIL %s save error %d" % [name, err])
	quit(0 if err == OK else 1)
