# Schema

Dibuat dari kode dengan `python scripts/schema.py`. Jangan diubah manual, karena test menolak file yang berbeda dari kode.
Kolom waktu disimpan dalam UTC. Kolom tanggal mengikuti tanggal di lokasi kerja.

## alerts

Pekerjaan atau tindakan aktif, satu PIC per baris. Waktu disimpan dalam UTC.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `key` | VARCHAR(200) | ya |  |
| `module` | VARCHAR(16) | ya |  |
| `rule` | VARCHAR(32) | ya |  |
| `subject` | VARCHAR(64) | ya |  |
| `message` | VARCHAR | ya |  |
| `pic` | VARCHAR(16) | ya |  |
| `source` | VARCHAR | ya |  |
| `status` | VARCHAR(12) | ya |  |
| `created` | DATETIME | ya |  |
| `updated` | DATETIME | ya |  |
| `handled_by` | VARCHAR(64) | tidak |  |
| `note` | VARCHAR | tidak |  |
| `sent` | BOOLEAN | ya |  |
| `resolved` | BOOLEAN | ya |  |

## hazard_events

Hazard yang terlihat kamera, bobot risikonya, dan hasil pengecekan orang.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `camera` | VARCHAR(32) | ya |  |
| `hazard` | VARCHAR(32) | ya |  |
| `at` | DATETIME | ya |  |
| `shift` | VARCHAR(16) | tidak |  |
| `confidence` | DOUBLE | ya |  |
| `likelihood` | INTEGER | tidak |  |
| `severity` | INTEGER | tidak |  |
| `weight` | INTEGER | tidak |  |
| `route` | VARCHAR(12) | ya |  |
| `snapshot` | VARCHAR | tidak |  |
| `model_version` | VARCHAR(64) | ya |  |
| `correct` | BOOLEAN | tidak |  |
| `verified_by` | VARCHAR(64) | tidak |  |
| `note` | VARCHAR | tidak |  |

## incidents

Insiden dan near miss dari register HSE. Hanya nomor, pekerjaan, tanggal, dan jenisnya.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `number` | VARCHAR(64) | ya | primary key |
| `job` | VARCHAR(64) | ya |  |
| `day` | DATE | ya |  |
| `kind` | VARCHAR(12) | ya |  |
| `by` | VARCHAR(64) | ya |  |

## job_logs

Satu kali pekerjaan di depan kamera. Tidak menyimpan nama pekerja.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `job` | VARCHAR(64) | ya |  |
| `camera` | VARCHAR(32) | ya |  |
| `day` | DATE | ya |  |
| `started` | DATETIME | ya |  |
| `ended` | DATETIME | ya |  |
| `by` | VARCHAR(64) | ya |  |

## ppe_counts

Hitungan per jam tanpa identitas pekerja, untuk kepatuhan APD per shift.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `camera` | VARCHAR(32) | ya | primary key |
| `hour` | DATETIME | ya | primary key |
| `shift` | VARCHAR(16) | ya | primary key |
| `item` | VARCHAR(16) | ya | primary key |
| `worn` | INTEGER | ya |  |
| `missing` | INTEGER | ya |  |

## units

Daftar unit. Kode unit menjadi acuan semua tabel lain.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `code` | VARCHAR(16) | ya | primary key |
| `kind` | VARCHAR(32) | ya |  |
| `model` | VARCHAR(32) | tidak |  |
| `location` | VARCHAR(32) | tidak |  |
| `active` | BOOLEAN | ya |  |
