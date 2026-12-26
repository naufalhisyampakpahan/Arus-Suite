# Arus Suite 1.2 Preview — audit iteratif
**Status:** prototipe sumber dan paket Windows x64 offline privat. Kernel FoehnCraft 2.3.0 tidak diubah. Bukan perangkat lunak industri tervalidasi atau rilis final.

## Temuan prioritas dari pengalaman pengguna
1. **Post tidak menampilkan hasil.** Screenshot pengguna menunjukkan “Viewer limitation: Partitioned results require consolidated VTU export.” Versi lama menolak flag ghost pada VTKHDF. Versi ini memanfaatkan reader bawaan upstream FoehnCraft v2.3.0 (MIT), dengan validasi array, konektivitas lokal/identitas global, batas memori, penghapusan duplicate ghost, dan rekonstruksi urutan sel. Uji nyata 69.120 sel, 2 partisi, 1.874 ghost dikeluarkan; pressure field, jumlah sel, slice dan probe diperiksa.
2. **Iterasi selesai tetapi native checks gagal.** Exit code 2 dengan result.json “failed-checks” dan medan asli sekarang dibuka sebagai DIAGNOSTIK, bukan solusi valid. Banner merah dan laporan HTML selalu menandai kegagalan. Hasil lama tidak ditampilkan untuk revisi kasus berbeda. Error lain tidak diubah menjadi keberhasilan.
3. **Tombol tidak bisa ditekan.** Menu “KENAPA?” menjelaskan kondisi yang melarang aksi. Pesan operasi CAD gagal menunjukkan kesalahan spesifik dan mempertahankan revisi terdahulu. Panduan pemula menjelaskan enam langkah dari Workbench sampai Post, dengan tombol latihan saluran baru.
4. **CAD terlalu sederhana.** Profil luar poligon/rectangle/circle mendukung hingga 16 lingkaran dalam yang menjadi lubang tembus; bidang XY/YZ/XZ, offset, dimensi presisi, loft dua persegi ber-offset, pola lubang rectangular, dan rebuild urutan fitur berbasis posisi melalui parameter yang diedit. OpenCascade membentuk solid asli, volume analitik diuji, dan Gmsh membuat mesh volume. Fillet/chamfer tetap menggunakan pemilihan tepi yang terverifikasi; replay otomatis untuk fitur edge-dependent sengaja dibatasi agar identitas topologi tidak salah.
5. **Installer tidak lengkap.** Paket Windows offline berisi CPython 3.12 x64, FoehnCraft 2.3.0, VTK, HDF5, CadQuery/OpenCascade, Gmsh, MCP, ikon modul dan shortcut. Tidak perlu instalasi paket terpisah. Install-Arus.cmd menjalankan tes native sebelum membuat shortcut; tidak membutuhkan administrator atau internet. Folder data preview terpisah dari Arus 1.0.

## Batasan yang masih jujur
- Constraint geometrik penuh (tangent, equal, coincident, parallel/perpendicular, DOF), sketch pada muka bebas, loft melingkar/sweep umum, assemblies, multiple solids, history yang dapat diedit untuk fillet/chamfer, dan otomatisasi ekstraksi domain fluida belum lengkap.
- Inflasi boundary layer, remesh CAD multizona langsung dan adaptive refinement belum ada. Refinement terstruktur multizona yang didukung diuji, tetapi bukan mesh independence.
- Consolidation VTKHDF untuk sel non-polyhedral sampai 250.000 sel unik, dengan batas raw data 160 MB. Polyhedral, jumlah sel yang lebih besar dan kasus bergerak kompleks memerlukan reader/LOD khusus atau alat post eksternal. Tidak ada perubahan discretization solver untuk mempercepat viewer.
- Detail pressure, velocities, conservation, properti dan kondisi batas tetap harus diverifikasi. Numerik konvergen tidak sama dengan validasi eksperimen.
- Paket Windows merupakan cross-stage dari wheel resmi; tes runtime pada Windows fisik belum dilakukan. Linux fresh install dan tes native adalah bukti cloud, bukan pengukuran performa laptop Joseph.
- Ikon setiap modul tersedia sebagai favicon/manifest dan shortcut Windows. Identitas taskbar jendela browser-app dapat tetap mengikuti browser; belum diverifikasi di Windows.
- Paket privat unsigned. Publikasi installer yang membundel dependensi CAD/Gmsh memerlukan peninjauan lisensi terlebih dahulu.

## Urutan audit lanjutan
A. Constraint sketch dan face-based coordinate system.
B. Editable parent/child graph, rollback, loft/sweep, domain extraction.
C. Near-wall mesh, multizone remesh, quality gates.
D. Native diagnostic/restore/restart dan kualitas Post, lalu benchmark RAM.
E. Ulangi 20 persona dan tes regresi setiap revisi yang menyentuh entry point pengguna; jangan mengaku lulus bila fitur tidak diuji.
