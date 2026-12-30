"""Tabel QHSE."""

from datetime import date, datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from ..core.db import Base


class HazardEvent(Base):
    """Hazard yang terlihat kamera, bobot risikonya, dan hasil pengecekan orang."""

    __tablename__ = "hazard_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    camera: Mapped[str] = mapped_column(String(32), index=True)
    hazard: Mapped[str] = mapped_column(String(32), index=True)
    at: Mapped[datetime] = mapped_column(index=True)
    shift: Mapped[str | None] = mapped_column(String(16))
    confidence: Mapped[float]
    likelihood: Mapped[int | None]
    severity: Mapped[int | None]
    weight: Mapped[int | None]
    # review = cek gambar, logged = rekap per shift, alert = ke Foreman
    route: Mapped[str] = mapped_column(String(12))
    snapshot: Mapped[str | None]
    model_version: Mapped[str] = mapped_column(String(64), default="")
    correct: Mapped[bool | None]
    verified_by: Mapped[str | None] = mapped_column(String(64))
    note: Mapped[str | None]


class PpeCount(Base):
    """Hitungan per jam tanpa identitas pekerja, untuk kepatuhan APD per shift."""

    __tablename__ = "ppe_counts"
    camera: Mapped[str] = mapped_column(String(32), primary_key=True)
    hour: Mapped[datetime] = mapped_column(primary_key=True)
    shift: Mapped[str] = mapped_column(String(16), primary_key=True)
    item: Mapped[str] = mapped_column(String(16), primary_key=True)
    worn: Mapped[int] = mapped_column(default=0)
    missing: Mapped[int] = mapped_column(default=0)


class JobLog(Base):
    """Satu kali pekerjaan di depan kamera. Tidak menyimpan nama pekerja."""

    __tablename__ = "job_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    job: Mapped[str] = mapped_column(String(64), index=True)
    camera: Mapped[str] = mapped_column(String(32))
    day: Mapped[date]  # tanggal setempat, untuk dicocokkan dengan laporan insiden
    started: Mapped[datetime]
    ended: Mapped[datetime]
    by: Mapped[str] = mapped_column(String(64))


class Incident(Base):
    """Insiden dan near miss dari register HSE. Hanya nomor, pekerjaan, tanggal, dan jenisnya."""

    __tablename__ = "incidents"
    number: Mapped[str] = mapped_column(String(64), primary_key=True)
    job: Mapped[str] = mapped_column(String(64), index=True)
    day: Mapped[date]
    kind: Mapped[str] = mapped_column(String(12))  # insiden atau near_miss
    by: Mapped[str] = mapped_column(String(64))
