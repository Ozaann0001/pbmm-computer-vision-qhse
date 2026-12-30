# Model training

Model ini wajib ada supaya kamera bisa mendeteksi hazard.

## Komputer untuk latihan

GPU NVIDIA dengan memori 12 GB atau lebih (usulan), Linux atau Windows dengan WSL2, disk kosong 100 GB.
Pasang PyTorch sesuai versi CUDA dari [pytorch.org](https://pytorch.org/get-started/locally/), lalu:

```bash
pip install -c requirements.lock -e ".[rfdetr,dev]"      # ganti ke yolo hanya setelah lisensinya disetujui
python -c "import torch; print(torch.cuda.is_available())"     # harus True
```

Kalau memori GPU habis, kecilkan `--batch` menjadi setengahnya.

## Model deteksi pekerja dan APD

### Langkah

```bash
# Bagi foto berlabel. Foto dari hari dan lokasi yang sama tidak terpisah ke bagian berbeda.
python -m pbmm.qhse.dataset --manifest data/apd/manifest.csv --names person helmet no_helmet machine --out datasets/apd

# RF-DETR (disarankan)
python -m pbmm.qhse.train rfdetr --data datasets/apd/data.yaml --out models/ppe_pbmm.pth --epochs 60 --batch 4
python -m pbmm.qhse.evaluate --backend rfdetr --weights models/ppe_pbmm.pth --data datasets/apd/data.yaml \
    --data-source pbmm --out models/ppe_pbmm.report.json

# YOLO, hanya setelah lisensinya disetujui
python -m pbmm.qhse.train yolo --data datasets/apd/data.yaml --weights yolo11s.pt --out models/ppe_pbmm.pt
python -m pbmm.qhse.evaluate --weights models/ppe_pbmm.pt --data datasets/apd/data.yaml --data-source pbmm
```

Lalu isi `backend` dan `weights` di `configs/qhse.yaml`.

`lolos_decision_point_2` hanya bernilai true kalau mAP50 `person` dan `helmet` minimal 0,80 pada foto PBMM. Hasil dari foto publik tidak pernah dianggap lolos.

### Hasil model awal

YOLO11n, 698 foto latih, 100 validasi, dan 200 uji dari dataset publik Construction-PPE. 30 epoch, gambar 480 piksel, dilatih dengan CPU.
Sebagian foto di dataset ini adalah gambar buatan. Precision dan recall dihitung pada confidence 0,60.

| Kelas | Label uji | mAP50 | Precision | Recall |
|---|---|---|---|---|
| `goggles` | 139 | 0,94 | 0,98 | 0,77 |
| `Person` | 481 | 0,91 | 0,99 | 0,80 |
| `vest` | 340 | 0,86 | 0,99 | 0,74 |
| `forklift` | 73 | 0,79 | 0,84 | 0,70 |
| `gloves` | 381 | 0,74 | 0,97 | 0,62 |
| `helmet` | 294 | 0,72 | 0,97 | 0,62 |
| `boots` | 481 | 0,68 | 0,90 | 0,55 |
| `no_boots` | 178 | 0,63 | 0,98 | 0,54 |
| `no_vest` | 130 | 0,62 | 0,96 | 0,51 |
| `no_gloves` | 203 | 0,54 | 0,97 | 0,37 |
| `no_helmet` | 179 | 0,54 | 0,97 | 0,39 |
| `no_goggle` | 82 | 0,16 | 0,50 | 0,04 |
| Rata-rata | | 0,68 | | |

Hasil script ini dibandingkan dengan penilaian bawaan Ultralytics pada data yang sama: 0,680 dan 0,685.

Di foto lapangan dengan sudut lebar, sebagian pekerja masih terlewat karena ukurannya jauh lebih kecil daripada di dataset publik. Karena itu foto dari lokasi pemakaian wajib ikut dilatih, dan `image_size` 1280 lebih cocok untuk kamera dengan sudut lebar.

### Yang diperiksa sebelum model dipakai

1. mAP50 per kelas pada foto uji PBMM.
2. Hasil siang dan malam dipisah. Nilai rata-rata bisa menutupi hasil malam yang buruk.
3. Jumlah alert palsu per shift selama mode shadow.
4. Kejadian yang terlewat. Ambil 100 gambar acak tanpa deteksi, lalu QHSE mengeceknya.

### RF-DETR

Alur latihan, simpan, muat ulang, dan penilaian sudah dijalankan untuk satu epoch dengan 8 foto dan tanpa bobot awal.
Jadi kodenya jalan, tetapi akurasinya belum diketahui. Download bobot awal diblokir di tempat paket ini disusun, jadi komputer latihan butuh akses internet saat pertama kali.

## Peluang hazard per pekerjaan

`job_risk.py` menggabungkan catatan kamera dengan register insiden. Ini rumus statistik, jadi tidak perlu dilatih.

1. Foreman mencatat pekerjaan, kamera, dan jamnya di halaman Peluang per pekerjaan, atau lewat `pbmm import pekerjaan file.csv`.
2. QHSE mencatat insiden dan near miss, atau lewat `pbmm import insiden file.csv`. Nama pekerja tidak disimpan.
3. Peluang kondisi tidak aman = pekerjaan yang punya hazard terverifikasi dibagi semua pekerjaan yang terhitung, dengan rentang 80% (Beta-binomial).
4. Perkiraan peluang insiden = peluang kondisi tidak aman x seberapa sering kondisi tidak aman diikuti insiden di semua pekerjaan.

- Satuannya satu kali pekerjaan, karena satu pelanggaran yang lama bisa tercatat berkali-kali.
- Pekerjaan tidak dihitung kalau kamera tidak aktif atau hazardnya belum dicek. Keduanya tidak dianggap aman.
- Angka tampil setelah 10 pekerjaan (usulan). Insiden dicocokkan menurut pekerjaan dan tanggal, bukan jam.
- Daftar pekerjaan ada di `jobs` di `configs/qhse.yaml`.

## Latih ulang

Latih ulang kalau ada warna helmet, posisi kamera, atau area baru, atau kalau koreksi dari Foreman dan QHSE bertambah banyak.
Foto uji tidak boleh berubah saat membandingkan model lama dan baru. Pakai model baru hanya kalau hasilnya lebih baik di foto uji yang sama.
