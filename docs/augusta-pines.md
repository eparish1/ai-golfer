# Camera-adaptive Augusta pines

Both nines use three mature pine forms with exposed trunks, irregular high
branches, and actual needle silhouettes. The previous opaque forms put the
branches in roughly the right place but read as solid clumps nearby.
The new close meshes use cropped, color-graded bark and twig textures from
[Poly Haven Pine Tree 01](https://polyhaven.com/a/pine_tree_01) by Rico
Cilliers and Rob Tuytel (CC0). That library's 1K glTF lists approximately
4.2–7.0 million triangles per original tree, so we use its photo-derived
textures rather than the whole high-detail model. The finished texture atlas
and bark image are included. Updating the game does not download the source
asset or use a paid asset library. The shapes are modeled from mature pine
references, not a botanical survey of Augusta.

## What the engine draws

- **Close:** textured trunk and layered needle branches, 2,940–3,414 triangles.
- **Mid-distance:** targets 58% of the close triangles (up from 43%) and
  switches at a smaller on-screen size.
- **Far:** targets 36% (up from 16%) and switches at 0.05 screen size
  instead of 0.085. This is intended to retain more of the canopy silhouette;
  the same needle material is used. The installer no longer copies a separate opaque mesh
  into the far LOD because Unreal's mesh-editing path crashed on macOS.
- **Too far or out of view:** the existing Unreal instance hierarchy can cull
  trees as groups. The authored range is 650 m, capped at 375 m by the
  default full-course tree budget; the closer levels switch based on screen size, not a fixed distance, so zooming the camera can bring back
  detail. These use [Unreal's instanced static meshes and
  LODs](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-static-mesh-component-in-unreal-engine).
  No per-frame Python or manual visibility toggles are used.

The close counts are authored. The reduced counts,
actual shift points, and Mac GPU frame time need an Unreal playtest.
The default full-course tree budget also disables shadows for large woodland groups.

## Apply it to existing maps

Close Unreal first. From the project:

```bash
bash scripts/update-augusta-pines.sh
bash scripts/play-full-course.sh
```

The updater backs up each affected map, rebuilds the editor module if needed,
and replaces only project-managed pines. It preserves pin and terrain data,
broadleaf trees, ornamentals, and manually placed trees. The new models anchor
at the trunk, using the same tree positions and taller art-directed heights.
No map rebake is required. Target one map with `--front`, `--back`, or
`--smooth`; new builds use the updated pines by default. Standalone Hole 12
retains its existing trees.

If the course still looks unchanged, close the editor, then launch the
full course with `UNREAL_SKIP_BUILD=0 bash scripts/play-full-course.sh`.
Look for `Augusta pines [AugustaFrontNine]` in the launch log. It counts
the textured v2 and other managed pine instances on the actual loaded map,
before thinning. At the turn the game reports the back-nine map separately.
The preceding lines show the asset paths and number of available detail
levels, not which level the camera is drawing. Look for
`augusta_pine_v2_stable_` in the asset path to confirm the newer reductions. Broadleaf trees and ornamental
plantings are not upgraded; distant pines use cheaper reduced geometry.

Use `bash scripts/play-full-course.sh --stats` to compare GPU frame time after
shader compilation, using the same camera, resolution and hole. The update
does not change the gameplay or commentary configuration.

## Asset checks and provenance

```bash
python3 -m unittest discover -s course-tools -p 'test_*augusta*pines.py'
bash scripts/test-augusta-pines-launch.sh
```

The tests cover geometry, slot and texture budgets, shape differences,
LOD selection configuration, and map backup/replacement with a stubbed Unreal
editor. The actual import and performance are not verified on macOS.

The atlas is reproducible with `course-tools/bake_augusta_pine_textures.py`.
Its inputs are the 1K
[needle color](https://dl.polyhaven.org/file/ph-assets/Models/jpg/1k/pine_tree_01/pine_tree_01_twig_diff_1k.jpg),
[needle alpha](https://dl.polyhaven.org/file/ph-assets/Models/png/1k/pine_tree_01/pine_tree_01_twig_alpha_1k.png),
and [bark color](https://dl.polyhaven.org/file/ph-assets/Models/jpg/1k/pine_tree_01/pine_tree_01_bark_diff_1k.jpg)
maps. Crown and trunk references include the USDA Forest Service's
[mature loblolly images](https://research.fs.usda.gov/feis/species-reviews/pintae)
and the [Masters No. 16 view](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI151&scat=24).
