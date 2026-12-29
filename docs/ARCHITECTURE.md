# Architecture

```
Kamera (RTSP/video) ─> deteksi ─> hazard ─> bobot L × S ─> database ─> dashboard
     │                                          │
izin berlaku?                              mode live saja: alert ke Foreman
```

Prinsip yang perlu dijaga saat kode dikembangkan:

1. Kamera membantu pengawas. Keputusan tetap di Foreman dan QHSE.
2. Angka dan alert dihitung dengan rumus. Model hanya mengusulkan score atau menandai gambar.
3. Data yang tidak wajar dikembalikan ke pengisi, tidak diperbaiki diam-diam.
4. Semua batas ada di `configs/*.yaml`, tidak ditulis di kode.
5. Nilai yang belum ada ditampilkan kosong, tidak ditebak.

## Project structure

| File | Tugas |
|---|---|
| `core/db.py` | Koneksi database, tabel unit dan alert |
| `qhse/tables.py` | Tabel QHSE |
| `qhse/routes.py` | API QHSE |
| `qhse/commands.py` | Perintah `pbmm` tambahan |
| `core/alerts.py` | Buat, selesaikan, dan kirim alert. Alert yang sama tidak dibuat dua kali |
| `core/runner.py` | Jalankan semua aturan |
| `qhse/detect.py` | Pembungkus YOLO dan RF-DETR |
| `qhse/hazards.py` | Ubah deteksi menjadi hazard, zona, dan shift |
| `qhse/pipeline.py` | Izin kamera, bobot L × S, mode shadow dan live, hapus gambar lama |
| `qhse/recommend.py` | Tindakan dengan nomor dokumen, atau eskalasi ke HSE |
| `qhse/job_risk.py` | Peluang hazard per pekerjaan, dari kamera dan data insiden |
| `qhse/dataset.py`, `train.py`, `evaluate.py` | Siapkan data, latih, dan nilai model |
| `core/units.py` | Format kode unit dan import daftar unit |
| `core/modules.py` | Temukan modul yang terpasang |
| `api/app.py` | API bersama |
| `api/static/` | Dashboard khusus sistem ini, lihat [USER_INTERFACE.md](USER_INTERFACE.md) |

## User roles

| Role | Akses utama |
|---|---|
| foreman | Cek hazard, lihat gambar kamera, catat pekerjaan |
| spv | Lihat semua dashboard |
| qhse | Cek hazard, lihat gambar kamera, catat pekerjaan dan insiden |
| sistem | Kirim data otomatis dari integrasi |
| admin | Semua |

Dokumentasi API otomatis tersedia di `/docs` kalau aplikasi dijalankan dengan `PBMM_DEV=1`. Di server halaman itu ditutup.

API key cukup untuk pilot. Sebelum dipakai semua unit, ganti `api/auth.py` dengan login perusahaan (misalnya Microsoft Entra ID).
Semua pemeriksaan role lewat file tersebut, jadi bagian lain tidak perlu diubah.

## Database migration

Tabel dibuat otomatis saat pertama kali jalan, tetapi kolom baru tidak ditambahkan otomatis.
Pasang Alembic sebelum mengubah tabel di server yang sudah berisi data.

## Hubungan dengan dua sistem lain

Sistem maintenance dan korosi berdiri sendiri, dengan database dan server masing-masing. Sistem ini tidak membutuhkan data dari keduanya, karena hazard dicatat per kamera dan area, bukan per unit.

Ketiga sistem memakai nama paket Python `pbmm` dan perintah `pbmm`. Pasang di virtual environment atau container yang berbeda.

Kalau nanti ingin digabung, salin dari repository lain ke sini: folder modulnya di `src/pbmm/`, isi `configs/` dan `data/templates/`, serta test-nya. Tambahkan juga dependency-nya di `pyproject.toml`. API modul yang terpasang dikenali otomatis. Dashboard tidak ikut tergabung, karena setiap sistem punya antarmuka sendiri. Data di database lama perlu dipindahkan sendiri.
