# Golf simulator

The standalone SI C++17 physics lives in `unreal/Source/AIGolfer/GolfPhysics.h`.
Run `bash scripts/test-golf-physics.sh` without Unreal. Build the runtime on Mac
with `bash scripts/run-unreal-hole12.sh build`, then launch any existing map,
e.g. `bash scripts/setup-hole12.sh --play --flowers`. No map regeneration.

Controls: mouse aim (yaw), left click hits, Q/E changes club, Tab shows stats,
G walks/teleports near a stationary dry ball, T resets a stopped ball to the tee.
R still resets the walking player. Aim pitch does not modify launch loft.
The ball stays at its lie and subsequent shots launch there. Five club presets
provide deterministic launch speed, elevation and spin. Core API also accepts
spin-axis tilt and wind. The standalone Hole 12 leaves those at zero.

Fixed 240 Hz midpoint integration with drag, Magnus force and spin decay.
Impact uses normal restitution and Coulomb-limited tangential impulse,
with additional empirical turf energy loss, then slope-dependent rolling resistance. Surface classification comes from the
existing export's RGB map, converted on launch to a small local binary raster.
The runtime uses Unreal sweep/ground queries; water hazards are inferred from
the classified terrain on contact, not water-mesh elevation. No tree canopy
collision, shot camera, or swing animation yet. The standalone Hole 12 is still a free-play practice map.
Surface coefficients and club presets are initial approximations, not calibrated
against measured launch monitor or Stimpmeter data. No separate fringe class yet.
If surface data is missing the runtime logs a warning and uses fairway defaults.
Current launch script supports local development, not packaged distribution.


## Augusta back nine: on-course feedback

Run `bash scripts/setup-back-nine.sh --play` to use the existing map with
the new native code. Wind arrows point in the direction the air is moving,
relative to your aim. The steady ~7 mph breeze changes ball flight; it does not
move putts. Rough, woodland, and bunker lies reduce launch speed and change loft
and spin; tee and fairway preserve the club preset. The green read shows the
local grade along your aim and to your right, not the break of the full putt.

Stand within 4.5 m of the lie to hit. Press G to get there. The HUD tracks
actual first-flight segments and fades the tracer after the ball stops. It also
reports carry and total distance, and shows power in percent as you charge.
The cup has a physical flag marker; the pin label remains a distance aid.

Newly generated back-nine maps get a low wind bed and positional water sounds.
The source is synthesized, not Augusta field audio. Set
`AIGOLFER_SKIP_AMBIENCE=1` before setup for a silent build. Existing maps do not
need to be regenerated for the wind physics, lie behavior, tracer or flag;
their ambient audio is unchanged.

Release gates: build and play all holes in Unreal, tune lies/wind and validate
putting/cup behavior, profile frame rate on the target Mac, and package course
data so a player can launch without source files or the editor.

## Optional smoother back-nine terrain

The original map uses bilinear height interpolation, which changes slope
abruptly at DEM-pixel edges. To compare with a monotone cubic reconstruction:

```sh
bash scripts/setup-back-nine.sh --smooth --reuse-dem
bash scripts/setup-back-nine.sh --smooth --play
```

Omit `--reuse-dem` if you don't already have the matching terrain crop locally.
The default 2017 grid is recommended with the 1 m input. The smooth variant
does not downsample; if a smaller landscape grid is needed, use `--spacing 2`
with the corresponding source crop. Use `--smooth --prepare-only` to bake files
without Unreal, then `--smooth --from-prepared` to import them.

This builds **AugustaBackNineSmooth** alongside the original map, using its
own terrain, placement manifest and generated assets. The interpolator keeps
original elevations at the DEM samples and bounds the result by each cell's
corner elevations. It does not invent LiDAR detail, blur green contours, or
redraw the mapped boundaries. Water elevations and course placements are
regenerated against the reconstructed heightfield; mapped water outlines and
playing-surface classifications are unchanged. The Unreal landscape itself is
still triangulated. Run the regular `--play` command to compare the two versions.

## Hole-by-hole detail: No. 10, Camellia

[Augusta's official No. 10 description](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI092)
identifies three visual anchors: the downhill tee, the MacKenzie bunker through
the fairway, and pines and camellias around the green plateau. The project uses
the existing terrain drop and mapped bunker, not a hand-sculpted substitute.
The new rose camellias have darker, broader leaves and layered flowers, and are
grouped off the green in uneven pockets. Those pockets are art direction, not
surveyed shrub coordinates. No terrain, lie masks, or routing changed.

From an unbuilt map, use the normal setup (optionally `--smooth`) to include the
art pass. For a previously built map, run `bash scripts/setup-back-nine.sh
--smooth --add-camellia` with matching prepared data and Unreal closed.
Omit `--smooth` for the original map. The command backs up the existing map
before adding the detail actors. The `V` camera tour starts with the tee,
MacKenzie bunker and green plateau when the detail is installed.

Keep the same source/approximation distinction as we move to the other holes:
White Dogwood (11), Golden Bell (12), Azalea (13), Chinese Fir (14), Firethorn
(15), Redbud (16), Nandina (17), and Holly (18). Check the tee view, the playable
conflict, and the green view before adding vegetation or landmarks.

## Back-nine detail pass (holes 10–18)

Fresh setup includes the full pass. To update a built map in place, with the
matching prepared course still present and Unreal closed:

```sh
bash scripts/setup-back-nine.sh --smooth --upgrade
bash scripts/setup-back-nine.sh --smooth --play
```

Omit `--smooth` for the original map. The full upgrade backs up the map, builds
the current native code, refreshes the runtime surface cache, and installs the
Camellia pass, remaining hole details and views, landmarks, grandstands, and
wind and water ambience, plus afternoon lighting, in a single editor session. It skips fully installed
passes and does not replace the Landscape, base art, or camera settings.
`--update` is an alias; `--add-camellia`, `--add-details`, and `--add-grandstands`
remain available for individual passes. This workflow
needs the complete cached OSM map extract, including the named landmarks, not
an extract containing only the playing routes.

The back-nine lighting preset uses Augusta's approximate sun direction at
4:45 p.m. EDT on Masters Sunday, with mild warm sunlight and sky fill in the
shade. This is an art preset, not a reconstruction of tournament weather. It
does not change exposure, terrain, or putting physics. Pull and run
`bash scripts/setup-back-nine.sh --smooth --afternoon` with Unreal closed to
update just the lighting; this backs up the map and needs no prepared course
files. To preserve hand-tuned lights during a full upgrade, set
`AIGOLFER_KEEP_LIGHTING=1`.

Press **V** to cycle the reference views for the current hole. These are
scouting views; they don't change the tee position or the ball's lie.

| Hole | What to look for |
| --- | --- |
| [10 · Camellia](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI092) | Downhill tee, mapped MacKenzie bunker, rose camellias around the plateau |
| [11 · White Dogwood](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI093) | Pond-left approach and a white-bracted dogwood offset from the green |
| [12 · Golden Bell](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI094) | Rae’s Creek, Hogan and Nelson bridge scenery, forsythia and existing azaleas |
| [13 · Azalea](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI096) | Creek-front approach, existing rear bunkers, new pale and magenta azalea pockets |
| [14 · Chinese Fir](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI097) | Low view of the existing putting contours, with tapered firs off the green |
| [15 · Firethorn](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI098) | Carry over the pond, Sarazen bridge scenery and restrained firethorn on the outside |
| [16 · Redbud](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI099) | Pond carry and three bunkers, redbud understory and a reverse view toward the tee |
| [17 · Nandina](https://pgatourmedia.pgatourhq.com/static-assets/page/files/tours/2019/pgatour/masterstournament/eventMediaGuide/Media_Guide.pdf#page=31) | Two-bunker approach and light nandina pockets; no reconstructed Eisenhower Tree |
| [18 · Holly](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI101) | Uphill finishing approach, holly, and an exterior clubhouse silhouette |

Terrain and surface data remain the USGS and OpenStreetMap inputs. Bridge
footprints are anchored to named OSM ways; arches and parapets are approximate
and scenery-only. The clubhouse depicts the visible portion of its mapped
footprint at the northern edge of the crop, not a measured building model.
Foliage is original project geometry and planting locations are illustrative.
No meshes from the reference photographs are used.

## Masters Sunday cups

Both back-nine maps default to the **April 12, 2026 final-round** locations.
The [published pin sheet](https://thegolfnewsnet.com/wp-content/uploads/2026/04/2026-masters-sunday-round-4-pin-sheet.jpg)
gives depth and setbacks in yards. The projector takes the fraction of the
green's front-to-back depth, then places the pin the stated lateral yardage
in from the mapped edge at that cross-section. Orientation follows the
mapped final approach. This is a transfer of the tournament layout onto our
terrain, not surveyed cup coordinates.

On launch, the game uses each chosen XY for the flag, cup and HUD distance,
and traces terrain to get its actual height. It does not move a valid
Sunday cup to a flatter spot. If a custom green does not fit, the game logs
a warning and identifies the fallback as a practice pin in the HUD.

Pull and launch an existing map as usual; no regeneration is needed.
For a comparison with the original pins:

```sh
bash scripts/setup-back-nine.sh --smooth --play -- -PracticePins
```

To reproject after editing the course data:

```sh
.venv/bin/python course-tools/project_sunday_pins.py \
  data/unreal/back-nine-smooth/landscape.json data/back-nine/features.geojson \
  --header unreal/Source/AIGolfer/GolfSundayPins.h
```

Putting friction, capture rules, and terrain are unchanged.

## Tournament observation stands

Fresh generation and the full upgrade include seven scenery-only stands with
painted forest-green rails and benches, darker treads, and open supports. For
a grandstand-only install on a matching existing map while Unreal is closed:

```sh
bash scripts/setup-back-nine.sh --smooth --add-grandstands
bash scripts/setup-back-nine.sh --smooth --play
```

Omit `--smooth` for the original map. The installer backs up the map before
saving. It does not alter terrain, pin settings, ball physics, or lie masks.
The stands are empty and non-colliding.

The [2026 Masters spectator map](https://www.masters.com/pdf/2026%20Masters%20Course%20Map.pdf)
sets the observation zones. The illustrated map is registered against nine
mapped green centers, then each stand is fitted outside the playable raster
classes and clear of modeled tree trunks and existing plant centers. Row
counts, widths, and rail dimensions are modeled estimates, not construction
drawings. The original photos are references only.

| Hole | Placement decision and reference |
| --- | --- |
| 10 Camellia | No added stand. Preserve the [right-side hillside gallery](https://www.chrisbodig.com/?p=389). The illustrated map identifies prime viewing rather than an observation stand at this green. |
| 11 White Dogwood | Shared stand on the spectator side of Amen Corner, looking toward the 12th tee and the action on 11. [DP World Tour photo field notes](https://www.europeantour.com/dpworld-tour/news/articles/detail/the-masters-tournament-behind-the-lens-at-augusta-national/). |
| 12 Golden Bell | Same stand above and behind the tee, not across the creek by the green. See the rails and gallery in the [tee-shot photograph](https://www.bunkered.co.uk/golf-news/how-to-play-amen-corner-working-on/). |
| 13 Azalea | Stand on the right-side corridor approaching the 14th tee. [Tournament photo essay](https://www.chrisbodig.com/?p=389). |
| 14 Chinese Fir | Shares the tee-side viewing zone from 13; a smaller stand uses the map's separate observation marker east of the green. The latter location is inferred from the illustrated map. |
| 15 Firethorn | Stands on both sides of the complex. The left siting uses the [Sports Illustrated aerial and viewing photographs](https://www.si.com/golf/news/the-best-spot-at-augusta-national-to-watch-a-ton-of-shots-might-surprise-you); the [tournament photo essay](https://www.chrisbodig.com/?p=389) shows the opposite-side viewing options. |
| 16 Redbud | Stand beside the tee, with adjacent viewing from 15; keep the green-side hillside free of invented tiers. [Tournament tee photograph](https://augustatoday.com/2025/04/04/masters-25-a-guide-to-navigating-the-tournament/). |
| 17 Nandina | Left of the green, consistent with the map and [tournament photo essay](https://www.chrisbodig.com/?p=389). |
| 18 Holly | No added stand. Preserve the grass amphitheater and chair gallery rather than adding structures around the finish. [Associated Press reporting](https://www.foxsports.com/stories/golf/best-seat-for-masters-finish-requires-chair-early-arrival). |

## Putting the back nine

Once the ball is on the green, **G** sets you behind it in a low putting
view. **C** toggles the view while you walk around and read the green.
The short line from the ball shows aim only: it does not forecast the
break or compensate for slope.

Hold and release left click as before. **X** switches between **Touch**
(up to 12 feet on a level green) and **Lag** (up to 63 feet). The game
selects Touch inside 10 feet after the ball stops, and Lag otherwise.
The meter shows equivalent pace on a flat green, not how far the ball
will roll on the current slope. Cup distance and the result of the last
putt are in feet. The putting surface, green speed, and cup rules have
not changed.

Pull the back-nine branch and launch with the native build enabled.
The putting changes work on an existing original or smooth map; no
scenery update or terrain bake is needed.

## Green-reading costs

The low putting view caches its 30 slope samples while the lie and aim are
steady. Slow aim changes refresh after two degrees; a fast pan refreshes at
most 12 times per second. A different ball lie or tee invalidates the cache.
The cup reuses its validated ground normal and its lip is drawn only nearby.
Actual shots and the optional break preview still query the terrain as before.
