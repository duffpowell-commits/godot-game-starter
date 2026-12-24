#!/usr/bin/env python3
"""Screen orientation (Duff, Dec 22 2026: "unless specified our games will be made widescreen as a
standard"). Two halves of the same rule:

  python3 tools/check_orientation.py [--root DIR] [--repo NAME]
      The project is set up wide: project.godot has window/handheld/orientation=4 (sensor landscape)
      and a base size wider than it is tall. tools/repo_doctor.py runs this one on every CI build.
  python3 tools/check_orientation.py --apk FILE [--root DIR] [--repo NAME]
      The finished APK opens wide. Reads the APK's own manifest, because a desktop window or a browser
      takes any shape and never meets a phone's rotate lock. It judges every way the phone can start the
      app: each activity or alias with a MAIN + LAUNCHER (or TV launcher) intent filter, an alias through
      to the activity it points at. No launch screen, an alias to nowhere, no orientation on a launch
      screen, or one that isn't a plain number: all fail. Other activities are listed, not judged.
Last line: ORIENTATION PASS, or ORIENTATION FAIL: <reason> with exit 1. Python only, no Android SDK.
Limit: a script that calls DisplayServer.screen_set_orientation() can still turn a running game.

An upright game is Duff's call. A sentence in a file can't prove he made it, so GAME_ORIENTATION is a
record that points at two things a reviewer opens, and this check only makes sure the record is whole:
  upright
  scope: https://docs.google.com/document/d/...                        this game's scope doc, where he says so
  confirmed: https://github.com/duffpowell-commits/<this repo>/pull/N#issuecomment-ID
                                       somebody other than the builder, who opened the scope doc and says so
PASS on an upright game means "on record", and prints both links for the reviewer.

What a launch screen may carry, and why (Android's ActivityInfo numbers):
  wide:    6 sensorLandscape, 11 userLandscape. Both open sideways with auto-rotate off and can turn
           to either sideways direction. Godot 4.8 writes 11 for orientation=4.
  upright: 1 portrait, 7 sensorPortrait, 12 userPortrait.
  Not 13 fullUser (Godot's plain "sensor", orientation=6): with auto-rotate off the phone keeps it
  upright. That's how Slop Wars shipped a test build Duff couldn't turn. Not 0 landscape either: it
  opens sideways but never flips to the other side.
"""
import argparse, os, re, struct, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_package  # noqa: E402

WIDE = {6: "sensorLandscape", 11: "userLandscape"}
UPRIGHT = {1: "portrait", 7: "sensorPortrait", 12: "userPortrait"}
OTHER = {-1: "unspecified", 0: "landscape", 2: "user", 3: "behind", 4: "sensor", 5: "nosensor",
         8: "reverseLandscape", 9: "reversePortrait", 10: "fullSensor", 13: "fullUser", 14: "locked"}
# android.R.attr ids. Attributes are matched by id: the names in a manifest can be stripped or faked.
A_NAME, A_ORIENTATION, A_TARGET = 0x01010003, 0x0101001E, 0x01010202
INT_TYPES = (0x10, 0x11)                 # Res_value: whole number, decimal or hex
LAUNCH = ("android.intent.category.LAUNCHER", "android.intent.category.LEANBACK_LAUNCHER")
SCOPE = re.compile(r"^https://docs\.google\.com/document/d/[\w-]{25,}(/\S*)?$")
CONFIRMED = r"^https://github\.com/duffpowell-commits/%s/(pull|issues)/\d+#(issuecomment-|pullrequestreview-|discussion_r)\d+$"


def record(root, repo):
    """({"scope": url, "confirmed": url} or None for a wide game, [problems]) from GAME_ORIENTATION."""
    path = os.path.join(root, "GAME_ORIENTATION")
    if not os.path.isfile(path):
        return None, []
    lines = [l.strip() for l in open(path, encoding="utf-8").read().splitlines() if l.strip()]
    if not lines or lines[0].lower() != "upright":
        return None, ["GAME_ORIENTATION line 1 is %r; the file only exists to say upright (delete it for a wide game)"
                      % (lines[0] if lines else "")]
    got = {}
    for l in lines[1:]:
        k, _, v = l.partition(":")
        got[k.strip().lower()] = v.strip()
    bad = []
    if not SCOPE.match(got.get("scope", "")):
        bad.append("GAME_ORIENTATION needs `scope:` with the link to this game's scope doc, where Duff says upright")
    if not re.match(CONFIRMED % re.escape(repo or "?"), got.get("confirmed", ""), re.I):
        bad.append("GAME_ORIENTATION needs `confirmed:` with the link to a comment in %s by somebody other than the "
                   "builder, who read the scope doc" % (repo or "this repo"))
    return got, bad


def setting(text, key, default):
    m = re.search(r"^%s=(-?\d+)" % re.escape(key), text, re.M)
    return int(m.group(1)) if m else default


def project_problems(root, repo=None):
    """Everything wrong with the project's own settings, as a list of sentences."""
    rec, out = record(root, repo or check_package.repo_name(root))
    want = "upright" if rec else "wide"
    try:
        text = open(os.path.join(root, "project.godot"), encoding="utf-8").read()
    except OSError:
        return out + ["project.godot is missing"]
    # Godot leaves a setting out of the file when it equals the engine default.
    o = setting(text, "window/handheld/orientation", 0)
    w = setting(text, "window/size/viewport_width", 1152)
    h = setting(text, "window/size/viewport_height", 648)
    if want == "wide":
        if o != 4:
            out.append("project.godot window/handheld/orientation is %d, want 4 (sensor landscape)" % o)
        if w <= h:
            out.append("project.godot base size is %dx%d, want it wider than tall (960x540)" % (w, h))
    else:
        if o not in (1, 5):
            out.append("GAME_ORIENTATION says upright but window/handheld/orientation is %d, want 1 or 5" % o)
        if h <= w:
            out.append("GAME_ORIENTATION says upright but the base size is %dx%d" % (w, h))
    return out


def elements(axml):
    """Yields (depth, tag, {attr id: (type, data, text or None)}) for each element of a binary manifest.
    The <manifest> element also carries its plain-name attributes under their names ("package")."""
    u16 = lambda at: struct.unpack_from("<H", axml, at)[0]
    u32 = lambda at: struct.unpack_from("<I", axml, at)[0]
    i32 = lambda at: struct.unpack_from("<i", axml, at)[0]
    if len(axml) < 8 or u16(0) != 0x0003:
        raise ValueError("AndroidManifest.xml isn't binary XML")
    strings, ids, depth, at = [], [], 0, u16(2)
    while at + 8 <= len(axml):
        kind, head, size = u16(at), u16(at + 2), u32(at + 4)
        if size < 8 or at + size > len(axml):
            raise ValueError("broken chunk in AndroidManifest.xml")
        if kind == 0x0001:                        # string pool
            count, utf8, base = u32(at + 8), u32(at + 16) & 0x100, at + u32(at + 20)
            for i in range(count):
                s = base + u32(at + head + 4 * i)
                if utf8:
                    s += 2 if axml[s] & 0x80 else 1            # length in characters
                    n = axml[s]
                    s += 1
                    if n & 0x80:
                        n = ((n & 0x7F) << 8) | axml[s]
                        s += 1
                    strings.append(axml[s:s + n].decode("utf-8", "replace"))
                else:
                    n = u16(s)
                    s += 2
                    if n & 0x8000:
                        n = ((n & 0x7FFF) << 16) | u16(s)
                        s += 2
                    strings.append(axml[s:s + 2 * n].decode("utf-16-le", "replace"))
        elif kind == 0x0180:                      # resource ids of the first strings
            ids = [u32(at + head + 4 * i) for i in range((size - head) // 4)]
        elif kind == 0x0102:                      # start of an element
            body = at + head
            first, step, n = body + u16(body + 8), u16(body + 10), u16(body + 12)
            attrs = {}
            for i in range(n):
                a = first + i * step
                key, typ, data = u32(a + 4), axml[a + 15], i32(a + 16)
                k = ids[key] if key < len(ids) and ids[key] else strings[key]
                if k in attrs:
                    raise ValueError("an element carries the same attribute twice")
                attrs[k] = (typ, data, strings[data] if typ == 0x03 and 0 <= data < len(strings) else None)
            depth += 1
            yield depth, strings[u32(body + 4)], attrs
        elif kind == 0x0103:
            depth -= 1
        at += size


def read_manifest(axml):
    """{full name: {"tag", "target", "orientation": (type, data) or None, "launch": bool}} per screen."""
    screens, package, cur, cur_depth, filt, filt_depth = {}, "", None, 0, None, 0
    full = lambda n: package + n if n.startswith(".") else n if "." in n else package + "." + n

    def close(depth):
        nonlocal cur, filt
        if filt is not None and depth <= filt_depth:
            if "android.intent.action.MAIN" in filt["action"] and filt["category"].intersection(LAUNCH):
                cur["launch"] = True
            filt = None
        if cur is not None and depth <= cur_depth:
            cur = None

    for depth, tag, attrs in elements(axml):
        close(depth)
        text = lambda key: (attrs.get(key) or (0, 0, None))[2]
        if tag == "manifest" and depth == 1:
            package = text("package") or ""
        elif tag in ("activity", "activity-alias"):
            name = text(A_NAME)
            if not name:
                raise ValueError("an %s has no readable name" % tag)
            if full(name) in screens:
                raise ValueError("%s is declared twice" % full(name))
            o = attrs.get(A_ORIENTATION)
            cur, cur_depth = {"tag": tag, "launch": False, "orientation": o and o[:2],
                              "target": text(A_TARGET) and full(text(A_TARGET))}, depth
            screens[full(name)] = cur
        elif tag == "intent-filter" and cur is not None:
            filt, filt_depth = {"action": set(), "category": set()}, depth     # by element: a name in the wrong one means nothing
        elif tag in ("action", "category") and filt is not None:
            filt[tag].add(text(A_NAME))
    close(0)
    return screens


def check_apk(apk, want):
    """A sentence about what's wrong with the APK's launch screens, or None."""
    base = os.path.basename(apk)
    try:
        with zipfile.ZipFile(apk) as z:
            if z.namelist().count("AndroidManifest.xml") != 1:
                return "%s doesn't hold exactly one AndroidManifest.xml" % base
            screens = read_manifest(z.read("AndroidManifest.xml"))
    except (OSError, KeyError, ValueError, IndexError, struct.error, zipfile.BadZipFile) as e:
        return "can't read the launch screen out of %s (%s)" % (base, e)
    good = WIDE if want == "wide" else UPRIGHT
    say = lambda o: "none" if o is None else "%d %s" % (o[1], {**WIDE, **UPRIGHT, **OTHER}.get(o[1], "unknown")) \
        if o[0] in INT_TYPES else "a value of type 0x%02x, not a number" % o[0]
    launch = [n for n in screens if screens[n]["launch"]]
    for n in screens:
        if screens[n]["tag"] == "activity" and n not in launch and n not in [screens[l]["target"] for l in launch]:
            print("not a launch screen: %s screenOrientation %s" % (n, say(screens[n]["orientation"])))
    if not launch:
        return "%s has no launch screen (MAIN + LAUNCHER)" % base
    for n in launch:
        opens = n
        if screens[n]["tag"] == "activity-alias":        # an alias has no orientation: its target's counts
            opens = screens[n]["target"]
            if opens not in screens or screens[opens]["tag"] != "activity":
                return "launch alias %s in %s points at %s, which isn't an activity in it" % (n, base, opens)
        o = screens[opens]["orientation"]
        print("launch screen: %s%s screenOrientation %s" % (opens, "" if opens == n else " (through %s)" % n, say(o)))
        if o is None:
            return "launch screen %s in %s has no screenOrientation, so the phone picks" % (opens, base)
        if o[0] not in INT_TYPES or o[1] not in good:
            return "launch screen %s in %s carries %s, want %s" % (
                opens, base, say(o), " or ".join("%d %s" % kv for kv in sorted(good.items())))
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--repo", default=None)
    ap.add_argument("--apk", default=None)
    a = ap.parse_args(argv)
    repo = a.repo or check_package.repo_name(a.root)
    rec, problems = record(a.root, repo)
    want = "upright" if rec else "wide"
    if a.apk:
        p = check_apk(a.apk, want)
        problems += [p] if p else []
    else:
        problems = project_problems(a.root, repo)
    if problems:
        print("ORIENTATION FAIL: " + " | ".join(problems))
        return 1
    if rec:
        print("upright is on record, not proven here. The reviewer opens both:\n  scope: %s\n  confirmed: %s"
              % (rec["scope"], rec["confirmed"]))
    print("ORIENTATION PASS (%s%s)" % (want, ", " + os.path.basename(a.apk) if a.apk else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
