# Arus Suite 2.47 — Independent named boundary groups

Role-prefixed lowercase names (inlet, outlet, wall, symmetry, or role_slug), ≤32 characters/group and ≤32 groups. Explicit native face IDs and confirmation required; at least one inlet and outlet. Native Gmsh physical names retained, independent local sizing and distinct boundary settings. No automatic assignment for custom faces.

Actual native translated box: inlet_feed −0.0002400000000000001, inlet_recycle −0.00015000000000000004, outlet_product 0.00039000000623622973 kg/s, walls zero. Remesh preserves exact group names and separately configured inlet speeds. No general physical validation implied.

Native tests 2/2 (4.515 s), actual Chromium custom and legacy selected-face workflow PASS, simulated personas 20/20, no-CAD MCP 2/2 (3.556 s). Installed Linux fixture update 2.46→2.47: 114 payload hashes, original solver/runtime/project preserved, backup and native five-group replay PASS. Full regression: 187/187 (251.576 s). MCP 73. Physical Windows latest not tested; public main stays at 2.8.
