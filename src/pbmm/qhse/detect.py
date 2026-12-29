"""Pembungkus model deteksi. Bagian lain tidak perlu tahu model apa yang dipakai."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

# Nama kelas dari berbagai dataset disamakan di sini.
ALIASES = {
    "person": "person", "helmet": "helmet", "hardhat": "helmet", "no_helmet": "no_helmet", "no-hardhat": "no_helmet",
    "gloves": "gloves", "no_gloves": "no_gloves", "boots": "boots", "no_boots": "no_boots", "goggles": "goggles",
    "no_goggle": "no_goggle", "machinery": "machine", "bulldozer": "machine", "wheel_loader": "machine",
    "forklift": "machine", "mooring_rope": "mooring_rope",
}


@dataclass(frozen=True)
class Detection:
    label: str
    confidence: float
    box: tuple[float, float, float, float]  # x1, y1, x2, y2 dalam piksel


class Detector(Protocol):
    version: str

    def detect(self, frame: np.ndarray, min_confidence: float) -> list[Detection]: ...


def _canonical(name: str) -> str | None:
    return ALIASES.get(name.strip().lower().replace(" ", "_"))


def _keep_known(raw: list[Detection]) -> list[Detection]:
    return [Detection(label, d.confidence, d.box) for d in raw if (label := _canonical(d.label))]


class UltralyticsDetector:
    """YOLO dari Ultralytics. AGPL-3.0 atau Enterprise License, lihat docs/LISENSI.md."""

    def __init__(self, weights: Path, image_size: int):
        from ultralytics import YOLO, settings

        settings.update({"sync": False})  # jangan kirim data pemakaian ke luar jaringan perusahaan
        self.model, self.size, self.version = YOLO(str(weights)), image_size, weights.stem

    def raw(self, frame: np.ndarray, min_confidence: float) -> list[Detection]:
        r = self.model.predict(frame, imgsz=self.size, conf=min_confidence, verbose=False)[0]
        rows = zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist(), r.boxes.cls.tolist(), strict=True)
        return [Detection(r.names[int(cls)], conf, tuple(box)) for box, conf, cls in rows]

    def detect(self, frame: np.ndarray, min_confidence: float) -> list[Detection]:
        return _keep_known(self.raw(frame, min_confidence))


class RfdetrDetector:
    """RF-DETR Small, Apache-2.0. Nama kelas tersimpan di dalam file bobot."""

    def __init__(self, weights: Path, image_size: int):
        from rfdetr import RFDETRSmall

        self.model = RFDETRSmall.from_checkpoint(str(weights))
        self.names, self.version = self.model.class_names, weights.stem

    def raw(self, frame: np.ndarray, min_confidence: float) -> list[Detection]:
        r = self.model.predict(frame[:, :, ::-1].copy(), threshold=min_confidence)
        rows = zip(r.xyxy.tolist(), r.confidence.tolist(), r.class_id.tolist(), strict=True)
        return [Detection(self.names[int(cls)], conf, tuple(box)) for box, conf, cls in rows]

    def detect(self, frame: np.ndarray, min_confidence: float) -> list[Detection]:
        return _keep_known(self.raw(frame, min_confidence))


def load(cfg: dict) -> Detector:
    weights = Path(cfg["weights"])
    if not weights.exists():
        raise FileNotFoundError(f"Bobot model {weights} tidak ada. Lihat docs/PELATIHAN_MODEL.md.")
    kinds = {"ultralytics": UltralyticsDetector, "rfdetr": RfdetrDetector}
    return kinds[cfg["backend"]](weights, cfg["image_size"])
