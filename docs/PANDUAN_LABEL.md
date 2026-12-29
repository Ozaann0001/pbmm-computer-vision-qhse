# Panduan label foto

## APD dan pekerja

Alat: CVAT atau Label Studio di server perusahaan. Bentuk: kotak. Export: format YOLO.
Jangan mengunggah foto pekerja ke layanan label publik.

| Tahap | Kelas |
|---|---|
| Tahap 1 | `person`, `helmet`, `no_helmet`, `machine` |
| Tahap 2 | `gloves`, `no_gloves`, `boots`, `no_boots`, `goggles`, `no_goggle` |
| Tahap 3 | `mooring_rope` |

- Kotak `person` mencakup seluruh badan yang terlihat.
- Kotak `helmet` dan `no_helmet` hanya di kepala.
- Kalau kepala tidak terlihat, jangan menebak. Beri label `person` saja.
- Pekerja yang tingginya kurang dari 20 piksel tidak perlu diberi label. Catat sebagai batas jarak kamera.
- Ambil foto siang, malam, hujan, dan silau. Sertakan foto tanpa pekerja sekitar 10%.

Isi `manifest.csv` dengan kolom `image,label,group`. Isi group dengan tanggal dan lokasi, misalnya `2027-02-03_dek-A`.
Foto dari satu video harus berada di group yang sama.

## Foto uji

Pisahkan foto uji sejak awal dan jangan pernah dipakai untuk latihan. Kalau foto uji ikut dilatih, nilai mAP dan F1 akan terlihat tinggi padahal model belum tentu bagus.
