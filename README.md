# PBMM Computer Vision QHSE

**Kamera menandai hazard, manusia yang memutuskan.** Sistem ini mengenali pekerja tanpa APD atau di zona alat berat, memberi bobot risiko, dan menampilkan tindakan beserta rujukan JSA-nya.

[![ci](https://github.com/Ozaann0001/pbmm-computer-vision-qhse/actions/workflows/ci.yml/badge.svg)](https://github.com/Ozaann0001/pbmm-computer-vision-qhse/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776ab)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688)
![PostgreSQL 16](https://img.shields.io/badge/database-PostgreSQL%2016-4169e1)

![Pekerja tanpa helmet dan pekerja di zona alat berat ditandai, lalu matriks L x S memberi bobot 12](docs/gambar/kamera-ke-risiko.svg)

## Kenapa dibuat

Satu pengawas tidak bisa melihat semua area kerja sepanjang shift. Kamera membantu melihat, tetapi alert yang terlalu sering akan diabaikan. Karena itu setiap kejadian diberi bobot, dicek oleh Foreman atau QHSE, dan baru dikirim sebagai alert setelah matriks risikonya disetujui HSE.

## Fitur

| Fitur | Penjelasan |
|---|---|
| Deteksi APD dan zona bahaya | Mendukung RF-DETR dan YOLO. Hazard harus terlihat di beberapa frame sebelum dicatat |
| Bobot risiko L x S | Likelihood dihitung dari kejadian yang sudah diverifikasi, severity dari matriks HSE |
| Tindakan berdokumen | Setiap tindakan menyebut nomor dan butir JSA. Tanpa dokumen, jawabannya eskalasi ke HSE |
| Peluang hazard per pekerjaan | Beta-binomial dari catatan kamera dan data insiden, dengan rentang 80% |
| Privasi | Kamera tidak merekam tanpa izin yang berlaku. Identitas pekerja tidak disimpan, dan gambar dihapus setelah masa simpan |
| Mode shadow | Hazard dicatat tanpa mengirim alert, sampai HSE menyetujui matriks |

## Cara kerja

```mermaid
flowchart LR
  K[Kamera atau video] --> I{Izin berlaku?}
  I -- Tidak --> X[Tidak merekam]
  I -- Ya --> D[Deteksi pekerja dan APD]
  D --> H[Hazard dan zona]
  H --> L[Bobot L x S]
  L --> P[Ruang pantau]
  P --> V[QHSE atau Foreman mengecek]
  L -- Mode live --> A[Alert ke Foreman]
  V --> J[Peluang per pekerjaan]
```

## Tampilan

![Halaman Kamera](docs/gambar/kamera.png)

![Halaman Peluang per pekerjaan](docs/gambar/peluang.png)

Gambar diambil dari sistem yang masih kosong. Isi tiap halaman dijelaskan di [docs/ANTARMUKA.md](docs/ANTARMUKA.md).

## Mulai

Butuh Python 3.12 atau lebih baru.

```bash
git clone https://github.com/Ozaann0001/pbmm-computer-vision-qhse.git
cd pbmm-computer-vision-qhse
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest -q

pbmm init
PBMM_DEV=1 uvicorn pbmm.api.app:app --port 8003
```

Buka http://localhost:8003. Dashboard masih kosong sampai datanya dimuat.
`PBMM_DEV=1` membuka semua akses tanpa kunci, jadi pakai hanya di laptop developer.
Di PowerShell, jalankan `$env:PBMM_DEV=1` lebih dulu, lalu perintah `uvicorn` tanpa awalan itu.

### Memuat data asli

Repository ini tidak berisi data perusahaan. Data dan konfigurasi asli dikirim terpisah lewat paket serah terima internal.

1. Salin isi folder `03_Data_PBMM` dari paket ke folder `data`. Semua isinya selain `data/templates` diabaikan git.
2. Arahkan aplikasi ke konfigurasi asli: `export PBMM_CONFIGS=data/configs`.
3. Muat datanya:

```bash
pip install -e ".[rfdetr]"        # atau .[yolo], baca docs/LISENSI.md dulu
# Salin model ke models/, lalu isi izin dan source kamera di data/configs/qhse.yaml
pbmm camera CAM-01
```

## Jalankan di server

```bash
cp .env.example .env          # isi POSTGRES_PASSWORD, PBMM_API_KEYS, dan CONFIG_DIR=./data/configs
docker compose up -d --build
docker compose ps             # web harus healthy
```

Aplikasi hanya terbuka di `127.0.0.1:8003`. Pasang reverse proxy HTTPS di depannya. Backup dan restore ada di [docs/OPERASI.md](docs/OPERASI.md).

## Perintah

| Perintah | Kegunaan |
|---|---|
| `pbmm camera CAM-01` | Jalankan deteksi untuk satu kamera |
| `pbmm import pekerjaan file.csv` | Import catatan pekerjaan. Jenis lain: insiden |
| `pbmm purge` | Hapus gambar yang lewat masa simpan |
| `python -m pbmm.qhse.train --help` | Latih RF-DETR atau YOLO |
| `python -m pbmm.qhse.evaluate --help` | Nilai model per kelas |

## Status

| Bagian | Kondisi sekarang |
|---|---|
| Ruang pantau, izin kamera, matriks, dan rekap | Berjalan dengan file video |
| Model APD | Model awal dari foto publik, mAP50 0,68. Target usulan 0,80, jadi belum lolos |
| Matriks risiko dan shift | Masih contoh. Mode live ditolak sampai HSE mengisi persetujuan |
| Peluang per pekerjaan | Kode siap. Butuh minimal 10 pekerjaan tercatat |

## Dokumentasi

| Dokumen | Isi |
|---|---|
| [ARSITEKTUR](docs/ARSITEKTUR.md) | Arsitektur dan peta kode |
| [ANTARMUKA](docs/ANTARMUKA.md) | Isi dan pengguna tiap halaman |
| [API](docs/API.md) | Daftar endpoint dan peran yang boleh memakainya |
| [PELATIHAN_MODEL](docs/PELATIHAN_MODEL.md) | Latihan model dan peluang per pekerjaan |
| [PANDUAN_LABEL](docs/PANDUAN_LABEL.md) | Cara memberi label foto |
| [OPERASI](docs/OPERASI.md) | Operasi harian, backup, dan restore |
| [LISENSI](docs/LISENSI.md) | Lisensi kode dan komponen |

Cara ikut mengembangkan ada di [CONTRIBUTING.md](CONTRIBUTING.md), pelaporan celah keamanan di [SECURITY.md](SECURITY.md), dan riwayat perubahan di [CHANGELOG.md](CHANGELOG.md).

## Sistem terkait

Setiap sistem berdiri sendiri, dengan database dan dashboard sendiri.

- [PBMM Sistem Maintenance](https://github.com/Ozaann0001/pbmm-sistem-maintenance)
- [PBMM Pengendalian Korosi](https://github.com/Ozaann0001/pbmm-pengendalian-korosi)

## Lisensi

Belum ada lisensi terbuka untuk kode di repository ini. Kode boleh dibaca, tetapi pemakaian di luar perusahaan perlu izin pemiliknya. Komponen pihak ketiga mengikuti lisensinya masing-masing, lihat [docs/LISENSI.md](docs/LISENSI.md).
