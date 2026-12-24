# Orientation fixtures (tools/check_orientation.py)

The `.apk` files hold nothing but an AndroidManifest.xml, taken from the studio's own published test
builds on Dec 22, 2026. They can't be installed.

| fixture | from | screenOrientation |
|---|---|---|
| `wide_11.apk` | No One Owns Tomorrow, `dev` release | 11 userLandscape |
| `upright_1.apk` | Rush, `dev` release | 1 portrait |
| `sensor_13.apk` | DuffQuest porch encounter, `dev` release | 13 fullUser |
| `fixed_0.apk` | DuffQuest, `dev` release | 0 landscape |

`proj_*` folders are project settings only.
