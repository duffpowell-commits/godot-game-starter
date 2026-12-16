#!/usr/bin/env python3
"""H0 proof PreToolUse rule: block any edit to the dummy file docs/HOOKS_PROOF_DUMMY.md.

Reads the hook JSON on stdin. Exit 2 + stderr = the tool call is blocked and Claude sees why.
Exit 0 = no decision (normal flow). Matches the exact project-relative path only (Codex review of
PR #33, finding 4): a file tool path, or a Bash write target, must resolve (from the hook's cwd) to
<project>/docs/HOOKS_PROOF_DUMMY.md. A same-named file anywhere else is left alone.
Bash (re-review of e0efcf5): the command is tokenised with shell operators split out (so
`echo hi>>docs/HOOKS_PROOF_DUMMY.md` is seen as `echo hi >> docs/HOOKS_PROOF_DUMMY.md`) and cut
into simple commands at ; && || | & ( ) and newlines. Only WRITE TARGETS count: the word after an
output redirect (> >> >| &> &>> <> n> ...), every file argument of tee/rm/mv/truncate/touch/shred/
unlink/sed -i/perl -i, the last argument of cp/install/ln, and dd's of=. Reading the dummy
(`cat docs/HOOKS_PROOF_DUMMY.md > notes/copy.md`, `cp docs/HOOKS_PROOF_DUMMY.md x`) stays allowed.
If the command can't be tokenised (unbalanced quotes), it is blocked when any word names the dummy.
Limits (proof hook, not a security boundary): `cd` chains, variables, globs, `bash -c "..."`,
`xargs` and other indirect writes aren't followed.
Every block is also appended to ~/.studio-hooks/h0.log so the proof leaves a trace.
"""
import json, os, re, shlex, sys, time

DUMMY = "docs/HOOKS_PROOF_DUMMY.md"  # project-relative
SEPARATORS = {";", "&&", "||", "|", "&", "|&", "(", ")", ";;", "\n"}
ALL_ARGS = {"tee", "rm", "mv", "truncate", "touch", "shred", "unlink"}
LAST_ARG = {"cp", "install", "ln"}
IN_PLACE = {"sed", "perl"}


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


def tokens(cmd):
    """Shell words with operators split out, e.g. 'echo hi>>f' -> ['echo','hi','>>','f']."""
    lx = shlex.shlex(cmd, posix=True, punctuation_chars="();<>|&\n")
    lx.whitespace = " \t\r"
    lx.whitespace_split = True
    return list(lx)


def is_redirect(tok):
    return bool(tok) and set(tok) <= set("<>&|") and ">" in tok  # > >> >| &> &>> <> >&


def write_targets(cmd):
    """Every path the command writes, as far as ordinary shell syntax shows (see docstring)."""
    toks = tokens(cmd)
    targets, simple = [], []
    for t in toks + [";"]:
        if t in SEPARATORS:
            if simple:
                targets += command_targets(simple)
            simple = []
        else:
            simple.append(t)
    return targets


def command_targets(words):
    out, args, i = [], [], 0
    while i < len(words):
        w = words[i]
        if is_redirect(w) or w in ("<", "<<", "<<<"):
            nxt = words[i + 1] if i + 1 < len(words) else ""
            if is_redirect(w) and not (w.endswith("&") and nxt.isdigit()):  # >&2 is an fd
                out.append(nxt)
            i += 2
            continue
        args.append(w)
        i += 1
    while args and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", args[0]):  # VAR=x cmd
        args.pop(0)
    while args and args[0] in ("sudo", "command", "env", "nice", "time"):
        args.pop(0)
    if not args:
        return out
    name, rest = os.path.basename(args[0]), args[1:]
    files = [a for a in rest if not a.startswith("-")]
    if name in ALL_ARGS:
        out += files
    elif name in LAST_ARG and files:
        out.append(files[-1])
    elif name in IN_PLACE and any(a.startswith("-i") or a == "--in-place" or
                                  (a.startswith("-") and not a.startswith("--") and "i" in a)
                                  for a in rest):
        out += files
    elif name == "dd":
        out += [a[3:] for a in rest if a.startswith("of=")]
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
        try:
            words = write_targets(cmd)
        except ValueError:  # unparseable: block if the dummy is named at all
            words = cmd.replace(">", " ").replace("<", " ").replace(";", " ").split()
        hit = any(project_rel(w, cwd, root) == DUMMY for w in words)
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
