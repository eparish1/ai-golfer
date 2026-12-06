# Augusta's front nine

The design uses a separate 2017×2017 Unreal Landscape from a USGS 3DEP
1 m-requested terrain crop. Smooth interpolation preserves the source
samples rather than sculpting famous contours by hand. OSM routes, tee boxes,
green outlines and bunkers define playable surfaces. The three cameras
per hole cover the tee, approach and green setting; they are not play spawns.

| Hole | Detail emphasis |
| --- | --- |
| [1 · Tea Olive](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI083) | Dogleg right, drive bunker on the right, left greenside sand, tea olives outside play. |
| [2 · Pink Dogwood](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI084) | Downhill par-five route, guarded green, pink dogwoods under the pine canopy. |
| [3 · Flowering Peach](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI085) | Short routing, mapped fairway bunker complex and perched green, peach blossoms. |
| [4 · Flowering Crab Apple](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI086) | Long downhill par three, guarding sand and crab apples on the right. |
| [5 · Magnolia](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI087) | Long approach and undulating green, low contour view with magnolia backdrop. |
| [6 · Juniper](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI088) | Elevated tee looking down at the green, pine surrounds and original juniper meshes. |
| [7 · Pampas](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI089) | Narrow pine corridor, shallow plateau and greenside bunker ring, tawny pampas on the left. |
| [8 · Yellow Jasmine](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI090) | Uphill par five, green-side mounding and a reverse view, jasmine outside the lies. |
| [9 · Carolina Cherry](https://shop.masters.com/details.aspx?cat=24&pn=MSTRI091) | Downhill drive, climb to the green, deep left-side bunkers, Carolina cherry and the clubhouse ridge. |

The [2026 final-round pin sheet](https://thegolfnewsnet.com/wp-content/uploads/2026/04/2026-masters-sunday-round-4-pin-sheet.jpg)
provides Sunday setback yardages. They are projected against the mapped
greens, with clearance checked both during preparation and at runtime.
The reproduced pin positions are approximate, not survey coordinates.
`-PracticePins` asks the game to use the practice placements instead.

Four observation stands use the [illustrated Masters map](https://www.masters.com/pdf/2026%20Masters%20Course%20Map.pdf):
No. 1 green side, the zone shared by No. 2 and No. 8, No. 4 green side, and
No. 5 green side. The footprint fitting excludes playing lies and existing
trunks; the painted green structure, seat counts and dimensions are modeled
estimates. The clubhouse and Eisenhower Cabin are scenery-only, using mapped
footprints and original approximate exterior geometry. These and the botany
are not photo scans. Positions of individual shrubs and trees are illustrative.

The map reuses the same instanced canopy, Air render profiles, afternoon
lighting and shot physics as the back nine. Season and existing back-nine
saves are unchanged. Prepare/validate on a workstation, then import and
playtest in Unreal on the target Mac; a successful data bake does not establish
frame rate or visual fidelity in play.
