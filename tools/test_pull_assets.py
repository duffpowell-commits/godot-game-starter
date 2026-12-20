#!/usr/bin/env python3
"""Self-test for tools/pull_assets.py against a throwaway git library. Last line: PULL ASSETS PASS."""
import hashlib, json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pull_assets  # noqa: E402


def sh(cwd, *a):
    subprocess.run(a, cwd=cwd, check=True, capture_output=True)


def make_library(root):
    lib = os.path.join(root, "library")
    os.makedirs(os.path.join(lib, "exports", "3d", "props", "food", "Textures"))
    files = {"3d/props/food/apple.glb": b"glTF-apple", "3d/props/food/Textures/colormap.png": b"png-colormap",
             "3d/props/food/old.glb": b"glTF-old", "3d/props/food/pie.glb": b"glTF-pie"}
    for p, data in files.items():
        open(os.path.join(lib, "exports", p), "wb").write(data)
    h = lambda p: hashlib.sha256(files[p]).hexdigest()
    row = lambda i, p, st, deps, tris, size: {"id": i, "export": "exports/" + p, "sha256": h(p), "status": st,
                                              "deps": deps, "license": "CC0-1.0", "source": "sources/x.md",
                                              "tris": {"play": tris}, "stats": {"bytes": size, "ship_bytes": None}}
    rows = [row("prop.food.apple", "3d/props/food/apple.glb", "approved", ["tex.food.colormap"], 300, 1000),
            row("tex.food.colormap", "3d/props/food/Textures/colormap.png", "approved", [], 0, 500),
            row("prop.food.old", "3d/props/food/old.glb", "retired", [], 100, 100),
            row("prop.food.pie", "3d/props/food/pie.glb", "placeholder", [], 900, 2000)]
    json.dump({"assets": rows}, open(os.path.join(lib, "manifest.json"), "w"))
    sh(root, "git", "init", "-q", "-b", "main")
    sh(root, "git", "add", "-A")
    sh(root, "git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "lib")
    return root


def run(*argv):
    try:
        return pull_assets.main(list(argv))
    except SystemExit as e:
        return 1 if e.code not in (0, None) else 0


with tempfile.TemporaryDirectory() as t:
    repo = make_library(os.path.join(t, "repo"))
    url = "file://" + repo
    dest = os.path.join(t, "game", "assets", "lib")

    assert run("--library", url, "--ref", "main", "--ids", "prop.food.apple", "--dest", dest) == 0
    lock = json.load(open(os.path.join(dest, "ASSETS.lock")))
    assert set(lock["assets"]) == {"prop.food.apple", "tex.food.colormap"}, lock["assets"]
    assert os.path.exists(os.path.join(dest, "3d/props/food/Textures/colormap.png")), "dep texture keeps its relative path"
    assert len(lock["commit"]) == 40, lock["commit"]
    print("ok  pulls an asset with its texture dep and pins the commit")

    assert run("--library", url, "--ref", "main", "--ids", "prop.food.pie", "--dest", dest) == 1
    print("ok  refuses a placeholder without --allow-placeholder")
    assert run("--library", url, "--ref", "main", "--ids", "prop.food.old", "--dest", dest, "--allow-placeholder") == 1
    print("ok  refuses a retired row")
    assert run("--library", url, "--ref", "main", "--ids", "prop.food.nope", "--dest", dest) == 1
    print("ok  refuses an unknown id")

    budget = os.path.join(t, "size_budget.json")
    json.dump({"tris_play_total": 1000}, open(budget, "w"))
    assert run("--library", url, "--ref", "main", "--ids", "prop.food.pie", "--dest", dest,
               "--allow-placeholder", "--budget", budget) == 1
    print("ok  refuses a pull that crosses the triangle budget (300 held + 900 > 1000)")
    json.dump({"bytes_total": 2500}, open(budget, "w"))
    assert run("--library", url, "--ref", "main", "--ids", "prop.food.pie", "--dest", dest,
               "--allow-placeholder", "--budget", budget) == 1
    print("ok  refuses a pull that crosses the byte budget (1500 held + 2000 > 2500)")

    assert run("--verify", "--dest", dest) == 0
    open(os.path.join(dest, "3d/props/food/apple.glb"), "ab").write(b"x")
    assert run("--verify", "--dest", dest) == 1
    print("ok  --verify catches a file changed after the pull")

    open(os.path.join(repo, "library/exports/3d/props/food/pie.glb"), "ab").write(b"tamper")
    sh(repo, "git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "tamper")
    assert run("--library", url, "--ref", "main", "--ids", "prop.food.pie", "--dest", dest + "2", "--allow-placeholder") == 1
    print("ok  refuses a file that does not match its manifest sha256")

# --- Provenance (Codex fresh-eyes FAIL at ae5eb7c, PR review 6430746749) ---
def commit_all(repo, msg):
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", msg)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def snapshot(d):
    out = {}
    for base, _, names in os.walk(d):
        for n in names:
            p = os.path.join(base, n)
            out[os.path.relpath(p, d)] = open(p, "rb").read()
    return out


def edit_manifest(repo, fn):
    mp = os.path.join(repo, "library", "manifest.json")
    m = json.load(open(mp))
    m["assets"] = fn(m["assets"])
    json.dump(m, open(mp, "w"))


with tempfile.TemporaryDirectory() as t:
    repo = make_library(os.path.join(t, "repo"))
    lib = os.path.join(repo, "library")
    os.makedirs(os.path.join(lib, "exports", "3d", "props", "furniture"))
    open(os.path.join(lib, "exports", "3d/props/furniture/chair.glb"), "wb").write(b"glTF-chair")
    chair = {"id": "prop.furniture.chair", "export": "exports/3d/props/furniture/chair.glb",
             "sha256": hashlib.sha256(b"glTF-chair").hexdigest(), "status": "approved", "deps": [],
             "license": "CC0-1.0", "source": "sources/y.md", "tris": {"play": 50}, "stats": {"bytes": 10, "ship_bytes": None}}
    edit_manifest(repo, lambda rows: rows + [chair])
    A = commit_all(repo, "A")
    url = "file://" + repo
    dest = os.path.join(t, "game", "assets", "lib")
    pin = os.path.join(t, "game", "assets", "library.pin")

    # Defect 1: --verify ignored the expected pin.
    assert run("--library", url, "--ref", A, "--ids", "prop.food.apple", "--dest", dest) == 0
    open(os.path.join(lib, "README.md"), "w").write("unrelated change")
    B = commit_all(repo, "B")
    assert run("--verify", "--dest", dest, "--ref", A) == 0
    assert run("--verify", "--dest", dest, "--ref", B) == 1
    print("ok  --verify --ref fails when the lock was pulled at a different commit")
    assert run("--verify", "--dest", dest, "--ref", "main") == 1
    print("ok  --verify --ref refuses a branch name (it must be the full commit sha)")
    open(pin, "w").write(B + "\n")
    assert run("--verify", "--dest", dest, "--pin", pin) == 1
    open(pin, "w").write(A + "\n")
    assert run("--verify", "--dest", dest, "--pin", pin) == 0
    print("ok  --verify --pin fails when the lock commit is not the recorded pin")
    before = snapshot(dest)
    assert run("--library", url, "--ref", "main", "--ids", "prop.furniture.chair", "--dest", dest, "--pin", pin) == 1
    assert snapshot(dest) == before, "a refused pull must leave the destination unchanged"
    print("ok  a pull whose ref resolves off the recorded pin is refused, destination unchanged")

    # Defect 2: a later library commit drops apple; pulling only the chair there must not re-label apple.
    os.remove(os.path.join(lib, "exports", "3d/props/food/apple.glb"))
    edit_manifest(repo, lambda rows: [r for r in rows if r["id"] != "prop.food.apple"])
    C = commit_all(repo, "C drops apple")
    before = snapshot(dest)
    assert run("--library", url, "--ref", C, "--ids", "prop.furniture.chair", "--dest", dest) == 1
    assert snapshot(dest) == before, "a refused pull must leave the destination unchanged"
    print("ok  a pin change is refused when a kept lock entry is gone from the new manifest, destination unchanged")

    # Kept entry still listed but with a different hash: also refused.
    sh(repo, "git", "checkout", "-q", A, "--", "library")
    open(os.path.join(lib, "exports", "3d/props/food/apple.glb"), "wb").write(b"glTF-apple-v2")
    edit_manifest(repo, lambda rows: [dict(r, sha256=hashlib.sha256(b"glTF-apple-v2").hexdigest())
                                      if r["id"] == "prop.food.apple" else r for r in rows])
    D = commit_all(repo, "D changes apple")
    assert run("--library", url, "--ref", D, "--ids", "prop.furniture.chair", "--dest", dest) == 1
    assert snapshot(dest) == before
    print("ok  a pin change is refused when a kept entry's hash changed in the new manifest")

    # Kept entry retired at the new commit: also refused.
    sh(repo, "git", "checkout", "-q", A, "--", "library")
    edit_manifest(repo, lambda rows: [dict(r, status="retired") if r["id"] == "prop.food.apple" else r for r in rows])
    R = commit_all(repo, "R retires apple")
    assert run("--library", url, "--ref", R, "--ids", "prop.furniture.chair", "--dest", dest) == 1
    assert snapshot(dest) == before
    print("ok  a pin change is refused when a kept entry is retired at the new commit")

    # Kept entries unchanged at the new commit: the pin moves and verify agrees.
    sh(repo, "git", "checkout", "-q", A, "--", "library")
    open(os.path.join(lib, "NOTES.md"), "w").write("docs only")
    E = commit_all(repo, "E docs only")
    assert run("--library", url, "--ref", E, "--ids", "prop.furniture.chair", "--dest", dest) == 0
    lock = json.load(open(os.path.join(dest, "ASSETS.lock")))
    assert lock["commit"] == E, lock["commit"]
    assert set(lock["assets"]) == {"prop.food.apple", "tex.food.colormap", "prop.furniture.chair"}, lock["assets"]
    assert run("--verify", "--dest", dest, "--ref", E) == 0
    print("ok  a pin change goes through when every kept entry revalidates at the new commit")
print("PULL ASSETS PASS")
