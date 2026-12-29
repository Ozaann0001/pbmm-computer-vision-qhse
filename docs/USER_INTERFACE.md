# User interface

Dashboard ini dibuat sebagai ruang pantau. Gambar kamera menjadi bagian terbesar, latarnya gelap, dan keputusan bisa diambil dengan satu tombol. Zona di gambar dan alur alert mengikuti dokumentasi [Ultralytics](https://docs.ultralytics.com/solutions/), yaitu Region Counting, TrackZone, dan Security Alarm.

## Halaman

| Halaman | Dipakai oleh | Isi |
|---|---|---|
| Pantau | QHSE, Foreman | Antrean hazard, gambar, matriks L × S, dan tindakan dengan rujukan JSA. Tombol B untuk benar, S untuk salah deteksi, panah untuk pindah |
| Peluang per pekerjaan | QHSE, Foreman, SPV | Peluang kondisi tidak aman dan insiden tiap pekerjaan, dengan form catat pekerjaan dan insiden |
| Rekap shift | QHSE, SPV | Kepatuhan APD dan jumlah hazard per shift, tanpa nama pekerja |
| Riwayat | QHSE, SPV | Semua hazard dan hasil ceknya |
| Kamera | QHSE, IT | Izin, masa berlaku, dan zona bahaya setiap kamera |
| Alert Foreman | Foreman | Alert yang dikirim saat mode live |

![Halaman Kamera](images/camera.png)

## Aturan tampilan

- Mode shadow atau live selalu terlihat di atas layar.
- Alamat kamera tidak pernah dikirim ke browser, karena bisa berisi password.
- Oranye untuk hal yang sedang dipilih, merah untuk bobot risiko yang mencapai ambang.
- Huruf: Atkinson Hyperlegible, yang dibuat supaya huruf mirip mudah dibedakan.

## Mengubah tampilan

| File di `src/pbmm/api/static` | Isi |
|---|---|
| `index.html` | Kerangka halaman dan form masuk |
| `app.js` | Semua halaman. Daftarnya ada di `PAGES` |
| `style.css` | Warna dan tata letak. Warna utama ada di `:root` |
| `ui.js` | Akses API, format angka, dan dialog |

Tidak ada proses build. Simpan file, lalu muat ulang browser. Tombol yang tidak boleh dipakai suatu role disembunyikan atau dimatikan, dan server tetap memeriksa ulang perannya.
