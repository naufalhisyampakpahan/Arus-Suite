# Arus Suite 2.48 — Advanced boundary mapping on an unchanged primitive

Native Gmsh face catalogue now opens on the exact previously unmapped primitive STEP. It clones original STEP/STL and separate wall; SHA-256, native volume and prior revision stay identical. Cap suggestions based on exact original axis-aligned planar bounds are unconfirmed and must be reviewed. New mesh required. Stale hash, already-mapped and missing source rejected; older revision remains accessible.

Real native cases: 100×80×50 mm box (0.0004 m³, six faces, 2045 cells in unit test), 50×100 mm pipe (three faces). Native mapping unit tests 2/2 (4.462 s). MCP stdio on actual unmapped primitive 1/1 (3.439 s), 74 tools. No-CAD MCP 2/2 (3.576 s). Simulated personas 20/20.

Actual Chromium from normal CAD primitive through native custom mapping, physically distinct two inlet names, local mesh refinement, initial flow setup, converged native solver, Post visualization and downloaded boundary mass CSV. 2957 cells. Feed −0.00023999999999999987, recycle −0.00015000000000000001, product +0.0003900000023964254 kg/s; native balance difference 2.396e−12 kg/s. Native quality warning 10 skewed faces / 19 flagged cells; mitigation changed native scheme; no mesh independence or physical validation claim. Initial browser harness hit a regular save confirmation dialog; explicit close fixed the harness and entire flow passed. This friction is the next usability target.

Linux installed 2.47→2.48, 114 payload SHA checks, original solver/runtime/project and backup preserved, native mapping 2/2 (4.144 s). Initial installed harness could not import a newer test helper from older installation; standalone harness fixed and tests passed. Physical Windows not tested; public main unchanged.
Final full regression: 190/190 (250.815 s).
