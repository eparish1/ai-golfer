# Initial golf simulator

The standalone SI C++17 physics lives in `unreal/Source/AIGolfer/GolfPhysics.h`.
Run `bash scripts/test-golf-physics.sh` without Unreal. Build the runtime on Mac
with `bash scripts/run-unreal-hole12.sh build`, then launch any existing map,
e.g. `bash scripts/setup-hole12.sh --play --flowers`. No map regeneration.

Controls: mouse aim (yaw), left click hits, Q/E changes club, Tab shows stats,
G walks/teleports near a stationary dry ball, T resets a stopped ball to the tee.
R still resets the walking player. Aim pitch does not modify launch loft.
The ball stays at its lie and subsequent shots launch there. Six club presets
provide deterministic launch speed, elevation and spin. Core API also accepts
spin-axis tilt and wind; wind remains API-only.

Fixed 240 Hz midpoint integration with drag, Magnus force and spin decay.
Impact uses normal restitution and Coulomb-limited tangential impulse,
with additional empirical turf energy loss, then slope-dependent rolling resistance. Surface classification comes from the
existing export's RGB map, converted on launch to a small local binary raster.
The runtime uses Unreal sweep/ground queries; water hazards are inferred from
the classified terrain on contact, not water-mesh elevation. No tree canopy collision or swing mechanics yet. The cup is a simple speed-limited swept capture rule and debug-rendered marker, not a physical mesh hole. The pin is approximate, selected near the existing green reference camera. Water recovery is stroke-and-distance replay, not full relief rules.
Surface coefficients and club presets are initial approximations, not calibrated
against measured launch monitor or Stimpmeter data. No separate fringe class yet.
If surface data is missing the runtime logs a warning and uses fairway defaults.
Current launch script supports local development, not packaged distribution.

## Play through Hole 12

Left click hits, Q/E changes club (including putter), arrow up/down adjusts power
(5–125%), left/right changes spin axis, PageUp/PageDown adjusts launch angle,
Home/End changes spin rate, bracket keys adjust green speed (5–15 ft).
C switches between the ball-follow camera and aim view. G moves near the
stationary ball and selects putter if on green; Tab displays settings, score,
distance to pin, and latest shot stats. B replays from the previous lie after
water, adding one penalty stroke. T resets the whole round; R resets player only.
The yellow debug tracer follows the most recent shot. Cup capture ends the hole;
Tab displays strokes relative to par 3. A valid classified green and reference
camera are needed for pin selection. No map regeneration.

Putter starts in rolling contact rather than ballistic launch. Stimp uses a
constant rolling deceleration derived from an assumed 1.83 m/s release speed.
This is an approximation, not turf calibration. Aerodynamic coefficients are
unchanged pending measured reference data. Tracer, camera and pin are prototype
visuals, not production UI. Standalone tests cover rolling-distance targets and
swept cup capture, including misses and high-speed lip-outs.
