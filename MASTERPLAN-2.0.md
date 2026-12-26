# ARUS SUITE 2.0 — Masterplan pengembangan
**26 Desember 2026 | Rancangan hidup, bukan daftar fitur yang sudah selesai.**
Baseline 1.3: 70 regresi + 20 skenario persona pada core instalasi Linux bersih; tambahan kurva Bézier dan bentuk presisi lulus pengujian terfokus. Windows portable 1.2 dibuat lintas platform, belum dieksekusi di Windows. Screenshot post multi-partisi sudah direproduksi dan diperbaiki untuk data non-polyhedron dalam batas viewer. Lihat AUDIT-1.3.md dan QA-PERSONAS.md.

## Visi dan aturan arsitektur
Workbench CFD lokal untuk mahasiswa, praktisi dan peneliti teknik. Pengalaman CAD parametrik yang efisien seperti CAD profesional, tidak mengklaim kesetaraan Fusion atau ANSYS. Kernel OCC/CadQuery melakukan geometri eksak; Gmsh memproduksi mesh; FoehnCraft asli menghitung fisika; Python mengatur orkestrasi; frontend ringan merender data. Pisahkan proses CAD, mesh, solver, viewer; metadata revisi atomik, file hasil asli immutable, pembatalan dan recovery aman. Data mentah dan histori tetap tersedia tanpa internet. Satu sumber kebenaran untuk UI dan MCP: skema, validasi, satuan, revisi, status dan pesan error. Tidak mengganti model matematika, mengubah kondisi batas atau menurunkan ketelitian tanpa pemberitahuan.

## Roadmap prioritas (urut dependensi, bukan janji tanggal)
| ID | Pekerjaan | Bukti penerimaan |
|---|---|---|
| CAD-01 | Sketsa manusia: snap grid/endpoint, pilih & seret handle garis/arc/Bézier, undo/redo, koordinat dan dimensi di layar, error lokasi yang jelas | Bentuk nontrivial digambar & diedit dengan mouse; undo/redo deterministik, volume OCC cocok analitik; input patah ditolak |
| CAD-02 | Solver constraint 2D: coincident, horizontal/vertical, parallel, perpendicular, tangent, equal, length/radius/angle, DOF, conflict diagnostics | Constraint berkonvergensi dalam toleransi; under/fully/over-constrained dibedakan; test regresi dan invalidasi |
| CAD-03 | Multi-loop, trim/extend, offset, mirror, construction lines, spline, drag/dimensi lubang | Profil multi-loop valid, trim mempertahankan topologi; solid eksak dan geometri invalid ditandai |
| CAD-04 | Plane pada muka, sketch on face, extrude join/cut/new body, selection dan tree, direct preview | Buat bracket, flange dan reducer dari langkah-langkah GUI; boolean valid, tidak mengubah revisi gagal |
| CAD-05 | Sweep/loft arbitrary section, revolve, shell, draft, fillet/chamfer, patterns, assembly, STEP | Volume analitik untuk kasus acuan, STEP roundtrip, update feature graph dan pemetaan referensi yang ambigu ditolak |
| MESH-01 | Fluid domain/cavity, geometry repair dan pemetaan muka; nama zone/interface persisten | Domain tertutup, normal konsisten, grup inlet/outlet/wall eksplisit, interface cocok |
| MESH-02 | Global/local sizing pada edge/face/region, gradation, refinement, quality maps/histograms, boundary layers/prism jika mesher mendukung | Verifikasi ukuran, jumlah sel, Jacobian/quality metrics, boundary tags, konservasi antarzona; gagal meshing tidak menghapus mesh lama |
| MESH-03 | Remesh multizona, tiga grid dan GCI independen untuk kasus acuan, budget RAM/disk | Sifat fisika dan mapping sama; konvergensi grid dilaporkan dengan batas validitas metode |
| FLOW-01 | Guided setup satuan, material, BC, initial condition, validasi under/overconstraint dan kompatibilitas model | Konfigurasi salah ditolak dengan arahan; case roundtrip tidak menghilangkan parameter yang tidak diedit |
| FLOW-02 | Solver run control, residual live, continuity/energy ledger, telemetry, timeout, native-supported restart | Channel, cavity, conduction & CHT acuan; toleransi numerik ditetapkan SEBELUM uji, hasil gagal ditandai diagnostik |
| FLOW-03 | Audit capability native: steady/transient, energy/RANS, scalar, VOF, porous, MRF, dispersed; integrasi fitur hanya sesuai schema versi solver | Kasus acuan tiap model; dukungan GUI/advanced-only/tidak diverifikasi dipisahkan |
| POST-01 | Reader partitioned data, bounded LOD besar dan polyhedron jika decoder tervalidasi, range global, ghost filtering | Hitung sel asli, nilai extrema dan probe cocok native; LOD hanya rendering, tidak mengubah solver/hasil numerik |
| POST-02 | Slice, contour, iso-surface, streamline, glyph, probe, integrasi permukaan, transient, ekspor dan comparison | Nilai probe/integrasi cocok acuan; video menunjukkan snapshot sesungguhnya; diagnostic watermark selalu ada saat cek gagal |
| UX-01 | Navigasi proyek, tree + breadcrumb, command search, shortcut, tooltip 'Kenapa?', bahasa ID/EN, bantuan kontekstual | Rute pemula → CAD → mesh → BC → solve → post selesai tanpa membaca kode; setiap kontrol disabled menyebut tindakan berikut |
| UX-02 | Autosave draft, history, recovery, invalidasi downstream, contoh berjenjang, report template | Tutup paksa saat kerja; data valid lama tetap aman; proyek lintas versi dapat dibuka atau dipulihkan |
| PERF-01 | Profil low-spec, lazy worker, mesh budgets, adaptive viewport, cache/cleanup | Catat cold start, peak RSS, disk, CPU, FPS dan latensi dari suite kasus yang sama; tetapkan baseline dahulu |
| INSTALL-01 | Portable offline complete; app-specific icon, preflight, signed/hash-pinned deps, update rollback, migration | Instalasi bersih Linux dan Windows x64 aktual bila platform tersedia; tidak ada unduhan tambahan saat offline; tes update/corrupt file/uninstall tanpa menghapus proyek |
| MCP-01 | API workflow lengkap sesuai kemampuan teruji, safe scope, parameter checks, revision guard, audit log | Tool native/UI menghasilkan metadata dan geometri yang sama, stale writes ditolak, tidak ada arbitrary shell |
| QA-01 | 20 persona, adversarial error paths, reproducible test fixture dan benchmark artefact, docs batas dukungan | Tes regresi wajib lulus, tidak ada P0/P1 terbuka, bukti platform dinyatakan tepat, hasil tidak diklaim '100% akurat' |

## Matriks QA: 20 persona fiktif, bukan manusia sebenarnya
Skenario wajib berkembang; tidak cukup mengulang skor lama.
1. Mahasiswa baru: tutorial pertama tanpa tahu CFD.
2. Pemula terburu-buru: Solve sebelum setup, memahami tindakan berikut.
3. Desainer amatir: profil terbuka, trim dan penutupan.
4. Visual learner: gambar dengan mouse, drag titik/lubang.
5. Eksploratif: self-intersection, constraint konflik, rollback.
6. Teknik mesin: loft/transisi/pattern kompleks.
7. Teknisi CAD: revisi dimensi berulang, dependency timeline.
8. Penggambar baru: cut/fillet gagal, lokasi penyebab.
9. Laptop kentang: budget mesh, viewport, peak RSS dan latency.
10. Pengguna baru offline: install lengkap, app icon, update.
11. CAD eksternal: STEP, repair, boundary mapping.
12. Teknik kimia: HX multizona, remesh dan interface.
13. Pengguna sembrono: iterasi minim, diagnosis tanpa klaim valid.
14. Analis: partisi, ghost, mesh besar, LOD, probe.
15. Dosen skeptis: toleransi, neraca, keterbatasan.
16. Pengguna iteratif: ubah BC/material setelah solve, status obsolete.
17. Peneliti: arsip hasil, run metadata, replay dan komparasi.
18. Bilingual: ID/EN, keyboard, tab order.
19. Engineer yang sering multitask: cancel, reopen, recovery, project isolation.
20. Analis post: probe titik/garis, transient dan ekspor.

Setiap scenario menyimpan tugas, langkah, expected, observed, PASS/FAIL/BLOCKED, durasi, komentar simulasi berdasarkan temuan, severity, fix, dan retest. Pisahkan penilaian heuristik dari temuan pengguna sungguhan. Capture screenshot bila UX berubah. Uji negatif dan interaksi langsung, bukan sekadar cek tombol ada.

## Siklus sprint dan quality gate
1. Pilih satu vertical slice dengan kriteria penerimaan dan reproduksi bug. P0: data hilang/hasil menyesatkan; P1: workflow inti buntu; P2: friksi/fitur penting; P3: kosmetik. P0/P1 pertama, lalu CAD dan rotasi modul.
2. Implementasi kecil, kode terpisah, test sebelum rilis. Feature flag bila belum siap; jangan tampilkan kontrol palsu.
3. Uji native + GUI pada cloud yang terpasang; uji kasus normal/invalid, dependency, rollback, ulang persona terdampak. Jalankan suite lengkap pada milestone; lakukan clean-room install pada perubahan packaging.
4. Benchmark terhadap baseline; catat versi solver/mesh/units/platform, toleransi dan known limitations. Gate kandidat rilis: 100% skenario **wajib yang terdefinisi** lulus, zero P0/P1, tidak ada regresi yang tidak dijelaskan, data numerik tervalidasi sesuai toleransi, installer terbukti pada platform yang diklaim.
5. Simpan commit lokal, artefak source, checklist, hash, bukti GUI/native dan changelog. Source-only update bila dependency sama, paket lengkap hanya ketika material berubah. Jangan publikasi tanpa izin spesifik/ulasan lisensi.
6. Kerjakan sprint berikutnya sampai Joseph meminta berhenti, sesuai kesempatan eksekusi. Hindari dua proses penyuntingan bersamaan. Jadwal sprint setengah jam tidak menjamin compute tanpa jeda.

## Target immediate
CAD-01: direct editing sketch curves, keyboard history dan validasi lokal. Selanjutnya CAD-02/03/04 secara bertahap; selipkan MESH-01/02, POST-01 dan UX-01 saat blocker ditemukan. Jangan dianggap selesai sampai hasil aktual tercatat.

**Inventaris native:** [FOEHNCRAFT-CAPABILITY-AUDIT.md](FOEHNCRAFT-CAPABILITY-AUDIT.md), 61 tool IDs dalam 23 kelompok. Status awal konservatif; perintah tool bukan selalu fitur GUI terpisah.
