#!/usr/bin/env python3
"""H0 proof PreToolUse rule: block any edit to the dummy file docs/HOOKS_PROOF_DUMMY.md.

Reads the hook JSON on stdin. Exit 2 + stderr = the tool call is blocked and Claude sees why.
Exit 0 = no decision (normal flow). Matches the exact project-relative path only (Codex review of
PR #33, finding 4): a file tool path, or a Bash write target, must resolve (from the hook's cwd) to
<project>/docs/HOOKS_PROOF_DUMMY.md. A same-named file anywhere else is left alone.
Bash (re-reviews of e0efcf5 and 4315909): a real shell-word tokenizer (`tokens`) splits the
command into words and operators the way the shell does. Quoted text stays a word, so `echo '>' x`
prints text and `echo '>' >> dummy` still appends; an unquoted number touching a redirect is its
descriptor (`cp a dummy 2>/dev/null` still writes the dummy). Simple commands are cut at ; && || | & ( ) and newlines. Only WRITE TARGETS count: the word after an
output redirect (> >> >| &> &>> <> n> ...), every file argument of tee/rm/mv/truncate/touch/shred/
unlink/sed -i/perl -i, the last argument of cp/install/ln, and dd's of=. Reading the dummy
(`cat docs/HOOKS_PROOF_DUMMY.md > notes/copy.md`, `cp docs/HOOKS_PROOF_DUMMY.md x`) stays allowed.
If the command can't be tokenised (unbalanced quotes), it is blocked when any word names the dummy.
Limits (proof hook, not a security boundary): `cd` chains, variables, globs, `bash -c "..."`,
`xargs` and other indirect writes aren't followed.
Every block is also appended to ~/.studio-hooks/h0.log so the proof leaves a trace.
"""
import json, os, re, sys, time

DUMMY = "docs/HOOKS_PROOF_DUMMY.md"  # project-relative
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


class Word(str):
    """A shell word after quote removal. .quoted is True if any part of it was quoted or escaped,
    so a quoted '>' or "2" is plain text, never an operator or a file-descriptor number."""
    quoted = False


class Op(str):
    """A shell operator. Redirects carry .fd: the adjacent unquoted descriptor number ('2' in
    2>/dev/null) or None. Control operators (; && | ...) have .fd None and .redirect False."""
    fd = None
    redirect = False


CONTROL_OPS = ["&&", "||", ";;", "|&", ";", "&", "|", "(", ")", "\n"]
REDIR_OPS = ["&>>", "<<<", "<<-", "&>", ">>", ">|", ">&", "<&", "<>", "<<", ">", "<"]  # longest first


def _op(text, fd=None, redirect=False):
    o = Op(text)
    o.fd, o.redirect = fd, redirect
    return o


def tokens(cmd):
    """Tokenise like a POSIX/bash shell (Codex re-review of 4315909, finding 4).

    Returns Word and Op tokens. Quoting is honoured: '...' is literal, "..." keeps backslash
    escapes for $ ` " \\ and newline, a bare backslash escapes the next character. $(...),
    `...` and ${...} stay inside the word they belong to. `#` at the start of a word starts a
    comment. An all-digit, unquoted word that touches a redirect operator is its descriptor
    (2>/dev/null); a separated or quoted number stays an ordinary argument. Here-doc bodies are
    skipped. Raises ValueError on an unclosed quote or substitution, like shlex did.
    """
    out, i, n = [], 0, len(cmd)
    buf, quoted, in_word = [], False, False
    heredocs = []  # delimiters waiting for the next newline

    def flush():
        nonlocal buf, quoted, in_word
        if in_word:
            w = Word("".join(buf))
            w.quoted = quoted
            out.append(w)
        buf, quoted, in_word = [], False, False

    def skip_subst(j, open_ch, close_ch):
        """j points just after open_ch; return index just after the matching close_ch."""
        depth = 1
        while j < n:
            c = cmd[j]
            if c == "\\":
                j += 2
                continue
            if c == "'":
                k = cmd.find("'", j + 1)
                if k < 0:
                    raise ValueError("unclosed quote")
                j = k + 1
                continue
            if c == '"':
                j = skip_dquote(j + 1)
                continue
            if c == open_ch:
                depth += 1
            elif c == close_ch:
                depth -= 1
                if depth == 0:
                    return j + 1
            j += 1
        raise ValueError("unclosed substitution")

    def skip_dquote(j):
        """j points just after an opening "; return index just after the closing "."""
        while j < n:
            c = cmd[j]
            if c == "\\":
                j += 2
                continue
            if c == '"':
                return j + 1
            if cmd.startswith("$(", j):
                j = skip_subst(j + 2, "(", ")")
                continue
            if c == "`":
                k = cmd.find("`", j + 1)
                if k < 0:
                    raise ValueError("unclosed backquote")
                j = k + 1
                continue
            j += 1
        raise ValueError("unclosed quote")

    while i < n:
        c = cmd[i]
        if c in " \t\r":
            flush()
            i += 1
            continue
        if c == "\n":
            flush()
            out.append(_op("\n"))
            i += 1
            while heredocs:  # skip each pending here-doc body
                delim = heredocs.pop(0)
                while i < n:
                    j = cmd.find("\n", i)
                    line = cmd[i:] if j < 0 else cmd[i:j]
                    i = n if j < 0 else j + 1
                    if line.strip("\t") == delim:
                        break
            continue
        if c == "#" and not in_word:
            j = cmd.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "\\":
            in_word, quoted = True, True
            if i + 1 < n and cmd[i + 1] != "\n":
                buf.append(cmd[i + 1])
            i += 2
            continue
        if c == "'":
            j = cmd.find("'", i + 1)
            if j < 0:
                raise ValueError("unclosed quote")
            buf.append(cmd[i + 1:j])
            in_word, quoted = True, True
            i = j + 1
            continue
        if c == '"':
            j = skip_dquote(i + 1)
            body, k, part = cmd[i + 1:j - 1], 0, []
            while k < len(body):  # quote removal inside "...": only \$ \` \" \\ \<newline>
                if body[k] == "\\" and k + 1 < len(body) and body[k + 1] in '$`"\\\n':
                    if body[k + 1] != "\n":
                        part.append(body[k + 1])
                    k += 2
                else:
                    part.append(body[k])
                    k += 1
            buf.append("".join(part))
            in_word, quoted = True, True
            i = j
            continue
        if c == "$" and i + 1 < n and cmd[i + 1] in "({":
            j = skip_subst(i + 2, cmd[i + 1], ")" if cmd[i + 1] == "(" else "}")
            buf.append(cmd[i:j])
            in_word = True
            i = j
            continue
        if c == "`":
            j = cmd.find("`", i + 1)
            if j < 0:
                raise ValueError("unclosed backquote")
            buf.append(cmd[i:j + 1])
            in_word = True
            i = j + 1
            continue
        red = next((o for o in REDIR_OPS if cmd.startswith(o, i)), None)
        if red:  # bash reads a&>b as: word a, then &>b
            fd = None
            if in_word and not quoted and buf and "".join(buf).isdigit() and not red.startswith("&"):
                fd = "".join(buf)  # 2>file: the touching digits are the descriptor
                buf, in_word = [], False
            flush()
            out.append(_op(red, fd, True))
            i += len(red)
            if red in ("<<", "<<-"):  # remember the here-doc delimiter (next word)
                j = i
                while j < n and cmd[j] in " \t":
                    j += 1
                k = j
                while k < n and cmd[k] not in " \t\n;&|()<>":
                    k += 1
                heredocs.append(cmd[j:k].strip("'\"").replace("\\", ""))
            continue
        ctl = next((o for o in CONTROL_OPS if cmd.startswith(o, i)), None)
        if ctl:
            flush()
            out.append(_op(ctl))
            i += len(ctl)
            continue
        buf.append(c)
        in_word = True
        i += 1
    flush()
    return out


def write_targets(cmd):
    """Every path the command writes, as far as ordinary shell syntax shows (see docstring)."""
    targets, simple = [], []
    for t in tokens(cmd) + [_op(";")]:
        if isinstance(t, Op) and not t.redirect:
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
        if isinstance(w, Op):  # only real (unquoted) redirect operators reach here
            nxt = words[i + 1] if i + 1 < len(words) else None
            if nxt is None or isinstance(nxt, Op):
                raise ValueError("redirect without a target")
            writes = ">" in w
            if w in (">&", "<&") and (nxt == "-" or (nxt.isdigit() and not nxt.quoted)):
                writes = False  # >&2, 2>&1, >&-: descriptor duplication, not a file
            if w in ("<<", "<<-", "<<<"):
                writes = False
            if writes:
                out.append(str(nxt))
            i += 2
            continue
        args.append(str(w))
        i += 1
    while args and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", args[0]):  # VAR=x cmd
        args.pop(0)
    while args and args[0] in ("sudo", "command", "env", "nice", "time", "exec"):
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
