# API

Kirim kunci akses di header `X-API-Key`. Peran `admin` boleh memakai semua endpoint. Skema lengkapnya ada di `/docs` kalau aplikasi dijalankan dengan `PBMM_DEV=1`.

```bash
curl -H "X-API-Key: $KUNCI" http://localhost:8003/api/alerts
```

| Metode | Alamat | Isi | Peran |
|---|---|---|---|
| GET | `/api/health` | Cek aplikasi hidup | terbuka |
| GET | `/api/me` | Nama dan peran pemilik kunci | semua yang masuk |
| GET | `/api/units` | Daftar unit aktif | semua yang masuk |
| GET | `/api/alerts` | Daftar alert | semua yang masuk |
| POST | `/api/alerts/{alert_id}` | Tindak lanjuti atau tutup alert | mekanik, foreman, planner, spv, qhse |
| POST | `/api/rules/run` | Hitung ulang alert | planner, spv, sistem |
| GET | `/api/qhse/events` | Daftar hazard | qhse, foreman, spv |
| POST | `/api/qhse/events/{event_id}/verify` | Nyatakan benar atau salah deteksi | qhse, foreman |
| GET | `/api/qhse/setup` | Aturan dan kamera, tanpa alamat kamera | qhse, foreman, spv |
| GET | `/api/qhse/summary` | Rekap per shift | qhse, foreman, spv |
| GET | `/api/qhse/job-risk` | Peluang hazard per pekerjaan | qhse, foreman, spv |
| POST | `/api/qhse/jobs` | Catat pekerjaan | qhse, foreman |
| POST | `/api/qhse/incidents` | Catat insiden atau near miss | qhse |
| GET | `/api/images/hazard/{row_id}` | Gambar hazard | qhse, foreman, spv |

| Kode | Arti |
|---|---|
| 401 | Kunci tidak ada atau salah |
| 403 | Peran tidak boleh memakai endpoint ini |
| 404 | Data tidak ditemukan |
| 422 | Isian tidak valid |
