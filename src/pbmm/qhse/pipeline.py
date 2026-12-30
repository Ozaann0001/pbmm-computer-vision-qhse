"""Jalankan kamera: ambil frame, deteksi, saring, hitung bobot, simpan, dan buat alert."""

import logging
import os
import time as clock
from datetime import date, datetime, timedelta
from pathlib import Path

import cv2
import numpy as np
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..core import alerts, config
from ..core.db import Alert, now, session
from . import hazards, recommend
from .detect import Detector, load
from .tables import HazardEvent, PpeCount

log = logging.getLogger(__name__)


class NotAllowed(RuntimeError):
    pass


def check_permit(cam: dict, today: date) -> None:
    permit = cam.get("permit") or {}
    until = permit.get("valid_until")
    if not permit.get("number") or not until:
        raise NotAllowed(f"{cam['id']}: izin perekaman belum diisi")
    if date.fromisoformat(str(until)) < today:
        raise NotAllowed(f"{cam['id']}: izin perekaman habis pada {until}")


def camera_source(cam: dict) -> int | str:
    """`env:NAMA` diambil dari environment, supaya password kamera tidak masuk git."""
    source = str(cam["source"])
    if source.startswith("env:"):
        name = source[4:]
        source = os.getenv(name, "")
        if not source:
            raise ValueError(f"{cam['id']}: isi {name} di .env")
    elif "://" in source and "@" in source:
        raise ValueError(f"{cam['id']}: alamat kamera berisi password. Pindahkan ke .env, lalu isi source dengan env:NAMA")
    return int(source) if source.isdigit() else source


def check_mode(cfg: dict) -> str:
    if cfg["mode"] not in ("shadow", "live"):
        raise NotAllowed(f"mode '{cfg['mode']}' tidak dikenal")
    if cfg["mode"] == "live" and not cfg["matrix"]["approved_by"]:
        raise NotAllowed("Mode live ditolak: matriks risiko belum disetujui HSE (matrix.approved_by kosong)")
    return cfg["mode"]


def recent_count(s: Session, camera: str, kind: str, at: datetime, days: int) -> int:
    """Kejadian yang sama di kamera yang sama. Yang sudah dinyatakan salah deteksi tidak dihitung."""
    q = select(func.count(HazardEvent.id)).where(
        HazardEvent.camera == camera, HazardEvent.hazard == kind,
        HazardEvent.at >= at - timedelta(days=days), HazardEvent.at < at,
        or_(HazardEvent.correct.is_(True), HazardEvent.correct.is_(None) & (HazardEvent.route != "review")),
    )
    return s.scalar(q) or 0


class CameraRunner:
    def __init__(self, cam: dict, detector: Detector, cfg: dict):
        check_permit(cam, date.today())
        self.mode = check_mode(cfg)
        self.cam, self.detector, self.cfg = cam, detector, cfg
        d = cfg["detection"]
        self.smoother = hazards.Smoother(d["persist_frames"], d["window_frames"], d["cooldown_seconds"])

    def process(self, s: Session, frame: np.ndarray, at: datetime) -> list[HazardEvent]:
        """`at` dalam UTC tanpa tzinfo."""
        det_cfg, matrix = self.cfg["detection"], self.cfg["matrix"]
        h, w = frame.shape[:2]
        dets = self.detector.detect(frame, det_cfg["review_confidence"])
        local = at + timedelta(hours=self.cam["timezone_offset_hours"])
        shift = hazards.shift_of(local.time(), self.cfg["shifts"])
        self._count(s, dets, at, shift)
        events = []
        for hz in self.smoother.update(hazards.find(dets, self.cam["zones"], w, h), at):
            n = recent_count(s, self.cam["id"], hz.kind, at, matrix["window_days"])
            lk, sv, weight = hazards.weigh(hz.kind, n + 1, matrix)
            ev = HazardEvent(
                camera=self.cam["id"], hazard=hz.kind, at=at, shift=shift, confidence=round(hz.confidence, 4),
                likelihood=lk, severity=sv, weight=weight, route=hazards.route(hz.confidence, weight, det_cfg, matrix),
                snapshot=self._snapshot(frame, hz, at), model_version=self.detector.version,
            )
            s.add(ev)
            s.flush()
            if ev.route == "alert" and self.mode == "live":
                self._alert(s, ev)
            events.append(ev)
        return events

    def _alert(self, s: Session, ev: HazardEvent) -> None:
        rec = recommend.for_hazard(ev.hazard)
        s.add(Alert(
            key=f"qhse:hazard:{ev.id}", module="qhse", rule=ev.hazard, subject=self.cam["name"],
            message=f"{rec['label']}. Bobot {ev.weight} (L {ev.likelihood} x S {ev.severity}). {rec['immediate']}.",
            pic="Foreman", source=f"Kamera {ev.camera}, kejadian {ev.id}",
        ))

    def _count(self, s: Session, dets: list, at: datetime, shift: str | None) -> None:
        hour = at.replace(minute=0, second=0, microsecond=0)
        for item, (worn, missing) in hazards.ppe_counts(dets).items():
            if worn or missing:
                key = {"camera": self.cam["id"], "hour": hour, "shift": shift or "-", "item": item}
                row = s.get(PpeCount, key)
                if row is None:
                    row = PpeCount(**key, worn=0, missing=0)
                    s.add(row)
                row.worn += worn
                row.missing += missing

    def _snapshot(self, frame: np.ndarray, hz: hazards.Hazard, at: datetime) -> str:
        img = frame.copy()
        x1, y1, x2, y2 = (int(v) for v in hz.box)
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 220), 2)
        folder = Path("qhse") / self.cam["id"] / f"{at:%Y%m%d}"
        (config.storage_dir() / folder).mkdir(parents=True, exist_ok=True)
        path = folder / f"{at:%H%M%S%f}_{hz.kind}.jpg"
        cv2.imwrite(str(config.storage_dir() / path), img)
        return str(path)


def purge(s: Session, days: int) -> int:
    """Hapus gambar yang lewat masa simpan. Angka kejadian tetap ada untuk rekap."""
    limit, n = now() - timedelta(days=days), 0
    for ev in s.scalars(select(HazardEvent).where(HazardEvent.at < limit, HazardEvent.snapshot.is_not(None))):
        (config.storage_dir() / ev.snapshot).unlink(missing_ok=True)
        ev.snapshot = None
        n += 1
    return n


def run_camera(camera_id: str, sample_fps: float = 2.0, max_frames: int | None = None) -> int:
    """Jalan terus sampai video habis atau dihentikan. Kamera RTSP disambung ulang kalau putus."""
    cfg = config.load("qhse")
    cam = next((c for c in cfg["cameras"] if c["id"] == camera_id), None)
    if cam is None:
        raise ValueError(f"Kamera {camera_id} tidak ada di configs/qhse.yaml")
    check_permit(cam, date.today())
    check_mode(cfg)
    runner = CameraRunner(cam, load(cfg["detection"]), cfg)
    source = camera_source(cam)
    live = isinstance(source, int) or "://" in str(source)
    began, done, wait, retry_at = now(), 0, 2.0, 0.0
    while True:
        cap = cv2.VideoCapture(source)
        fps = cap.get(cv2.CAP_PROP_FPS) or 25
        step, i, next_at = max(1, round(fps / sample_fps)), 0, 0.0
        while cap.isOpened():
            ok = cap.grab()
            if not ok:
                break
            due = clock.monotonic() >= next_at if live else i % step == 0
            if due:
                ok, frame = cap.retrieve()
                if not ok:
                    break
                next_at, wait = clock.monotonic() + 1 / sample_fps, 2.0
                check_permit(cam, date.today())
                with session() as s:
                    events = runner.process(s, frame, now() if live else began + timedelta(seconds=i / fps))
                    s.commit()  # kejadian disimpan dulu, webhook yang lambat tidak boleh menghilangkannya
                    if events or clock.monotonic() >= retry_at:
                        alerts.deliver(s)
                        retry_at = clock.monotonic() + 60
                done += 1
                if max_frames and done >= max_frames:
                    cap.release()
                    return done
            i += 1
        cap.release()
        if not live:
            if done == 0:
                raise ValueError(f"Video {source} tidak bisa dibaca")
            return done
        log.warning("%s terputus, coba lagi dalam %.0f detik", camera_id, wait)
        clock.sleep(wait)
        wait = min(wait * 2, 60)


def purge_expired(s) -> int:
    return purge(s, config.load("qhse")["retention_days"])
