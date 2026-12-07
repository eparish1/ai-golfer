# AI Golfer — Unreal Engine development

The active visual benchmark targets Unreal Engine 5.7 on macOS. The previous Godot prototype remains available on the m0-walkable-terrain branch. Our geospatial data generation is engine-independent.

Install Unreal 5.7, Xcode and Python, then run `bash scripts/setup-hole12.sh` for a fresh course or `bash scripts/setup-hole12.sh --upgrade` for an existing map. Launch with `bash scripts/setup-hole12.sh --play`. See the [setup and recovery guide](docs/UNREAL.md). GitHub Actions are manual-only.

For the separate original-1-meter LiDAR and turf benchmark, see [LiDAR benchmark](docs/lidar-benchmark.md) (`bash scripts/setup-hole12.sh --lidar`).

---

## Previous Godot prototype notes

# AI Golfer

A Mac-first 3D golf game with real-world, data-driven courses. The long-term goal is to combine engaging golf gameplay with physically realistic shots and optional launch-monitor integration.

## Current status

M0 and M1: synthetic terrain, real Augusta-area 5 m and 2.5 m elevation grids, tiled collision and walking have passed headless tests. M2 mapped surfaces and scenery are under development; visual Mac acceptance remains outstanding.

## First objective

Build a walkable 3D recreation of a real golf course using LiDAR terrain, with Augusta National as the initial target subject to data availability and rights. Establish the 12th hole as the visual benchmark before extending detail across the full course.

The first release focuses on terrain, first-person exploration, realistic golf-course surfaces, vegetation, water and lighting. Golf physics and launch monitors come later.

## Run locally

Install [Godot 4.5.1 stable](https://godotengine.org/download/archive/4.5.1-stable/) (standard edition, not .NET). Open `game/project.godot` in Godot and press F5, or run:

```sh
./scripts/run-game.sh
```

Set `GODOT_BIN` if Godot is not in `/Applications/Godot.app/Contents/MacOS/Godot` or on your PATH. See [development guide](docs/DEVELOPMENT.md) for controls and tests.

## Launch Augusta locally

After installing Godot and the Python dependencies (`python3 -m pip install -r course-tools/requirements.txt`, preferably in a virtual environment), run `bash scripts/run-augusta.sh`. It reuses downloaded terrain and map data where available. The scenery download remains dependent on external OSM services.

## Import a course

See [course import instructions](docs/COURSE_IMPORT.md) for USGS discovery, DEM export and launching the game with an imported terrain. Real Augusta data has not yet been acquired or verified.

## Development

See the [project plan](docs/PROJECT_PLAN.md) for architecture, milestones, acceptance criteria, data provenance and the immediate backlog.

Proposed stack: Godot 4, Terrain3D and Python geospatial tooling; target native Apple Silicon execution. These choices will be validated during the bootstrap milestone.

This is an independent project, not affiliated with or endorsed by Augusta National Golf Club or any golf equipment or software vendor.

### Augusta back nine in Unreal (first detail pass)

This adds a separate `AugustaBackNine` map for holes 10–18. It does not replace the Hole 12 maps.
One continuous landscape uses the USGS 3DEP elevation service and half-meter OpenStreetMap surface
masks for the greens, tees, fairways, bunkers, woodland and water. The scenery reuses the non-polygon pine and broadleaf meshes from a locally saved Hole 12 map,
alongside textured turf and flowering-shrub assets, with artistic azalea plantings around 12 and 13.
Terrain is sampled at 1 m by default; the source service's native resolution may be coarser.
The georeferenced route endpoints are mapped approximations, not surveyed tees and pins.
Water elevations, tree species and planting locations are visual estimates.

With the project's Python environment and UE 5.7/Xcode set up, and a saved non-polygon Hole 12 map (preferably the flowers variant):

```bash
.venv/bin/python -m pip install -r course-tools/requirements.txt shapely==2.1.2
bash scripts/setup-back-nine.sh --prepare-only  # bake and validate data, no Unreal required
bash scripts/setup-back-nine.sh --from-prepared # build the editor target and save the new map
bash scripts/setup-back-nine.sh --play
```

The round starts on 10 by default. Press **H** to open the hole selector, **Left/Right** to choose any hole 10–18, and **Enter** to tee off. Press H again or right-click to cancel. Selecting a hole restarts that hole and abandons the unfinished attempt; other completed scores are retained. You may also launch directly with `bash scripts/setup-back-nine.sh --smooth --play -- -Hole=12`. The default classic circular swing uses a single golf-ball gauge. **Hold left click** to start, release at the desired power (12 o'clock is 100%; red beyond it adds power for full shots), then click again as the returning needle passes 6 o'clock. Releasing locks power but the needle continues to the top before reversing. Early/late snap errors bias the shot left/right; overswing increases the penalty. Missing the snap altogether produces a late strike. **Right click** cancels before the strike, **M** switches to the simple hold-and-release swing, **B** toggles the ball-follow camera, **Q/E** select clubs,
and **G** walks you directly to the ball and faces the pin. The putter is selected automatically
after the ball comes to rest on the green. The cup captures a slow rolling ball; it is a
gameplay zone on the solid terrain, not a carved hole. The 2026 Masters Sunday pins are
the default. **T** replays the previous lie with one penalty stroke. **Tab** shows the
scorecard, **Enter** moves to the next tee after holing out, and **V** cycles views of the
current hole. After holing out, Enter advances to the next unplayed hole (wrapping if necessary). Once all nine holes are scored, Enter starts a new round. The scorecard is session-only.

For an existing smooth map, pull the branch and run one upgrade with Unreal closed:

```bash
bash scripts/setup-back-nine.sh --smooth --upgrade
bash scripts/setup-back-nine.sh --smooth --play
```

### Clubs and flight

**Q/E** cycle the 14-club bag. For full swings, press **J** to cycle Stock,
Low, and High. Low keeps the ball under the wind and usually releases more;
High adds launch and spin for a steeper approach. The HUD shows club loft and
flight choice, then the actual launch angle and spin from your last full swing.
Short-shot and putting controls are unchanged.

On a flat, still range at full power, a clean stock driver carries about 253 yd,
a 7 iron 187 yd, and a pitching wedge 136 yd. These are deliberate gameplay
calibrations, not measured distances for a particular golfer. The model uses
delivered loft, attack angle, lie and face-to-path to vary launch and spin;
see Trackman's explanations of [spin loft](https://www.trackman.com/blog/spin-loft)
and [face to path](https://www.trackman.com/blog/face-to-path).

### Chipping, pitching, and greenside sand

The game picks a chip from a clean lie within 18 yards, a pitch out to 42
yards, or a splash from sand within 45. It does not replace the tee club or
change putting. Press **G** to address the ball, then **Z** to choose Auto,
Chip, Pitch, or Full; in a bunker, **Z** switches between Splash and Full.
The manual choice resets at the next tee. **Q/E** can still select the putter.

For chips, pitches, and splashes, **hold left click for carry, then release to
strike**. No snap click is needed. The meter reads carry in yards, not
percent. The white guide shows projected first contact and the gold guide
shows rollout and projected stop. The guidance uses the actual terrain and
wind, but is approximate. Use a chip when you can let it run, a pitch to
land and stop it, or a splash to carry a bunker lip. With ball follow on
(**B**), the camera is closer for short shots.

### Tee markers, flagstick, and cup

The active tee has two small, course-styled blocks aligned with the starting
line. Each block samples the ground separately; the markers do not affect
where the ball starts, collisions, or scoring.

The flag responds to course wind and the cup rim follows the green's local
slope. Around the cup, the dark centre and liner are rendered over the solid
terrain; the swept ball-capture zone is unchanged. These runtime meshes do
not need a course or landscape rebuild.

### Reading the green

On the green, press **G** to step behind the ball. The green read shows a
two-foot grid sampled from the terrain, with dots moving downhill and gold
dots on steeper breaks. The center line points from the lie toward the cup;
it is not the predicted putt. The short white line shows your aim, and the
gold preview appears while you set power.

With the read open, a low follow camera automatically tracks your putt, even
when normal shot follow is off. Look for the navy alignment stripe rotating
on the full-size ball. Press **B** to leave the camera or **C** at address to
turn off the read and its automatic camera. No map rebuild is needed.

### MacBook Air runtime profile

Play the existing smooth back-nine map with the lightweight Air settings:

```bash
bash scripts/setup-back-nine.sh --smooth --play
```

Omit `--smooth` if you built the original back-nine map. No rebake is needed.
The default **Air** profile uses a 1280×720 window at 75% internal resolution,
temporal AA, shorter shadows, reduced foliage LOD distance, and a 30 FPS cap.
It turns off landscape grass instances and Lumen; it keeps the course routing,
pins, turf textures, and ball physics. If it still stutters, add
`--profile air-lite` for a 960×540 window at 70%, simpler effects, and no dynamic
shadows. Use `--profile standard` to restore the original graphics settings.
A 30 FPS cap is a target, not a measured frame rate on MacBook Air.

Use `--stats` to show FPS and game/render/GPU frame timings. For a comparison,
keep the hole and camera location the same (e.g. add `-- -Hole=12` to the end of
the command) and compare after shaders finish compiling. At 30 FPS the frame
budget is 33.3 ms. Set `UNREAL_SKIP_BUILD=1` for subsequent launches only after
building these changes at least once.

### Start in the clubhouse

```bash
bash scripts/play-golf.sh --player "Your Name"
```

Choose **Stroke Play**, pick **Augusta National** or **Pebble Beach**, and select
**Tee Off**. The menu works with a mouse or with the arrow keys, Enter and Esc.
Each round starts on No. 1 and carries your score through the turn. The start
screen uses three lightweight illustrations, not a live 3D scene. Neither
course loads until you choose one.

If a course says **Course not installed**, close the game and run
`bash scripts/play-golf.sh --install augusta` or
`bash scripts/play-golf.sh --install pebble`. Use `--install all` for both.
This only builds missing maps and validates the local course data; already
installed maps do not need a rebuild. See [Pebble Beach setup](docs/pebble-beach.md)
for Python prerequisites.

The Clubhouse defaults to **Balanced**: a 1600×900 window, 85% render scale,
30 FPS cap, shadow quality 2 with 1536-pixel sun shadow maps, and screen-space
reflections instead of Lumen. It retains authored tree density and draw distances. Use `--render-scale 75`
to lower the pixel cost without changing lighting, shadow settings, or trees.
Use `--profile air` for the older lighter profile or `--profile standard`
without `--stats` if passing custom Unreal `-ExecCmds`. Use
`--trees thinned` for fewer trees without shortening their draw distance or
`--trees light` for the previous performance preset. Explicit `--profile air-lite`
defaults to light trees unless you override it. ChatGPT commentary is enabled at
Augusta. Pebble keeps commentary off rather than reusing Augusta's course lines.
The course-specific commands below still skip the menu.

If Augusta was built before the fuller pine crowns and pine-dominant woodland
mix, close Unreal and run `bash scripts/update-augusta-pines.sh --front`.
Omit `--front` to refresh both nines. The updater backs up the maps, reuses tree
positions and mapped specimen roles, and leaves unrelated scenery alone. The
woodland mix changes only where the broadleaf groups use project-generated assets.

For existing Augusta maps, run `bash scripts/update-augusta-lighting.sh --front`
with Unreal closed to install the revised daylight look. Omit `--front` for all
installed Augusta maps. It backs up each map, changes lighting only, and leaves
any designer-authored post-process volume untouched. Add `--raking` to try a
lower sun that makes green slopes more visible, or `--afternoon` to revert.
Separately, `bash scripts/play-golf.sh --profile lumen-lite --stats` compares
software Lumen bounce light against Balanced. It keeps reflections, trees,
output resolution and the shadow settings the same. Omit the profile to
return to Balanced.

Augusta commentary calls the shot, explains a course feature on each tee,
and adds an occasional strategy beat if you pause over an approach. The
optional `--player` name can be used in the welcome and a few standout moments.
The launcher keeps your name out of requests sent to ChatGPT; if live speech
isn't configured, you'll see the name in captions and hear a recorded fallback.

### Try the Tea Olive turf

With Unreal closed, run `bash scripts/update-tea-olive-turf.sh --preview`
on an existing Augusta front nine. The first pass can download Pillow and NumPy
into a private project-local venv and compiles a small editor helper. It keeps the original material and backs up the map, then swaps just
the albedo texture in a duplicated material. No new shader samples, grass
instances, or terrain rebuild. For an A/B comparison, use the same graphics
profile and start on No. 1; fully close the game and rerun that script with
`--baseline` to restore the exact original material without a new bake.

### Play all 18 holes directly

With Unreal closed, run:

```bash
bash scripts/play-full-course.sh --player "Your Name"
```

The in-round scorebug shows the player's name, hole and par, score through
completed holes (`E` is even), current lie, distance to the pin, and stroke
number. The name is optional and defaults to Player.

The launcher builds a missing nine once and reuses maps you already built.
Start at No. 1 and press **Enter** after each hole. After No. 9, the game
shows your score and loads the 10th tee in the same session. Press **Enter**
to go straight there instead of waiting six seconds. **Tab** shows one
18-hole card, and the final total includes both nines. Only one landscape
is loaded at a time.

By default the launcher uses your existing smooth back nine if available,
or your original map. Use `--back original` or `--back smooth` to choose.
Air graphics remain the default. The full-course launcher also keeps about
60% of the trees in large, generated woodland groups by default, caps those
groups' draw distance at 375 m, and turns off their dynamic tree shadows.
This works with existing maps and doesn't change terrain, water, or ornamental
plantings. Use `--trees thinned` for the same density with the original draw
distance and shadows, or `--trees full` to restore the original woodland.
To compare rendering on the same tee with frame timings, use
`--stats -- --commentary=local`, then repeat with
`--trees thinned --stats -- --commentary=local`. To isolate commentary,
repeat the first run without the local override and compare during speech.
Full-course play requests ChatGPT commentary for every line when you're
signed in, with local commentary as a fallback. Add `-- --commentary=local`
for offline play or `-- --commentary=chatgpt` for highlights only.
Standalone nine-hole practice and the separate back-nine season are unchanged.
The full-round card lasts for your game session; quitting the game ends it.

### Augusta front nine

Build holes 1–9 as a separate map. New maps use the original Augusta pines
and still reuse broadleaf meshes from the local Hole 12 map. Close the
editor before building. To update only the pines on existing front and back
nines, run `bash scripts/update-augusta-pines.sh` once. [Pine upgrade details](docs/augusta-pines.md).

```bash
bash scripts/setup-front-nine.sh
bash scripts/setup-front-nine.sh --play
```

Use **H** to choose holes, **V** for the tee, approach and greenside camera
views, and **Tab** for the card. Launch directly on No. 6 with
`bash scripts/setup-front-nine.sh --play -- -Hole=6`. Air graphics are the
default; use `--profile air-lite` if needed. The existing back-nine maps don't
need to be rebuilt. Tournament season mode still runs on the back nine.

For a split build, `--prepare-only` generates the terrain and scenery files
without Unreal and `--from-prepared` imports them. When reusing a cached full
Augusta OSM extract, add `--osm-json data/back-nine/osm-raw.json` to the
preparation command. The front nine has its own 3DEP terrain crop; it is not
the back-nine heightmap. See [front-nine details and sources](docs/front-nine.md).

### Augusta Series (offline season)

```bash
bash scripts/setup-back-nine.sh --smooth --play --season
```

Play the Camellia Open, Amen Corner Invitational, and Sunday Finale: three
nine-hole events on the existing course, with different wind conditions.
The wind indicator shows the wind at your lie; higher shots encounter
stronger wind in season mode. Putting is unchanged.

Press **L** for the leaderboard. **Tab** switches the board between the
current event and the full season, or opens your scorecard when the board
is closed. Five fictional rivals post simulated scores through the same
holes you have completed. This is offline, not online multiplayer.

The game saves each completed hole and your best complete season locally.
If you close the game mid-hole, it resumes from that tee. **Enter** advances
to the next tee or event, and starts a new attempt when the series ends.
Season mode uses the Sunday pins where they fit and disables hole selection;
launch without `--season` for normal practice. The original and smooth maps
track separate scorecards under `unreal/Saved/GolfSeason/`.

### Shot feedback

Normal play and season mode now use positional shot sounds: a clean strike,
a duller mishit, a bunker shot, a putter tap, surface-specific landings, water
and a cup rattle. The landing sound plays once, but a later roll into water
still splashes. Hole-out feedback names the score, including birdie and par.

These are original synthesized sounds, not tournament recordings. No downloads,
additional scenery, or map rebuild are needed. Add `-- -NoGolfSFX` to a play
command to mute only the new shot sounds while leaving ambience enabled.

### On-course commentary

The front and back nine have a prerecorded neural announcer and bottom-center
captions from the first tee. They work offline, are the default for standalone
practice, and back up ChatGPT in full-course play.
Use `-- --commentary-captions-only` for captions without voice, or
`-- --commentary=off` to mute both (shot and ambient audio still play).

For optional **AI commentary**, provide a dedicated API key in
`AIGOLFER_OPENAI_API_KEY` through your terminal or secret manager, then launch:

```bash
bash scripts/setup-front-nine.sh --play -- --commentary=ai --commentary-voice
# Or use scripts/setup-back-nine.sh --smooth --play with the same options.
```

Prefer to use your ChatGPT plan without an API key? On your Mac, run
`bash scripts/setup-chatgpt-commentary.sh install`, then
`bash scripts/setup-chatgpt-commentary.sh login`. Launch with
`-- --commentary=chatgpt --commentary-voice` instead of API-key mode.

To speak fresh lines in the same voice, install the local speech model once
with `bash scripts/setup-golf-live-voice.sh`, then launch with
`-- --commentary=chatgpt`. Or pass `--commentary-system-voice` after `--`
to prefer macOS speech. By default, macOS reads the same caption whenever
local neural speech is unavailable. If neither voice can speak, fresh
captions stay silent; stock clips only play with their own captions. See [commentary setup and limits](docs/commentary.md).
No map rebuild is needed. `bash scripts/play-full-course.sh` requests fresh
ChatGPT writing for routine shots, upcoming shots, and color as well as
highlights. Use `-- --commentary=local` to skip ChatGPT entirely.

### Experimental V9 graphics pass

Close Unreal, then run:

```bash
bash scripts/setup-back-nine.sh --smooth --graphics
bash scripts/setup-back-nine.sh --smooth --play -- -Hole=12
```

This downloads required 4K CC0 photographic maps into a separate cache, computes two packed vector-distance masks from the original course polygons, imports the existing textured turf meshes, creates a new material, and increases skylight fill. The map is backed up before installation. Terrain heights, collision, existing gameplay masks, pin locations, and trees are unchanged. The whole back-nine map receives the material, so compare Hole 12 first before deciding whether to keep it.

The distance textures use power-of-two dimensions with a 32-million-pixel cap per texture; the nominal shader transition is 8 cm, not surveyed 8 cm boundary accuracy. The default V9 grass geometry is now foreground-only: fairway 3–5 m at density 90, fringe 5–8 m at density 140, and rough 8–12 m at density 180. Greens remain texture-only. For a map already upgraded to V9, run `bash scripts/setup-back-nine.sh --smooth --grass-lite` with Unreal closed, then launch normally. This reuses the local texture and distance-mask cache, creates a new versioned ground material and backs up the map. Texture memory may still affect Mac performance. This is a ground-rendering pass, not a new bunker mesh or full physical lighting calibration. If installation fails, keep the old map backup and inspect the editor log. The offline test command is `.venv/bin/python -m unittest discover -s course-tools -p test_visual_masks.py`.

To replace polygon trees in an existing back-nine map, close Unreal and run:

```bash
bash scripts/setup-back-nine.sh --smooth --trees
bash scripts/setup-back-nine.sh --smooth --play
```

This backs up the selected map, reuses the exact tree meshes from the flowers, turf, LiDAR or baseline Hole 12 map (in that order), and preserves other scenery and terrain. Fresh builds use the same tree source automatically. If no non-polygon source is available, setup fails rather than falling back to polygon trees.

On the green, press **G** to line up behind the ball, or **C** to toggle the low green-reading view. In that view, downhill arrows sample the actual green collision surface, mouse yaw is slowed, and the swing power phase shows an approximate rolling path with the selected pace. **X** switches between touch and lag ranges. The gold meter tick estimates the required level-green pace from the cup elevation; it is not an exact break solution. The cup is drawn on the surface but still uses a speed-dependent capture zone rather than a carved hole.

Omit `--smooth` for the original map. The upgrade backs up the map, builds the current
native code and installs the hole scenery, bridges, grandstands, ambience and
afternoon lighting without rebaking the landscape. To update lighting alone, use
`bash scripts/setup-back-nine.sh --smooth --afternoon`. `--update` is an alias for `--upgrade`. Use `--landscape-size 1009` on the prepare step for a
lighter Unreal landscape, or use `--reuse-dem` to reuse the exact
matching DEM crop. Prepared inputs are under `data/back-nine` and output/provenance under
`data/unreal/back-nine`. Setup refuses to overwrite an existing `AugustaBackNine.umap`.

The revised azaleas use lower leaf-heavy silhouettes, smaller muted blooms and irregular planting
beds behind 12 and 13. They are versioned separately from the old flowers. For the standalone
Hole 12 LiDAR comparison, `bash scripts/setup-hole12.sh --lidar --flowers` creates a new
`Hole12_Lidar_Flowers_V2` map using the existing LiDAR terrain; `bash scripts/setup-hole12.sh --play --flowers`
opens it. The old map is not overwritten. For the back nine, rerun the preparation step
with `--reuse-dem` before importing the revised assets.
