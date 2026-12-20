# Pulling art from the Foxboard library

The studio warehouse lives in Foxboard (`library/`, private). Games never reach back to it at build time:
they pull pinned, hash-checked copies into `assets/lib/` and commit them with `assets/lib/ASSETS.lock`.

**Current pin (Dec 20, 2026):** Foxboard `main` @ `9081cca15dba5ee14fc73d29cdea3e358eb0a62e` (PR #25 merge, `library/` live
on main). Pull with `--ref` set to that sha, not a branch name, so the lock records the exact commit.

```
python3 tools/pull_assets.py --library https://github.com/duffpowell-commits/foxboard --ref 9081cca15dba5ee14fc73d29cdea3e358eb0a62e \
    --ids prop.food.apple,prop.furniture.chair_cushion --dest assets/lib [--allow-placeholder] [--budget size_budget.json]
python3 tools/pull_assets.py --verify --dest assets/lib     # game CI: files still match the lock
```

- Shared textures come along as deps and keep their relative paths, so GLBs import as-is.
- `placeholder` rows need `--allow-placeholder` (prototypes only); `retired` rows are refused; release
  builds should hold approved rows only.
- `size_budget.json` (optional): `{"bytes_total": N, "tris_play_total": M}`. Bytes use `ship_bytes` once the
  library measures it, file bytes until then (the tool warns). Class budgets: small 2D 40 MB, story 2D
  80 MB, 3D action 150 MB (Foxboard plan section 6c); triangle lines: triangle standard, Amendment 1.
- Self-test: `python3 tools/test_pull_assets.py` -> `PULL ASSETS PASS`.
