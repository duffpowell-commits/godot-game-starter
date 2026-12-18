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
print("PULL ASSETS PASS")
