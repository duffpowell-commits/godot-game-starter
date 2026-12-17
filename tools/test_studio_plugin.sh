#!/bin/sh
# Tests the H0 studio plugin's hook scripts by feeding them hook JSON, the way Claude Code does.
# Proves the scripts behave; it does NOT prove the plugin fires in a project thread (that's Duff's
# live test, see the H0 PR). Usage: tools/test_studio_plugin.sh -> last line STUDIO PLUGIN PASS
SRC=$(cd "$(dirname "$0")/.." && pwd); H="$SRC/studio-plugin/hooks"
export HOME=$(mktemp -d) CLAUDE_PROJECT_DIR=/repo
FAILS=0
blk() {  # blk <want exit> <label> <json>; invalid JSON fails the case (bad JSON exits 0, a vacuous allow)
  if [ "$2" != "bad input never blocks" ] && ! printf '%s\n' "$3" | python3 -c 'import json,sys; json.load(sys.stdin)' 2>/dev/null; then
    echo "FAIL $2 (fixture is not valid JSON)"; FAILS=$((FAILS+1)); return; fi
  printf '%s\n' "$3" | python3 "$H/h0_block_dummy.py" 2>/dev/null; RC=$?
  if [ "$RC" = "$1" ]; then echo "PASS $2"; else echo "FAIL $2 (exit $RC)"; FAILS=$((FAILS+1)); fi
}
blk 2 "Edit on the dummy is blocked" '{"tool_name":"Edit","cwd":"/repo","tool_input":{"file_path":"/repo/docs/HOOKS_PROOF_DUMMY.md"}}'
blk 2 "Write on the dummy is blocked" '{"tool_name":"Write","cwd":"/repo","tool_input":{"file_path":"docs/HOOKS_PROOF_DUMMY.md","content":"x"}}'
blk 2 "Bash redirect into the dummy is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"echo hi >> docs/HOOKS_PROOF_DUMMY.md"}}'
blk 2 "sed -i on the dummy is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"sed -i s/a/b/ docs/HOOKS_PROOF_DUMMY.md"}}'
blk 0 "reading the dummy is allowed" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"cat docs/HOOKS_PROOF_DUMMY.md"}}'
blk 0 "editing another file is allowed" '{"tool_name":"Edit","cwd":"/repo","tool_input":{"file_path":"docs/HANDOFF.md"}}'
# Codex finding 4: exact project-relative path only, never the bare name.
blk 0 "same-name file elsewhere: Edit allowed" '{"tool_name":"Edit","cwd":"/repo","tool_input":{"file_path":"notes/HOOKS_PROOF_DUMMY.md"}}'
blk 0 "same-name file elsewhere: Bash write allowed" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"echo x > notes/HOOKS_PROOF_DUMMY.md"}}'
blk 0 "same path outside the project allowed" '{"tool_name":"Write","cwd":"/repo","tool_input":{"file_path":"/other/docs/HOOKS_PROOF_DUMMY.md","content":"x"}}'
blk 2 "dummy reached from cwd docs/ is blocked" '{"tool_name":"Edit","cwd":"/repo/docs","tool_input":{"file_path":"HOOKS_PROOF_DUMMY.md"}}'
blk 2 "unspaced redirect into the dummy is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"echo hi >./docs/../docs/HOOKS_PROOF_DUMMY.md"}}'
# Codex re-review of e0efcf5, finding 4: only real write targets count, redirects parsed mid-word.
blk 0 "reading the dummy into another file is allowed" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"cat docs/HOOKS_PROOF_DUMMY.md > notes/copy.md"}}'
blk 2 "no-space append into the dummy is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"echo hi>>docs/HOOKS_PROOF_DUMMY.md"}}'
blk 2 "stderr redirect into the dummy is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"ls 2>docs/HOOKS_PROOF_DUMMY.md"}}'
blk 0 "copying the dummy elsewhere is allowed" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"cp docs/HOOKS_PROOF_DUMMY.md notes/copy.md"}}'
blk 2 "copying over the dummy is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"cp notes/x.md docs/HOOKS_PROOF_DUMMY.md"}}'
blk 0 "piping the dummy into tee elsewhere is allowed" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"cat docs/HOOKS_PROOF_DUMMY.md | tee notes/copy.md"}}'
blk 2 "tee -a onto the dummy after another command is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"date && echo x | tee -a docs/HOOKS_PROOF_DUMMY.md"}}'
# Codex re-review of 4315909, finding 4: quoted text is never an operator; a touching fd belongs to its redirect.
blk 2 "quoted > then a real append into the dummy is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"echo '"'"'>'"'"' >> docs/HOOKS_PROOF_DUMMY.md"}}'
blk 0 "quoted > before the dummy name only prints text" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"echo '"'"'>'"'"' docs/HOOKS_PROOF_DUMMY.md"}}'
blk 2 "cp onto the dummy with 2>/dev/null is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"cp notes/copy.md docs/HOOKS_PROOF_DUMMY.md 2>/dev/null"}}'
blk 0 "separated 2 stays a cp argument (dummy is a source)" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"cp notes/copy.md docs/HOOKS_PROOF_DUMMY.md 2 >/dev/null"}}'
blk 2 "double-quoted > then append into the dummy is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"echo \">\" >>docs/HOOKS_PROOF_DUMMY.md"}}'
blk 0 "escaped \> before the dummy only prints text" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"echo \\> docs/HOOKS_PROOF_DUMMY.md"}}'
blk 2 "quoted 2 then > into the dummy is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"echo \"2\">docs/HOOKS_PROOF_DUMMY.md"}}'
blk 0 "2>&1 is fd duplication, not a file" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"cat docs/HOOKS_PROOF_DUMMY.md 2>&1 | tee notes/copy.md"}}'
blk 2 "here-doc into the dummy is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"cat <<EOF > docs/HOOKS_PROOF_DUMMY.md\nhi\nEOF"}}'
blk 0 "> inside a here-doc body is text" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"cat <<EOF > notes/n.md\necho > docs/HOOKS_PROOF_DUMMY.md\nEOF"}}'
blk 0 "> inside a comment is not a redirect" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"ls # > docs/HOOKS_PROOF_DUMMY.md"}}'
blk 2 "&> into the dummy is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"make&>docs/HOOKS_PROOF_DUMMY.md"}}'
blk 2 "unclosed quote naming the dummy is blocked" '{"tool_name":"Bash","cwd":"/repo","tool_input":{"command":"echo \"oops > docs/HOOKS_PROOF_DUMMY.md"}}'
blk 0 "bad input never blocks" 'not json'
grep -q "BLOCK Edit on docs/HOOKS_PROOF_DUMMY.md" "$HOME/.studio-hooks/h0.log" && echo "PASS a block is logged" || { echo "FAIL a block is logged"; FAILS=$((FAILS+1)); }
OUT=$(echo '{"session_id":"t1","cwd":"/repo"}' | python3 "$H/h0_stop_log.py"); RC=$?
if [ "$RC" = 0 ] && echo "$OUT" | python3 -c 'import json,sys; m=json.load(sys.stdin)["systemMessage"]; assert "Stop log" in m and "t1" in m'; then
  echo "PASS Stop prints a systemMessage and exits 0"; else echo "FAIL Stop output (exit $RC: $OUT)"; FAILS=$((FAILS+1)); fi
grep -q "Stop log: .* session t1" "$HOME/.studio-hooks/h0.log" && echo "PASS Stop writes the log line" || { echo "FAIL Stop log line"; FAILS=$((FAILS+1)); }
python3 -c 'import json,sys; [json.load(open(p)) for p in sys.argv[1:]]' "$SRC/.claude-plugin/marketplace.json" "$SRC/studio-plugin/.claude-plugin/plugin.json" "$SRC/studio-plugin/hooks/hooks.json" \
  && echo "PASS plugin JSON files parse" || { echo "FAIL plugin JSON"; FAILS=$((FAILS+1)); }
rm -rf "$HOME"
if [ "$FAILS" = 0 ]; then echo "STUDIO PLUGIN PASS"; else echo "STUDIO PLUGIN FAIL ($FAILS)"; exit 1; fi
