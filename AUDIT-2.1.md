# Arus 2.1 · Native solver and conservation audit preview

## Reproduced defect in 2.0
Native FoehnCraft wrote real remediation data in its result, but the ordinary Flow/Post UI did not surface counts, threshold or automatic scheme changes. More importantly, UI summary and parameter-study CSV incorrectly labeled the native aggregate `mass_imbalance` as kg/s. On the tested case that aggregate exactly matched native `balance.largest_mass_relative`, not the absolute mass-rate imbalance. Acceptance tests on the separately installed 2.0 archive failed because the audit interface did not exist.

## New workflow
- Flow Solve, Post visualization and Report have a prominent native audit button. The status, exit code and convergence are displayed independently.
- Separate the explicit native `balance.last.mass.imbalance` rate (kg/s), domain relative fraction (% display), largest relative fraction, net outflow and storage; no inferred zeros. Preserve native aggregate separately if it cannot be associated with the largest relative metric. Correct the previous kg/s label and the parameter-study CSV name. Native boundary mass flows have a separate table.
- Remediation section displays native skewed-face count, poor-cell count, max skewness, threshold, wall-cell count and exact actual scheme changes. Distinguish a missing remediation record from a reported record with zero anomalies. Face counts are not the same metric as per-cell filter counts. Native schemes remain unchanged by Arus; the interface reports what FoehnCraft actually did.
- Native conservation ledger shows actual quantity/region, native quantity unit, imbalance and relative fraction, per-entry storage, boundary, contributions and native terms. Native quantity unit is not assumed to be the rate unit. Jump tabs for mass, schemes, ledger; separate ledger CSV, boundary-flow CSV (kg/s), full audit JSON, native HTML report; direct path to Mesh. Preserve the full raw native summary. Polling state carries only the small audit summary, detailed ledger/terms loaded on demand through revision-checked endpoint.
- MCP `solution_audit(revision)` is read-only and requires the active result; now 23 tools. Stale revision rejected.

## Actual native benchmark
Same civilian channel protrusion from 2.0: 1673 tetrahedra, 55 iterations, native finished exit 0, converged. Solver reported 2 skewed faces, 4 poor cells, 78 wall cells, max skewness 1.1426835676745644 against 0.9 threshold; automatic changes:
- solver.pressure_gradient: "least-squares" -> "gauss"
- solver.face_velocity: "interpolated" -> "bounded"

Explicit native domain mass imbalance 3.1154180797632325e-12 kg/s, while native relative fraction 1.4725813059075958e-9 (1.4725813059075958e-7%), largest relative identical for this case. Native aggregate 1.4725813059075964e-9 matches the latter within floating-point rounding. Boundary flow sum agrees with native net outflow. These are different quantities, not interchangeable units. The solver converged despite mesh warning; no claim of ideal quality. Report missing values as —/null, not zero, and do not interpret convergence as physical validation.

Actual failed-check run with 1 iteration: exit 2/status failed-checks, convergence false. Audit remains available for diagnosis; no relabeling as accepted. Case edit invalidates audit and previous run history remains intact. Missing-record contract tests do not manufacture numbers. Verified reopen of native saved result and same audit.

## User-facing QA
Fictitious novice: see clearly what the numbers mean and whether the result converged. Fictitious process engineer: rate vs fraction and boundary-flow ledger downloadable, with exact native terms. Fictitious mesh specialist: actual scheme changes and count thresholds, direct Mesh entry to investigate. Actual browser tests use real meshed/solved cases, not mock data or human interviews. Existing diagnostic/normal workflows retained. Linux installed cloud verified; Windows physical run still unverified. No GitHub publication, no new dependencies, no FoehnCraft solver change.

## Release gate
86/86 native/server regression tests passed; additional actual heated transient and species CO₂ ledger verification passed in final three-test focused suite, for 87 distinct tests. Final 23-tool MCP stdio regression separately passed (2/2), including stale revision rejection. Final real browser audit with jump tabs, native CSV ledger and boundaries, exact JSON, HTML, false-convergence/failed-check status tests passed; prior four-frame transient Post playback/probe/CSV/WebM UI regression passed. 20/20 scripted fictitious persona flows passed. Updater separately passed 2/2 tests, complete manifest and all nine supported prior-version fixture installs verified. Clean Linux cloud dependency check, no physical Windows execution.
