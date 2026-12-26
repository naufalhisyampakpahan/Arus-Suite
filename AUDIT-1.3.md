# Arus 1.3 CAD increment — usability and complex sketches

A 1.2 offline Windows package has already been delivered. This is the next CAD source increment (same pinned native solver and dependency set).

## New workflows
- CAD tool ribbon separates create geometry, modify solids and model/history. Tools are visible and have disabled reasons.
- Curved sketch: draw line edges, three-point circular arcs and exact cubic Bézier curves with the mouse or numeric entry, fit/zoom, close profile, then create an exact OpenCascade solid. Limit 32 segments; no fabricated spline approximation or mesh-as-CAD output.
- Ellipse and slot: cursor-driven center/radius or center/direction/width, with a lightweight 2D preview and editable numeric parameters. Exact OCC ellipse and slot extrusions, analytical checks, plane/offset selection.
- Rectangle width and height locks preserve dimensions during handle edits. Explicit precise dimension changes remain possible. These are simple constraints, not a general geometric constraint solver.
- Revolve detail opens from the sketch toolbar; old feature, CAD mapping, flow and Post paths are regression-tested.
- 19 MCP tools including curved profiles and ellipse/slot. No new runtime dependencies.

## Remaining high-priority CAD work for humans
1. General constraint solver with degrees of freedom, tangent/equal/coincident and auto constraints.
2. Multi-contour sketches, interpolating splines, fully draggable segment/feature handles and automatic dimension annotation.
3. Face-based local workplane, real preview/cut/join on an existing solid, connected multiple body trees and assembly.
4. Sweep/loft between arbitrary profiles, shell, offset, pattern, repair and dedicated fluid-cavity tools.
5. Tested feature graph with edge-dependent fillet/chamfer replay, robust topology mapping, and CFD near-wall mesh.

Do not claim Fusion parity; these are scoped CAD capabilities backed by actual geometry. Continue fresh-cloud and persona audit before a new complete Windows package.

## Verified QA
- Clean cloud install from 1.2 with the 1.3 source revision: 70/70 regression tests, 20/20 original persona workflows.
- Subsequent exact cubic Bézier addition: analytic area × extrusion height verified; native mesh tests include line+arc, Bézier, ellipse and slot. Actual Chromium user flow from ribbon → mouse-created curves → OCC solid, mouse-created ellipse/slot, and dimension locks passed. Failed first trace of clearing a curved sketch exposed a retained zoom, so clear now resets viewport and the complete curve UI scenario passes.
- Source-only updater preserves 1.2 code backup and project directory, rejects corrupted payload and wrong version in local filesystem tests. Windows shortcut detection/actual replacement has not been exercised on a Windows machine.
