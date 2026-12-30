# PRD: Computer Vision QHSE

## Masalah

Satu pengawas tidak bisa melihat semua area kerja sepanjang shift, dan alert yang terlalu sering akan diabaikan.

## Tujuan

Hazard terlihat lebih cepat, diberi bobot risiko, dan diputuskan oleh Foreman atau QHSE dengan rujukan JSA.

## Pengguna

| Peran | Kebutuhan utama |
|---|---|
| QHSE | Mengecek hazard, melihat rekap shift, dan menetapkan matriks risiko |
| Foreman | Mendatangi lokasi saat alert masuk |

## Fitur dan contoh

Nilai mengikuti konfigurasi contoh di repository, bukan nilai resmi HSE.

| Fitur | Input | Output yang benar |
|---|---|---|
| Hazard | Terlihat di 2 dari 5 frame | Belum dicatat, karena minimal 3 frame |
| Bobot risiko | Tanpa helmet, L 3 dan S 4 | Bobot 12, melewati batas alert 10 |
| Confidence | 0,59 dengan batas 0,60 | Masuk antrean cek gambar, bukan alert |
| Izin kamera | Izin kosong atau sudah habis | Kamera tidak merekam |
| Mode shadow | Hazard dengan bobot tinggi | Dicatat, alert tidak dikirim |
| Tindakan | Hazard tanpa dokumen JSA | Eskalasi ke HSE, tanpa saran karangan |

## Di luar cakupan

- Mengenali atau menilai orang tertentu. Data dihitung per shift.
- Menghentikan alat secara otomatis. Keputusan ada di Foreman.
- Mode live sebelum matriks disetujui pejabat HSE.

## Diterima kalau

- Semua test lolos dan setiap contoh di atas berlaku.
- HSE sudah menyetujui matriks dan izin perekaman.
- Model APD mencapai mAP50 minimal 0,80 pada foto lapangan. Target ini masih usulan.
