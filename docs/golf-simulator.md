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
