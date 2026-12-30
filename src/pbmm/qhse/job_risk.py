"""Peluang hazard per pekerjaan: frekuensi kondisi tidak aman dari kamera, digabung dengan data insiden.

Satuannya satu kali pekerjaan, bukan satu kejadian, karena satu pelanggaran yang berlangsung lama bisa tercatat
berkali-kali. Peluang dihitung dengan Beta-binomial, jadi hasilnya rentang yang menyempit saat data bertambah.
Pekerjaan hanya dihitung kalau kameranya terbukti aktif dan semua hazardnya sudah dicek QHSE atau Foreman.
"""

import csv
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core import config, db
from . import recommend
from .tables import HazardEvent, Incident, JobLog, PpeCount


def chance(hit: int, n: int, seed: int = 0) -> dict:
    """Peluang dengan rentang 80%. Awalnya dianggap belum tahu apa-apa (Jeffreys prior)."""
    draws = np.random.default_rng(seed).beta(hit + 0.5, n - hit + 0.5, 20000)
    return {"mid": (hit + 0.5) / (n + 1), "low": float(np.percentile(draws, 10)), "high": float(np.percentile(draws, 90)), "hit": hit, "n": n}


def camera(camera_id: str) -> dict:
    for c in config.load("qhse")["cameras"]:
        if c["id"] == camera_id:
            return c
    raise ValueError(f"Kamera {camera_id} tidak ada di configs/qhse.yaml")


def add_job(s: Session, job: str, camera_id: str, started: datetime, ended: datetime, by: str) -> JobLog:
    """Waktu diisi dengan jam setempat, lalu disimpan sebagai UTC seperti catatan kamera."""
    if job not in config.load("qhse")["jobs"]:
        raise ValueError(f"Pekerjaan '{job}' tidak ada di configs/qhse.yaml")
    shift = timedelta(hours=camera(camera_id)["timezone_offset_hours"])
    if started.tzinfo or ended.tzinfo:
        raise ValueError("Pakai jam setempat tanpa zona waktu")
    if not timedelta() < ended - started <= timedelta(hours=24):
        raise ValueError("Jam selesai harus setelah jam mulai, paling lama 24 jam")
    a, b = started - shift, ended - shift
    clash = select(JobLog).where(JobLog.job == job, JobLog.camera == camera_id, JobLog.started < b, JobLog.ended > a)
    if s.scalars(clash).first():
        raise ValueError("Pekerjaan yang sama di kamera ini sudah dicatat pada jam tersebut")
    row = JobLog(job=job, camera=camera_id, day=started.date(), started=a, ended=b, by=by)
    s.add(row)
    s.flush()
    return row


def add_incident(s: Session, number: str, job: str, day: date, kind: str, by: str) -> Incident:
    if job not in config.load("qhse")["jobs"]:
        raise ValueError(f"Pekerjaan '{job}' tidak ada di configs/qhse.yaml")
    if kind not in ("insiden", "near_miss"):
        raise ValueError("Jenis harus insiden atau near_miss")
    if day > db.today():
        raise ValueError("Tanggal di masa depan")
    if not number.strip():
        raise ValueError("Nomor laporan kosong")
    return s.merge(Incident(number=number.strip(), job=job, day=day, kind=kind, by=by))


def import_csv(s: Session, kind: str, path: Path) -> dict:
    """data/templates/pekerjaan.csv atau insiden.csv. Baris salah ditolak dengan alasannya."""
    saved, rejected = 0, []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for i, r in enumerate(csv.DictReader(f), 2):
            try:
                if kind == "pekerjaan":
                    add_job(s, r["pekerjaan"], r["kamera"], datetime.fromisoformat(r["mulai"]), datetime.fromisoformat(r["selesai"]), "import")
                else:
                    add_incident(s, r["nomor"], r["pekerjaan"], date.fromisoformat(r["tanggal"]), r["jenis"], "import")
                s.flush()
                saved += 1
            except KeyError as e:
                raise ValueError(f"Kolom {e} tidak ada di {path.name}") from None
            except (ValueError, TypeError, AttributeError) as e:
                rejected.append(f"baris {i}: {e}")
    return {"tersimpan": saved, "ditolak": rejected}


def summary(s: Session) -> dict:
    cfg = config.load("qhse")
    logs = list(s.scalars(select(JobLog)))
    events = defaultdict(list)
    for e in s.scalars(select(HazardEvent)):
        events[e.camera].append(e)
    active = {(c.camera, c.hour) for c in s.scalars(select(PpeCount))}
    incidents = list(s.scalars(select(Incident)))
    bad_days = {(i.job, i.day) for i in incidents}

    state = {}  # id pekerjaan -> daftar hazard, atau alasan tidak dihitung
    for j in logs:
        mine = [e for e in events[j.camera] if j.started <= e.at < j.ended]
        hours = {j.started.replace(minute=0, second=0, microsecond=0) + timedelta(hours=h) for h in range(26)}
        seen = mine or any((j.camera, h) in active for h in hours if h < j.ended)
        if not seen:
            state[j.id] = "kamera tidak aktif"
        elif any(e.correct is None for e in mine):
            state[j.id] = "belum dicek"
        else:
            state[j.id] = {e.hazard for e in mine if e.correct}
    counted = [j for j in logs if isinstance(state[j.id], set)]

    # Seberapa sering kondisi tidak aman diikuti insiden, dari semua pekerjaan sekaligus karena insiden jarang.
    unsafe = [j for j in counted if state[j.id]]
    follow = chance(sum((j.job, j.day) in bad_days for j in unsafe), len(unsafe)) if incidents and unsafe else None

    out = []
    for name in cfg["jobs"]:
        rows = [j for j in counted if j.job == name]
        every = [j for j in logs if j.job == name]
        why = Counter(state[j.id] for j in every if isinstance(state[j.id], str))
        row = {
            "job": name, "logged": len(every), "counted": len(rows), "unchecked": why["belum dicek"], "no_camera": why["kamera tidak aktif"],
            "incidents": sum(i.job == name for i in incidents), "ready": len(rows) >= cfg["job_risk"]["min_jobs"],
            "unsafe": None, "incident": None, "hazards": [],
        }
        if row["ready"]:
            row["unsafe"] = chance(sum(bool(state[j.id]) for j in rows), len(rows))
            tally = Counter(h for j in rows for h in state[j.id])
            row["hazards"] = [{"label": recommend.for_hazard(h)["label"], **chance(n, len(rows))} for h, n in tally.most_common()]
            row["incident"] = follow and row["unsafe"]["mid"] * follow["mid"]
        out.append(row)
    out.sort(key=lambda r: (not r["ready"], -(r["unsafe"]["mid"] if r["unsafe"] else 0)))
    return {"jobs": out, "min_jobs": cfg["job_risk"]["min_jobs"], "incidents": len(incidents), "follow": follow}
