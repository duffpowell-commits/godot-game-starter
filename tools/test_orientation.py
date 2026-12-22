#!/usr/bin/env python3
"""Self-test for tools/check_orientation.py's APK half. Builds small binary manifests, one trick each,
and checks every one passes or fails for the stated reason. Last line: ORIENTATION SELFTEST PASS.
Run by tools/test_universal_checks.sh. The loophole cases come from Vig's review of 0ff6416: a launch
screen with no orientation passed as long as some other screen was sideways."""
import io, os, struct, sys, tempfile, zipfile
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_orientation as co  # noqa: E402

IDS = {"name": co.A_NAME, "screenOrientation": co.A_ORIENTATION, "targetActivity": co.A_TARGET}
INT, HEX, REF, STR = 0x10, 0x11, 0x01, 0x03


def manifest(tree, swap_names=False):
    """Binary XML from (tag, {attr: "text" or (type, number)}, [children])."""
    strings = list(IDS)
    ids = [IDS[s] for s in strings]
    if swap_names:                       # the readable names lie; the ids don't
        strings = ["x1", "x2", "x3"]
    keys = {k: i for i, k in enumerate(IDS)}

    def s(t):
        if t not in strings[3:]:
            strings.append(t)
        return strings.index(t, 3)
    out = []

    def walk(node):
        tag, attrs, kids = node
        tag_i, rows = s(tag), []
        for k, v in attrs if isinstance(attrs, list) else attrs.items():
            typ, data = (STR, s(v)) if isinstance(v, str) else v
            rows.append(struct.pack("<IIiHBBi", 0xFFFFFFFF, keys[k] if k in keys else s(k),
                                    data if typ == STR else -1, 8, 0, typ, data))
        body = struct.pack("<IIHHHHHH", 0xFFFFFFFF, tag_i, 20, 20, len(rows), 0, 0, 0) + b"".join(rows)
        out.append(struct.pack("<HHIII", 0x0102, 16, 16 + len(body), 1, 0xFFFFFFFF) + body)
        for k in kids:
            walk(k)
        out.append(struct.pack("<HHIIIII", 0x0103, 16, 24, 1, 0xFFFFFFFF, 0xFFFFFFFF, tag_i))
    walk(tree)
    blob, offs = b"", []
    for t in strings:
        offs.append(len(blob))
        e = t.encode("utf-16-le")
        blob += struct.pack("<H", len(e) // 2) + e + b"\0\0"
    blob += b"\0" * (-len(blob) % 4)
    pool = struct.pack("<HHIIIIII", 0x0001, 28, 28 + 4 * len(offs) + len(blob), len(offs), 0, 0, 28 + 4 * len(offs), 0)
    pool += struct.pack("<%dI" % len(offs), *offs) + blob
    rest = pool + struct.pack("<HHI3I", 0x0180, 8, 20, *ids) + b"".join(out)
    return struct.pack("<HHI", 0x0003, 8, 8 + len(rest)) + rest


def filt(action="android.intent.action.MAIN", *cats):
    return ("intent-filter", {}, [("action", {"name": action}, [])] +
            [("category", {"name": c}, []) for c in cats or ("android.intent.category.LAUNCHER",)])


def raw_filt(*rows):
    """An intent filter from (element, name) pairs, for shapes `filt` can't make."""
    return ("intent-filter", {}, [(tag, {"name": n}, []) for tag, n in rows])


def act(name, o=None, *kids):
    a = {"name": name}
    if o is not None:
        a["screenOrientation"] = o if isinstance(o, (tuple, str)) else (INT, o)
    return ("activity", a, list(kids))


def alias(name, target, *kids):
    return ("activity-alias", {"name": name, "targetActivity": target}, list(kids))


def app(*screens):
    return ("manifest", {"package": "com.x.game"}, [("application", {}, list(screens))])


MAIN, ICON = "android.intent.action.MAIN", "android.intent.category.LAUNCHER"
TV = "android.intent.category.LEANBACK_LAUNCHER"
CASES = [   # (label, manifest tree, wanted reason or None for a pass, shape)
    ("launch activity 11 passes", app(act(".Main", 11, filt())), None, "wide"),
    ("launch activity 6, written in hex, passes", app(act(".Main", (HEX, 6), filt())), None, "wide"),
    ("alias to a sideways activity passes (Godot 4.8's own shape)",
     app(act("com.x.Main", 11), alias(".Start", "com.x.Main", filt())), None, "wide"),
    ("a helper screen with no orientation doesn't matter",
     app(act(".Helper"), act(".Main", 11, filt())), None, "wide"),
    ("LOOPHOLE: upright launch screen beside a sideways helper fails",
     app(act(".Helper", 11), act(".Main", 1, filt())), "launch screen com.x.game.Main in t.apk carries 1 portrait", "wide"),
    ("LOOPHOLE: launch screen with no orientation beside a sideways helper fails",
     app(act(".Helper", 11), act(".Main", None, filt())), "launch screen com.x.game.Main in t.apk has no screenOrientation", "wide"),
    ("LOOPHOLE: alias to an upright activity beside a sideways one fails",
     app(act(".Side", 11), act(".Main", 1), alias(".Start", ".Main", filt())), "launch screen com.x.game.Main in t.apk carries 1", "wide"),
    ("alias to an activity with no orientation fails",
     app(act(".Main"), alias(".Start", ".Main", filt())), "has no screenOrientation", "wide"),
    ("an orientation written on the alias itself doesn't count",
     app(act(".Main"), ("activity-alias", {"name": ".Start", "targetActivity": ".Main", "screenOrientation": (INT, 11)}, [filt()])),
     "has no screenOrientation", "wide"),
    ("alias to nowhere fails", app(act(".Main", 11), alias(".Start", ".Gone", filt())), "which isn't an activity in it", "wide"),
    ("alias to another alias fails", app(act(".Main", 11), alias(".A", ".Main"), alias(".B", ".A", filt())), "which isn't an activity in it", "wide"),
    ("second launch icon that opens upright fails",
     app(act(".Main", 11, filt()), act(".Editor", 1, filt())), "launch screen com.x.game.Editor in t.apk carries 1", "wide"),
    ("TV launch screen that opens upright fails",
     app(act(".Main", 11, filt()), act(".Tv", 1, filt("android.intent.action.MAIN", TV))), "launch screen com.x.game.Tv", "wide"),
    ("no launch screen at all fails", app(act(".Main", 11)), "has no launch screen", "wide"),
    ("MAIN without LAUNCHER isn't a launch screen",
     app(act(".Main", 11, filt("android.intent.action.MAIN", "android.intent.category.INFO"))), "has no launch screen", "wide"),
    ("MAIN and LAUNCHER split over two filters isn't a launch screen",
     app(act(".Main", 11, filt("android.intent.action.MAIN", "x"), filt("android.intent.action.VIEW"))), "has no launch screen", "wide"),
    ("the two names swapped, LAUNCHER as the action and MAIN as the category, isn't a launch screen",
     app(act(".Main", 11, raw_filt(("category", MAIN), ("action", ICON)))), "has no launch screen", "wide"),
    ("both names as actions isn't a launch screen",
     app(act(".Main", 11, raw_filt(("action", MAIN), ("action", ICON)))), "has no launch screen", "wide"),
    ("both names as categories isn't a launch screen",
     app(act(".Main", 11, raw_filt(("category", MAIN), ("category", ICON)))), "has no launch screen", "wide"),
    ("a swapped filter on a helper doesn't hide the real upright launch screen",
     app(act(".Helper", 11, raw_filt(("category", MAIN), ("action", ICON))), act(".Main", 1, filt())),
     "launch screen com.x.game.Main in t.apk carries 1", "wide"),
    ("orientation as a resource reference fails", app(act(".Main", (REF, 11), filt())), "a value of type 0x01, not a number", "wide"),
    ("orientation as text fails", app(act(".Main", "11", filt())), "a value of type 0x03, not a number", "wide"),
    ("an unknown number fails", app(act(".Main", 99, filt())), "carries 99 unknown", "wide"),
    ("the same activity twice fails", app(act(".Main", 11, filt()), act("com.x.game.Main", 1)), "is declared twice", "wide"),
    ("the same attribute twice fails",
     app(("activity", [("name", ".Main"), ("screenOrientation", (INT, 11)), ("screenOrientation", (INT, 1))], [filt()])),
     "same attribute twice", "wide"),
    ("upright launch screen passes for an upright game", app(act(".Side", 11), act(".Main", 1, filt())), None, "upright"),
    ("sideways launch screen fails for an upright game", app(act(".Tall", 1), act(".Main", 11, filt())), "carries 11 userLandscape", "upright"),
]


def main():
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        apk = os.path.join(d, "t.apk")

        def case(label, axml, want, shape, names=("AndroidManifest.xml",)):
            nonlocal bad
            with zipfile.ZipFile(apk, "w") as z:
                for n in names:
                    z.writestr(n, axml)
            with redirect_stdout(io.StringIO()):
                got = co.check_apk(apk, shape)
            ok = got is None if want is None else got is not None and want in got
            bad += not ok
            print("%s orientation: %s" % ("PASS" if ok else "FAIL", label) + ("" if ok else " (got %r)" % got))
        for label, tree, want, shape in CASES:
            case(label, manifest(tree), want, shape)
        tree = app(act(".Helper", 11), act(".Main", 1, filt()))
        case("attributes are read by id, whatever their names say", manifest(tree, True), "carries 1 portrait", "wide")
        case("a cut-off manifest fails", manifest(tree)[:-30], "broken chunk", "wide")
        case("an APK with no manifest fails", b"", "exactly one AndroidManifest.xml", "wide", ("other.xml",))

        # The record that lets a game be upright.
        ok_scope = "scope: https://docs.google.com/document/d/" + "a" * 44 + "/edit"
        ok_conf = "confirmed: https://github.com/duffpowell-commits/mygame/pull/7#issuecomment-123"
        for label, text, want in [
                ("whole record passes", "upright\n%s\n%s\n" % (ok_scope, ok_conf), None),
                ("a sentence isn't authorization", 'upright\nExample only: "make this one upright" (Duff)\n', "needs `scope:`"),
                ("no independent confirmation fails", "upright\n%s\n" % ok_scope, "needs `confirmed:`"),
                ("a confirmation from another game's repo fails", "upright\n%s\n%s\n" % (ok_scope, ok_conf.replace("mygame", "other")), "needs `confirmed:`"),
                ("a link to a whole PR isn't a confirmation", "upright\n%s\n%s\n" % (ok_scope, ok_conf.split("#")[0]), "needs `confirmed:`"),
                ("a record that says anything but upright fails", "sideways\n", "only exists to say upright")]:
            open(os.path.join(d, "GAME_ORIENTATION"), "w").write(text)
            got = " | ".join(co.record(d, "mygame")[1])
            ok = got == "" if want is None else want in got
            bad += not ok
            print("%s orientation record: %s" % ("PASS" if ok else "FAIL", label) + ("" if ok else " (got %r)" % got))
    print("ORIENTATION SELFTEST " + ("FAIL (%d)" % bad if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
