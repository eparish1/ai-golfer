# Augusta-inspired mature pines

The older nine-hole builds borrowed their tree meshes from whichever Hole 12
map was available. This pass gives both nines the same three mature pine forms:
narrow woodland columns, irregular ridge crowns, and wider edge trees. They
have open lower trunks, sparse branch scaffolds, and high clusters with visible
gaps. This is art direction, not a botanical inventory or survey.

The visual references were the [Masters' No. 6 photo and description](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI088&scat=11),
the [Masters' No. 16 pond view](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI151&scat=24),
and the USDA Forest Service's [mature loblolly pine photographs](https://research.fs.usda.gov/feis/species-reviews/pintae).
No reference imagery is shipped. The mesh generator creates all geometry and
vertex color locally. Each form has 3,076 triangles and one opaque material.
The Unreal importer requests three LODs with reduction targets of 100%, 32% and
11% of the original faces and LOD screen sizes 1.0, 0.19 and 0.07. Those are
targets, not measured imported reductions. Pines use the existing hierarchical
instancing path and cull at 650 m (fade starts at 552.5 m). This changes
neither grass settings nor shadow settings.

## Upgrade existing maps

Close Unreal first. From the checkout's project environment:

```bash
bash scripts/update-augusta-pines.sh
bash scripts/play-full-course.sh
```

The update uses your existing prepared data. It backs up the generated maps,
rebuilds the editor code the first time, and installs only the project-managed
pine groups. It does not re-download or rebake the course. Individual targets
are `--front`, `--back`, and `--smooth`; the same pass is available via
`setup-front-nine.sh --trees` or `setup-back-nine.sh [--smooth] --trees`.
New builds of the nines use the new pines by default. Standalone Hole 12 builds
and broadleaf trees still use their previous assets.

The pine locations are the same baked tree points. Heights come from the
existing placement estimates adjusted for the mature visual look; they are
not measured tree heights. The new meshes anchor on the trunk, not the center
of their asymmetric crowns. Other actors, terrain, pin and scorecard data,
ornamentals, and manually placed trees are not changed. The installer rejects
unrecognized groups that use its reserved managed labels. The backup remains
available even if Unreal does not confirm the update.

## Verify

```bash
python -m unittest discover -s course-tools -p 'test_*augusta_pines.py'
bash scripts/test-augusta-pines-launch.sh
```

The geometry tests check triangle budgets, outward-facing surfaces, tall
clear trunks, distinct silhouettes, and deterministic single-material GLBs.
The launcher test uses a stubbed editor. Native Unreal import and frame time
still need a Mac 5.7 playtest.
