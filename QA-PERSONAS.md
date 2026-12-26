# Rekap QA 20 persona — Arus Suite 1.2

**Metode:** Semua persona di bawah fiktif. Komentar adalah simulasi sudut pandang berdasarkan interaksi UI dan solver yang benar-benar dijalankan di Chromium Linux cloud, bukan wawancara pengguna manusia. Setiap persona punya konteks, tugas, pemeriksaan terukur dan catatan lanjutan.

Putaran 1: **17/20** lulus. Tiga kegagalan diperbaiki dan retest terfokus **3/3** lulus.
Putaran 2 pada instalasi bersih: **20/20 lulus**. Seluruh 20 skenario diulang; bukan hanya tiga kegagalan. Selain itu 68/68 tes regresi Python/native lulus di instalasi yang sama.

## Temuan dan tindakan

- **P07**: timeline dapat dibuka saat worker CAD masih berjalan; tombol rebuild terkunci. Perbaikan: timeline menunggu state terminal dan menampilkan alasan saat proses aktif.
- **P08**: operasi cut di luar solid gagal, alasan teknis sebelumnya tersembunyi. Perbaikan: banner CAD menampilkan penyebab spesifik dan mempertahankan model lama.
- **P20**: default probe garis membingungkan pengguna yang mengira sedang mengambil titik. Perbaikan: mode titik sebagai default, penjelasan bidang terkunci dan sampel di luar domain, validasi koordinat.
- **P14**: reproduksi masalah nyata pengguna. VTKHDF 69.120 sel, 2 partisi, 1.874 ghost duplikat; konsolidasi dengan reader upstream dan topology checks memungkinkan slice/probe.

## Catatan setiap persona

### P01 — Rani (PASS → PASS)
Mahasiswa baru, belum kenal CFD; mengikuti petunjuk.
- Tugas: Mulai demo dengan panduan.
- Bukti aktual: 6 tahap dijelaskan; latihan saluran baru benar-benar dibuat..
- Komentar simulasi: “Sekarang aku tahu urutannya. Buat contoh saluran dulu lebih masuk akal daripada diminta menggambar dari nol.”
- Rekomendasi: Perlu latihan interaktif berjenjang dan istilah visual.

### P02 — Bayu (PASS → PASS)
Pemula terburu-buru; langsung menekan Solve.
- Tugas: Engine belum terpasang.
- Bukti aktual: Tombol Solve terkunci dengan alasan engine belum ditemukan..
- Komentar simulasi: “Kalau awalnya belum ada engine, seharusnya aku langsung tahu harus ke mana, bukan terus mengeklik Solve.”
- Rekomendasi: Tawarkan satu jalur menuju pengaturan engine.

### P03 — Dhea (PASS → PASS)
Desainer amatir; menggambar tanpa menutup.
- Tugas: Extrude profil terbuka.
- Bukti aktual: Profil terbuka tidak dapat diekstrusi; syaratnya terbaca..
- Komentar simulasi: “Bagus ada penjelasan profil belum tertutup; aku ingin garis yang belum tersambung kelihatan jelas.”
- Rekomendasi: Sediakan indikator penutupan profil lebih jelas.

### P04 — Lukman (PASS → PASS)
Visual learner; lebih suka mouse daripada koordinat.
- Tugas: Sketsa dua loop.
- Bukti aktual: Lingkaran dalam digambar lewat mouse; volume analitik cocok..
- Komentar simulasi: “Aku bisa langsung klik pusat dan radius lubang. Akan lebih enak kalau pegangan lubang bisa digeser.”
- Rekomendasi: Tambah handle lubang yang dapat diseret dan multi-loop polygon.

### P05 — Nisa (PASS → PASS)
Eksploratif; mencoba titik silang.
- Tugas: Profil menyilang.
- Bukti aktual: Poligon menyilang tidak menghasilkan solid; extrude diblokir..
- Komentar simulasi: “Kalau profil silang, jangan sampai model rusak. Tolong tandai garis yang salah, tidak hanya mengatakan tidak valid.”
- Rekomendasi: Sorot segmen yang berpotongan, tidak hanya status.

### P06 — Rizal (PASS → PASS)
Mahasiswa mekanik; pengetahuan CAD tingkat dasar.
- Tugas: Loft transisi offset.
- Bukti aktual: Loft persegi 2 bidang menghasilkan volume prismoidal tepat; navigasi orientasi bekerja..
- Komentar simulasi: “Transisi loft benar-benar terbentuk; aku ingin membandingkan dua profil secara serentak.”
- Rekomendasi: Tambah preview antara profil dan loft melingkar.

### P07 — Tio (FAIL → PASS)
Teknisi tooling; mengubah ukuran berulang.
- Tugas: Pola lubang dan timeline.
- Bukti aktual: Pola empat lubang dan rebuild tinggi berhasil; revisi awal tetap ada..
- Komentar simulasi: “Sebelumnya timeline terkunci sehabis bikin fitur. Sekarang aku bisa ubah tinggi dan empat lubang tetap ada.”
- Rekomendasi: Buat timeline visual di bawah viewport dan constraint dependency.

### P08 — Wawan (FAIL → PASS)
Tukang gambar baru; salah angka koordinat.
- Tugas: Potong di luar solid.
- Bukti aktual: Potong di luar model ditolak; model lama aman dan penyebab terlihat..
- Komentar simulasi: “Kalau alat potong di luar benda, sekarang jelas kenapa gagal dan gambar sebelumnya masih aman.”
- Rekomendasi: Kegagalan fitur harus terlihat di CAD tanpa membuka Flow.

### P09 — Sari (PASS → PASS)
Laptop kentang; takut jumlah sel terlalu besar.
- Tugas: Budget mesh.
- Bukti aktual: Budget terlalu kecil ditolak; 192 sel benar-benar dibuat setelah diperbaiki..
- Komentar simulasi: “Budget mesh membantu. Aku masih ingin perkiraan RAM aplikasi keseluruhan.”
- Rekomendasi: Tampilkan estimasi RAM keseluruhan, bukan hanya solver.

### P10 — Yusuf (PASS → PASS)
Pengguna instalasi pertama; tidak tahu add-on.
- Tugas: CAD dependency hilang.
- Bukti aktual: Ketiadaan mesher dijelaskan, bukan tombol bisu..
- Komentar simulasi: “Jangan menyuruhku mencari Gmsh sendiri. Pemeriksaan paket lengkap harus terjadi ketika installer dibuka.”
- Rekomendasi: Paket offline harus menguji add-on otomatis.

### P11 — Amel (PASS → PASS)
Pengguna CAD eksternal; mengira semua muka otomatis BC.
- Tugas: Pemetaan batas hilang.
- Bukti aktual: Model STEP hasil fitur meminta konfirmasi inlet/outlet/wall sebelum mesh..
- Komentar simulasi: “Aku sempat mengira semua muka otomatis inlet atau wall. Permintaan pemetaan dulu tepat.”
- Rekomendasi: Wizard penamaan muka dan templat BC yang tidak menebak fisika.

### P12 — Fikri (PASS → PASS)
Mahasiswa teknik kimia; heat exchanger.
- Tugas: Refinement zona.
- Bukti aktual: Refinement 5.600 → 44.800 sel, tanpa perubahan zona dan split asli..
- Komentar simulasi: “Aku dapat menaikkan refinement tanpa merusak zona penukar panas. Aku ingin remesh STEP multizona selanjutnya.”
- Rekomendasi: Remesh STEP multizona yang mempertahankan interface masih perlu.

### P13 — Bobby (PASS → PASS)
Asal masukkan satu iterasi; ingin lihat hasil.
- Tugas: Hasil gagal konvergen.
- Bukti aktual: 1 iterasi gagal cek; Post tetap dapat dibuka untuk diagnosis, bukan hasil valid..
- Komentar simulasi: “Aku sengaja hanya satu iterasi. Medannya tetap terlihat, tetapi jelas bukan hasil yang boleh langsung dipakai.”
- Rekomendasi: Panduan residual dan neraca perlu contoh visual.

### P14 — Citra (PASS → PASS)
Analis CFD; mesh lebih dari 65 ribu sel.
- Tugas: Visualisasi multi-block asli.
- Bukti aktual: Medan 2 partisi disatukan: 69120 sel unik; 1874 ghost dibuang..
- Komentar simulasi: “Partisi tidak lagi menghalangi visualisasi. Jumlah sel unik harus cocok dengan hasil native.”
- Rekomendasi: Batas viewer >250k dan polyhedral perlu jalur LOD yang aman.

### P15 — Maya (PASS → PASS)
Dosen; skeptis atas klaim hasil.
- Tugas: Watermark diagnostik laporan.
- Bukti aktual: Laporan HTML dapat diunduh dan tetap menyatakan cek gagal..
- Komentar simulasi: “Laporan hasil yang gagal diberi tanda. Ini lebih jujur daripada sekadar grafik berwarna.”
- Rekomendasi: Sertakan tabel validasi dan ketidakpastian yang belum selesai.

### P16 — Adit (PASS → PASS)
Sering mengganti parameter setelah solve.
- Tugas: Hasil kedaluwarsa.
- Bukti aktual: Perubahan fisika membatalkan tampilan run lama; tidak menyamarkan hasil usang..
- Komentar simulasi: “Setelah ubah densitas, tidak boleh menampilkan hasil lama seolah masih valid. Versi ini sudah membedakan.”
- Rekomendasi: Tambah tombol buat run pembanding.

### P17 — Fahri (PASS → PASS)
Peneliti; ingin reproduksi hasil lama.
- Tugas: Riwayat hasil.
- Bukti aktual: Riwayat run identik dapat dibuka kembali dan menampilkan medan asli..
- Komentar simulasi: “Riwayat run bisa dibuka kembali; tambahkan tag dan catatan supaya penelitian lebih mudah diulang.”
- Rekomendasi: Tambahkan tag, cap versi dan catatan eksperimen.

### P18 — Elena (PASS → PASS)
Pengguna bilingual; mengandalkan istilah Inggris.
- Tugas: Lokalisasi bantuan dan ikon.
- Bukti aktual: Bahasa Inggris dan ikon CAD sesuai; petunjuk tombol juga berubah..
- Komentar simulasi: “Bahasa Inggris harus konsisten sampai bantuan dan label. Ikon CAD kini sesuai modul.”
- Rekomendasi: Periksa semua istilah bantuan, bukan hanya tombol utama.

### P19 — Andi (PASS → PASS)
Perangkat RAM rendah; memilih tampilan sederhana.
- Tugas: Viewport low mode.
- Bukti aktual: Mode ringan dan surface berjalan; bukan pengukuran RAM laptop fisik..
- Komentar simulasi: “Aku lebih suka tampilan ringan. Mode ini berfungsi, tetapi jangan klaim hemat RAM tanpa benchmark Windows.”
- Rekomendasi: Ukur RAM/CPU pada Windows fisik secara terpisah.

### P20 — Veri (FAIL → PASS)
Engineer kritis; mencoba koordinat di luar domain.
- Tugas: Probe invalid.
- Bukti aktual: Probe di luar geometri tidak mengarang nilai..
- Komentar simulasi: “Aku tadinya mengira probe default titik, padahal garis. Sekarang titik menjadi default; di luar domain tidak diberi nilai palsu.”
- Rekomendasi: Tampilkan koordinat dan unit langsung di overlay.

## Batas hasil
20 persona adalah cakupan skenario yang diuji, bukan jaminan semua pengguna atau semua kombinasi CFD. Linux cloud bukan perangkat Windows fisik. Hasil numerik tidak disamakan dengan validasi eksperimen. Paket Windows lengkap harus lulus pemeriksaan runtime saat dibuka.