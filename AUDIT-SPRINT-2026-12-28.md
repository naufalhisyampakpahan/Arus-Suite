# Arus Suite — Rekap sprint pengembangan 27–28 Desember 2026
**Target final: 2.50 Guided QA Preview (privat).** Baseline publik: 2.8. Tujuan sprint: meningkatkan kemampuan CAD, kontrol mesh, integrasi FoehnCraft, inspeksi hasil, serta kemudahan pengguna. Perubahan dibuat dan diuji pada komputer cloud Linux, dengan solver FoehnCraft 2.3.0 asli, CAD kernel dan mesher asli. Tidak ada hasil solver tiruan.

## Apa yang meningkat sejak 2.8?
| Modul | Peningkatan teruji pada cakupan tertentu |
|---|---|
| CAD | Pemilihan tepi STEP asli, kurva dan profil dalam, pola radial/grid, loft lingkaran/elips/persegi multistation, sweep pipa dengan radius dan dinding, fillet/chamfer, geser/rotasi/cermin, shell dan rongga, revisi parametrik, batas CAD bernama, pemetaan muka pada model asli tanpa perubahan STEP. |
| Mesh | Multizona tetrahedral, refinement muka dan volume, pengaturan grading terstruktur per segmen, banding kandidat, evaluasi hotspot sel berdasarkan threshold asli, nama grup fisik independen dan audit kualitas. |
| Flow | Definisi kondisi fisik independen per batas, preview input dan biaya, data properti IF97, audit skema native, migrasi schema, laboratorium verifikasi Poisson/scalar, CPU benchmark dan batas memori. |
| Post | Medan native, panah kecepatan asli, datum geometri, audit y+/geser dinding, hasil per bagian, perbandingan run, ekspor HDF5/CSV/JSONL, neraca konservasi dan penanda hasil diagnostik. |
| UX | Tampilan Arus bertema modul, petunjuk langkah, tombol terkunci dengan alasan, checklist CAD, saran tipe batas eksplisit, nilai fisik harus diisi, penyimpanan setup pertama tanpa modal yang menghalangi, alur lanjut ke solver. |
| MCP | 74 alat Arus dengan guard dan cakupan fitur tersendiri. Ini berbeda dari 61 ID alat native FoehnCraft. |

Seluruh audit versi 2.9 sampai 2.50 disertakan pada source. Modul dan metode spesifik hanya dianggap teruji sesuai cakupan yang disebutkan, bukan semua parameter/model.

## Bukti kasus terintegrasi (contoh pendidikan)
Model kotak 100 × 80 × 50 mm, awalnya model CAD sederhana. Katalog muka yang asli mengizinkan grup `inlet_feed`, `inlet_recycle`, `outlet_product`, `wall`, dan `wall_hot`. Konfigurasi case udara contoh, dua inlet dengan kecepatan berbeda, mesh setempat 2.957 sel.

| Besaran | Hasil native |
|---|---:|
| Inlet feed, kg/s | −0,0002400000 |
| Inlet recycle, kg/s | −0,0001500000 |
| Outlet product, kg/s | +0,0003900000024 |
| Selisih laju massa absolut, kg/s | 2,396 × 10⁻¹² |
| Status | Konvergen pada kasus ini |

Perhitungan mengungkap peringatan kualitas (10 muka skewed, 19 sel buruk pada run browser 2.48) dan native melakukan perubahan skema yang tercatat di audit. **Konvergensi tidak sama dengan validasi fisik.** Jangan menyembunyikan peringatan kualitas, dan jangan menggunakan hasil untuk desain nyata tanpa verifikasi mesh dan validasi eksperimen.

## Metode audit
1. Pengujian unit dan integrasi Python dengan FoehnCraft, CAD dan Gmsh asli.
2. Browser Chromium asli, alur pengguna dengan data, pengaturan, aksi dan ekspor aktual; bukan screenshot mockup.
3. 20 persona fiktif dengan karakter/pengalaman berbeda dan komentar simulasi berdasarkan alur yang benar-benar dijalankan. Ini bukan wawancara atau uji terhadap 20 manusia.
4. Uji tanpa CAD worker, kompatibilitas input lama, guard terhadap data stale, sumber dan output asli.
5. Penginstalan dari source pada sistem Linux bersih, upgrade langsung dari public 2.8 tanpa reinstall dependensi; hash dan project lama diverifikasi.
6. Audit khusus tombol terkunci pada kelima modul, resolusi 1366×768 dan 1024×768. Hasil UI untuk alur baru tidak berarti semua kontrol pada semua keadaan telah diuji.

## Batas yang masih ada
- **CAD:** belum setara Fusion 360, khususnya general nonlinear geometric constraint solver, assembly/multi-body, dan modelling kompleks dengan seluruh fitur industri.
- **CFD:** belum setara ANSYS. Belum ada validasi eksperimen menyeluruh, general mesh independence, atau GPU/semua model khusus. Pada katalog FoehnCraft 2.3.0 asli: 61 ID di 23 kategori; W16 workflow ekuivalen teruji dalam cakupan, P23 parsial, N22 belum terverifikasi. Tidak boleh menganggap semua endpoint telah diimplementasikan atau semua kasus fisik valid.
- **Windows:** tidak tersedia uji fisik terbaru Windows pada sprint ini. Uji cloud adalah Linux/Chromium, bukan laptop pengguna. Performa aktual pada RAM/storage pengguna harus diuji langsung.
- **Distribusi:** Arus Suite 2.50 adalah kandidat privat, bukan rilis GitHub publik atau EXE baru. Kode utama publik tidak diubah dalam sprint ini.
- **Kalibrasi:** hasil angka dan benchmark merupakan contoh numerik/verification, bukan pengesahan perangkat rekayasa teknik.

## Cara memakai
Jika telah memasang paket Windows lengkap Arus Suite 1.2 Preview (atau update setelahnya), ekstrak compact updater, tunggu solver idle, klik Apply-Update.cmd. Updater memeriksa SHA-256, versi asal, dan menyimpan backup kode. Tidak perlu mengunduh dependensi ulang. Semua proyek tetap ada. Jika baru pertama memasang, gunakan paket 1.2 offline sebelumnya, lalu updater, atau jalankan instalasi source lengkap mengikuti BACA-DULU.txt. Source ZIP ini bukan installer offline EXE baru.

Jalankan Workbench → CAD → Mesh → Flow → Post. Mulai dari contoh saluran atau kotak sederhana. Pada laptop berspesifikasi terbatas gunakan kualitas Ringan, mesh kecil dan tutup modul yang tidak aktif. Gunakan tombol KENAPA? dan status kontrol jika fungsi belum tersedia.

## Prioritas setelah pengguna mengaudit
1. Audit Windows fisik, kinerja pada laptop pengguna, navigasi tanpa bantuan, dengan pengguna manusia.
2. CAD: assembly/multibody dan generic constraint solver dengan translasi input dan validasi geometry native yang terisolasi.
3. Perluas benchmark kasus industri umum; validasi ilmiah, konservasi serta independensi mesh. Prioritaskan kualitas dibanding jumlah tombol.
4. Perbarui matriks dukungan setiap fitur hanya setelah bukti tersedia; jangan memaksa klaim 100% atau mengubah GitHub sebelum izin.

## Hasil akhir 2.50 (terverifikasi)
| Pemeriksaan | Hasil |
|---|---:|
| Regresi checkout (unit/integrasi/native) | 190/190, 314,224 s |
| Regresi dari instalasi source Linux bersih | 190/190, 258,203 s |
| Seluruh skrip smoke Chromium lama pada 2.50 | 77/77 |
| Skenario 20 persona simulasi | 20/20 |
| MCP tanpa worker CAD | 2/2 |
| Baseline audit alasan tombol, 5 modul × 2 resolusi | 30 kontrol terkunci terlihat, 30 alasan spesifik |
| Instalasi source lengkap + launch aktual + shutdown | Lulus |
| Upgrade langsung 2.8 → 2.50 | 114 payload, 57 backup source, 20 file proyek asli terjaga |
| Buka ulang run lama + workflow native baru pada instalasi upgrade | Lulus |
| Workflow native pada instalasi baru, 1024×768 | Lulus |

Panduan pengguna terpisah (8 halaman) disertakan dengan tiga studi kasus, screenshot UI aktual, solusi, dan troubleshooting.

Angka 77/77 merupakan skrip UI yang diulang pada versi 2.50, bukan 77 manusia. Dua kesalahan harness pada putaran 2.49 (selector lama dan env tanpa CAD yang belum diaktifkan) sudah dikoreksi dan tidak berulang pada putaran 2.50. Regresi akhir mengandung skenario negatif yang secara sengaja menguji kegagalan dan diagnostics; "lulus" berarti sistem memberikan hasil/penolakan yang diharapkan.
