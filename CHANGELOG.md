# Changelog

## Unreleased

- Halaman Alert Foreman menampilkan umur alert dan mengurutkan yang paling lama di atas.
- "Hari ini" mengikuti lokasi kerja lewat `PBMM_UTC_OFFSET`. Sebelumnya isian tanggal hari ini ditolak sebelum jam 08.00 WITA.
- Di HP, menu bergeser ke halaman yang sedang dibuka.
- Rollback dan savepoint di SQLite sekarang bekerja penuh.
- Dokumen PRD dan SCHEMA. SCHEMA dibuat dari kode dan dicek oleh test.
- Test untuk nilai yang tepat di batas aturan.
- Nama file dokumentasi, heading, dan istilah developer memakai istilah standar, misalnya `ARCHITECTURE.md` dan API key.
- Kejadian disimpan sebelum alert dikirim, dan webhook yang mati dicoba lagi paling cepat setelah satu menit, tidak di setiap frame.
- Alert tidak lagi tercatat atau terkirim ganda saat beberapa proses menghitung ulang bersamaan di PostgreSQL.
- Pekerjaan rutin tetap berjalan setelah satu putaran gagal.
- Versi dependency dikunci di `requirements.lock`.

## 0.1.0, 29 Desember 2026

Versi pertama yang dibuka.

- Deteksi APD dan zona bahaya, bobot risiko, dan ruang pantau.
- Rujukan JSA untuk setiap tindakan, dengan eskalasi ke HSE kalau dokumennya tidak ada.
- Peluang hazard per pekerjaan.
- Data dan konfigurasi asli perusahaan dipisah dari repository.
