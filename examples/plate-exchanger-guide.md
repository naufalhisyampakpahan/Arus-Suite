# Plate & frame | Counterflow passage pair
## Panduan praktikum CFD / CFD laboratory case

**Model ini adalah satu pasangan saluran representatif penukar kalor tipe pelat-dan-rangka, bukan seluruh unit industri.** Dua saluran air mengalir berlawanan arah dan terpisah oleh pelat stainless steel yang diselesaikan sebagai zona padat. Pelat datar, tidak ada corrugation, gasket, port manifold, bypass, fouling, kontak antar pelat, atau kerugian minor; tidak boleh dipakai untuk rating atau desain industri tanpa validasi. Output adalah FoehnCraft asli, bukan animasi buatan.

### Geometri dan kondisi batas

| Parameter | Nilai |
|---|---:|
| Panjang aktif (x) | 200 mm |
| Lebar aktif (z) | 50 mm |
| Celah panas / dingin | masing-masing 3 mm |
| Pelat padat | 1 mm; area perpindahan 0,01 m² |
| Material air (properti konstan) | 998,2 kg/m³; μ 0,001 Pa·s; Cp 4.180 J/(kg·K); k 0,6 W/(m·K) |
| Pelat stainless generik (konstan) | 8.000 kg/m³; Cp 500 J/(kg·K); k 16 W/(m·K) |
| Inlet panas (xmin) | 340 K; 0,015 m/s |
| Outlet panas (xmax) | 0 Pa gauge |
| Inlet dingin (cold_inlet, xmax) | 300 K; 0,015 m/s |
| Outlet dingin (cold_outlet, xmin) | 0 Pa gauge |
| Dinding luar dan ujung pelat | no-slip, adiabatik |
| Interfaces fluida–padat | konduksi konjugat, resistansi kontak 0 |
| Native solver | SIMPLEC, steady, laminar, energy constant density |
| Diameter hidraulik per saluran | 2wh/(w+h) = 5,66 mm |
| Reynolds (estimasi inlet) | 84,8; laminar |

Aliran panas berjalan +x pada y=0…3 mm; pelat y=3…4 mm; aliran dingin −x pada y=4…7 mm. Konvensi native mengagregasikan dua saluran terpisah dalam ledger region fluid; neraca masing-masing saluran disusun dari **empat port masing-masing**. Tidak menggunakan total fluks antarmuka agregat sebagai duty exchanger (aliran masuk dan keluar pelat saling menghapus).

### Cara pakai

1. Workbench → Proyek baru → **Plate & frame: pasangan aliran berlawanan**.
2. Buka Mesh → Cek/buat pratinjau. Tiga zona; 5.600 sel (4.800 sel aliran + 800 padat). Periksa kualitas.
3. Buka Flow → Batas/Panas dan CHT; periksa keempat port dan material. Tekan Periksa lalu Hitung.
4. Buka Post → Suhu (K), potongan z, posisi tengah; pilihan zona dan tekanan juga tersedia. Karena pelat tipis secara fisik, gunakan rotasi/zoom atau gambar potongan beraspek diperbesar.
5. Laporan → **Plate & frame · Counterflow**. Unduh CSV kinerja atau laporan HTML; Ekspor paket ZIP untuk replikasi kasus.
   File plate-exchanger.step berisi tiga volume CAD sesuai dimensi (mm). Untuk studi CFD terverifikasi, gunakan template hexahedral di atas; impor STEP memerlukan pemetaan muka, material zona, dan kondisi batas baru.
6. Studi sensitivitas mandiri: salin TOML; ubah jumlah sel dan tiga segmen y secara serentak sesuai tabel di bawah. Jangan mengubah BC/properti. Jangan mengubah geometri ketika membandingkan grid.

### Hasil numerik native (Linux, FoehnCraft v2.3.0)

| Grid | Sel total / fluida | Iterasi | T hot,out (K) | T cold,out (K) | Q (W) | Δp hot (Pa) |
|---|---:|---:|---:|---:|---:|---:|
| 20×7×5 (3/1/3) | 700 / 600 | 37 | 329,7353 | 310,2647 | 97,5462 | 3,3319 |
| 40×14×10 (6/2/6) | 5.600 / 4.800 | 48 | 329,7587 | 310,2413 | 97,0453 | 3,9168 |
| 80×28×20 (12/4/12) | 44.800 / 38.400 | 124 | 329,8133 | 310,1867 | 96,1961 | 4,1276 |

Semua mencapai konvergensi native. Base ke fine: Q berubah ~0,88%, Δp berubah ~5,38%; **mesh independence belum diklaim**. Gunakan fine jika memori memungkinkan; studi lebih rapat diperlukan jika pressure drop kritis. Native base 46,3 MB perkiraan solver, bukan RAM aplikasi total.

- Massa inlet per stream: 0,00224595 kg/s; selisih relatif masing-masing < 1e-9.
- Duty total sisi panas: 97,045306 W; sisi dingin: 97,045306 W. Selisih relatif ≈ 2,55e−11. Termasuk konduksi bersih pada port, berdasarkan ledger entalpi native, bukan kalkulasi animasi.
- Konsistensi sederhana: m·Cp·ΔT = 96,1461 W (sekitar 0,93% di bawah duty pada ledger native; definisi entalpi native tidak identik dengan pendekatan Cp konstan). Jangan menyamakan mixed-mean T dengan entalpi penuh tanpa mencatat definisi solver.
- LMTD = 29,7587 K. U tampak = Q/(A·LMTD) = 326,1 W/(m²·K); efektivitas = Q/[Cmin(Th,in−Tc,in)] = 25,84%. Konvensi ini hanya cocok dengan model dan area di atas.
- Δp di kedua saluran ≈ 3,917 Pa (tekanan area-mean, bukan total pressure loss).
- Lakukan uji sensitivitas properti air dan mesh serta bandingkan korelasi/eksperimen sebelum menerapkan pada peralatan nyata.

Source: case included in this repository and native numerical outputs. Constants are declared demo assumptions, not manufacturer data. FoehnCraft MIT notices included in THIRD_PARTY.
