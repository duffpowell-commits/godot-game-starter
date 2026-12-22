#!/usr/bin/env python3
"""AI-tell census (Duff's order, Dec 18 2026: "audit for the usual AI indicators ... we avoid anything
flagged as AI"; his example: "Claude loves lanterns"). Deterministic half of the AI-TELL gate. The
subjective half (does it LOOK generic?) is a reviewer charter item, not this script.

  python3 tools/ai_tell_census.py [--root DIR] [--md OUT] [--json OUT] [--gate] [--write-baseline]

Counts, per unit (each .tscn/.tres, each .gd, each declared level file), the indicators listed in
tools/ai_tells.json (human list: docs/AI_TELLS.md):
  M  motif props   asset paths, node names, string literals and level placements in a motif class
                   (the lantern class: lantern/lamp/candle/torch...). Engine identifiers such as
                   fog_density are never counted: only res:// paths, node names, text and level glyphs.
  D  defaults      stock Godot icon, Godot boot splash, engine default font/theme, untouched
                   ProceduralSkyMaterial, CapsuleMesh stand-ins, default-named nodes, default project name.
  P  placeholders  magenta textures, flat one/two-colour images, placeholder file names, filler text.
  F  free packs    pack markers (kenney, quaternius, mixamo...) in shipped file names or model bytes.
  T  AI prose      stock AI phrasing in player-facing strings ("tapestry", "testament to"...).
  L  layouts       mirror-symmetric or row-duplicated level grids; tscn sibling grids of one prop.

A game declares motifs that are its design (Lethemoor's lantern IS the oil clock) in
ai_tells.declared.json at its root: {"motifs": {"light_props": {"source": "docs/design/x.md",
"words": ["lantern"], "units": ["scripts/player.gd"]}},
"levels": [{"glob": "rooms/*.txt", "legend": {"L": "light_props"}}]}. A declaration covers only those
words in those files (exact paths; an art or model file is named by its own path). Everything else in
the class still counts toward a flag, so one approved lantern can't excuse a room full of lamps.
Declared hits are still counted and printed on every run, tagged DECLARED. A declaration with no
words, no units, a malformed entry, or a source that isn't a file in the repo is ignored and flagged.
A level glob adds the grid checks to a file; it never replaces the file's own checks. Globs that overlap
add their legends together; one glyph given two motifs is flagged and counts as both.

Flags whose id is in AI_TELL_BASELINE.txt (one id per line) are printed as BASELINED, never hidden.
Output ends with: "AI-TELL CENSUS: CLEAN ..." or "AI-TELL CENSUS: FLAGGED <n> new ...".
--gate exits 1 when any flag is not baselined. The script never edits game files.
"""
import argparse, fnmatch, glob, json, os, re, sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
MARKER = "<!-- ai-tell-census -->"
IMG = (".png", ".jpg", ".jpeg", ".webp")
MODEL = (".glb", ".gltf", ".fbx", ".obj", ".blend")
RES_RE = re.compile(r'res://[^"\'\s)]+')
STR_RE = re.compile(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'')
NODE_RE = re.compile(r'^\[node name="([^"]+)"(?: type="([^"]+)")?(?: parent="([^"]*)")?', re.M)
NAME_ASSIGN_RE = re.compile(r'\.name\s*=\s*"([^"]+)"')


def tokens(s):
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    return re.findall(r"[a-z]+", s.lower())   # digits split words too: Lantern3 -> lantern


class Census:
    def __init__(self, root, cfg):
        self.root, self.cfg = os.path.abspath(root), cfg
        self.word2motif = {w: m for m, ws in cfg["motifs"].items() for w in ws}
        self.units = defaultdict(lambda: Counter())   # unit -> Counter("M:light_props:path"...)
        self.covered = defaultdict(lambda: Counter())  # unit -> Counter(motif): hits a declaration covers
        self.flags = []                               # (id, text)
        self.info = []
        self.declared, self.levels = self._declared()
        self.excludes = self._export_excludes()

    # ---------- helpers ----------
    def rel(self, p):
        return os.path.relpath(p, self.root).replace(os.sep, "/")

    def shipped(self, rel):
        top = rel.split("/")[0]
        if top in self.cfg["not_shipped"] or rel.endswith(".import") or "/." in "/" + rel:
            return False
        # the export presets decide the real shipping set: excluded by EVERY preset = never ships
        return not (self.excludes and all(any(fnmatch.fnmatchcase(rel, p) or fnmatch.fnmatchcase("res://" + rel, p)
                                              for p in pats) for pats in self.excludes))

    def _export_excludes(self):
        path = os.path.join(self.root, "export_presets.cfg")
        if not os.path.exists(path):
            return []
        out, cur = [], None
        for line in open(path, encoding="utf-8", errors="replace"):
            line = line.strip()
            if re.match(r"^\[preset\.\d+\]$", line):
                cur = []
                out.append(cur)
            elif cur is not None and line.startswith("exclude_filter="):
                cur.extend(p.strip() for p in line.split("=", 1)[1].strip().strip('"').split(",") if p.strip())
        return out

    def files(self):
        for d, dirs, fs in os.walk(self.root):
            r = self.rel(d)
            dirs[:] = [x for x in dirs if self.shipped(x if r == "." else r + "/" + x)]
            for f in fs:
                rel = f if r == "." else r + "/" + f
                if self.shipped(rel):
                    yield rel

    def flag(self, fid, text):
        self.flags.append((fid.replace("\n", "\\n"), text.replace("\n", "\\n")))   # one flag, one line

    def hits(self, unit, s, how, where=None):
        """Count every motif word in s. `where` is the file a declaration must name (default: the unit)."""
        for w in tokens(s):
            m = self.word2motif.get(w)
            if not m:
                continue
            self.units[unit]["M:%s:%s" % (m, how)] += 1
            d = self.declared.get(m)
            if d and w in d["words"] and (where or unit) in d["units"]:
                self.covered[unit][m] += 1

    def read(self, rel):
        try:
            return open(os.path.join(self.root, rel), encoding="utf-8", errors="replace").read()
        except OSError:
            return ""

    def _declared(self):
        path = os.path.join(self.root, "ai_tells.declared.json")
        if not os.path.exists(path):
            return {}, []
        dup = []

        def pairs(kv):
            seen = Counter(k for k, _ in kv)
            dup.extend(k for k in seen if seen[k] > 1)
            return dict(kv)
        try:
            d = json.load(open(path, encoding="utf-8"), object_pairs_hook=pairs)
        except (OSError, ValueError, RecursionError) as e:
            self.flag("declared-malformed:json", "D  ai_tells.declared.json can't be read as JSON (%s): ignored" % e)
            return {}, []
        for k in sorted(set(dup)):
            self.flag("declared-malformed:duplicate:%s" % k, "D  ai_tells.declared.json: key %r appears twice in one object; only the last counts" % k)
        if not isinstance(d, dict):
            d = {"motifs": d}   # not the documented shape: falls through to the malformed flag below
        motifs, specs = d.get("motifs", {}), d.get("levels", [])
        if not isinstance(motifs, dict):
            self.flag("declared-malformed:motifs", "D  ai_tells.declared.json: 'motifs' is not an object: ignored")
            motifs = {}
        if not isinstance(specs, list):
            self.flag("declared-malformed:levels", "D  ai_tells.declared.json: 'levels' is not a list: ignored")
            specs = []
        ok, levels = {}, []
        for m, v in motifs.items():
            v = v if isinstance(v, dict) else {}
            src = v.get("source", "")
            scope = {k: v.get(k) for k in ("words", "units")}
            if not all(isinstance(x, list) and x and all(isinstance(y, str) and y for y in x) for x in scope.values()):
                self.flag("declared-no-scope:%s" % m,
                          "D  motif '%s' declared without a list of words and a list of units: declaration ignored" % m)
            elif self.is_repo_file(src):
                ok[m] = {"source": src, "words": sorted(set(scope["words"])), "units": sorted(set(scope["units"]))}
            else:
                self.flag("declared-no-source:%s" % m,
                          "D  motif '%s' declared without an existing source doc in this repo (%r): declaration ignored" % (m, src))
        for i, spec in enumerate(specs):
            if isinstance(spec, dict) and spec.get("glob") and isinstance(spec["glob"], str) and isinstance(spec.get("legend", {}), dict):
                legend = {}
                for ch, m in spec.get("legend", {}).items():
                    if len(ch) == 1 and isinstance(m, str) and m in self.cfg["motifs"]:
                        legend[ch] = m
                    else:
                        self.flag("declared-malformed:levels:%d:%s" % (i, ch),
                                  "D  ai_tells.declared.json: level entry %d legend %r -> %r needs one character and a motif name from tools/ai_tells.json: ignored" % (i, ch, m))
                levels.append({"glob": spec["glob"], "legend": legend})
            else:
                self.flag("declared-malformed:levels:%d" % i,
                          "D  ai_tells.declared.json: level entry %d needs a glob string and a legend object: ignored" % i)
        return ok, levels

    def is_repo_file(self, src):
        """A regular file inside the repo, by its path from the root. A folder, an absolute or outside path, or a
        link out of the repo is no design doc."""
        if not isinstance(src, str) or not src or os.path.isabs(src):
            return False
        root = os.path.realpath(self.root)
        try:
            p = os.path.realpath(os.path.join(root, src))
        except ValueError:   # NUL or a character no file name can hold
            return False
        return p.startswith(root + os.sep) and os.path.isfile(p)

    # ---------- units ----------
    def scene(self, rel, text):
        u = self.units[rel]
        for p in RES_RE.findall(text):
            self.hits(rel, p.rsplit("/", 1)[-1], "path")
        nodes = NODE_RE.findall(text)
        defaults = 0
        sib = Counter()
        for name, typ, parent in nodes:
            self.hits(rel, name, "node")
            if re.sub(r"\d+$", "", name) in self.cfg["default_node_names"] and re.sub(r"\d+$", "", name) == typ:
                defaults += 1
        # sibling grid: same parent + same instanced scene, many copies
        for m in re.finditer(r'^\[node name="[^"]+"(?: type="[^"]+")? parent="([^"]*)"[^\]]*instance=ExtResource\("([^"]+)"\)', text, re.M):
            sib[(m.group(1), m.group(2))] += 1
        if defaults:
            u["D:default_node_names"] = defaults
        if defaults >= self.cfg["default_node_flag_at"]:
            self.flag("default-nodes:%s" % rel, "D  %s: %d nodes still carry their type as name (Label, Node3D...)" % (rel, defaults))
        for (parent, res), n in sib.items():
            if n >= self.cfg["prop_grid_flag_at"]:
                self.flag("prop-grid:%s:%s" % (rel, res), "L  %s: %d copies of one instanced prop under '%s'" % (rel, n, parent or "."))
        self._common(rel, text, u)

    def script(self, rel, text):
        u = self.units[rel]
        for p in RES_RE.findall(text):
            self.hits(rel, p.rsplit("/", 1)[-1], "path")
        for n in NAME_ASSIGN_RE.findall(text):
            self.hits(rel, n, "node")
        code = "\n".join(l.split("#", 1)[0] if not l.lstrip().startswith("##") else "" for l in text.splitlines())
        for a, b in STR_RE.findall(code):
            s = a or b
            if s.startswith("res://") or s.startswith("user://"):
                continue
            self.hits(rel, s, "text" if " " in s else "key")
            if " " in s:   # player-facing-ish text only: identifiers and keys have no spaces
                low = s.lower()
                for ph in self.cfg["filler_text"]:
                    if re.search(r"\b%s\b" % re.escape(ph), low):
                        u["P:filler_text"] += 1
                        self.flag("filler:%s:%s" % (rel, ph), "P  %s: filler text '%s' in a string" % (rel, ph))
                for ph in self.cfg["ai_prose"]:
                    if re.search(r"\b%s" % re.escape(ph), low):
                        u["T:ai_prose"] += 1
                        self.flag("prose:%s:%s" % (rel, ph), "T  %s: stock AI phrasing '%s'" % (rel, ph))
        if "CapsuleMesh.new()" in code:
            u["D:capsule_mesh"] += code.count("CapsuleMesh.new()")
            self.flag("capsule:%s" % rel, "D  %s: CapsuleMesh stand-in built in code" % rel)
        self._common(rel, code, u)

    def _common(self, rel, text, u):
        if "ProceduralSkyMaterial" in text and "sky_top_color" not in text and "sky_horizon_color" not in text:
            u["D:default_sky"] += 1
            self.flag("default-sky:%s" % rel, "D  %s: ProceduralSkyMaterial with no sky colours set (engine default sky)" % rel)
        if "type=\"CapsuleMesh\"" in text:
            u["D:capsule_mesh"] += text.count("type=\"CapsuleMesh\"")
            self.flag("capsule:%s" % rel, "D  %s: CapsuleMesh stand-in in a scene" % rel)

    def level(self, rel, text, legend):
        """legend: glyph -> set of motifs, merged from every level glob that matches the file."""
        u = self.units[rel]
        grid = [l.rstrip("\n") for l in text.splitlines() if l.strip()]
        for row in grid:
            for ch in row:
                for m in legend.get(ch, ()):
                    u["M:%s:placed" % m] += 1
        for ch, ms in sorted(legend.items()):
            if len(ms) > 1:
                self.flag("level-conflict:%s:%s" % (rel, ch), "D  %s: level globs map %r to different motifs (%s): counted as each" % (rel, ch, ", ".join(sorted(ms))))
        if len(grid) >= 4:
            w = max(len(r) for r in grid)
            g = [r.ljust(w) for r in grid]
            inner = [r[1:-1] for r in g[1:-1]]
            cells = sum(len(r) for r in inner) or 1
            h = sum(1 for r in inner for i, c in enumerate(r) if c == r[-1 - i]) / cells
            v = sum(1 for j, r in enumerate(inner) for i, c in enumerate(r) if c == inner[-1 - j][i]) / cells
            dup = 1 - len(set(inner)) / len(inner)
            u["L:mirror_h_pct"] = round(h * 100)
            u["L:mirror_v_pct"] = round(v * 100)
            u["L:dup_rows_pct"] = round(dup * 100)
            if max(h, v) >= self.cfg["symmetry_flag_at"]:
                self.flag("symmetric:%s" % rel, "L  %s: %d%% mirror-symmetric grid" % (rel, round(max(h, v) * 100)))
            if dup >= self.cfg["repeat_rows_flag_at"]:
                self.flag("dup-rows:%s" % rel, "L  %s: %d%% of rows are copies" % (rel, round(dup * 100)))

    def asset(self, rel):
        u = self.units["(asset files)"]
        name = rel.rsplit("/", 1)[-1]
        stem = name.rsplit(".", 1)[0]
        low = rel.lower()
        if low.endswith(IMG + MODEL):
            self.hits("(asset files)", stem, "file", rel)
            toks = tokens(stem)
            hit = [t for t in self.cfg["placeholder_names"] if t in toks]
            if hit:
                self.flag("placeholder-name:%s" % rel, "P  %s: placeholder-style name (%s)" % (rel, ",".join(hit)))
        marks = [m for m in self.cfg["free_pack_markers"] if m in low]
        if low.endswith(MODEL) and not marks:
            try:
                blob = open(os.path.join(self.root, rel), "rb").read(4 << 20).lower()
                marks = [m for m in self.cfg["free_pack_markers"] if m.encode() in blob]
            except OSError:
                pass
        if marks and low.endswith(IMG + MODEL):
            self.flag("free-pack:%s" % rel, "F  %s: free-pack marker (%s); ship it reworked, not raw" % (rel, ",".join(marks)))
        if low.endswith(IMG + MODEL) and not self.is_ref(rel):
            u["D:unreferenced_art"] += 1
        if low.endswith(IMG):
            self.image(rel)

    def image(self, rel):
        try:
            from PIL import Image
            im = Image.open(os.path.join(self.root, rel)).convert("RGBA")
        except Exception:
            self.info.append("image not read: %s" % rel)
            return
        if im.width * im.height > 512 * 512:
            im.thumbnail((512, 512), 0)   # nearest: keeps flat colours flat
        data = im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata()
        px = [p for p in data if p[3] > 0]
        if not px:
            return
        mag = sum(1 for r, g, b, a in px if r > 230 and b > 230 and g < 40) / len(px)
        if mag >= self.cfg["magenta_share_flag_at"]:
            self.flag("magenta:%s" % rel, "P  %s: %d%% magenta pixels (missing-texture or chroma-key colour)%s" % (rel, round(mag * 100), self.unref(rel)))
        if min(im.size) >= self.cfg["flat_image_min_px"] and len(px) >= 0.5 * im.width * im.height and not set(tokens(rel.rsplit("/", 1)[-1])) & {"bg", "background", "mask"}:
            top = Counter(px).most_common(2)   # RGBA: a one-colour glow with an alpha ramp is not flat
            share = sum(n for _, n in top) / len(px)
            if share >= 0.98:
                self.flag("flat:%s" % rel, "P  %s: %d-colour flat image (%dx%d), placeholder fill%s" % (rel, len(top), im.width, im.height, self.unref(rel)))

    def project(self):
        pg = self.read("project.godot")
        u = self.units["project.godot"]
        name = re.search(r'^config/name="([^"]*)"', pg, re.M)
        if not name or name.group(1).strip().lower() in ("new game project", "", "starter game"):
            self.flag("project-name", "D  project.godot: default/template name %r" % (name.group(1) if name else None))
        icon = re.search(r'^config/icon="res://([^"]+)"', pg, re.M)
        icon_rel = icon.group(1) if icon else None
        for cand in filter(None, {icon_rel, "icon.svg"}):
            body = self.read(cand).lower()
            if body and any(c in body for c in self.cfg["godot_icon_colors"]):
                self.flag("godot-icon:%s" % cand, "D  %s: stock Godot icon (Godot blue %s)" % (cand, self.cfg["godot_icon_colors"][0]))
        if not icon_rel:
            self.flag("godot-icon:unset", "D  project.godot: no config/icon (Godot ships its own)")
        if "boot_splash/image=" not in pg and "boot_splash/show_image=false" not in pg:
            self.flag("boot-splash", "D  project.godot: no boot_splash/image and show_image not false: engine default boot splash")
        all_files = list(self.files())
        fonts = [f for f in all_files if f.lower().endswith((".ttf", ".otf", ".woff", ".woff2", ".fnt"))]
        if not fonts and "theme/custom_font" not in pg:
            self.flag("default-font", "D  no font files shipped: every label uses the engine default font")
        themed = "gui/theme/custom" in pg or any(f.endswith(".theme") for f in all_files)
        if not themed:
            for f in all_files:
                if f.endswith((".gd", ".tres", ".tscn")):
                    t = self.read(f)
                    if "Theme.new()" in t or 'type="Theme"' in t or "StyleBoxFlat" in t:
                        themed = True
                        break
        if not themed:
            self.flag("default-theme", "D  no Theme or StyleBox anywhere: engine default UI theme")
        u["D:font_files"] = len(fonts)
        return all_files

    # ---------- run ----------
    def unref(self, rel):
        return "" if self.is_ref(rel) else "; unreferenced, ships unused"

    def is_ref(self, rel):
        stem = rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        return rel in self.refs or stem in self.ref_text

    def run(self):
        files = self.project()
        self.refs, texts = set(), []
        for rel in files:
            if rel == "ai_tells.declared.json":
                continue   # naming a file in a declaration isn't using it
            if rel.lower().endswith((".tscn", ".tres", ".gd", ".godot", ".cfg", ".json")):
                t = self.read(rel)
                texts.append(t)
                self.refs.update(p[6:] for p in RES_RE.findall(t))
        self.ref_text = "\n".join(texts)
        level_files = {}
        for spec in self.levels:
            for p in sorted(glob.glob(os.path.join(self.root, spec["glob"]))):
                merged = level_files.setdefault(self.rel(p), defaultdict(set))   # overlapping globs add up
                for ch, m in spec["legend"].items():
                    merged[ch].add(m)
        for rel in files:
            low = rel.lower()
            if rel in level_files and not low.endswith(IMG + MODEL):
                self.level(rel, self.read(rel), level_files[rel])   # on top of the file's own checks, never instead
            if low.endswith((".tscn", ".tres")):
                self.scene(rel, self.read(rel))
            elif low.endswith(".gd"):
                self.script(rel, self.read(rel))
            else:
                self.asset(rel)
        # motif flags, per unit. Declared hits don't count toward them; level placements have no word, so
        # a declaration never covers those.
        for unit, c in self.units.items():
            per = Counter()
            for k, n in c.items():
                if k.startswith("M:"):
                    _, m, how = k.split(":")
                    per[(m, how == "placed")] += n
            for (m, placed), n in per.items():
                at = self.cfg["motif_flag_at"]["per_level_placements" if placed else "per_unit"]
                ok = 0 if placed else self.covered[unit][m]
                if n - ok >= at:
                    self.flag("motif:%s:%s" % (m, unit), "M  %s: %d %s motif %s%s" % (
                        unit, n - ok, m, "placements" if placed else "hits", " (%d more declared)" % ok if ok else ""))
        return self

    def totals(self):
        t = Counter()
        for c in self.units.values():
            for k, n in c.items():
                if k.startswith("M:"):
                    t[k.split(":")[1]] += n
        return t


def load_baseline(root):
    p = os.path.join(root, "AI_TELL_BASELINE.txt")
    if not os.path.exists(p):
        return set()
    return {l.strip() for l in open(p) if l.strip() and not l.startswith("#")}


def report(c, base, head=""):
    new = [(i, t) for i, t in c.flags if i not in base]
    old = [(i, t) for i, t in c.flags if i in base]
    tot = c.totals()
    lines = [MARKER, "**AI-TELL census** for `%s`%s" % (os.path.basename(c.root), (" at `%s`" % head) if head else ""), ""]
    dec = Counter()
    for per in c.covered.values():
        dec.update(per)
    lines.append("Motif totals (all units): " + (", ".join("%s %d%s" % (m, n, " (%d DECLARED, %s)" % (dec[m], c.declared[m]["source"]) if m in c.declared else "")
                                                  for m, n in tot.most_common()) or "none"))
    lines += ["", "| unit | motif hits (path/node/text/file/placed) | other counts |", "|---|---|---|"]
    for unit in sorted(c.units):
        cnt = c.units[unit]
        mot = Counter()
        for k, n in cnt.items():
            if k.startswith("M:"):
                _, m, how = k.split(":")
                mot["%s/%s" % (m, how)] += n
        mot.update({"%s DECLARED" % m: n for m, n in c.covered[unit].items()})
        other = ", ".join("%s %s" % (k, n) for k, n in sorted(cnt.items()) if not k.startswith("M:"))
        if mot or other:
            lines.append("| `%s` | %s | %s |" % (unit, ", ".join("%s %d" % kv for kv in sorted(mot.items())) or "-", other or "-"))
    lines.append("")
    for i, t in new:
        lines.append("AI-TELL FLAG [%s] %s" % (i, t))
    for i, t in old:
        lines.append("AI-TELL BASELINED [%s] %s" % (i, t))
    lines.append("")
    if new:
        lines.append("AI-TELL CENSUS: FLAGGED %d new, %d baselined, declared: %s" % (len(new), len(old), ",".join(sorted(c.declared)) or "none"))
    else:
        lines.append("AI-TELL CENSUS: CLEAN 0 new, %d baselined, declared: %s" % (len(old), ",".join(sorted(c.declared)) or "none"))
    # a lone surrogate from a declaration can't be printed or written: show it escaped
    return "\n".join(lines).encode("utf-8", "backslashreplace").decode("utf-8"), new


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--config", default=os.path.join(HERE, "ai_tells.json"))
    ap.add_argument("--md")
    ap.add_argument("--json")
    ap.add_argument("--head", default="")
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--write-baseline", action="store_true")
    a = ap.parse_args(argv)
    c = Census(a.root, json.load(open(a.config))).run()
    if a.write_baseline:
        with open(os.path.join(c.root, "AI_TELL_BASELINE.txt"), "w") as f:
            f.write("# AI-tell flags accepted at adoption. Every one still prints as BASELINED on each run.\n")
            f.write("# Removing a line is always fine; adding one is a choice Duff sees in the PR diff.\n")
            for i, _ in sorted(set(c.flags)):
                f.write(i + "\n")
    text, new = report(c, load_baseline(c.root), a.head)
    print(text)
    if a.md:
        open(a.md, "w").write(text + "\n")
    if a.json:
        json.dump({"root": os.path.basename(c.root), "head": a.head, "units": {k: dict(v) for k, v in c.units.items()},
                   "totals": dict(c.totals()), "declared": c.declared,
                   "flags": [{"id": i, "text": t, "new": (i, t) in new} for i, t in c.flags]}, open(a.json, "w"), indent=2)
    return 1 if (a.gate and new) else 0


if __name__ == "__main__":
    sys.exit(main())
