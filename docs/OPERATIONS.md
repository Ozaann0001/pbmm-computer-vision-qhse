# Operations

## Jadwal

Container `jobs` menghitung ulang alert dan menghapus gambar QHSE lama setiap jam. Tanpa Docker, jadwalkan `pbmm jobs`.

| Kapan | Siapa | Apa |
|---|---|---|
| Setiap shift | QHSE | Cek antrean hazard, tandai benar atau salah |
| Setiap bulan | IT | Uji restore backup, pasang security update |

## API key

Buat satu API key untuk satu orang, bukan satu API key per role. Nama pada API key tercatat saat hazard diverifikasi.
Untuk mencabut akses, hapus API key-nya dari `PBMM_API_KEYS` di `.env`, lalu jalankan `docker compose up -d`.

## Kamera

1. QHSE mengisi nomor izin dan masa berlaku di `configs/qhse.yaml`. Tanpa izin yang berlaku, kamera tidak merekam.
2. Isi alamat RTSP di `CAM_01_SOURCE` pada `.env`, ubah `source` menjadi `env:CAM_01_SOURCE`, simpan model di folder `models`, dan samakan `EXTRAS` di `docker-compose.yml` dengan `backend` di `configs/qhse.yaml`.
3. Jalankan `docker compose --profile kamera up -d --build`. Container kamera memakai database dan penyimpanan yang sama dengan web.
4. Kalau server punya GPU, buka komentar `gpus: all` di `docker-compose.yml`.
5. Tambah satu service seperti `kamera` untuk setiap kamera baru.

Mode awal adalah `shadow`: hazard dicatat tetapi alert tidak dikirim. Ubah ke `live` hanya setelah matriks risiko ditandatangani HSE dan `matrix.approved_by` diisi.
Aplikasi menolak mode `live` kalau nama itu kosong.

## Mengganti model

1. Simpan model lama dengan tanggalnya.
2. Salin model baru ke `models/`. Sesuaikan `backend` dan `weights` di `configs/qhse.yaml`.
3. Jalankan `docker compose --profile kamera restart kamera`.
4. Cek antrean QHSE. Kalau hasilnya lebih buruk, kembalikan file lama.

## Security

- Isi `.env` hanya di server. File itu, data perusahaan, foto, model, dan backup sudah dikecualikan dari git. Jalankan `chmod 600 .env`.
- Kalau API key atau password pernah masuk git atau chat, ganti segera. Menghapus filenya saja tidak cukup.
- Aplikasi hanya terbuka di `127.0.0.1`. Pasang reverse proxy HTTPS di depannya, batasi ukuran upload di proxy (30 MB cukup), dan batasi percobaan masuk per alamat IP.
- `PBMM_DEV=1` membuka semua akses tanpa API key. Jangan dipakai di server.
- Buka file model hanya dari sumber internal, karena file `.joblib` dan `.pt` bisa menjalankan kode saat dibuka.
- Alamat kamera berisi password, jadi simpan di `.env`. Aplikasi menolak alamat dengan password yang ditulis di `configs/qhse.yaml`.

## Backup dan restore

```bash
docker compose exec -T db pg_dump -U pbmm pbmm | gzip > backup_$(date +%F).sql.gz
docker run --rm -v pbmm-qhse_storage:/s -v "$PWD":/b alpine tar czf /b/storage_$(date +%F).tgz -C /s .

# Restore. Perintah ini menghapus isi database yang sekarang.
docker compose stop web jobs
docker compose exec -T db dropdb -U pbmm pbmm
docker compose exec -T db createdb -U pbmm pbmm
gunzip -c backup_2027-01-31.sql.gz | docker compose exec -T db psql -q -U pbmm pbmm
docker compose start web jobs
```

Backup storage berisi foto pekerja. Simpan dengan akses terbatas dan hapus sesuai masa simpan yang sama.

## Notifikasi

Alert keluar lewat satu pintu, yaitu `ALERT_WEBHOOK_URL`. Aplikasi mengirim JSON berisi `text`, `id`, `module`, dan `source`, jadi salurannya bisa diganti tanpa mengubah kode aplikasi.

| Saluran | Catatan |
|---|---|
| Dashboard | Selalu jalan, tanpa pengaturan |
| Chat kerja yang menerima webhook | Paling sederhana. Perlu penghubung kecil kalau format JSON-nya berbeda |
| WhatsApp | Hanya lewat WhatsApp Business Platform resmi, dengan nomor perusahaan, template pesan, dan persetujuan IT. Jangan memakai nomor pribadi atau library tidak resmi, karena nomornya bisa diblokir dan data keluar dari kendali perusahaan |

Mulai dari dashboard. Tambah saluran lain setelah jumlah alert per hari diketahui, supaya pesan tidak diabaikan.

## Troubleshooting

| Gejala | Cek |
|---|---|
| Tanggal hari ini ditolak | `PBMM_UTC_OFFSET` di `.env`, isi 8 untuk WITA |
| Web tidak healthy | `docker compose logs web` |
| Semua orang ditolak masuk | `PBMM_API_KEYS`: format `name:role:key`, API key minimal 24 karakter |
| Alert tidak terkirim | `ALERT_WEBHOOK_URL`. Alert yang gagal dikirim ulang pada jadwal berikutnya |
| Kamera berhenti dengan pesan izin | Masa berlaku izin di `configs/qhse.yaml` |

## Memperbarui dependency

Versi semua paket dikunci di `requirements.lock`, supaya server, CI, dan laptop developer memakai versi yang sama. Untuk memperbarui, jalankan perintah ini, lalu jalankan test sebelum commit.

```bash
uv pip compile pyproject.toml --extra postgres --extra dev --extra rfdetr --universal --python-version 3.13 --no-header --no-annotate --upgrade -o requirements.lock
```
