# Native tree assets — recommended next visual milestone

The generated preview, decimated Poly Haven, and procedural canopy trees are experiments, not photorealistic production assets. Do not spend more Blender time on them. Install native Unreal assets with artist-authored foliage, materials and LODs. Free starting candidates:

- [Trees Gen02 Volume 01](https://www.fab.com/listings/b7281477-1014-489d-b063-b53ddd5a48bd): five pine meshes averaging 2.7k triangles (publisher description).
- [Quixel Norway Maple](https://www.fab.com/listings/1f65d477-f44e-4ccb-95c1-788c99e33b56): broadleaf variants with authored LODs and foliage shaders.
- [Quixel European Black Alder](https://www.fab.com/listings/9de7ce19-5813-42d2-a5f0-5e6447006f72): alternative broadleaf collection.
- [European Forest Environment](https://www.fab.com/listings/c849e5f2-fb4a-4c22-ae57-36cb904a8a7c): one-pack alternative with pine/oak/birch tags; exact mesh names and budgets unverified.

These are visual stand-ins, not exact Augusta species. Preview the asset gallery before selecting. On the M1 Air prioritize standard static meshes with authored LODs, not Nanite-only meshes. Fab account/license acceptance and adding the packs to the local AIGolfer Unreal project are manual. No third-party marketplace content is committed or automatically downloaded. Check the license and keep content local.

## Replace trees in an existing map

Add the chosen packs to the AIGolfer Unreal project's Content folder with Fab/Epic Launcher (or migrate content from a compatible sample project using Unreal's Migrate operation). Close Unreal. From the ai-golfer checkout:

```bash
git pull
bash scripts/setup-hole12.sh --native-trees
bash scripts/setup-hole12.sh --play
```

The installer backs up the existing map and searches third-party /Game content for named pine, oak, maple, alder or beech static meshes. It excludes common names for branch/stump/dead/billboard/Nanite/alternate LOD objects. It prioritizes assets with authored LODs and uses up to four variants per role, retaining the original source materials. It checks the non-Nanite render triangle count (max 100k, or 30k for meshes with fewer than three LODs). It stages the forest before removing any old generated actors, and refuses to replace unknown/custom tree actors. If either role cannot be identified the map remains unchanged. Use the log for chosen mesh paths and counts. Naming rules are heuristic, not a guarantee that the selected assets are appropriate; preview the result at all three reference views and measure FPS.

Restrict discovery to a specific folder with AIGOLFER_NATIVE_TREE_ROOT=/Game/YourPack (only if that folder contains both roles), or specify exact assets copied from the Content Browser in a local data/vegetation/native-trees.json:

```json
{
  "schema_version": 1,
  "roles": {
    "pine": ["/Game/YourPack/SM_Pine_01"],
    "broadleaf": ["/Game/OtherPack/SM_Maple_01"]
  }
}
```

These are example paths, not actual paths in the packs. Specify 1–8 assets per role. The manifest takes precedence over automatic selection. Re-run the native tree installer to replace its previously installed forest; subsequent regular setup upgrades preserve it. The existing automated fresh-build procedural tree profiles remain available, but native assets are the recommended visual upgrade.

This is an untested local editor integration; no packs have been downloaded, no screenshots generated and no CI started in the development environment. The map backup is under failed_maps and logs under data/setup.
