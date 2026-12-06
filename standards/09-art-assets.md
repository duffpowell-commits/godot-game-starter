# Art and assets (standard 8)

- Standard humanoid skeleton, glTF, every source listed with its licence (02-movement.md).
- Source art lives in **Foxboard** (Duff's art app). Finished art arrives in
  `grok_art/<date>-foxboard/` via its Send to game button. `grok_art/` never ships.
- **Texture imports are set by hand, never "detect":** colour maps sRGB with normal map OFF; only
  `*_n` / `*_normal` files are normal maps (Import dock -> Normal Map).
- Never ask an image generator for a "seamless tile": use one big painted surface and make the
  seams/repeats in code.
- Small images go into atlases (05-performance.md).
Checks: `test_models_portable`, `test_texture_imports_explicit`.

## Reference lock and asset budget

Record the approved reference ID, revision or digest, permitted use and approver before modeling.
Keep the original intact and use matched camera, pose and lighting for silhouette comparisons.
If a replacement reference changes the intended look, obtain the applicable art decision first.

Budget each LOD's triangles, texture count, dimensions, format, resident memory and exported file
size before authoring. Record targets, maxima and actual exported values separately. Verify rig
and scale on import, then show representative animated poses and joint deformations beside the
reference. Link the four-character device run required by [performance](05-performance.md).
