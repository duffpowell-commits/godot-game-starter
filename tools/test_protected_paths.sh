#!/bin/sh
# Tests tools/protected_paths.py in a throwaway local repo. Never touches GitHub.
# Usage: tools/test_protected_paths.sh   -> last line PROTECTED PATHS PASS (or ... FAIL)
SRC=$(cd "$(dirname "$0")/.." && pwd)
T=$(mktemp -d); cd "$T" || exit 1
export GIT_AUTHOR_NAME=pp-test GIT_AUTHOR_EMAIL=pp@test GIT_COMMITTER_NAME=pp-test GIT_COMMITTER_EMAIL=pp@test
git init -q . && mkdir -p .github/workflows signing scripts tools
echo build > .github/workflows/build.yml; echo other > .github/workflows/other.yml
echo key > signing/README.md; echo presets > export_presets.cfg; echo code > scripts/game.gd
git add -A && git commit -qm base && BASE=$(git rev-parse HEAD)
FAILS=0
expect() {  # expect <want exit> <label>
  OUT=$(python3 "$SRC/tools/protected_paths.py" "$BASE" HEAD); RC=$?
  if [ "$RC" = "$1" ]; then echo "PASS $2"; else echo "FAIL $2 (exit $RC: $OUT)"; FAILS=$((FAILS+1)); fi
  git reset -q --hard "$BASE"
}
echo more >> scripts/game.gd; git commit -qam code; expect 0 "code change is clean"
echo more >> .github/workflows/other.yml; git commit -qam wf; expect 0 "another workflow is clean"
echo "# x" >> .github/workflows/build.yml; git commit -qam b; expect 1 "build.yml is protected"
echo x >> signing/README.md; git commit -qam s; expect 1 "signing/ is protected"
echo x >> export_presets.cfg; git commit -qam e; expect 1 "export_presets.cfg is protected"
git rm -q .github/workflows/build.yml; git commit -qm del; expect 1 "deleting build.yml is protected"
git mv .github/workflows/build.yml .github/workflows/b2.yml; git commit -qm mv; expect 1 "moving build.yml away is protected"
echo j > tools/protected_paths.py; git add -A; git commit -qm j; expect 1 "the judge itself is protected"
echo w > .github/workflows/protected_paths.yml; git add -A; git commit -qm w; expect 1 "the check's workflow is protected"
mkdir -p tools; echo g > tools/protected_paths_gate.py; git add -A; git commit -qm g; expect 1 "the gate is protected"
# Codex finding 2: names git would quote/escape in line output must still be caught (-z parsing).
echo k > "signing/café.txt"; git add -A; git commit -qm c; expect 1 "non-ASCII signing path (signing/café.txt) is protected"
echo k > 'signing/a "q"	tab.txt'; git add -A; git commit -qm q; expect 1 "quote+tab signing path is protected"
OUT=$(python3 "$SRC/tools/protected_paths.py" deadbeef HEAD 2>/dev/null); RC=$?
if [ "$RC" = 2 ]; then echo "PASS a bad base fails closed (exit 2)"; else echo "FAIL bad base (exit $RC)"; FAILS=$((FAILS+1)); fi

# Codex finding 3: the gate (label + head freshness), fed fixtures, never GitHub.
gate() {  # gate <want exit> <label> <json> [must-print]
  echo "$3" > "$T/case.json"
  OUT=$(python3 "$SRC/tools/protected_paths_gate.py" --fixture "$T/case.json"); RC=$?
  if [ "$RC" = "$1" ] && { [ -z "$4" ] || echo "$OUT" | grep -q "$4"; }; then echo "PASS $2"
  else echo "FAIL $2 (exit $RC: $OUT)"; FAILS=$((FAILS+1)); fi
}
SEEN='"head_first_seen":"2026-12-16T20:00:00Z"'
gate 0 "gate: clean is green" '{"judge_rc":0}'
gate 1 "gate: touched without duff-ok is red" '{"judge_rc":1,"labels":[]}'
gate 1 "gate: judge error is red" '{"judge_rc":2,"labels":["duff-ok"]}'
gate 0 "gate: duff-ok added after this head was pushed is green" '{"judge_rc":1,"action":"labeled","labels":["duff-ok"],"label_times":["2026-12-16T20:05:00Z"],'"$SEEN"'}'
gate 1 "gate: push drops duff-ok (red, label removed)" '{"judge_rc":1,"action":"synchronize","labels":["duff-ok"],"label_times":["2026-12-16T21:00:00Z"],'"$SEEN"'}' "duff-ok removed"
gate 1 "gate: failed removal on push is a loud red" '{"judge_rc":1,"action":"synchronize","labels":["duff-ok"],"delete_ok":false,'"$SEEN"'}' "REVOCATION FAILED"
gate 1 "gate: removal that says ok but label stays is a loud red" '{"judge_rc":1,"action":"synchronize","labels":["duff-ok"],"label_sticks":true,'"$SEEN"'}' "REVOCATION FAILED"
gate 1 "gate: failed removal, then a later reopened event: stale duff-ok stays red" '{"judge_rc":1,"action":"reopened","labels":["duff-ok"],"delete_ok":false,"label_times":["2026-12-16T19:00:00Z"],'"$SEEN"'}' "REVOCATION FAILED"
gate 1 "gate: stale duff-ok on ready_for_review is red and removed" '{"judge_rc":1,"action":"ready_for_review","labels":["duff-ok"],"label_times":["2026-12-16T19:00:00Z"],'"$SEEN"'}' "label-removal-attempted"
gate 1 "gate: can't tell when the head was pushed is red" '{"judge_rc":1,"action":"labeled","labels":["duff-ok"],"label_times":["2026-12-16T21:00:00Z"]}'

# Re-review of e0efcf5, finding 3: label names come from raw API JSON through the production
# parser (GitHub class) and are compared whole, never split on spaces.
SUITES='"check_suites":"{\\"total_count\\":1,\\"check_suites\\":[{\\"head_branch\\":\\"pr-branch\\",\\"created_at\\":\\"2026-12-16T20:00:00Z\\"}]}"'
EV_LATE='"events":"[{\\"event\\":\\"labeled\\",\\"label\\":{\\"name\\":\\"duff-ok\\"},\\"created_at\\":\\"2026-12-16T20:05:00Z\\"},{\\"event\\":\\"unlabeled\\",\\"label\\":{\\"name\\":\\"duff-ok\\"},\\"created_at\\":\\"2026-12-16T20:10:00Z\\"}]"'
gate 1 "raw API: duff-ok removed, multi-word 'needs duff-ok review' left: red" '{"judge_rc":1,"action":"unlabeled","gh":{"labels":"[{\"name\":\"needs duff-ok review\"},{\"name\":\"needs-codex-review\"}]",'"$EV_LATE"','"$SUITES"'}}' "needs Duff's duff-ok label"
gate 1 "raw API: label 'not duff-ok' alone is not approval" '{"judge_rc":1,"action":"labeled","gh":{"labels":"[{\"name\":\"not duff-ok\"}]",'"$EV_LATE"','"$SUITES"'}}'
gate 0 "raw API: exact duff-ok added after this head is green" '{"judge_rc":1,"action":"labeled","gh":{"labels":"[{\"name\":\"needs-codex-review\"},{\"name\":\"duff-ok\"}]",'"$EV_LATE"','"$SUITES"'}}'
gate 1 "raw API: removal reported ok but duff-ok still listed: loud red" '{"judge_rc":1,"action":"synchronize","gh":{"labels":"[{\"name\":\"duff-ok\"}]","labels_after_delete":"[{\"name\":\"duff-ok\"}]",'"$EV_LATE"','"$SUITES"'}}' "REVOCATION FAILED"
gate 1 "raw API: removal leaves only a multi-word label: red, not revocation failure" '{"judge_rc":1,"action":"synchronize","gh":{"labels":"[{\"name\":\"duff-ok\"},{\"name\":\"needs duff-ok review\"}]","labels_after_delete":"[{\"name\":\"needs duff-ok review\"}]",'"$EV_LATE"','"$SUITES"'}}' "duff-ok removed"
gate 1 "raw API: suite only on another branch: can't confirm head, red" '{"judge_rc":1,"action":"labeled","head_ref":"other","gh":{"labels":"[{\"name\":\"duff-ok\"}]",'"$EV_LATE"','"$SUITES"'}}' "Can't confirm"

# Codex finding 1: the deciding workflow must be main's (pull_request_target), run no PR code or
# PR tests, have no fallback to the PR's judge, and never swallow a label-delete error.
WF="$SRC/.github/workflows/protected_paths.yml"
lint() {  # lint <label> <python expr over s (file text) that must be true>
  if python3 -c 'import sys,re; s=open(sys.argv[1]).read(); sys.exit(0 if eval(sys.argv[2]) else 1)' "$WF" "$2"
  then echo "PASS $1"; else echo "FAIL $1"; FAILS=$((FAILS+1)); fi
}
lint "workflow: triggered only by pull_request_target" 're.search(r"^\s+pull_request_target:", s, re.M) and not re.search(r"^\s+pull_request:", s, re.M)'
lint "workflow: checks out main (github.sha), never the PR" '"ref: ${{ github.sha }}" in s and "head.sha }}\n" not in s.split("actions/checkout")[1].split("- name")[0]'
lint "workflow: runs no PR self-tests" '"tools/test_" not in s'
lint "workflow: no fallback to the PR's judge" '"cp tools/protected_paths.py" not in s and "git show" not in s'
lint "workflow: label delete errors are never swallowed" 'not re.search(r"DELETE[^\n]*\|\|\s*true", s)'
lint "workflow: posts the result on the exact head SHA" '"statuses: write" in s and "--head \"$SHA\"" in s'

rm -rf "$T"
if [ "$FAILS" = 0 ]; then echo "PROTECTED PATHS PASS"; else echo "PROTECTED PATHS FAIL ($FAILS)"; exit 1; fi
