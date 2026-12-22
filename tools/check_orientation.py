#!/usr/bin/env python3
"""Screen orientation (Duff, Dec 22 2026: "unless specified our games will be made widescreen as a
standard"). Two halves of the same rule:

  python3 tools/check_orientation.py [--root DIR]
      The project is set up wide: project.godot has window/handheld/orientation=4 (sensor landscape)
      and a base size wider than it is tall. tools/repo_doctor.py runs this one on every CI build.
  python3 tools/check_orientation.py --apk FILE [--root DIR]
      The finished APK opens wide. Reads android:screenOrientation out of the APK's own manifest,
      because a desktop window or a browser takes any shape and never meets a phone's rotate lock.
Last line: ORIENTATION PASS, or ORIENTATION FAIL: <reason> with exit 1. Python only, no Android SDK.

An upright game is Duff's call, so it says so in a GAME_ORIENTATION file in --root:
  line 1: upright
  line 2: his words and where they are (the scope doc). An empty line 2 fails.

What the APK may carry, and why (Android's ActivityInfo numbers):
  wide:    6 sensorLandscape, 11 userLandscape. Both open sideways with auto-rotate off and can turn
           to either sideways direction. Godot 4.8 writes 11 for orientation=4.
  upright: 1 portrait, 7 sensorPortrait, 12 userPortrait.
  Not 13 fullUser (Godot's plain "sensor", orientation=6): with auto-rotate off the phone keeps it
  upright. That's how Slop Wars shipped a test build Duff couldn't turn. Not 0 landscape either: it
  opens sideways but never flips to the other side.
"""
import argparse, os, re, struct, sys, zipfile

WIDE = {6: "sensorLandscape", 11: "userLandscape"}
UPRIGHT = {1: "portrait", 7: "sensorPortrait", 12: "userPortrait"}
OTHER = {-1: "unspecified", 0: "landscape", 2: "user", 3: "behind", 4: "sensor", 5: "nosensor",
         8: "reverseLandscape", 9: "reversePortrait", 10: "fullSensor", 13: "fullUser", 14: "locked"}
SCREEN_ORIENTATION = 0x0101001E          # android.R.attr.screenOrientation


def declared(root):
    """("wide" | "upright", problem or None) from GAME_ORIENTATION; no file means wide."""
    path = os.path.join(root, "GAME_ORIENTATION")
    if not os.path.isfile(path):
        return "wide", None
    lines = [l.strip() for l in open(path, encoding="utf-8").read().splitlines()] + ["", ""]
    if lines[0].lower() != "upright":
        return "wide", "GAME_ORIENTATION line 1 is %r; it only exists to say upright (delete it for a wide game)" % lines[0]
    if not lines[1]:
        return "upright", "GAME_ORIENTATION says upright but line 2 is empty: quote Duff's words and where they are"
    return "upright", None


def setting(text, key, default):
    m = re.search(r"^%s=(-?\d+)" % re.escape(key), text, re.M)
    return int(m.group(1)) if m else default


def project_problems(root):
    """Everything wrong with the project's own settings, as a list of sentences."""
    want, bad = declared(root)
    out = [bad] if bad else []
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


def manifest_orientations(axml):
    """[(activity name, screenOrientation int)] from a binary AndroidManifest.xml."""
    u16 = lambda at: struct.unpack_from("<H", axml, at)[0]
    u32 = lambda at: struct.unpack_from("<I", axml, at)[0]
    i32 = lambda at: struct.unpack_from("<i", axml, at)[0]
    if len(axml) < 8 or u16(0) != 0x0003:
        raise ValueError("AndroidManifest.xml isn't binary XML")
    strings, attr_ids, found = [], [], []
    at = u16(2)
    while at + 8 <= len(axml):
        kind, head, size = u16(at), u16(at + 2), u32(at + 4)
        if size < 8:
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
            attr_ids = [u32(at + head + 4 * i) for i in range((size - head) // 4)]
        elif kind == 0x0102:                      # start of an element
            body = at + head
            tag = strings[u32(body + 4)]
            first, step, n = body + u16(body + 8), u16(body + 10), u16(body + 12)
            name, value = "?", None
            for i in range(n):
                a = first + i * step
                key, raw = u32(a + 4), i32(a + 8)
                if key < len(attr_ids) and attr_ids[key] == SCREEN_ORIENTATION:
                    value = i32(a + 16)
                elif strings[key] == "name" and raw >= 0:
                    name = strings[raw]
            if tag in ("activity", "activity-alias") and value is not None:
                found.append((name, value))
        at += size
    return found


def check_apk(apk, want):
    try:
        with zipfile.ZipFile(apk) as z:
            found = manifest_orientations(z.read("AndroidManifest.xml"))
    except (OSError, KeyError, ValueError, IndexError, struct.error, zipfile.BadZipFile) as e:
        return "can't read the orientation out of %s (%s)" % (os.path.basename(apk), e)
    if not found:
        return "no screenOrientation in %s, so the phone picks" % os.path.basename(apk)
    good = WIDE if want == "wide" else UPRIGHT
    for name, v in found:
        label = {**WIDE, **UPRIGHT, **OTHER}.get(v, "unknown")
        print("%s screenOrientation: %d %s" % (name, v, label))
        if v not in good:
            return "%s carries %d %s, want %s" % (os.path.basename(apk), v, label,
                                                  " or ".join("%d %s" % kv for kv in sorted(good.items())))
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--apk", default=None)
    a = ap.parse_args(argv)
    want, bad = declared(a.root)
    problems = ([bad] if bad else []) if a.apk else project_problems(a.root)
    if a.apk:
        p = check_apk(a.apk, want)
        problems += [p] if p else []
    if problems:
        print("ORIENTATION FAIL: " + " | ".join(problems))
        return 1
    print("ORIENTATION PASS (%s%s)" % (want, ", " + os.path.basename(a.apk) if a.apk else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
