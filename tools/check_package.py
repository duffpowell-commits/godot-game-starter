#!/usr/bin/env python3
"""Universal check 3: Android package identity (Torque work order, Dec 16 2026).

Usage: python3 tools/check_package.py [--root DIR] [--repo NAME]
  --root  folder holding export_presets.cfg (default: .)
  --repo  repo name (default: $GITHUB_REPOSITORY's name, else the git remote's name)
Last line: PACKAGE CHECK PASS, or PACKAGE CHECK FAIL: <reason> with exit 1.

The repo's declared game package is:
  - the first line of GAME_PACKAGE in --root, if that file exists (for a game whose installed
    package predates this rule), else
  - com.duffpowell.<slug>, slug = repo name lowercased with everything but a-z0-9 removed
    (a leading digit gets a "g"): the rule build.yml has always used.
Fails if the Android preset's package/unique_name differs from it, or if either is the template
default com.duffpowell.starter (Rush shipped that from its preset). CI exports the preset as-is,
so what passes here is what the APK carries; build.yml also checks the APK's package with aapt.
"""
import argparse, os, re, subprocess, sys

DEFAULT = "com.duffpowell.starter"
JAVA_PKG = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")


def fail(msg):
    print("PACKAGE CHECK FAIL: " + msg)
    return 1


def repo_name(root):
    gr = os.environ.get("GITHUB_REPOSITORY", "")
    if "/" in gr:
        return gr.split("/", 1)[1]
    try:
        url = subprocess.run(["git", "-C", root, "config", "--get", "remote.origin.url"],
                             capture_output=True, text=True).stdout.strip()
    except OSError:
        url = ""
    return re.sub(r"\.git$", "", url.rstrip("/").rsplit("/", 1)[-1]) if url else ""


def slug_package(name):
    slug = re.sub(r"[^a-z0-9]", "", name.lower())
    if slug[:1].isdigit():
        slug = "g" + slug
    return "com.duffpowell." + slug


def android_unique_names(cfg_text):
    """unique_name of every preset whose platform is Android."""
    names, section, platform = [], None, {}
    for line in cfg_text.splitlines():
        m = re.match(r"^\[preset\.(\d+)(\.options)?\]$", line.strip())
        if m:
            section = m.group(1)
            continue
        if section is None:
            continue
        kv = re.match(r'^(platform|package/unique_name)="(.*)"$', line.strip())
        if kv:
            platform.setdefault(section, {})[kv.group(1)] = kv.group(2)
    for sec, vals in sorted(platform.items()):
        if vals.get("platform") == "Android":
            names.append(vals.get("package/unique_name", ""))
    return names


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--repo", default=None)
    a = ap.parse_args()
    cfg = os.path.join(a.root, "export_presets.cfg")
    if not os.path.isfile(cfg):
        return fail("no export_presets.cfg in %s" % a.root)
    declared_file = os.path.join(a.root, "GAME_PACKAGE")
    if os.path.isfile(declared_file):
        declared, source = open(declared_file).read().strip().splitlines()[0].strip(), "GAME_PACKAGE"
    else:
        repo = a.repo or repo_name(a.root)
        if not repo:
            return fail("can't tell the repo name (pass --repo, or add GAME_PACKAGE)")
        declared, source = slug_package(repo), "repo name %r" % repo
    print("declared package: %s (from %s)" % (declared, source))
    if not JAVA_PKG.match(declared):
        return fail("declared package %r is not a valid Android package name" % declared)
    if declared == DEFAULT:
        return fail("declared package is the template default %s; give the game its own" % DEFAULT)
    names = android_unique_names(open(cfg).read())
    if not names:
        return fail("no Android preset in export_presets.cfg")
    for n in names:
        if n == DEFAULT:
            return fail("Android preset still has the template default unique_name %s (want %s)" % (DEFAULT, declared))
        if n != declared:
            return fail("Android preset unique_name %r does not match the declared package %r" % (n, declared))
    print("ok Android unique_name: %s" % ", ".join(names))
    print("PACKAGE CHECK PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
