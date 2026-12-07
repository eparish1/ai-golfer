# Augusta garden refresh

This optional artwork update replaces the existing generated shrubs and ornamental flowering trees on the installed Augusta maps. It does not place new plants, move authored instances, rebake terrain, alter collisions, or change lighting. It recognizes project-generated azalea, camellia and hole botany assets and leaves custom plants alone. Standalone Hole 12 benchmark maps are not changed.

For the full artwork update (pines and garden together), quit Unreal and run `bash scripts/update-augusta-vegetation.sh`. This invokes both guarded installers. To update shrubs and ornamentals only, quit Unreal and run:

```bash
UNREAL_SKIP_BUILD=1 bash scripts/update-augusta-garden.sh
UNREAL_SKIP_BUILD=1 bash scripts/play-golf.sh --player Eric
```

Omit `UNREAL_SKIP_BUILD=1` if the editor module has not been built since the last C++ update. The updater supports `--front`, `--back` (both installed back variants), and `--smooth`. It writes map backups and individual editor logs under the printed backup directory. To revert, quit Unreal and copy the original map back from that backup. Fresh maps can use the same updater after the normal course install.

The new assets use the original placement height and pivot offsets. Each replacement is one opaque vertex-colored mesh with the existing three-stage reduced LOD policy. No extra shader textures, draw sections, instances, or lights were added. The close mesh budgets are validated per species; e.g., pink azalea uses 9,076 triangles instead of 10,116 and camellia uses 8,656 instead of 10,416. Exact frame time still needs a native Mac measurement.

`course-tools/render_augusta_garden_blender.py` renders the old and new exported meshes from matching cameras and lights. Its scenes are planted asset studies, not screenshots from the Unreal map or surveys of the real course.
