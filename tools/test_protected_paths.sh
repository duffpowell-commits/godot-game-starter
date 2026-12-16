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
OUT=$(python3 "$SRC/tools/protected_paths.py" deadbeef HEAD 2>/dev/null); RC=$?
if [ "$RC" = 2 ]; then echo "PASS a bad base fails closed (exit 2)"; else echo "FAIL bad base (exit $RC)"; FAILS=$((FAILS+1)); fi
rm -rf "$T"
if [ "$FAILS" = 0 ]; then echo "PROTECTED PATHS PASS"; else echo "PROTECTED PATHS FAIL ($FAILS)"; exit 1; fi
