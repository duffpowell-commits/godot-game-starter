#!/bin/sh
# Self-test for tools/ai_tell_census.py: one fixture game full of AI tells must raise every flag
# class, one clean fixture must come out CLEAN, a declaration must silence its named words in its named
# files and nothing else (but still print them), and a baseline must turn a FLAG into BASELINED without hiding it.
# Prints AI-TELL TEST PASS, or AI-TELL TEST FAIL: <what> (exit 1). Needs python3 + Pillow.
set -u
here=$(cd "$(dirname "$0")" && pwd)
t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
fail() { echo "AI-TELL TEST FAIL: $1"; exit 1; }

# ---------- tells fixture ----------
g="$t/tells"; mkdir -p "$g/scenes" "$g/scripts" "$g/assets/art" "$g/assets/models" "$g/rooms"
cat > "$g/project.godot" <<'EOF'
[application]
config/name="New Game Project"
config/icon="res://icon.svg"
EOF
printf '<svg><rect fill="#478CBF"/></svg>' > "$g/icon.svg"
cat > "$g/scenes/street.tscn" <<'EOF'
[gd_scene format=3]
[ext_resource type="PackedScene" path="res://assets/models/street_lantern.glb" id="1"]
[sub_resource type="ProceduralSkyMaterial" id="s1"]
[node name="Street" type="Node3D"]
[node name="Lantern1" parent="." instance=ExtResource("1")]
[node name="Lantern2" parent="." instance=ExtResource("1")]
[node name="Lantern3" parent="." instance=ExtResource("1")]
[node name="Lantern4" parent="." instance=ExtResource("1")]
[node name="Lantern5" parent="." instance=ExtResource("1")]
[node name="Lantern6" parent="." instance=ExtResource("1")]
[node name="Lantern7" parent="." instance=ExtResource("1")]
[node name="Lantern8" parent="." instance=ExtResource("1")]
[node name="Label" type="Label" parent="."]
[node name="Label2" type="Label" parent="."]
[node name="Node3D" type="Node3D" parent="."]
[node name="Node3D2" type="Node3D" parent="."]
[node name="Camera3D" type="Camera3D" parent="."]
EOF
cat > "$g/scripts/intro.gd" <<'EOF'
extends Node
func _ready():
	var m := CapsuleMesh.new()
	print("Embark on a journey through a rich tapestry of fog")
	print("Lorem ipsum dolor sit amet")
EOF
python3 - "$g" <<'EOF'
import sys
from PIL import Image
g = sys.argv[1]
Image.new("RGB", (64, 64), (255, 0, 255)).save(g + "/assets/art/wall_temp.png")
Image.new("RGB", (32, 32), (90, 90, 90)).save(g + "/assets/art/floor.png")
open(g + "/assets/models/street_lantern.glb", "wb").write(b"glTF....mixamo.com....")
open(g + "/assets/models/kenney_crate.glb", "wb").write(b"glTF....")
EOF
cat > "$g/rooms/a.txt" <<'EOF'
#########
#L.L.L.L#
#.#...#.#
#.#...#.#
#L.L.L.L#
#########
EOF
printf '{"levels":[{"glob":"rooms/*.txt","legend":{"L":"light_props"}}]}' > "$g/ai_tells.declared.json"

out=$(python3 "$here/ai_tell_census.py" --root "$g" --gate); rc=$?
[ $rc -eq 1 ] || fail "tells fixture: --gate exit $rc, want 1"
echo "$out" | grep "AI-TELL FLAG \[magenta:assets/art/wall_temp.png\]" | grep -q "unreferenced, ships unused" || fail "unreferenced art not called out"
for id in "godot-icon:icon.svg" "project-name" "boot-splash" "default-font" "default-theme" \
          "default-sky:scenes/street.tscn" "default-nodes:scenes/street.tscn" \
          "prop-grid:scenes/street.tscn:1" "motif:light_props:scenes/street.tscn" \
          "capsule:scripts/intro.gd" "prose:scripts/intro.gd:tapestry" "prose:scripts/intro.gd:embark on" \
          "filler:scripts/intro.gd:lorem ipsum" "magenta:assets/art/wall_temp.png" \
          "placeholder-name:assets/art/wall_temp.png" "flat:assets/art/floor.png" \
          "free-pack:assets/models/street_lantern.glb" "free-pack:assets/models/kenney_crate.glb" \
          "motif:light_props:rooms/a.txt" "symmetric:rooms/a.txt" "dup-rows:rooms/a.txt"; do
  echo "$out" | grep -qF "AI-TELL FLAG [$id]" || fail "tells fixture: no flag [$id]"
done
echo "$out" | tail -1 | grep -q "^AI-TELL CENSUS: FLAGGED" || fail "tells fixture: last line not FLAGGED"
# engine identifiers are not motifs: fog in a sentence counts as text, fog_density never does
echo "$out" | grep -q "fog_density" && fail "identifier leaked into census"

# ---------- declaration: silences only the named words in the named files, keeps the count, needs a real source ----------
mkdir -p "$g/docs"; echo "light is the clock" > "$g/docs/design.md"
printf '{"motifs":{"light_props":{"source":"docs/design.md","words":["lantern"],"units":["scenes/street.tscn"]}},"levels":[{"glob":"rooms/*.txt","legend":{"L":"light_props"}}]}' > "$g/ai_tells.declared.json"
out=$(python3 "$here/ai_tell_census.py" --root "$g")
echo "$out" | grep -qF "AI-TELL FLAG [motif:light_props:scenes/street.tscn]" && fail "declared motif still flagged in its own unit"
echo "$out" | grep -q "light_props [0-9]* (9 DECLARED, docs/design.md)" || fail "declared hits not printed with their count"
echo "$out" | grep -qF "AI-TELL FLAG [motif:light_props:rooms/a.txt]" || fail "declaring one scene silenced a level full of lights"
printf '{"motifs":{"light_props":{"source":"docs/nope.md","words":["lantern"],"units":["scenes/street.tscn"]}}}' > "$g/ai_tells.declared.json"
out=$(python3 "$here/ai_tell_census.py" --root "$g")
echo "$out" | grep -qF "AI-TELL FLAG [declared-no-source:light_props]" || fail "sourceless declaration not flagged"
echo "$out" | grep -qF "AI-TELL FLAG [motif:light_props:scenes/street.tscn]" || fail "sourceless declaration silenced the motif"
# a declaration for the whole class (no words, no units) is what let one lantern excuse every room
for scope in '' ',"words":["lantern"]' ',"units":["scenes/street.tscn"]' ',"words":[],"units":[]' ',"words":"lantern","units":"scenes/street.tscn"'; do
  printf '{"motifs":{"light_props":{"source":"docs/design.md"%s}}}' "$scope" > "$g/ai_tells.declared.json"
  out=$(python3 "$here/ai_tell_census.py" --root "$g")
  echo "$out" | grep -qF "AI-TELL FLAG [declared-no-scope:light_props]" || fail "declaration without words and units not flagged ($scope)"
  echo "$out" | grep -qF "AI-TELL FLAG [motif:light_props:scenes/street.tscn]" || fail "declaration without words and units silenced the motif ($scope)"
done

# the source has to be a file in this repo: a folder, a missing string or a path that leaves the repo is no design doc
echo "not ours" > "$t/outside.md"; ln -s "$t/outside.md" "$g/docs/link.md"
for src in '"."' '"docs"' '"docs/"' '"../outside.md"' "\"$t/outside.md\"" '"docs/link.md"' "\"$g/docs/design.md\"" '["docs/design.md"]' '7'; do
  printf '{"motifs":{"light_props":{"source":%s,"words":["lantern"],"units":["scenes/street.tscn"]}}}' "$src" > "$g/ai_tells.declared.json"
  out=$(python3 "$here/ai_tell_census.py" --root "$g" 2>&1)
  echo "$out" | grep -qF "AI-TELL FLAG [declared-no-source:light_props]" || fail "source $src accepted as a design doc, or crashed the census"
  echo "$out" | grep -qF "AI-TELL FLAG [motif:light_props:scenes/street.tscn]" || fail "source $src silenced the motif"
done
# malformed entries are flagged and ignored, never a crash
for bad in '{"source":"docs/design.md","words":["lantern",7],"units":["scenes/street.tscn"]}' \
           '{"source":"docs/design.md","words":["lantern"],"units":["scenes/street.tscn",{"a":1}]}' \
           '{"source":"docs/design.md","words":["lantern",null],"units":["scenes/street.tscn"]}' \
           '{"source":"docs/design.md","words":["lantern",""],"units":["scenes/street.tscn"]}' \
           '"docs/design.md"' '["lantern"]' 'null'; do
  printf '{"motifs":{"light_props":%s}}' "$bad" > "$g/ai_tells.declared.json"
  out=$(python3 "$here/ai_tell_census.py" --root "$g" 2>&1)
  echo "$out" | grep -qF "AI-TELL FLAG [declared-no-scope:light_props]" || fail "malformed declaration not flagged, or crashed the census: $bad"
  echo "$out" | grep -qF "AI-TELL FLAG [motif:light_props:scenes/street.tscn]" || fail "malformed declaration silenced the motif: $bad"
done
for bad in '{"motifs":["light_props"]}' '{"levels":{"glob":"rooms/*.txt"}}' '{"levels":["rooms/*.txt"]}' '{"levels":[{"legend":{"L":"light_props"}}]}' \
           '{"levels":[{"glob":"rooms/*.txt","legend":["L"]}]}' '["light_props"]'; do
  echo "$bad" > "$g/ai_tells.declared.json"
  out=$(python3 "$here/ai_tell_census.py" --root "$g" 2>&1)
  echo "$out" | grep -qF "AI-TELL FLAG [declared-malformed" || fail "malformed declaration file not flagged, or crashed the census: $bad"
  echo "$out" | grep -qF "AI-TELL FLAG [motif:light_props:scenes/street.tscn]" || fail "malformed declaration file silenced the motif: $bad"
done
# a file that isn't JSON, or says one key twice (the last would win in silence), is flagged, never a crash
for bad in '' '{' '{"levels":[{"glob":"rooms/*.txt","legend":{"L":"light_props","L":"moons"}}]}' \
           '{"levels":[{"glob":"rooms/*.txt","legend":{"L":"light_props"}}],"levels":[]}'; do
  echo "$bad" > "$g/ai_tells.declared.json"
  out=$(python3 "$here/ai_tell_census.py" --root "$g" 2>&1)
  echo "$out" | grep -qF "AI-TELL FLAG [declared-malformed" || fail "unreadable declaration file not flagged, or crashed the census: $bad"
  echo "$out" | grep -qF "AI-TELL FLAG [motif:light_props:scenes/street.tscn]" || fail "unreadable declaration file silenced the motif: $bad"
done
# characters no path or terminal takes (NUL, a lone surrogate) and absurd nesting are refused like the rest
for bad in '{"motifs":{"light_props":{"source":"x\u0000y","words":["lantern"],"units":["scenes/street.tscn"]}}}' \
           '{"motifs":{"light_props":{"source":"\ud800","words":["lantern"],"units":["scenes/street.tscn"]}}}' \
           '{"levels":[{"glob":"rooms/*.txt","legend":{"\ud800":"x"}}]}' "$(python3 -c 'print("[" * 100000)')"; do
  printf '%s' "$bad" > "$g/ai_tells.declared.json"
  out=$(python3 "$here/ai_tell_census.py" --root "$g" --md "$t/o.md" 2>&1)
  echo "$out" | grep -q "AI-TELL FLAG \[declared-" || fail "odd characters or nesting not flagged, or crashed the census: $(printf '%.60s' "$bad")"
  echo "$out" | grep -qF "AI-TELL FLAG [motif:light_props:scenes/street.tscn]" || fail "odd characters or nesting silenced the motif: $(printf '%.60s' "$bad")"
done
# a legend maps one glyph to one known motif; a bad entry is flagged and the good one beside it still counts
for bad in '"#":"light:props"' '"#":"light_props:x"' '"#":""' '"#":"lanterns"' '"#":7' '"#":null' '"#":["light_props"]' '"#":{"a":1}' \
           '"LL":"light_props"' '"":"light_props"'; do
  for legend in "$bad,\"L\":\"light_props\"" "\"L\":\"light_props\",$bad"; do
    printf '{"levels":[{"glob":"rooms/*.txt","legend":{%s}}]}' "$legend" > "$g/ai_tells.declared.json"
    out=$(python3 "$here/ai_tell_census.py" --root "$g" 2>&1)
    echo "$out" | grep -qF "AI-TELL FLAG [declared-malformed:levels:0:" || fail "bad legend entry not flagged, or crashed the census: $bad"
    echo "$out" | grep -qF "AI-TELL FLAG [motif:light_props:rooms/a.txt]" || fail "a bad legend entry hid the good one beside it: $legend"
  done
done
# level globs that overlap add up, in either order: four placements stay four, not none and not eight
mkdir -p "$g/halls"; printf '######\n#L..L#\n#.L..#\n#...L#\n#..#.#\n######\n' > "$g/halls/four.txt"
one='{"glob":"halls/*.txt","legend":{"L":"light_props"}}'
for two in '{"glob":"halls/*","legend":{}}' '{"glob":"halls/*"}' '{"glob":"halls/*","legend":{"#":"moons"}}' '{"glob":"halls/*","legend":{"L":"light_props"}}'; do
  for specs in "$one,$two" "$two,$one"; do
    printf '{"levels":[%s]}' "$specs" > "$g/ai_tells.declared.json"
    out=$(python3 "$here/ai_tell_census.py" --root "$g" 2>&1)
    echo "$out" | grep -F "AI-TELL FLAG [motif:light_props:halls/four.txt]" | grep -qF ": 4 light_props motif placements" || fail "overlapping level globs changed the placement count: $specs"
    echo "$out" | grep -qF "level-conflict" && fail "compatible level globs called a conflict: $specs"
  done
done
# two globs that give one glyph different motifs: flagged, and neither count is lost
two='{"glob":"halls/*","legend":{"L":"moons"}}'
for specs in "$one,$two" "$two,$one"; do
  printf '{"levels":[%s]}' "$specs" > "$g/ai_tells.declared.json"
  out=$(python3 "$here/ai_tell_census.py" --root "$g" 2>&1)
  for id in "level-conflict:halls/four.txt:L" "motif:light_props:halls/four.txt" "motif:moons:halls/four.txt"; do
    echo "$out" | grep -qF "AI-TELL FLAG [$id]" || fail "conflicting level globs: no flag [$id]: $specs"
  done
done
rm -r "$g/halls"
# a level glob adds the grid checks, it never replaces a file's own
printf '{"levels":[{"glob":"scenes/*","legend":{}},{"glob":"scripts/*","legend":{}},{"glob":"assets/*/*","legend":{}},{"glob":"rooms/*.txt","legend":{"L":"light_props"}}]}' > "$g/ai_tells.declared.json"
out=$(python3 "$here/ai_tell_census.py" --root "$g")
for id in "motif:light_props:scenes/street.tscn" "default-nodes:scenes/street.tscn" "prop-grid:scenes/street.tscn:1" "default-sky:scenes/street.tscn" \
          "capsule:scripts/intro.gd" "prose:scripts/intro.gd:tapestry" "filler:scripts/intro.gd:lorem ipsum" \
          "magenta:assets/art/wall_temp.png" "free-pack:assets/models/kenney_crate.glb" "motif:light_props:rooms/a.txt" "symmetric:rooms/a.txt"; do
  echo "$out" | grep -qF "AI-TELL FLAG [$id]" || fail "a level glob hid [$id]"
done

# ---------- the pair from review: the player's lantern is the design, a room full of lamps is not ----------
p="$t/pair"; mkdir -p "$p/scenes" "$p/scripts" "$p/assets/models" "$p/docs"
echo "light is the clock" > "$p/docs/design.md"
cat > "$p/scripts/player.gd" <<'EOF'
extends Node
func _ready():
	$Hand.name = "Lantern"
	show_hint("Raise the lantern")
	show_hint("Hood the lantern")
	show_hint("Your lantern gutters")
	show_hint("Fill the lantern")
	show_hint("The lantern is out")
EOF
cat > "$p/scenes/parlour.tscn" <<'EOF'
[gd_scene format=3]
[node name="Parlour" type="Node3D"]
[node name="Lantern1" type="Node3D" parent="."]
[node name="Lantern2" type="Node3D" parent="."]
[node name="Lantern3" type="Node3D" parent="."]
[node name="Lantern4" type="Node3D" parent="."]
[node name="Lantern5" type="Node3D" parent="."]
[node name="Lantern6" type="Node3D" parent="."]
EOF
pair_decl() { printf '{"motifs":{"light_props":{"source":"docs/design.md","words":["lantern"],"units":[%s]}}}' "$1" > "$p/ai_tells.declared.json"; }
pair_run() { python3 "$here/ai_tell_census.py" --root "$p"; }
rm -f "$p/ai_tells.declared.json"
pair_run | grep -qF "AI-TELL FLAG [motif:light_props:scripts/player.gd]" || fail "pair fixture: undeclared player lantern should flag"
pair_decl '"scripts/player.gd"'; out=$(pair_run)
echo "$out" | grep -qF "AI-TELL FLAG [motif:light_props:scripts/player.gd]" && fail "approved player lantern still flagged"
echo "$out" | grep -q "scripts/player.gd.*light_props DECLARED 7" || fail "approved player lantern not shown as DECLARED on its own row"
echo "$out" | grep -qF "AI-TELL FLAG [motif:light_props:scenes/parlour.tscn]" || fail "the player's lantern excused an unrelated room"
# same file, other light props: the design covers the lantern, not a wall of candles
python3 - "$p/scripts/player.gd" <<'EOF'
import sys
open(sys.argv[1], "a").write("".join('\tadd("candle_%d")\n' % i for i in range(6)))
EOF
pair_run | grep -qF "AI-TELL FLAG [motif:light_props:scripts/player.gd] M  scripts/player.gd: 6 light_props motif hits (7 more declared)" || fail "declared lantern excused undeclared candles in the same file"
# art files share one unit, so each is declared by its own path
for n in 1 2 3 4 5 6; do printf 'glTF....' > "$p/assets/models/lantern_$n.glb"; done
pair_decl '"scripts/player.gd","assets/models/lantern_1.glb"'
pair_run | grep -qF "AI-TELL FLAG [motif:light_props:(asset files)]" && fail "five undeclared lantern models flagged, threshold is six"
printf 'glTF....' > "$p/assets/models/lantern_7.glb"
pair_run | grep -qF "AI-TELL FLAG [motif:light_props:(asset files)]" || fail "declaring one lantern model excused the other six"
# naming an art file in a declaration is not using it: it still counts as shipped and unused
pair_run | grep -qF "D:unreferenced_art 7" || fail "a declaration made an unused model look used"

# ---------- baseline: FLAG -> BASELINED, still printed, gate passes ----------
python3 "$here/ai_tell_census.py" --root "$g" --write-baseline > /dev/null
out=$(python3 "$here/ai_tell_census.py" --root "$g" --gate); rc=$?
[ $rc -eq 0 ] || fail "baselined fixture: --gate exit $rc, want 0"
echo "$out" | grep -qF "AI-TELL BASELINED [magenta:assets/art/wall_temp.png]" || fail "baselined flag hidden"
echo "$out" | tail -1 | grep -q "^AI-TELL CENSUS: CLEAN 0 new" || fail "baselined fixture: last line not CLEAN"

# ---------- export presets decide the shipping set ----------
x="$t/export"; mkdir -p "$x/assets/art/foxboard"
printf '[application]\nconfig/name="Rush"\nconfig/icon="res://icon.svg"\nboot_splash/image="res://icon.svg"\n' > "$x/project.godot"
printf '<svg><rect fill="#1d2433"/></svg>' > "$x/icon.svg"; printf '{}' > "$x/a.ttf"; printf 'var s := StyleBoxFlat.new()\n' > "$x/ui.gd"
python3 -c "from PIL import Image; Image.new('RGB',(32,32),(255,0,255)).save('$x/assets/art/foxboard/raw-1.png')"
printf '[preset.0]\nname="Android"\nexclude_filter="docs/*, assets/art/foxboard/raw-1.png"\n[preset.1]\nname="Web"\nexclude_filter="docs/*"\n' > "$x/export_presets.cfg"
python3 "$here/ai_tell_census.py" --root "$x" | grep -qF "AI-TELL FLAG [magenta:assets/art/foxboard/raw-1.png]" || fail "excluded from one preset only, but it still ships in the other"
printf '[preset.0]\nname="Android"\nexclude_filter="docs/*, assets/art/foxboard/raw-1.png"\n[preset.1]\nname="Web"\nexclude_filter="res://assets/art/foxboard/raw-*.png"\n' > "$x/export_presets.cfg"
out=$(python3 "$here/ai_tell_census.py" --root "$x")
echo "$out" | grep -q "magenta:assets/art/foxboard/raw-1.png" && fail "file excluded by every export preset still counted as shipped"

# ---------- clean fixture ----------
c="$t/clean"; mkdir -p "$c/scenes" "$c/scripts" "$c/assets/fonts" "$c/assets/art" "$c/branding"
cat > "$c/project.godot" <<'EOF'
[application]
config/name="Rush"
config/icon="res://icon.svg"
boot_splash/image="res://branding/splash.png"
EOF
printf '<svg><rect fill="#1d2433"/></svg>' > "$c/icon.svg"
printf 'x' > "$c/assets/fonts/body.ttf"
cat > "$c/scenes/kitchen.tscn" <<'EOF'
[gd_scene format=3]
[node name="Kitchen" type="Node2D"]
[node name="Grill" type="Sprite2D" parent="."]
EOF
cat > "$c/scripts/ui.gd" <<'EOF'
extends Node
func style():
	var s := StyleBoxFlat.new()
	var env_fog_density := 0.09
	print("Tickets are backing up on the line")
EOF
python3 - "$c" <<'EOF'
import sys, random
from PIL import Image
c = sys.argv[1]
random.seed(4)
im = Image.new("RGB", (32, 32))
im.putdata([(random.randint(0, 255), random.randint(0, 255), random.randint(0, 255)) for _ in range(1024)])
im.save(c + "/assets/art/rush_tile_grill_v1.png")
im.save(c + "/branding/splash.png")
glow = Image.new("RGBA", (48, 48))
glow.putdata([(255, 190, 120, (x * 5) % 256) for x in range(48 * 48)])   # one colour, alpha ramp
glow.save(c + "/assets/art/rush_fx_glow_v1.png")
Image.new("RGB", (64, 64), (29, 36, 51)).save(c + "/assets/art/rush_icon_bg_v1.png")
sparse = Image.new("RGBA", (48, 48)); sparse.putpixel((20, 20), (242, 194, 90, 255)); sparse.putpixel((21, 20), (242, 194, 90, 255))
sparse.save(c + "/assets/art/rush_fx_spark_v1.png")   # a few lit pixels on clear: an overlay, not a fill
EOF
out=$(python3 "$here/ai_tell_census.py" --root "$c" --gate); rc=$?
[ $rc -eq 0 ] || { echo "$out"; fail "clean fixture: --gate exit $rc, want 0"; }
echo "$out" | tail -1 | grep -q "^AI-TELL CENSUS: CLEAN 0 new, 0 baselined" || { echo "$out"; fail "clean fixture not CLEAN"; }

echo "AI-TELL TEST PASS"
