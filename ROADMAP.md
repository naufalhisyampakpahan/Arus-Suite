# Arus Studio development roadmap

**Mission:** independent, local-first engineering CFD workbench powered by FoehnCraft, not a replacement or imitation of its solver. Indonesian/English, lightweight view, explicit numerical limitations, reproducible projects. No personal test data in releases. The inspected FoehnCraft 2.3.0 command catalogue has 61 tools; support must be tracked by tested capability, not invented percentage or claimed certification.

| Milestone | Outcome | Exit tests |
|---|---|---|
| 0.2 | Core project, safe TOML revisions, original solver, mesh and result preview, residual, trace video and report | Channel/cavity, API & UI smoke, Windows later |
| 0.3 | Parametric CAD, STEP/STL exports, fluid domain, named boundary groups, optional tetra mesher, mesh quality | Valid solid and analytical volume; inlet/outlet selection; check/solve CAD-generated cases |
| 0.3.1 | Solids STEP impor, pemilihan muka 3D, grup batas eksplisit, meshing domain fluida | Uji bentuk independen, tolak assembly dan pembukaan tidak valid, solve asli |
| 0.4 | Workbench modular, empat aplikasi jendela terpisah, satu engine, duplikasi input, invalidasi lintas modul | 5 jendela Chromium, kasus terpisah dan deteksi revisi kadaluarsa |
| 0.4.1 | Mouse-driven XY sketch, polygon/rectangle/circle, precision edits, extrusion | Real CAD, analytical volume, draft persistence, mesh/solve from mouse-drawn profile |
| 0.4.2 | Dedicated module layouts, CAD revolve/hole/cut/union/fillet/chamfer, reversible revision history | Six solid kernel tests, hole solve, edge selection, revolve from sketch, larger native workspaces |
| 0.4.3 | Native material catalogue, expanded flow BC, energy BC, first-law reporting, turbulence and time configuration | GUI heated channel, 10 BC checks, mass flow and heat flux, SST and transient solve |
| 0.4.x | Schema-driven setup, materials, full boundary types, steady/transient, energy, gravity, RANS, safe run control and restart | Thermal/channel benchmarks, unknown fields preserved, compatibility/round-trip checks |
| 0.5.0 | Native time series, fixed color scale, timestamped playback/video, point and line probes, CSV | Actual 4 snapshots; restored run, bounded grid cache; browser playback/probe/video |
| 0.5.1 | Native structured meshing resolution/gradation, HXT/Delaunay local sizing, quality contours/histograms and isolated native 3-grid GCI | Grading, CAD remesh physics retained, 192/1536/12288 sweep, browser CSV tests |
| 0.5.2 | Independent CAD refinement comparison and analytic Poiseuille verification, private GitHub CI | Elbow and imported STEP three grids, unchanged physics, CSV, reproducible ZIP, native field downloads, benchmark |
| 0.5.x | Richer visual filters, cross-case comparison, CAD boundary layer, surface integration | Native validation and reference benchmarks |
| 0.6.0 | Native passive scalar transport, nonreacting fixed-fluid species, Boussinesq, transport numerics and native reports | Scalar range, two-stream composition balance, buoyancy on/off, browser and CI tests |
| 0.7.0 | Native two-phase isothermal laminar VOF: initial box/sphere regions, inlet fraction, gravity, interface schemes, diagnostics and timeline | Closed dam break volume conservation; open channel uniform fraction; browser and CI |
| 0.7.1 | CHT: conformal cell zones, solid material, contact resistance, temperature and interface heat transfer, regional first laws | Layered analytic conduction with/without contact resistance; forced heated plate; native multizone import |
| 0.7.2 | Native isotropic porous zones and Ergun packed-bed inputs, boundary pressure and CSV | Manual Darcy–Forchheimer and Ergun analytics, browser workflow and mass balance |
| 0.7.3 | Native steady one-rotor MRF with configurable axis, speed, explicit wall motion, rotor torque/power CSV | Taylor–Couette analytic frame reversal and angular momentum ledger; native bladed-rotor limitation retained |
| 0.7.4 | Native laminar isothermal two-fluid dispersion, gas velocity/fraction and time-series diagnostics | Bubble-column drag-law slip and bounded fraction; browser; thermal/phase-change combinations remain unverified TOML |
| 0.8.0 | Conformal multi-solid STEP → native zone mesh, face/interface catalogue, case import/export, explicit CHT solver controls | Two-solid imported conduction against analytic reference; reject overlaps/disconnected; browser import; round-trip |
| 0.8.5 | Native one-factor parameter sweeps, comparative pressure/flow and CPU/RAM diagnostics, bounded history, reproducible archive | Three immutable cases with same mesh, CSV/ZIP and Chromium; memory estimate and convergence guard |
| 0.9.0 | Original radical editorial instrument UI: separate module accents, quick workflows, bilingual, responsive, keyboard focus | Chromium actual native workflow in four modules, bilingual, 1366/1024 desktop, all implemented physics and studies regression |
| 1.0.0 | Python 3.12 bootstrap installer, isolated dependency install, SHA-pinned official solver, clean-package launch and CFD smoke; plate-and-frame counterflow example (three grids, engineering report) | Windows/Linux CI, native data, documented limits; public release only after owner approval |

Track official tool families: system/case/diag/materials/expression; mesh/motion; flow/session/run/result; post; study/bench/journal; spray/SPH/structure/circuits/body; chemistry/fuel/radiation. Inspect capabilities by installed version (`foehn commands --json`, `foehn schema --json`). Expose advanced TOML/command route without pretending a feature has a tested visual workflow. CAD worker and mesher optional, load only when requested. Keep solver memory estimate separate from UI memory; do not alter discretization or physics silently for rendering performance. Cite upstream license and review Gmsh GPL/OCCT licensing before any public bundle.
