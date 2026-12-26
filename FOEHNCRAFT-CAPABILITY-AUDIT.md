# Inventaris kemampuan FoehnCraft 2.3.0 — baseline audit 26 Des 2026
Katalog dibaca dari executable asli dengan `foehn commands --json`: **61 tool IDs, 23 kelompok**. Ini bukan hitungan fitur GUI atau persen cakupan.

**W** = workflow ekuivalen terintegrasi melalui CLI/native data dan telah memiliki bukti pengujian pada modul Arus, bukan klaim exact tool endpoint. **P** = sebagian fungsi terkait ada; kontrak tool/edge cases belum diverifikasi. **N** = belum ada bukti integrasi yang cukup (bukan berarti solver tak mendukung). **U** = tidak didukung executable/schema jika telah dibuktikan; belum ditempel tanpa bukti. Model TOML advanced tidak otomatis dihitung W.

| Tool ID | Kategori | Status awal | Bukti / pekerjaan berikutnya |
|---|---|---|---|
| `system.info` | system | P | Engine detected and info CLI read; complete structured native fields not mapped. |
| `system.backends` | system | N | Explicit backend inventory/selection pending. |
| `system.commands` | system | P | Native catalogue browser integrated in 1.5; schema and exact endpoint coverage still pending. |
| `case.schema` | case | P | arus/flow_config.py reads native schema; curated enums only. |
| `case.check` | case | W | arus/core.py flow --check and server native precheck; workflow covered through equivalent CLI. |
| `case.resolve` | case | P | Native resolved TOML preserved in run/study output; separate resolver not verified. |
| `case.estimate` | case | W | Actual native read-only resource cost estimate for bounded supported mesh types. |
| `case.upgrade` | case | N | Versioned case migration audit pending. |
| `diag.codes` | diag | P | Native error text and disabled-control reasons; diagnostic catalogue not mapped. |
| `materials.list` | materials | W | Native materials CLI and GUI fluid catalogue, filtered gas/liquid. |
| `materials.show` | materials | W | Native property lookup with temperature/pressure checks. |
| `materials.steam` | materials | N | Steam-specific lookup/phase envelope GUI pending. |
| `expression.eval` | expression | N | Independent expression evaluator not mapped. |
| `mesh.process` | mesh | W | Native mesh CLI and report, supported structured/CAD workflows. |
| `mesh.surface` | mesh | P | Surface display and CAD boundaries via existing workbench; native surface tool equivalence not verified. |
| `motion.replay` | motion | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `motion.example` | motion | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `flow.run` | flow | W | Native flow CLI with verified model scenarios; not all physical models. |
| `result.read` | result | W | Native result.json read, diagnostic/report, revision identity. |
| `result.page` | result | W | Exact native catalogue, CSV and record pagination with selected-run identity and source fingerprint. |
| `session.open` | session | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `session.info` | session | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `session.advance` | session | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `session.get` | session | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `session.set` | session | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `session.snapshot` | session | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `session.restore` | session | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `session.close` | session | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `session.list` | session | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `run.status` | run | P | Local run/phase monitoring; native run.status not mapped. |
| `run.stop` | run | P | Audit cancellation/restart semantics and native run.stop. |
| `run.set` | run | N | Live parameter mutation via native run.set not mapped. |
| `post.derive` | post | P | Viewer-derived speed/slice/probe; native post.derive coverage pending. |
| `post.dataset` | post | P | Native output reader, VTKHDF/VTU, limits; exact post.dataset API not mapped. |
| `post.datums` | post | N | Dedicated native datum API not mapped. |
| `post.droplets` | post | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `post.penetration` | post | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `spray.devices` | spray | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `spray.place` | spray | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `sph.run` | sph | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `sph.fill` | sph | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `structure.run` | structure | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `structure.fitclamp` | structure | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `circuits.run` | circuits | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `body.run` | body | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `body.springcurve` | body | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `study.scalar` | study | P | Native passive scalar workflow, exact study.scalar not mapped. |
| `study.poisson` | study | N | Native independent benchmark UI pending. |
| `study.g1` | study | N | Native study.g1 exact mapping pending. |
| `bench.suite` | bench | P | Local engineering benchmarks; direct bench.suite mapping pending. |
| `journal.replay` | journal | N | Dedicated native journal replay not mapped. |
| `chemistry.reactor` | chemistry | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `chemistry.equilibrium` | chemistry | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `chemistry.flamelet` | chemistry | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `chemistry.table` | chemistry | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `chemistry.compare` | chemistry | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `fuel.surrogate` | fuel | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `fuel.particle` | fuel | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `fuel.bed` | fuel | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `radiation.lbl` | radiation | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |
| `radiation.mie` | radiation | N | Belum ada bukti workflow GUI/native tool spesifik; audit kontrak, dukungan runtime, unit dan skenario sipil sebelum implementasi. |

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
