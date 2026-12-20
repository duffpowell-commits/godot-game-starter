# Pulling art from the Foxboard library

The studio warehouse lives in Foxboard (`library/`, private). Games never reach back to it at build time:
they pull pinned, hash-checked copies into `assets/lib/` and commit them with `assets/lib/ASSETS.lock`.

**Current pin (Dec 20, 2026):** Foxboard `main` @ `9081cca15dba5ee14fc73d29cdea3e358eb0a62e` (PR #25 merge, `library/` live
on main). Pull with `--ref` set to that sha, not a branch name, so the lock records the exact commit.

**Expected pin (`--pin`).** A game commits the sha it means to use in `assets/library.pin` (one line, the full
40-character sha), separate from the lock. Pulls with `--pin` refuse a `--ref` that resolves to any other
commit, and `--verify --pin` fails when the lock's commit isn't the pin. Without this, a valid but unintended
ref could replace the pin and `--verify` would still pass (Codex fresh-eyes, PR #43 review 6430746749).

```
python3 tools/pull_assets.py --library https://github.com/duffpowell-commits/foxboard --ref 9081cca15dba5ee14fc73d29cdea3e358eb0a62e \
    --pin assets/library.pin --ids prop.food.apple,prop.furniture.chair_cushion --dest assets/lib \
    [--allow-placeholder] [--budget size_budget.json]
python3 tools/pull_assets.py --verify --dest assets/lib --pin assets/library.pin   # game CI: files and commit match
```

- Moving the pin: when a pull lands at a different commit than the lock, every entry the lock keeps (not
  re-pulled now) must still be in the new manifest with the same path and sha256, not be retired (or a
  placeholder without `--allow-placeholder`), and be unchanged on disk. If any entry fails, the pull is
  refused and nothing in `assets/lib/` changes. Re-pull those ids in the same pull or remove them first.
  Update `assets/library.pin` in the same commit.
- Shared textures come along as deps and keep their relative paths, so GLBs import as-is.
- `placeholder` rows need `--allow-placeholder` (prototypes only); `retired` rows are refused; release
  builds should hold approved rows only.
- `size_budget.json` (optional): `{"bytes_total": N, "tris_play_total": M}`. Bytes use `ship_bytes` once the
  library measures it, file bytes until then (the tool warns). Class budgets: small 2D 40 MB, story 2D
  80 MB, 3D action 150 MB (Foxboard plan section 6c); triangle lines: triangle standard, Amendment 1.
- Self-test: `python3 tools/test_pull_assets.py` -> `PULL ASSETS PASS`.
