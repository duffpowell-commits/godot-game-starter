#!/bin/sh
# Self-test for the brand hooks (tools/brand_lint.py): every check on one fixture it must PASS and
# at least one it must FAIL, with the expected reason. Fixtures: tests/fixtures/brand/.
# Usage: tools/test_brand_lint.sh -> last line BRAND LINT SELFTEST PASS   (needs pillow)
cd "$(dirname "$0")/.." || exit 1
B=tests/fixtures/brand
L="python3 tools/brand_lint.py"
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
# 1. Page kit complete
case_ 0 "BRAND PAGEKIT PASS" "pagekit: complete kit passes" $L pagekit --root $B/pk_pass
case_ 1 "has 9 tags, needs exactly 10" "pagekit: 9 tags fails" $L pagekit --root $B/pk_fail_tags
case_ 1 "cover.png is 640x640, needs 630x500" "pagekit: wrong cover size fails" $L pagekit --root $B/pk_fail_cover
case_ 1 "has 2 phone-size screenshots" "pagekit: 2 phone shots (+1 landscape) fails" $L pagekit --root $B/pk_fail_shots
case_ 1 "description.md is missing or empty" "pagekit: emptied description (Markdown-only change) fails" $L pagekit --root $B/pk_fail_empty_description
case_ 1 "cover.png can't be decoded" "pagekit: truncated cover (header only) fails" $L pagekit --root $B/pk_fail_truncated_cover
case_ 1 "has 2 phone-size screenshots" "pagekit: truncated screenshot isn't counted" $L pagekit --root $B/pk_fail_truncated_shot
# 2. Logo canonical (a tiny stand-in master, so fixtures don't copy the real logo)
C="--repo mygame --canonical-file $B/canonical_logo.webp"
case_ 0 "BRAND LOGO PASS" "logo: identical to the master passes" $L logo --root $B/logo_pass $C
case_ 1 "differs from the canonical master" "logo: altered logo fails" $L logo --root $B/logo_fail_altered $C
case_ 1 "studio_logo.webp is missing" "logo: missing logo fails" $L logo --root $B/logo_fail_missing $C
case_ 1 "forked logo copy: assets/art/mygame_ui_game_logo_v1.png" "logo: per-repo forked copy fails" $L logo --root $B/logo_fail_forked $C
case_ 0 "BRAND LOGO PASS" "logo: third-party logo in an addons/SOURCES.md folder passes" $L logo --root $B/logo_pass_vendored $C
case_ 1 "addons/thirdparty/assets/badge.webp has the logo's bytes" "logo: studio logo bytes inside a listed addon still fail" $L logo --root $B/logo_fail_vendored_bytes $C
case_ 1 "forked logo copy: addons/thirdparty/assets/logo.png" "logo: logo in an addon not in SOURCES.md fails" $L logo --root $B/logo_fail_unlisted_addon $C
# 3. Package + disclosure
case_ 0 "BRAND DISCLOSURE PASS" "disclosure: own package + disclosure line passes" $L disclosure --root $B/disc_pass --repo mygame
case_ 1 "ai_disclosure is missing or empty" "disclosure: empty line fails" $L disclosure --root $B/disc_fail_empty --repo mygame
case_ 1 "ai_disclosure is a placeholder" "disclosure: TODO placeholder fails" $L disclosure --root $B/disc_fail_placeholder --repo mygame
case_ 1 "template default unique_name com.duffpowell.starter" "disclosure: template package fails" $L disclosure --root $B/disc_fail_template --repo mygame
# 4. Naming contract
case_ 0 "BRAND NAMING PASS" "naming: contract names + baselined legacy pass" $L naming --root $B/nm_pass --repo mygame
case_ 1 "assets/art/Hero Final.png" "naming: new off-contract asset fails" $L naming --root $B/nm_fail_new --repo mygame
if [ "$FAILS" = 0 ]; then echo "BRAND LINT SELFTEST PASS"; else echo "BRAND LINT SELFTEST FAIL ($FAILS)"; exit 1; fi
