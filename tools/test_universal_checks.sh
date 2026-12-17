#!/bin/sh
# Self-test for the four universal checks (Torque work order, Dec 16 2026). Each check runs on one
# fixture it must PASS and at least one it must FAIL, with the expected reason, so a check that
# stopped biting turns this red. Fixtures: tests/fixtures/universal/.
# Usage: tools/test_universal_checks.sh [--no-web]  -> last line UNIVERSAL CHECKS PASS
#   --no-web skips check 2 (needs Chromium + pip playwright pillow).
cd "$(dirname "$0")/.." || exit 1
F=tests/fixtures/universal
FAILS=0
case_() {  # case_ <want exit> <must-contain> <label> <command...>
  WANT=$1; GREP=$2; LABEL=$3; shift 3
  OUT=$("$@" 2>&1); RC=$?
  if [ "$RC" = "$WANT" ] && printf '%s' "$OUT" | grep -q -- "$GREP"; then
    echo "PASS $LABEL"
  else
    echo "FAIL $LABEL (exit $RC, want $WANT and \"$GREP\")"; printf '%s\n' "$OUT" | tail -4 | sed 's/^/    /'
    FAILS=$((FAILS+1))
  fi
}
# 1. Signing completeness + fail-closed
case_ 0 "SIGNING CHECK PASS" "signing: complete + fail-closed fixture passes" python3 tools/check_signing.py $F/sig_pass
case_ 1 "succeeds with KEYSTONE_PASS unset (keytool asked to generate a key" "signing: throwaway-key unlock.sh (old starter/hunter pattern) fails" python3 tools/check_signing.py $F/sig_fail_open
case_ 1 "no SHA-256 pin" "signing: missing sha256 pin fails" python3 tools/check_signing.py $F/sig_fail_missing_pin
# 3. Package identity
case_ 0 "PACKAGE CHECK PASS" "package: preset matches declared package passes" python3 tools/check_package.py --root $F/pkg_pass --repo mygame
case_ 1 "template default unique_name com.duffpowell.starter" "package: template default (Rush) fails" python3 tools/check_package.py --root $F/pkg_fail_default --repo mygame
case_ 1 "does not match the declared package" "package: preset for another game fails" python3 tools/check_package.py --root $F/pkg_fail_mismatch --repo mygame
# 4. Gate B receipt verify
case_ 0 "RECEIPT VERIFY PASS" "receipt: matching size + sha256 passes" python3 tools/receipt.py verify $F/receipt/receipt_pass.json $F/receipt/artifact.apk
case_ 1 "sha256 is" "receipt: tampered sha256 fails" python3 tools/receipt.py verify $F/receipt/receipt_fail_tampered.json $F/receipt/artifact.apk
# 2. Web export smoke
if [ "$1" != "--no-web" ]; then
  case_ 0 "WEB SMOKE PASS" "web: canvas with a real first frame passes" python3 tools/web_smoke.py $F/web_pass --timeout 20
  case_ 1 "one colour" "web: canvas-dead page (Lethemoor) fails" python3 tools/web_smoke.py $F/web_fail_blank --timeout 8
else
  echo "SKIP web smoke fixtures (--no-web)"
fi
if [ "$FAILS" = 0 ]; then echo "UNIVERSAL CHECKS PASS"; else echo "UNIVERSAL CHECKS FAIL ($FAILS)"; exit 1; fi
