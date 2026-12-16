#!/usr/bin/env python3
"""H0 proof PreToolUse rule: block any edit to the dummy file docs/HOOKS_PROOF_DUMMY.md.

Reads the hook JSON on stdin. Exit 2 + stderr = the tool call is blocked and Claude sees why.
Exit 0 = no decision (normal flow). Bash is blocked only when it names the file AND looks like a
write (redirect, sed -i, tee, rm, mv, cp, truncate); reading the file stays allowed.
Every block is also appended to ~/.studio-hooks/h0.log so the proof leaves a trace.
"""
import json, os, re, sys, time

DUMMY = "HOOKS_PROOF_DUMMY.md"
WRITE_HINT = re.compile(r"(>|\bsed\s+-i|\btee\b|\brm\b|\bmv\b|\bcp\b|\btruncate\b|\bdd\b|\bperl\s+-p?i)")


def log(line):
    try:
        d = os.path.join(os.path.expanduser("~"), ".studio-hooks")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "h0.log"), "a") as f:
            f.write(time.strftime("%Y-%m-%dT%H:%M:%S%z") + " " + line + "\n")
    except OSError:
        pass


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0  # not our business; never break a session on bad input
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    hit = False
    if tool == "Bash":
        cmd = ti.get("command", "")
        hit = DUMMY in cmd and bool(WRITE_HINT.search(cmd))
    else:
        path = ti.get("file_path") or ti.get("notebook_path") or ""
        hit = os.path.basename(path) == DUMMY
    if hit:
        log("BLOCK %s on %s (session %s)" % (tool, DUMMY, data.get("session_id", "?")))
        sys.stderr.write("BLOCKED by studio-hooks (H0 proof): %s is a protected dummy file. "
                         "This block is the test passing; do not try another way to edit it.\n" % DUMMY)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
