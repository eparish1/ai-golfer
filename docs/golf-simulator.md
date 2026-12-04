# Initial golf simulator

The standalone SI C++17 physics lives in `unreal/Source/AIGolfer/GolfPhysics.h`.
Run `bash scripts/test-golf-physics.sh` without Unreal. Build the runtime on Mac
with `bash scripts/run-unreal-hole12.sh build`, then launch any existing map,
e.g. `bash scripts/setup-hole12.sh --play --flowers`. No map regeneration.

Controls: mouse aim (yaw), left click hits, Q/E changes club, Tab shows stats,
G walks/teleports near a stationary dry ball, T resets a stopped ball to the tee.
R still resets the walking player. Aim pitch does not modify launch loft.
The ball stays at its lie and subsequent shots launch there. Five club presets
provide deterministic launch speed, elevation and spin. Core API also accepts
spin-axis tilt and wind; no in-game controls for these yet.

Fixed 240 Hz midpoint integration with drag, Magnus force and spin decay.
Impact uses normal restitution and Coulomb-limited tangential impulse,
with additional empirical turf energy loss, then slope-dependent rolling resistance. Surface classification comes from the
existing export's RGB map, converted on launch to a small local binary raster.
The runtime uses Unreal sweep/ground queries; water hazards are inferred from
the classified terrain on contact, not water-mesh elevation. No tree canopy
collision, cup, scoring, drop rules, tracer, shot camera, or swing mechanics yet.
Surface coefficients and club presets are initial approximations, not calibrated
against measured launch monitor or Stimpmeter data. No separate fringe class yet.
If surface data is missing the runtime logs a warning and uses fairway defaults.
Current launch script supports local development, not packaged distribution.
