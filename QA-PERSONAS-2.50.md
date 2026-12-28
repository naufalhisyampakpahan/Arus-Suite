# Rekap 20 persona simulasi — Arus Suite 2.50

**Metode:** persona fiktif, komentar simulasi berdasarkan pengujian UI/solver aktual. Bukan responden manusia. 20/20 skenario lulus sesuai kriteria yang diuji. Rekomendasi bukan bukti bahwa seluruh kekurangan telah selesai.

## P01 — Rani (PASS)
**Latar belakang:** Mahasiswa baru, belum kenal CFD; mengikuti petunjuk
**Tujuan:** Mulai demo dengan panduan
**Observasi:** 6 tahap dijelaskan; latihan saluran baru benar-benar dibuat.
**Saran tindak lanjut:** Perlu latihan interaktif berjenjang dan istilah visual.

## P02 — Bayu (PASS)
**Latar belakang:** Pemula terburu-buru; langsung menekan Solve
**Tujuan:** Engine belum terpasang
**Observasi:** Tombol Solve terkunci dengan alasan engine belum ditemukan.
**Saran tindak lanjut:** Tawarkan satu jalur menuju pengaturan engine.

## P03 — Dhea (PASS)
**Latar belakang:** Desainer amatir; menggambar tanpa menutup
**Tujuan:** Extrude profil terbuka
**Observasi:** Profil terbuka tidak dapat diekstrusi; syaratnya terbaca.
**Saran tindak lanjut:** Sediakan indikator penutupan profil lebih jelas.

## P04 — Lukman (PASS)
**Latar belakang:** Visual learner; lebih suka mouse daripada koordinat
**Tujuan:** Sketsa dua loop
**Observasi:** Lingkaran dalam digambar lewat mouse; volume analitik cocok.
**Saran tindak lanjut:** Tambah handle lubang yang dapat diseret dan multi-loop polygon.

## P05 — Nisa (PASS)
**Latar belakang:** Eksploratif; mencoba titik silang
**Tujuan:** Profil menyilang
**Observasi:** Poligon menyilang tidak menghasilkan solid; extrude diblokir.
**Saran tindak lanjut:** Sorot segmen yang berpotongan, tidak hanya status.

## P06 — Rizal (PASS)
**Latar belakang:** Mahasiswa mekanik; pengetahuan CAD tingkat dasar
**Tujuan:** Loft transisi offset
**Observasi:** Loft persegi 2 bidang menghasilkan volume prismoidal tepat; navigasi orientasi bekerja.
**Saran tindak lanjut:** Tambah preview antara profil dan loft melingkar.

## P07 — Tio (PASS)
**Latar belakang:** Teknisi tooling; mengubah ukuran berulang
**Tujuan:** Pola lubang dan timeline
**Observasi:** Pola dan rebuild benar; satu titik sketsa muka yang belum selesai tersimpan, lalu pulih setelah reload.
**Saran tindak lanjut:** Dukung lebih banyak profil muka dan constraint dependency; draf per STEP sudah dapat dipulihkan.

## P08 — Wawan (PASS)
**Latar belakang:** Tukang gambar baru; salah angka koordinat
**Tujuan:** Potong di luar solid
**Observasi:** Potong di luar solid dan footprint ditolak; model dan draf tersimpan tetap aman, alasan terlihat.
**Saran tindak lanjut:** Sorot batas footprint yang melampaui muka secara langsung; draf gagal sudah dipertahankan.

## P09 — Sari (PASS)
**Latar belakang:** Laptop kentang; takut jumlah sel terlalu besar
**Tujuan:** Budget mesh
**Observasi:** Budget mesh kecil ditolak; 192 sel aktual dibuat. Skenario RAM 1 MiB memunculkan peringatan jelas sebelum solve.
**Saran tindak lanjut:** Tambahkan profil kapasitas perangkat terukur dan overhead viewer; estimasi native bukan total.

## P10 — Yusuf (PASS)
**Latar belakang:** Pengguna instalasi pertama; tidak tahu add-on
**Tujuan:** CAD dependency hilang
**Observasi:** Ketiadaan mesher dijelaskan, bukan tombol bisu.
**Saran tindak lanjut:** Paket offline harus menguji add-on otomatis.

## P11 — Amel (PASS)
**Latar belakang:** Pengguna CAD eksternal; mengira semua muka otomatis BC
**Tujuan:** Pemetaan batas hilang
**Observasi:** Model STEP hasil fitur meminta konfirmasi inlet/outlet/wall sebelum mesh.
**Saran tindak lanjut:** Wizard penamaan muka dan templat BC yang tidak menebak fisika.

## P12 — Fikri (PASS)
**Latar belakang:** Mahasiswa teknik kimia; heat exchanger
**Tujuan:** Refinement zona
**Observasi:** Refinement 5.600 → 44.800 sel, tanpa perubahan zona dan split asli.
**Saran tindak lanjut:** Remesh STEP multizona yang mempertahankan interface masih perlu.

## P13 — Bobby (PASS)
**Latar belakang:** Asal masukkan satu iterasi; ingin lihat hasil
**Tujuan:** Hasil gagal konvergen
**Observasi:** 1 iterasi gagal cek; Post tetap dapat dibuka untuk diagnosis, bukan hasil valid.
**Saran tindak lanjut:** Panduan residual dan neraca perlu contoh visual.

## P14 — Citra (PASS)
**Latar belakang:** Analis CFD; mesh lebih dari 65 ribu sel
**Tujuan:** Visualisasi multi-block asli
**Observasi:** Medan 2 partisi disatukan: 69120 sel unik; 1874 ghost dibuang.
**Saran tindak lanjut:** Batas viewer >250k dan polyhedral perlu jalur LOD yang aman.

## P15 — Maya (PASS)
**Latar belakang:** Dosen; skeptis atas klaim hasil
**Tujuan:** Watermark diagnostik laporan
**Observasi:** Laporan HTML dan tabel native sama-sama bertanda diagnostik; nilai asli dapat diperiksa tanpa klaim sukses.
**Saran tindak lanjut:** Sertakan tabel validasi dan ketidakpastian yang belum selesai.

## P16 — Adit (PASS)
**Latar belakang:** Sering mengganti parameter setelah solve
**Tujuan:** Hasil kedaluwarsa
**Observasi:** Perubahan fisika membatalkan tampilan run lama; tidak menyamarkan hasil usang.
**Saran tindak lanjut:** Tambah tombol buat run pembanding.

## P17 — Fahri (PASS)
**Latar belakang:** Peneliti; ingin reproduksi hasil lama
**Tujuan:** Riwayat hasil
**Observasi:** Run yang dipilih di riwayat menampilkan medan dan tabel native dari ID run lama yang sama.
**Saran tindak lanjut:** Tambahkan tag, cap versi dan catatan eksperimen.

## P18 — Elena (PASS)
**Latar belakang:** Pengguna bilingual; mengandalkan istilah Inggris
**Tujuan:** Lokalisasi bantuan dan ikon
**Observasi:** Bahasa Inggris dan ikon CAD sesuai; petunjuk tombol juga berubah.
**Saran tindak lanjut:** Periksa semua istilah bantuan, bukan hanya tombol utama.

## P19 — Andi (PASS)
**Latar belakang:** Perangkat RAM rendah; memilih tampilan sederhana
**Tujuan:** Viewport low mode
**Observasi:** Mode ringan dan surface berjalan. Estimasi memperlihatkan ketidakpastian dan contoh RAM aktual; hasil lama tidak berubah.
**Saran tindak lanjut:** Tetap ukur RAM/CPU Windows fisik; contoh cloud tidak digeneralisasi.

## P20 — Veri (PASS)
**Latar belakang:** Engineer kritis; mencoba koordinat di luar domain
**Tujuan:** Probe invalid
**Observasi:** Probe di luar geometri tidak mengarang nilai.
**Saran tindak lanjut:** Tampilkan koordinat dan unit langsung di overlay.
