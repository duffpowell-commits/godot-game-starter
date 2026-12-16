#!/usr/bin/env python3
"""H0 proof PreToolUse rule: block any edit to the dummy file docs/HOOKS_PROOF_DUMMY.md.

Reads the hook JSON on stdin. Exit 2 + stderr = the tool call is blocked and Claude sees why.
Exit 0 = no decision (normal flow). Matches the exact project-relative path only (Codex review of
PR #33, finding 4): a file tool path, or a Bash word, must resolve (from the hook's cwd) to
<project>/docs/HOOKS_PROOF_DUMMY.md. A same-named file anywhere else is left alone. Bash is blocked
only when such a word is present AND the command looks like a write (redirect, sed -i, tee, rm, mv,
cp, truncate); reading the file stays allowed. Limit: Bash `cd` chains aren't followed, so
`cd docs && echo x > HOOKS_PROOF_DUMMY.md` is not caught (proof hook, not a security boundary).
Every block is also appended to ~/.studio-hooks/h0.log so the proof leaves a trace.
"""
import json, os, re, shlex, sys, time

DUMMY = "docs/HOOKS_PROOF_DUMMY.md"  # project-relative
WRITE_HINT = re.compile(r"(>|\bsed\s+-i|\btee\b|\brm\b|\bmv\b|\bcp\b|\btruncate\b|\bdd\b|\bperl\s+-p?i)")


def log(line):
    try:
        d = os.path.join(os.path.expanduser("~"), ".studio-hooks")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "h0.log"), "a") as f:
            f.write(time.strftime("%Y-%m-%dT%H:%M:%S%z") + " " + line + "\n")
    except OSError:
        pass


def project_rel(path, cwd, root):
    """path as seen from cwd -> path relative to the project root (or None if outside it)."""
    if not path or not root:
        return None
    full = os.path.normpath(path if os.path.isabs(path) else os.path.join(cwd or root, path))
    rel = os.path.relpath(full, os.path.normpath(root))
    return None if rel == ".." or rel.startswith("../") else rel.replace(os.sep, "/")


def bash_words(cmd):
    try:
        words = shlex.split(cmd, posix=True)
    except ValueError:
        words = cmd.split()
    out = []
    for w in words:
        for part in re.split(r"[;&|]+", w):
            part = re.sub(r"^\d*[<>]+&?", "", part)  # >>file, 2>file
            if part:
                out.append(part)
    return out


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0  # not our business; never break a session on bad input
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    cwd = data.get("cwd") or ""
    root = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    hit = False
    if tool == "Bash":
        cmd = ti.get("command", "")
        hit = bool(WRITE_HINT.search(cmd)) and any(
            project_rel(w, cwd, root) == DUMMY for w in bash_words(cmd))
    else:
        path = ti.get("file_path") or ti.get("notebook_path") or ""
        hit = project_rel(path, cwd, root) == DUMMY
    if hit:
        log("BLOCK %s on %s (session %s)" % (tool, DUMMY, data.get("session_id", "?")))
        sys.stderr.write("BLOCKED by studio-hooks (H0 proof): %s is a protected dummy file. "
                         "This block is the test passing; do not try another way to edit it.\n" % DUMMY)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
