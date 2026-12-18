#!/usr/bin/env python3
"""Protected-paths gate (H0): turns the judge's answer + Duff's duff-ok label into the
`protected-paths` result for one exact PR head. Run by .github/workflows/protected_paths.yml from
main's checkout (pull_request_target), never from the PR's code.

Usage (CI):   protected_paths_gate.py --repo OWNER/REPO --pr N --base SHA --head SHA
                                      --head-ref BRANCH --action ACTION
Usage (test): protected_paths_gate.py --fixture case.json   (no network; see tools/test_protected_paths.sh)

Rules:
- Judge clean (0): green. Judge error (not 0 or 1): red (fails closed).
- Touched (1): green only if duff-ok is on the PR right now (read live, not from the event) AND
  Duff's latest duff-ok tap is newer than the moment GitHub first saw this head on the PR branch
  (earliest check suite for that commit on that branch). So an approval of an older head never
  carries to a new one, even if removing the label failed earlier.
- On a push (synchronize) that still touches protected paths, duff-ok is removed, then re-read.
  A failed or unconfirmed removal is a loud red (REVOCATION FAILED), never ignored.
- If which head was approved can't be confirmed (no check-suite time, API error): red.
- Label names are read from the API's JSON and compared whole (case-insensitive, as GitHub does),
  never split on spaces: a remaining `needs duff-ok review` is not duff-ok (re-review of e0efcf5).
The result is posted as commit status `protected-paths` on the exact head SHA, and is the exit code.
"""
import argparse, json, os, subprocess, sys
from datetime import datetime

LABEL = "duff-ok"
CONTEXT = "protected-paths"


def parse_pages(text):
    """`gh api --paginate` raw output (one JSON value per page, back to back) -> list of items.
    Arrays are flattened; objects are kept whole."""
    dec, i, out = json.JSONDecoder(), 0, []
    text = text.strip()
    while i < len(text):
        val, i = dec.raw_decode(text, i)
        out += val if isinstance(val, list) else [val]
        while i < len(text) and text[i].isspace():
            i += 1
    return out


def is_label(name):
    return isinstance(name, str) and name.casefold() == LABEL.casefold()


def ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")


def decide(io, action):
    """io supplies: judge() -> (rc, text); labels() -> list; label_times() -> list of ISO times
    of duff-ok 'labeled' events; head_first_seen() -> ISO time or None; remove_label() -> bool.
    Returns (green: bool, message: str)."""
    rc, hits = io.judge()
    if hits:
        print(hits.rstrip("\n"))
    if rc == 0:
        return True, "No protected paths touched"
    if rc != 1:
        return False, "Protected-paths judge errored (exit %s): counts as touched" % rc
    if not any(is_label(l) for l in io.labels()):
        return False, "Touches protected paths: needs Duff's duff-ok label"
    if action == "synchronize":
        return revoke(io, "New push still touches protected paths: duff-ok removed, "
                          "Duff re-approves this version")
    seen = io.head_first_seen()
    if not seen:
        return False, "Can't confirm duff-ok is for this head: Duff re-adds duff-ok"
    times = io.label_times()
    if not times or max(ts(t) for t in times) <= ts(seen):
        return revoke(io, "duff-ok was added before this head was pushed (stale): "
                          "Duff re-approves this version")
    return True, "Touches protected paths, approved by Duff (duff-ok) for this head"


def revoke(io, msg):
    ok = io.remove_label()
    if not ok or any(is_label(l) for l in io.labels()):
        print("::error::REVOCATION FAILED: duff-ok could not be removed (or is still on the PR). "
              "It does not count for this head.")
        return False, "REVOCATION FAILED: stale duff-ok kept; it does not approve this head"
    return False, msg


class Fixture:
    """Test double: every answer comes from a JSON case file."""
    def __init__(self, c):
        self.c, self._labels, self.removed = c, list(c.get("labels", [])), False

    def judge(self):
        return self.c["judge_rc"], self.c.get("judge_out", "")

    def labels(self):
        return self._labels

    def label_times(self):
        return self.c.get("label_times", [])

    def head_first_seen(self):
        return self.c.get("head_first_seen")

    def remove_label(self):
        self.removed = True
        if self.c.get("delete_ok", True):
            if not self.c.get("label_sticks", False):
                self._labels = [l for l in self._labels if not is_label(l)]
            return True
        return False


class GitHub:
    """Live GitHub reads. `runner(args) -> (rc, stdout)` runs `gh api ARGS`; tests swap in canned
    raw API JSON so the production parsing below is what gets tested."""
    def __init__(self, a, runner=None):
        self.a = a
        self.runner = runner or self._gh

    @staticmethod
    def _gh(args):
        r = subprocess.run(["gh", "api"] + list(args), capture_output=True, text=True)
        if r.returncode != 0:
            sys.stderr.write("gh api %s: %s\n" % (args[-1], r.stderr.strip()))
        return r.returncode, r.stdout

    def api(self, *args):
        rc, out = self.runner(list(args))
        if rc != 0:
            raise RuntimeError("gh api %s failed (exit %s)" % (args[-1], rc))
        return out

    def judge(self):
        here = os.path.dirname(os.path.abspath(__file__))
        r = subprocess.run([sys.executable, "-I", os.path.join(here, "protected_paths.py"),
                            self.a.base, self.a.head], capture_output=True, text=True,
                           errors="replace")
        sys.stderr.write(r.stderr)
        return r.returncode, r.stdout

    def labels(self):
        items = parse_pages(self.api("--paginate", "repos/%s/issues/%s/labels?per_page=100"
                                     % (self.a.repo, self.a.pr)))
        return [i["name"] for i in items]

    def label_times(self):
        items = parse_pages(self.api("--paginate", "repos/%s/issues/%s/events?per_page=100"
                                     % (self.a.repo, self.a.pr)))
        return [i["created_at"] for i in items
                if i.get("event") == "labeled" and is_label((i.get("label") or {}).get("name"))]

    def head_first_seen(self):
        items = parse_pages(self.api("repos/%s/commits/%s/check-suites?per_page=100"
                                     % (self.a.repo, self.a.head)))
        times = [cs["created_at"] for page in items for cs in page.get("check_suites", [])
                 if cs.get("head_branch") == self.a.head_ref]
        return min(times, key=ts) if times else None

    def remove_label(self):
        rc, _ = self.runner(["-X", "DELETE", "repos/%s/issues/%s/labels/%s"
                             % (self.a.repo, self.a.pr, LABEL)])
        return rc == 0

    def post_status(self, green, msg):
        self.api("-X", "POST", "repos/%s/statuses/%s" % (self.a.repo, self.a.head),
                 "-f", "state=%s" % ("success" if green else "failure"),
                 "-f", "context=%s" % CONTEXT, "-f", "description=%s" % msg[:140])


def canned_github(case):
    """GitHub reader whose `gh api` calls return the case's raw API JSON (no network)."""
    raw, state = case["gh"], {"deleted": False}
    ns = argparse.Namespace(repo="o/r", pr="1", base="b", head="h", head_ref=case.get("head_ref", "pr-branch"))

    def runner(args):
        url = args[-1]
        if args[:2] == ["-X", "DELETE"]:
            state["deleted"] = True
            return (0, "") if case.get("delete_ok", True) else (1, "")
        if "/labels" in url:
            return 0, raw["labels_after_delete" if state["deleted"] and "labels_after_delete" in raw
                          else "labels"]
        if "/events" in url:
            return 0, raw["events"]
        if "/check-suites" in url:
            return 0, raw["check_suites"]
        return 1, ""

    gh = GitHub(ns, runner)
    gh.judge = lambda: (case["judge_rc"], case.get("judge_out", ""))
    gh.removed_flag = state
    return gh


def main(argv):
    p = argparse.ArgumentParser()
    for f in ("--repo", "--pr", "--base", "--head", "--head-ref", "--action", "--fixture"):
        p.add_argument(f)
    a = p.parse_args(argv)
    if a.fixture:
        with open(a.fixture) as f:
            case = json.load(f)
        if "gh" in case:  # raw API JSON through the production GitHub parser
            io = canned_github(case)
        else:
            io = Fixture(case)
        try:
            green, msg = decide(io, case.get("action", "opened"))
        except Exception as e:  # any surprise fails closed
            green, msg = False, "gate error: %s" % e
        print(msg)
        if getattr(io, "removed", False) or getattr(io, "removed_flag", {}).get("deleted"):
            print("label-removal-attempted")
        return 0 if green else 1
    for f in ("repo", "pr", "base", "head", "head_ref", "action"):
        if not getattr(a, f):
            sys.stderr.write("missing --%s\n" % f.replace("_", "-"))
            return 1
    gh = GitHub(a)
    try:
        green, msg = decide(gh, a.action)
    except Exception as e:  # API trouble, bad timestamps...: fail closed
        green, msg = False, "Gate error, counts as not approved: %s" % e
    print("head %s: %s" % (a.head, msg))
    if not green:
        print("::error::%s" % msg)
    try:
        gh.post_status(green, msg)
    except RuntimeError as e:
        print("::error::Could not post the protected-paths status on %s: %s" % (a.head, e))
        return 1
    return 0 if green else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
