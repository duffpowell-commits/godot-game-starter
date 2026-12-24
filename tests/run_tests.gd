extends SceneTree
## Rule tests, headless: godot --headless --path . --script tests/run_tests.gd
## Last line is "ALL PASS (N)" or "FAILED k of N". Add a test_* function for every rule.
## A new test only counts once you've seen it fail (break the code, watch it go red, restore).

const Config = preload("res://scripts/config.gd")
const UI = preload("res://scripts/ui.gd")
const Updater = preload("res://scripts/updater.gd")
const BugReport = preload("res://scripts/bug_report.gd")

var n := 0
var bad := 0


func _initialize() -> void:
	await process_frame   # autoloads are ready after the first frame
	for m in get_method_list():
		if m.name.begins_with("test_"):
			n += 1
			var before := bad
			await call(m.name)
			print(("ok   " if bad == before else "FAIL ") + m.name)
	print("ALL PASS (%d)" % n if bad == 0 else "FAILED %d of %d" % [bad, n])
	quit(1 if bad > 0 else 0)


func check(ok: bool, what: String) -> void:
	if not ok:
		bad += 1
		print("  failed: " + what)


func test_save_roundtrip() -> void:
	var save: Node = root.get_node("Save")
	save.path = "user://test_run.json"
	save.clear()
	check(not save.exists(), "no save at start")
	check(save.write({"level": 3, "score": 27, "lives": 1}), "write ok")
	var d: Dictionary = save.read()
	check(int(d.get("level")) == 3 and int(d.get("score")) == 27, "same values back")
	check(int(d.get("_version")) == save.VERSION, "version stamped")
	save.clear()
	check(not save.exists(), "cleared")
	save.path = "user://run.json"


func test_corrupt_save_is_ignored() -> void:
	var save: Node = root.get_node("Save")
	save.path = "user://test_bad.json"
	var f := FileAccess.open(save.path, FileAccess.WRITE)
	f.store_string("{not json")
	f.close()
	check(save.read().is_empty(), "garbage save reads as empty, no crash")
	save.clear()
	save.path = "user://run.json"


func test_settings_defaults_and_persist() -> void:
	var s: Node = root.get_node("Settings")
	s.reset_for_tests()
	for k in ["music", "sfx", "vibration", "gamma", "text_size", "invert_y", "sensitivity",
			"low_graphics", "left_handed", "subtitles", "high_contrast", "colorblind"]:
		check(s.DEFAULTS.has(k), "setting exists: " + k)
	s.set_value("music", 0.25)
	s.values["music"] = 0.9
	s.load_settings()
	check(absf(float(s.get_value("music")) - 0.25) < 0.001, "music volume saved to disk")
	var bus := AudioServer.get_bus_index("Music")
	check(bus > 0, "Music bus exists at boot")
	check(AudioServer.get_bus_index("SFX") > 0, "SFX bus exists at boot")
	check(absf(AudioServer.get_bus_volume_db(bus) - linear_to_db(0.25)) < 0.1, "music slider moves the bus")
	s.reset_for_tests()
	s.save_settings()


func test_text_scale_steps() -> void:
	var s: Node = root.get_node("Settings")
	s.values["text_size"] = 3
	check(UI.font_size(20) > 20, "large text is larger")
	s.values["text_size"] = 1
	check(UI.font_size(20) == 20, "normal is unchanged")


func test_colorblind_swaps_key_colors() -> void:
	var s: Node = root.get_node("Settings")
	s.values["colorblind"] = false
	var a := UI.key("good")
	s.values["colorblind"] = true
	check(UI.key("good") != a, "colorblind palette differs")
	s.values["colorblind"] = false


func test_touch_targets() -> void:
	check(UI.MIN_TOUCH >= 62, "min touch >= 48dp (~62 base units)")
	var b := UI.button("X")
	check(b.custom_minimum_size.y >= UI.MIN_TOUCH, "buttons use the minimum")
	b.free()


func test_updater_compare() -> void:
	check(Updater.is_newer(5, 4), "newer build offered")
	check(not Updater.is_newer(4, 4), "same build not offered")
	check(not Updater.is_newer(9, 0), "editor build (0) never offered")
	check(Updater.should_offer(6, 4, 5), "build newer than the one put off is offered")
	check(not Updater.should_offer(5, 4, 5), "LATER holds for that build")
	check(Updater.should_offer(5, 4, 0), "nothing put off: newer build offered")


func test_config_paths() -> void:
	check(Config.apk_name().ends_with(".apk"), "apk name")
	check(Config.release_url().begins_with("https://github.com/") and Config.release_url().ends_with("/releases/download/dev/"), "release url")


func test_bug_report_text() -> void:
	var t := BugReport.report_text("it broke", self)
	check(t.begins_with("it broke"), "note first")
	check("build:" in t and "device:" in t, "build + device added")
	check(BugReport.issue_url(t).contains("/issues/new?"), "issue link")


# ---------------------------------------------------------------- house standards (GROK_STANDARDS.md)

## 11. Every game action works on keyboard AND gamepad, and remaps survive a restart.
func test_controls_keyboard_and_pad() -> void:
	var c: Node = root.get_node("Controls")
	for a in c.ACTIONS:
		var has_key := false
		var has_pad := false
		for e in InputMap.action_get_events(a):
			has_key = has_key or e is InputEventKey
			has_pad = has_pad or c.is_pad(e)
		check(has_key and has_pad, a + " has a key and a pad input")
	var k := InputEventKey.new()
	k.physical_keycode = KEY_G
	c.rebind("attack", k)
	var fresh: Node = load("res://scripts/controls.gd").new()
	fresh._load()
	check(fresh._custom.has("attack") and (fresh._custom.attack.key as InputEventKey).physical_keycode == KEY_G, "remap saved and loaded")
	fresh.free()
	c.reset()
	check(not InputMap.action_has_event("attack", k), "reset restores defaults")


## 9 + 12. Stats stay on the phone unless the player opts in AND an endpoint is set; a run that
## didn't close cleanly is spotted next launch.
func test_telemetry_offline_and_crash_flag() -> void:
	var t: Node = root.get_node("Telemetry")
	check(not t.allowed(), "nothing is sent by default")
	var before: int = t.events().size()
	t.event("unit_test", {"x": 1})
	check(t.events().size() == before + 1, "event kept locally")
	var f := FileAccess.open(t.RUN_FLAG, FileAccess.WRITE)
	f.store_string("Game v0.1.0")
	f = null
	var fresh: Node = load("res://scripts/telemetry.gd").new()
	root.add_child(fresh)
	check(fresh.crashed_last_run, "unclean exit detected")
	fresh.clean_exit()
	check(not FileAccess.file_exists(t.RUN_FLAG), "clean exit clears the flag")
	fresh.queue_free()
	var http := 0
	for n in root.find_children("*", "HTTPRequest", true, false):
		if t.is_ancestor_of(n):
			http += 1
	check(http == 0, "no network request without consent")


## 8. Portable assets: every model is glTF on the standard humanoid skeleton and listed in SOURCES.
func test_models_portable() -> void:
	var sources := FileAccess.get_file_as_string("res://assets/models/SOURCES.md")
	var d := DirAccess.open("res://assets/models")
	var count := 0
	for f in d.get_files():
		if f.ends_with(".import") or f.ends_with(".md"):
			continue
		count += 1
		check(f.ends_with(".glb") or f.ends_with(".gltf"), f + " is glTF")
		check(f in sources, f + " listed in SOURCES.md")
		var scene: Node = (load("res://assets/models/" + f) as PackedScene).instantiate()
		var sk := scene.find_children("*", "Skeleton3D", true, false)
		check(sk.size() == 1, f + " has one skeleton")
		if sk.size() == 1:
			for b in ["pelvis", "spine_01", "Head", "thigh_l", "calf_l", "foot_l", "upperarm_r", "hand_r"]:
				check((sk[0] as Skeleton3D).find_bone(b) >= 0, f + " has bone " + b)
			_check_model_scale(f, scene as Node3D, sk[0] as Skeleton3D)
		scene.free()
	check(count > 0, "models found")


## Normalised import: 1 unit = 1 m, root scale 1, feet on y = 0, same facing as the mannequin
## (glTF +Z forward; Character3D turns it). Catches 100x centimetre roots and floating feet.
func _check_model_scale(f: String, root: Node3D, sk: Skeleton3D) -> void:
	check(root.scale.is_equal_approx(Vector3.ONE), f + " root scale is 1")
	var xf := Transform3D.IDENTITY
	var n: Node = sk
	while n != null:
		if n is Node3D:
			xf = (n as Node3D).transform * xf
		n = n.get_parent()
	var head := (xf * sk.get_bone_global_rest(sk.find_bone("Head"))).origin
	var foot := (xf * sk.get_bone_global_rest(sk.find_bone("foot_l"))).origin
	var toe_i := sk.find_bone("ball_l")
	var toe := (xf * sk.get_bone_global_rest(toe_i)).origin if toe_i >= 0 else foot
	check(head.y > 1.2 and head.y < 2.2, f + " is human height in metres (head at %.2f)" % head.y)
	check(minf(toe.y, foot.y) > -0.05 and minf(toe.y, foot.y) < 0.12, f + " feet on y = 0 (%.2f)" % minf(toe.y, foot.y))
	check(toe_i < 0 or toe.z > foot.z, f + " faces +Z like the mannequin")


## Texture imports are explicit: colour maps are sRGB and never normal maps; only *_n / *_normal
## files may be normal maps. (Godot's "detect" setting can flip a colour map to a normal map.)
func test_texture_imports_explicit() -> void:
	for path: String in _files("res://assets", [".png.import", ".jpg.import", ".jpeg.import", ".webp.import"]):
		var cfg := ConfigFile.new()
		if cfg.load(path) != OK:
			continue
		var base: String = path.get_file().get_basename().get_basename()
		var is_normal: bool = base.ends_with("_n") or base.ends_with("_normal")
		var nm: int = cfg.get_value("params", "compress/normal_map", 0)
		check(nm == (1 if is_normal else 2), "%s normal_map is %s (set it, don't detect)" % [path, "on" if is_normal else "off"])


func _files(dir: String, ends: Array) -> Array:
	var out := []
	var d := DirAccess.open(dir)
	if d == null:
		return out
	for f in d.get_files():
		for e in ends:
			if f.ends_with(e):
				out.append(dir + "/" + f)
	for sub in d.get_directories():
		out.append_array(_files(dir + "/" + sub, ends))
	return out


## Phone textures: 3D textures import as ETC2/ASTC (the VRAM formats Android phones read directly).
func test_mobile_texture_compression() -> void:
	check(ProjectSettings.get_setting("rendering/textures/vram_compression/import_etc2_astc", false),
		"ETC2/ASTC texture compression is on for phones")


## Atlases: a sheet + json made by tools/pack_atlas.py hands back the right piece.
func test_atlas_regions() -> void:
	var Atlas = preload("res://scripts/atlas.gd")
	var t: AtlasTexture = Atlas.tex("res://tests/fixtures/atlas_demo", "coin")
	check(t != null and t.region == Rect2(26, 0, 16, 16), "coin region read from the json")
	if t != null:
		var c := t.atlas.get_image().get_pixel(26 + 8, 8)
		check(c.r > 0.85 and c.g > 0.7 and c.b < 0.3, "coin pixel is gold (%s)" % c)
	check(Atlas.names("res://tests/fixtures/atlas_demo").size() == 3, "three images in the sheet")
	check(Atlas.tex("res://tests/fixtures/atlas_demo", "coin") == t, "atlas pieces are cached")


## Quality tiers: LOW sets low graphics + a smaller 3D render, HIGH undoes it, the pick is saved.
func test_quality_tiers() -> void:
	var Q = preload("res://scripts/quality.gd")
	var st: Node = root.get_node_or_null("Settings")
	check(st != null, "Settings autoload present")
	if st == null:
		return
	Q.apply(self, 0)
	check(st.get_value("low_graphics") == true and st.get_value("tier") == 0 and is_equal_approx(root.scaling_3d_scale, 0.7), "LOW applies")
	Q.apply(self, 2)
	check(st.get_value("low_graphics") == false and st.get_value("tier") == 2 and is_equal_approx(root.scaling_3d_scale, 1.0), "HIGH applies")
	check(Q.NAMES.size() == 3 and Q.SCALE.size() == 3, "three tiers")


## The rulebook stays split: every standards/ file is listed in the GROK_STANDARDS.md index,
## every link in the index exists, and no topic file grows past 60 lines (load only what you need).
func test_standards_index() -> void:
	var index := FileAccess.get_file_as_string("res://GROK_STANDARDS.md")
	check(index.length() > 0, "GROK_STANDARDS.md index exists")
	var d := DirAccess.open("res://standards")
	check(d != null, "standards/ folder exists")
	if d == null:
		return
	var count := 0
	for f in d.get_files():
		if not f.ends_with(".md"):
			continue
		count += 1
		check(("standards/" + f) in index, f + " is listed in the index")
		var lines := FileAccess.get_file_as_string("res://standards/" + f).split("\n").size()
		check(lines <= 60, "%s is short (%d lines)" % [f, lines])
	check(count >= 10, "topic files present")
	for m in RegEx.create_from_string("\\((standards/[^)]+)\\)").search_all(index):
		check(FileAccess.file_exists("res://" + m.get_string(1)), m.get_string(1) + " exists")


## Your own music: GAME MUSIC off mutes only the Music bus; sound effects keep playing. On iPhone
## the game mixes with other apps' audio. (Android: Godot never grabs audio focus, so Spotify etc.
## keep playing; never add a plugin that does.)
func test_play_your_own_music() -> void:
	var s: Node = root.get_node("Settings")
	var music := AudioServer.get_bus_index("Music")
	var sfx := AudioServer.get_bus_index("SFX")
	s.set_value("game_music", false)
	check(AudioServer.is_bus_mute(music) and not AudioServer.is_bus_mute(sfx), "GAME MUSIC off mutes music only")
	s.set_value("game_music", true)
	check(not AudioServer.is_bus_mute(music), "GAME MUSIC on brings it back")
	check(ProjectSettings.get_setting("audio/general/ios/mix_with_others", false), "iPhone mixes with other apps' music")


## Battery saver: paused/menu/idle = 30 fps, background = 5 fps + low-processor, play = full speed.
func test_battery_saver_states() -> void:
	var b: Node = root.get_node("Battery")
	b.set_state("saver")
	check(Engine.max_fps == 30, "saver caps at 30 fps")
	b.set_state("background")
	check(Engine.max_fps == 5 and OS.low_processor_usage_mode, "background drops to 5 fps, low-processor mode")
	b.set_state("play")
	check(Engine.max_fps == 60 and not OS.low_processor_usage_mode, "play is full speed")


## 7. Coach hints are short (no text walls).
func test_coach_hints_short() -> void:
	var re := RegEx.create_from_string('Coach\\.teach\\([^,]+,\\s*"[^"]+",\\s*"([^"]+)"')
	for f in ["res://scripts/character_test.gd", "res://scripts/game.gd"]:
		if not FileAccess.file_exists(f):
			continue
		for m in re.search_all(FileAccess.get_file_as_string(f)):
			check(m.get_string(1).split(" ", false).size() <= 4, "hint '%s' is 4 words or fewer" % m.get_string(1))


func test_tune_saves_applies_and_reports() -> void:
	var Tune = preload("res://scripts/tune_panel.gd")
	var feel: Node = root.get_node("Feel")
	var dm: Node = root.get_node("DebugMenu")
	Tune.clear()
	check(feel.is_in_group("tunable") and "feel" in Tune.kinds(self), "Feel is tunable")
	check(dm.tune_defaults.get("feel.shake_scale") == 1.0, "code value remembered")
	Tune.save_value("feel", "shake_scale", 2.0)
	feel.shake_scale = 1.0
	Tune.apply(feel)
	check(is_equal_approx(feel.shake_scale, 2.0), "saved value applied")
	var lines: PackedStringArray = Tune.changed_lines(self, dm.tune_defaults)
	check("feel.shake_scale = 2.0 (code 1.0)" in lines, "changed value reported: %s" % [lines])
	check("labels=tuning" in Tune.share_url("x"), "share link files a tuning issue")
	Tune.clear()
	feel.shake_scale = 1.0
	check(Tune.saved("feel", "shake_scale") == null, "reset clears saved values")


## Real audio: a converted clip (.ogg/.mp3 from tools/audio_intake.py) beats the placeholder .wav of
## the same name, a missing name is silent, and music_* clips loop without touching their .import.
func test_audio_prefers_real_clips() -> void:
	var a: Node = root.get_node("Audio")
	var dir := "res://tests/fixtures/audio/"
	check(a.find_clip("pick", dir) == dir + "pick.ogg", "ogg beats the placeholder wav")
	check(a.find_clip("only", dir) == dir + "only.wav", "wav still plays when it's all there is")
	check(a.find_clip("nope", dir) == "", "a missing sound resolves to nothing")
	var m: AudioStream = a.load_clip("music_pick", dir)
	check(m is AudioStreamOggVorbis and m.loop, "music_* ogg loops")
	var s: AudioStream = a.load_clip("pick", dir)
	check(s is AudioStreamOggVorbis and not s.loop, "sound effects don't loop")
	a.sfx("no_such_sound")
	check(a.missing.has("no_such_sound"), "a sound with no clip is remembered as missing (autoplay AUDIO PASS)")
	a.step("lava")
	check(not a.missing.has("step_lava"), "an unknown footstep surface falls back to stone, not missing")
	a.missing.clear()


func test_menu_toolkit() -> void:
	# Menu/UI toolkit (addons/, Dec 17 2026): every vendored folder keeps its upstream LICENSE and
	# has a SOURCES.md row, and every demo scene loads, instantiates and runs a few frames on 4.8.
	var Demos = load("res://scenes/toolkit_demos/demos.gd")
	var sources := FileAccess.get_file_as_string("res://addons/SOURCES.md")
	for folder in Demos.VENDORED:
		var lic: String = "res://addons/%s/%s" % [folder, Demos.VENDORED[folder]]
		check(FileAccess.file_exists(lic), "license kept: " + lic)
		check(sources.contains("`addons/%s/`" % folder), "SOURCES.md row for addons/%s/" % folder)
	for name in Demos.DEMOS:
		var packed: PackedScene = load(Demos.DEMOS[name])
		check(packed != null, "demo scene loads: " + name)
		if packed == null:
			continue
		var node := packed.instantiate()
		check(node != null, "demo scene instantiates: " + name)
		root.add_child(node)
		for i in 5:
			await process_frame
		# A full-screen post-effect overlay must never eat taps meant for the menu under it.
		for layer in node.find_children("*", "CanvasLayer", true, false):
			if layer.get_script() == load("res://addons/post_effect_stack/canvas_post_effect.gd"):
				for rect in layer.find_children("*", "ColorRect", false, false):
					check(rect.mouse_filter == Control.MOUSE_FILTER_IGNORE, "post effect overlay lets taps through: " + name)
		node.queue_free()
		await process_frame


## Widescreen (Duff, Dec 22 2026: "unless specified our games will be made widescreen as a standard").
## Every starter screen fits a wide phone: each button is thumb-sized, on screen or whole after scrolling
## to it, and no two overlap. Checked at 16:9, 19.5:9 (Duff's phone, iPhone 11) and 20:9, with normal and
## with the biggest text, for both hands. Add your game's screens to `screens`.
func test_wide_screens_fit() -> void:
	var s: Node = root.get_node("Settings")
	var save: Node = root.get_node("Save")
	save.path = "user://test_wide.json"
	var Sheet = preload("res://scripts/settings_sheet.gd")
	var screens := {
		"title": func(v): v.add_child(load("res://scenes/title.tscn").instantiate()),
		"title with a save": func(v):
			save.write({"level": 2, "score": 10, "lives": 3})
			v.add_child(load("res://scenes/title.tscn").instantiate()),
		"intro": func(v): v.add_child(load("res://scenes/intro.tscn").instantiate()),
		"splash": func(v): v.add_child(load("res://branding/studio_splash.tscn").instantiate()),
		"game": func(v): v.add_child(load("res://scenes/game.tscn").instantiate()),
		"pause": func(v):
			var g: Node = load("res://scenes/game.tscn").instantiate()
			v.add_child(g)
			g.pause(),
		"game over": func(v):
			var g: Node = load("res://scenes/game.tscn").instantiate()
			v.add_child(g)
			g.game_over(),
		"settings": func(v): Sheet.open(v),
		"controls": func(v): Sheet.open_controls(v),
		"bug report": func(v): BugReport.open(v),
		"dev menu": func(v):
			var m: Node = load("res://scripts/debug_menu.gd").new()
			v.add_child(m)
			m.enabled = true
			m.open(),
		"tune": func(v): preload("res://scripts/tune_panel.gd").open(v, {}, func(): pass),
		"action buttons": func(v): v.add_child(load("res://scenes/character_test.tscn").instantiate()),
	}
	# A game on record as upright (GAME_ORIENTATION) is held to the same test at upright phone sizes.
	var sizes := [Vector2i(960, 540), Vector2i(1170, 540), Vector2i(1200, 540)]
	if _upright():
		sizes = sizes.map(func(z): return Vector2i(z.y, z.x))
	for size: Vector2i in sizes:
		for text: int in [1, s.TEXT_SCALES.size() - 1]:
			for hand: bool in [false, true]:
				s.values["text_size"] = text
				s.values["left_handed"] = hand
				for name: String in screens:
					save.clear()
					var v := SubViewport.new()
					v.size = size
					root.add_child(v)
					screens[name].call(v)
					for i in 4:
						await process_frame
					await _check_fits(v, "%s at %dx%d, text %d%s" % [name, size.x, size.y, text, ", left-handed" if hand else ""])
					v.free()
	save.clear()
	save.path = "user://run.json"
	s.reset_for_tests()
	root.get_node("Audio").missing.clear()


## The one place the tests learn the game's shape: tools/check_orientation.py judges the record itself.
func _upright() -> bool:
	return FileAccess.get_file_as_string("res://GAME_ORIENTATION").strip_edges().to_lower().begins_with("upright")


func _check_fits(v: SubViewport, where: String) -> void:
	var screen := Rect2(Vector2.ZERO, v.size)
	var sheets := v.find_children("*", "Control", true, false).filter(func(c): return c.is_in_group("sheet"))
	var top: Node = sheets[-1] if sheets.size() > 0 else v      # a sheet covers what's under it
	var seen: Array = []
	for b: Button in top.find_children("*", "Button", true, false):
		if not b.is_visible_in_tree():
			continue
		check(b.size.y >= UI.MIN_TOUCH, "%s: %s is thumb-sized (%d tall)" % [where, b.text, b.size.y])
		# Reachable: scroll every list that holds it, inside out, then it's whole and on screen.
		var lists: Array = []
		var p := b.get_parent()
		while p != null and p != v:
			if p is ScrollContainer:
				lists.append(p)
			p = p.get_parent()
		for l: ScrollContainer in lists:
			l.ensure_control_visible(b)
			await process_frame                # the inner list settles before the outer one looks for the button
		var r := b.get_global_rect()
		check(screen.encloses(r), "%s: %s can be brought on screen %s" % [where, b.text, r])
		for l: ScrollContainer in lists:
			check(screen.encloses(l.get_global_rect()), "%s: the list holding %s is on screen %s" % [where, b.text, l.get_global_rect()])
			check(l.get_global_rect().grow(1).encloses(r), "%s: %s isn't cut off by its list %s" % [where, b.text, r])
		# Overlaps, measured where scrolling can't fool it: against the innermost list's own content.
		var home: Vector2 = (lists[0] as Control).get_child(0).global_position if lists.size() > 0 else Vector2.ZERO
		var at := Rect2(r.position - home, r.size)
		for o: Array in seen:
			if o[2] == (lists[0] if lists.size() > 0 else null):
				check(not at.grow(-1).intersects(o[1]), "%s: %s and %s don't overlap" % [where, b.text, o[0]])
		seen.append([b.text, at, lists[0] if lists.size() > 0 else null])
	check(seen.size() > 0, where + " has buttons")


## The settings that make a phone open sideways. tools/check_orientation.py holds the same line in CI,
## and with --apk it reads the finished APK.
func test_opens_sideways() -> void:
	if _upright():
		print("  upright on record: tools/check_orientation.py checks the record and the settings")
		return
	check(ProjectSettings.get_setting("display/window/handheld/orientation", 0) == DisplayServer.SCREEN_SENSOR_LANDSCAPE,
		"sensor landscape: sideways with auto-rotate off, both ways round")
	var w: int = ProjectSettings.get_setting("display/window/size/viewport_width")
	var h: int = ProjectSettings.get_setting("display/window/size/viewport_height")
	check(w > h and h == 540, "wide base with a 540 short side, which UI.MIN_TOUCH counts on (%dx%d)" % [w, h])


func test_toolkit_stays_out_of_exports() -> void:
	# The toolkit is opt-in, so default exports must not pack it (PR #40 review: fonts, logos and
	# demos were shipped without their OFL/attribution notices). A game that adopts an addon removes
	# its pattern here and adds its notices to include_filter (docs/MENU_TOOLKIT.md).
	var Demos = load("res://scenes/toolkit_demos/demos.gd")
	var cfg := ConfigFile.new()
	check(cfg.load("res://export_presets.cfg") == OK, "export_presets.cfg loads")
	var presets := 0
	for section in cfg.get_sections():
		if not (section.begins_with("preset.") and section.count(".") == 1):
			continue
		presets += 1
		var name: String = cfg.get_value(section, "name", section)
		var ex: PackedStringArray = str(cfg.get_value(section, "exclude_filter", "")).replace(" ", "").split(",")
		for folder in Demos.VENDORED:
			check(ex.has("addons/%s/*" % folder), "%s export leaves out addons/%s/" % [name, folder])
		check(ex.has("scenes/toolkit_demos/*"), "%s export leaves out scenes/toolkit_demos/" % name)
	check(presets >= 2, "Android and Web presets found")
