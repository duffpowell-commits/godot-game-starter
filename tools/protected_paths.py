#!/usr/bin/env python3
"""Protected paths (Studio Hooks scope v1, milestone H0): files no PR changes without Duff.

Usage: tools/protected_paths.py BASE HEAD   (git revisions; run inside the repo)
Prints each protected path the PR changes, one per line. Exit 1 if any, 0 if none,
2 on a git error (fails closed: counts as a hit).
Reads `git diff -z` (NUL-delimited, never quoted), so a path git would quote or escape
(signing/café.txt, a tab or quote in the name) can't slip past as a non-matching quoted string.
.github/workflows/protected_paths.yml runs on pull_request_target from main, with main's copy of
this file and tools/protected_paths_gate.py, so a PR can't loosen its own judge or workflow.
Protected: the build/release workflow, the signing folder, the export presets, and this check's own
files (so a PR can't delete the check). H1 widens the list per scope section 5.
"""
import os, re, subprocess, sys

PROTECTED = re.compile(
    r"^(\.github/workflows/build\.yml|signing/.*|export_presets\.cfg"
    r"|\.github/workflows/protected_paths\.yml|tools/protected_paths\.py"
    r"|tools/protected_paths_gate\.py)$", re.S)


def changed_paths(base, head):
    """Paths changed between merge-base(base, head) and head, exactly as stored in git."""
    r = subprocess.run(["git", "-c", "core.quotepath=false", "diff", "--name-only", "-z",
                        "--no-renames", "--no-ext-diff", "--no-textconv", "%s...%s" % (base, head)],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace").strip())
    return [p.decode("utf-8", "surrogateescape") for p in r.stdout.split(b"\0") if p]


def main(argv):
    if len(argv) != 3:
        sys.stderr.write("usage: protected_paths.py BASE HEAD\n")
        return 2
    try:
        paths = changed_paths(argv[1], argv[2])
    except RuntimeError as e:
        sys.stderr.write("protected_paths: git diff failed: %s\n" % e)
        return 2
    hits = [p for p in paths if PROTECTED.match(p)]
    for p in hits:
        sys.stdout.buffer.write(os.fsencode(p).replace(b"\n", b"\\n") + b"\n")
    sys.stdout.flush()
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
