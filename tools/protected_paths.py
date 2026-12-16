#!/usr/bin/env python3
"""Protected paths (Studio Hooks scope v1, milestone H0): files no PR changes without Duff.

Usage: tools/protected_paths.py BASE HEAD   (git revisions; run inside the repo)
Prints each protected path the PR changes, one per line. Exit 1 if any, 0 if none,
2 on a git error (fails closed: counts as a hit).
.github/workflows/protected_paths.yml runs main's copy of this file, so a PR can't loosen its own
judge, and sets the `protected-paths` check: red until Duff adds the `duff-ok` label.
Protected: the build/release workflow, the signing folder, the export presets, and this check's own
two files (so a PR can't delete the check). H1 widens the list per scope section 5.
"""
import re, subprocess, sys

PROTECTED = re.compile(
    r"^(\.github/workflows/build\.yml|signing/.*|export_presets\.cfg"
    r"|\.github/workflows/protected_paths\.yml|tools/protected_paths\.py)$")


def main(argv):
    if len(argv) != 3:
        sys.stderr.write("usage: protected_paths.py BASE HEAD\n")
        return 2
    r = subprocess.run(["git", "diff", "--name-only", "--no-renames", "%s...%s" % (argv[1], argv[2])],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write("protected_paths: git diff failed: %s\n" % r.stderr.strip())
        return 2
    hits = [p for p in r.stdout.splitlines() if PROTECTED.match(p)]
    for p in hits:
        print(p)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
