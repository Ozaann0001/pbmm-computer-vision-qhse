# License

Bagian ini ringkasan teknis, bukan nasihat hukum. Minta Legal memeriksa sebelum dipakai penuh.

| Komponen | Lisensi | Di paket ini | Catatan |
|---|---|---|---|
| Kode PBMM di repository ini | Belum ada lisensi terbuka | Ya | Boleh dibaca. Pemakaian lain perlu izin pemiliknya |
| [Ultralytics YOLO](https://github.com/ultralytics/ultralytics) | AGPL-3.0 atau Enterprise | Dipasang lewat pip | Menurut [halaman lisensinya](https://www.ultralytics.com/license), model hasil latihan dan pemakaian internal juga ikut aturan ini |
| [RF-DETR](https://roboflow.com/model-licenses/rf-detr) Nano sampai Large | Apache-2.0 | Dipasang lewat pip | Ukuran XL dan 2XL memakai lisensi lain |
| [Construction-Site-Safety-PPE-Detection](https://github.com/snehilsanyal/Construction-Site-Safety-PPE-Detection) | Tidak ada file lisensi | Hanya link | Jangan salin kode atau bobotnya tanpa izin pemilik |
| Dataset Construction-PPE (Ultralytics) | CC BY 4.0 | Tidak, hanya model hasil latihannya | Wajib menyebut sumber |
| Huruf Atkinson Hyperlegible | OFL 1.1 | Ya, di `api/static` | Teks lisensi ada di `FONT_LICENSE.txt` |

## Saran untuk model deteksi

Pakai RF-DETR Small untuk versi yang dipakai penuh. Kodenya sudah tersedia dan dataset-nya sama dengan YOLO.
Pakai YOLO hanya untuk pembanding, atau setelah perusahaan membeli Enterprise License atau Legal menyetujui kewajiban AGPL-3.0.

Paket `ultralytics` tidak dipasang otomatis. Paket itu hanya terpasang dengan `pip install -e ".[yolo]"`.

## Attribution

Ultralytics Construction-PPE Dataset, Ultralytics, CC BY 4.0. Dipakai untuk melatih `ppe_baseline.pt`. Gambar diperkecil ke 512 piksel dan pembagian datanya diubah.
