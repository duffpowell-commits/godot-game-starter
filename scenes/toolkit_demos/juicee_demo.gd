extends Node2D
## Menu toolkit demo: Juicee (addons/juicee, MIT). Fires a few effects on placeholder sprites.
## Juicee is NOT a starter autoload: a game that wants it enables the plugin (which registers the
## `Juicee` autoload). This demo makes a private instance so it runs without that step.

const JuiceeApi := preload("res://addons/juicee/core/juicee.gd")

var juicee: Node
var targets: Array[Sprite2D] = []


func _ready() -> void:
	var bg := ColorRect.new()
	bg.color = Color(0.09, 0.1, 0.14)
	bg.size = Vector2(540, 960)
	add_child(bg)
	juicee = JuiceeApi.new()
	add_child(juicee)
	var title := Label.new()
	title.text = "Juicee on Godot 4.8"
	title.position = Vector2(40, 60)
	title.add_theme_font_size_override("font_size", 36)
	add_child(title)
	for i in 3:
		var s := Sprite2D.new()
		s.texture = preload("res://icon.svg")
		s.position = Vector2(135 + i * 135, 480)
		add_child(s)
		targets.append(s)
	_fire()
	var t := Timer.new()
	t.wait_time = 0.4   # re-fire so a screenshot at any frame catches effects mid-flight
	t.timeout.connect(_fire)
	add_child(t)
	t.start()


func _fire() -> void:
	juicee.sparkle(targets[0], 10, 60.0, 1.5)
	juicee.damage_number(targets[1], 42, true)
	juicee.squash_land(targets[2])
