# Checklist audit manusia — Arus Suite 2.50
Checklist ini sengaja disediakan untuk menguji keterbatasan yang tidak dapat dipastikan dari Linux cloud. Gunakan proyek latihan baru/salinan proyek, bukan satu-satunya salinan data penting.

| No. | Tindakan | Kriteria lulus | Hasil Windows |
|---:|---|---|---|
| 1 | Tunggu engine idle; ekstrak updater; jalankan Apply-Update.cmd | Identitas versi, verifikasi dan backup muncul; tidak ada download Python/CAD/solver lagi | ☐ |
| 2 | Buka shortcut Arus dari desktop | Logo Arus; Workbench membuka; versi 2.50 pada tag; tidak ada dialog dependency hilang | ☐ |
| 3 | Buka kembali salah satu proyek lama (tanpa mengubah input) | CAD/mesh/run lama yang kompatibel dapat dibuka; hasil usang diberi status tidak valid | ☐ |
| 4 | Buat proyek latihan kotak 100 × 80 × 50 mm | Solid 3D muncul, dapat putar/zoom; input = mm; proyek lama tidak berubah | ☐ |
| 5 | Gunakan pemetaan batas lanjutan | Checkbox volume fluida dan checklist; pada awalnya Lanjut terkunci dengan alasan konkret | ☐ |
| 6 | Tetapkan inlet, outlet, wall; jika perlu grup khusus | Nama muka nyata, warna sesuai, syarat lengkap, Lanjut menjadi aktif | ☐ |
| 7 | Coba CAD Pola Cincin tanpa solid valid atau parameter yang menyebabkan tumpang tindih, pada proyek latihan | Tombol terkunci dengan penyebab yang tepat; model sebelumnya tidak hilang | ☐ |
| 8 | Generate mesh contoh 10 mm, kualitas Ringan | Mesh asli muncul; jumlah dan audit sel tersedia; tampilkan kualitas buruk jika ada | ☐ |
| 9 | Atur Flow: gunakan saran jenis, masukkan nilai; kosongkan nilai yang diperlukan atau isi densitas 0 sebelum memperbaiki | Tidak boleh disimpan sampai benar; satuan dan alasan jelas; saran jenis tidak menimpa pilihan manual | ☐ |
| 10 | Simpan setup, Lanjut ke Solver, jalankan perhitungan contoh | Tidak ada modal konfirmasi penghalang; solver benar-benar memulai dan monitor memperbarui | ☐ |
| 11 | Post: cek visualisasi, besaran, neraca, CSV, ekspor | Native result terbaca; warning/diagnostic tetap tampil; tidak membuat nilai palsu | ☐ |
| 12 | Coba satu proyek partisi yang sebelumnya gagal ditampilkan (jika masih ada) | Hasil yang didukung ditampilkan dengan identitas partisi/field, atau alasan spesifik dan log jika format tidak didukung | ☐ |
| 13 | Simpan, tutup engine idle, buka lagi | Proyek tersimpan, hasil yang cocok tetap dapat diakses | ☐ |
| 14 | Uji sambil melihat Task Manager selama CAD/mesh/solve | Catat CPU, RAM, waktu respons dan jumlah sel; bukan sekadar klaim lancar | ☐ |

**Jika gagal:** catat nomor checklist, langkah sebelum gagal, pesan atau screenshot, versi, dan bila ada log native. Jangan menghapus proyek atau memaksa operasi. Laporan ini belum diisi karena Windows fisik tidak diuji pada sprint cloud.

**Uji lanjut:** model kompleks dengan sketch dan fitur, assembly (bila tersedia), mesh kandidat, study independensi mesh, transient/thermal, dan validasi data eksperimen. Skor lulus checklist awal tidak menggantikan validasi ilmiah.
