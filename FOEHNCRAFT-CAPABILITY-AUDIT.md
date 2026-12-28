# Inventaris kemampuan FoehnCraft 2.3.0 — baseline audit 26 Des 2026
Katalog dibaca dari executable asli dengan `foehn commands --json`: **61 tool IDs, 23 kelompok**. Ini bukan hitungan fitur GUI atau persen cakupan.

**W** = workflow ekuivalen terintegrasi melalui CLI/native data dan telah memiliki bukti pengujian pada modul Arus, bukan klaim exact tool endpoint. **P** = sebagian fungsi terkait ada; kontrak tool/edge cases belum diverifikasi. **N** = belum ada bukti integrasi yang cukup (bukan berarti solver tak mendukung). **U** = tidak didukung executable/schema jika telah dibuktikan; belum ditempel tanpa bukti. Model TOML advanced tidak otomatis dihitung W.

| Tool ID | Kategori | Status awal | Bukti / pekerjaan berikutnya |
|---|---|---|---|
| `system.info` | system | P | Engine detected and info CLI read; complete structured native fields not mapped. |
| `system.backends` | system | N | Explicit backend inventory/selection pending. |
| `system.commands` | system | P | Native catalogue browser integrated in 1.5; schema and exact endpoint coverage still pending. |
| `case.schema` | case | P | Baseline P; current 2.21 registry W: complete actual D77 schema reference and local navigation; curated Arus editors remain partial. |
| `case.check` | case | W | arus/core.py flow --check and server native precheck; workflow covered through equivalent CLI. |
| `case.resolve` | case | P | Native resolved TOML preserved in run/study output; separate resolver not verified. |
| `case.estimate` | case | W | Actual native read-only resource cost estimate for bounded supported mesh types. |
| `case.upgrade` | case | N | Baseline N; 2.18 registry W: native upgrade preview, exact copy, native resolver and original preservation. |
| `diag.codes` | diag | P | Native error text and disabled-control reasons; diagnostic catalogue not mapped. |
| `materials.list` | materials | W | Native materials CLI and GUI fluid catalogue, filtered gas/liquid. |
| `materials.show` | materials | W | Native property lookup with temperature/pressure checks. |
| `materials.steam` | materials | N | Steam-specific lookup/phase envelope GUI pending. |
| `expression.eval` | expression | N | Baseline N; 2.20 registry P: actual native expression compiler and numeric constants, bounded point queries, no table files. |
| `mesh.process` | mesh | W | Native mesh CLI and report, supported structured/CAD workflows. |
| `mesh.surface` | mesh | P | Baseline P; 2.32 registry W: exact native mesh.surface for bounded active original or normalized/generated STL; source units, defect counts, JSON/CSV, no repair. |
| `motion.replay` | motion | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `motion.example` | motion | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `flow.run` | flow | W | Native flow CLI with verified model scenarios; not all physical models. |
| `result.read` | result | W | Native result.json read, diagnostic/report, revision identity. |
| `result.page` | result | W | Exact native catalogue, CSV and record pagination with selected-run identity and source fingerprint. |
| `session.open` | session | N | Baseline N; 2.45 registry P: same-thread native journal lifecycle status verified, no field-array parity nor persistent MCP session. |
| `session.info` | session | N | Baseline N; 2.45 registry P: same-thread native journal lifecycle status verified, no field-array parity nor persistent MCP session. |
| `session.advance` | session | N | Baseline N; 2.45 registry P: same-thread native journal lifecycle status verified, no field-array parity nor persistent MCP session. |
| `session.get` | session | N | Baseline N; 2.45 registry P: same-thread native journal lifecycle status verified, no field-array parity nor persistent MCP session. |
| `session.set` | session | N | Baseline N; 2.45 registry P: same-thread native journal lifecycle status verified, no field-array parity nor persistent MCP session. |
| `session.snapshot` | session | N | Baseline N; 2.45 registry P: same-thread native journal lifecycle status verified, no field-array parity nor persistent MCP session. |
| `session.restore` | session | N | Baseline N; 2.45 registry P: same-thread native journal lifecycle status verified, no field-array parity nor persistent MCP session. |
| `session.close` | session | N | Baseline N; 2.45 registry P: same-thread native journal lifecycle status verified, no field-array parity nor persistent MCP session. |
| `session.list` | session | N | Baseline N; 2.45 registry P: same-thread native journal lifecycle status verified, no field-array parity nor persistent MCP session. |
| `run.status` | run | P | Local run/phase monitoring; native run.status not mapped. |
| `run.stop` | run | P | Audit cancellation/restart semantics and native run.stop. |
| `run.set` | run | N | Live parameter mutation via native run.set not mapped. |
| `post.derive` | post | P | Exact native post.derive now verified for five steady-flow field families and native cell parity; transient, wall, heat and turbulence-specific derived workflows remain pending. |
| `post.dataset` | post | P | Actual 2.23 bounded native HDF5 cell/graph export for accepted single-block steady runs; transient, multi-block and derived sources not yet mapped. |
| `post.datums` | post | N | Baseline N; current 2.38 registry P: native steady axis-aligned cut/faces, arbitrary planes, finite discs/rectangles, boundary, box and cylinder; signed flux, native averages, nominal versus sampled volume; remaining datum types/transient pending. |
| `post.droplets` | post | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `post.penetration` | post | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `spray.devices` | spray | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `spray.place` | spray | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `sph.run` | sph | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `sph.fill` | sph | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `structure.run` | structure | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `structure.fitclamp` | structure | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `circuits.run` | circuits | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `body.run` | body | N | Baseline N; 2.43 registry P: actual isolated ideal no-contact oscillator, analytic velocity/displacement and energy ledger; other forces/impact/coupling not mapped. |
| `body.springcurve` | body | N | Baseline N; 2.42 registry P: isolated ideal linear, progressive, series and parallel spring curve with independent force check; other elements not mapped. |
| `study.scalar` | study | P | Native passive scalar workflow, exact study.scalar not mapped. |
| `study.poisson` | study | N | Baseline N; current 2.25 P: actual bounded manufactured Poisson benchmark with CPU/serial and three solvers; other source types and GPU not mapped. |
| `study.g1` | study | N | Native study.g1 exact mapping pending. |
| `bench.suite` | bench | P | Local engineering benchmarks; direct bench.suite mapping pending. |
| `journal.replay` | journal | N | Baseline N; 2.45 registry P: fixed isolated native 16-call session journal, three intended diagnostic guards, no arbitrary script. |
| `chemistry.reactor` | chemistry | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `chemistry.equilibrium` | chemistry | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `chemistry.flamelet` | chemistry | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `chemistry.table` | chemistry | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `chemistry.compare` | chemistry | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `fuel.surrogate` | fuel | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `fuel.particle` | fuel | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `fuel.bed` | fuel | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `radiation.lbl` | radiation | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `radiation.mie` | radiation | N | Baseline N; 2.41 registry P: native isolated built-in water Mie table, measured radius and Planck temperature grid, exact original JSON; external index/coupling not mapped. |

## Definisi selesai per ID
1. Periksa input/output schema, versi, backends dan batas runtime actual; tetapkan model kasus dan toleransi.
2. Rancang alur GUI yang masuk akal; utility internal tidak wajib menjadi tombol terpisah. Tidak membuat kontrol pura-pura.
3. Uji parameter normal/invalid, unit, error, cancel/recovery, hasil asli, repeatability. Tambah MCP hanya jika validasi dan guard yang sama tersedia.
4. Tandai unsupported/unverified dengan alasan bila belum dapat dipenuhi. Tidak menebak kemampuan dari nama tool.
5. Rekap per tool, termasuk bukti versi dan fixture, lalu prioritas penggunaan teknik kimia/civil; integrasi bertahap, tanpa mengubah solver asli.


## 2.3 update
`materials.steam`: verified equivalent/exact native CLI workflow in Arus Steam Table. Seven native input combinations, phase semantics, saturation sweep and native reference test values; scope read-only properties, no automatic phase-change CFD setup. Runtime catalogue remains 61 commands/23 categories; verified workflow count grows from six to seven on native FoehnCraft 2.3.0.

## 2.5 update
`system.info`, `system.backends`, `diag.codes` and `case.resolve`: actual read-only native tool calls integrated. Separate advertised kernel and flow backend lists, original diagnostic registry with severity/search/lookup, effective input native resolver, bounded optional preview threads and iteration cap, structured errors and source hash, native TOML and comparison exports. No generic tool executor, runtime GPU check, or arbitrary override/path; resolution is not case.check or solving. Verified equivalent workflow count increases 7→11, partial 14→11, unverified 40→39; native catalogue remains 61 IDs/23 categories.

## 2.6 update
`case.estimate`: native scoped resource preview, with native resolved mesh preflight, original output groups and bytes, level counts/iteration budget, host versus device memory, nullable runtime and cost, native diagnostics and guarded revision. Preview does not run the solver or promise convergence, actual peak memory or runtime. Verified W 11→12, P 11→10, N 39 unchanged.

## 2.8 update
`result.page`: exact native catalogue, CSV and JSONL record paging on selected current matching completed/diagnostic flow run with bounded top-level sources, hash identity, filter and original row semantics, independent of 3D fields. GUI Post/Report and scoped MCP with revision guard; exports revalidate the current page. Native parity tested on steady and transient runs; W 12→13, P 10→9, N 39 unchanged.

Current 2.25 scoped registry for native 2.3.0: W15 / P11 / N35 (61 IDs). This is not a GUI coverage percentage; native post.derive and post.datums are partial scoped workflows.

## 2.32 update
Native mesh.surface now W: exact original native STL topology report on active bounded project source, original vs normalized/generative source identity and unit conversion, safe read-only resource guards, explicit clean false diagnosis and no repair. Actual native open/degenerate and closed fluid/wall parity; W16 / P10 / N35 over 61 tool IDs.

## 2.33 update
Native study.scalar partial mapping strengthened: direct bounded manufactured unit-box diffusion/convection-diffusion, central/upwind, light/standard CPU grid levels, native L2/Linf/residual and observed order independently verified, native failed-checks retained. Arbitrary native scalar cases and GPU remain unverified; W16/P10/N35 unchanged.

## 2.34 update
bench.suite partial stronger: actual native bounded CPU timing on official v2.3.0 channel/cavity fixtures with pinned upstream MIT provenance and integrity. Native no_reference unranked measurements, memory guard and skipped ladder retained; other official cases, GPU and full-size reference ranking not mapped. W16/P10/N35 unchanged.

## 2.49 current inventory — 28 Dec 2026
Regenerated from the actual pinned FoehnCraft 2.3.0 executable and the current Arus capability parser: 61 native tool IDs across 23 categories; **W16 / P23 / N22**. The increase in P is specifically due to bounded water Mie, ideal spring/oscillator, and same-thread session-journal lifecycle tests. This is a scoped audit registry, not a success percentage, not a promise to integrate all native endpoints, and not a claim of physical model validation. Partial sessions have no persistent cross-thread native MCP guarantee or field-array parity. See the included current native JSON evidence in the QA bundle.
