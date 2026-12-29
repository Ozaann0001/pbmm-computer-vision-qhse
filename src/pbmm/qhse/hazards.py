"""Ubah hasil deteksi menjadi hazard, lalu hitung bobot L x S. Semua aturan di sini kode biasa, bukan AI."""

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, time

import cv2
import numpy as np

from .detect import Detection

PPE = {"no_helmet": "helmet", "no_gloves": "gloves", "no_boots": "boots", "no_goggle": "goggles"}


@dataclass(frozen=True)
class Hazard:
    kind: str
    confidence: float
    box: tuple[float, float, float, float]


def _inside(item: Detection, person: Detection) -> bool:
    """Titik tengah APD berada di kotak pekerja, dengan sedikit kelonggaran di atas untuk helmet."""
    x1, y1, x2, y2 = person.box
    pad = 0.08 * (y2 - y1)
    cx, cy = (item.box[0] + item.box[2]) / 2, (item.box[1] + item.box[3]) / 2
    return x1 - pad <= cx <= x2 + pad and y1 - pad <= cy <= y2 + pad


def in_zone(person: Detection, polygon: list[list[float]], width: int, height: int) -> bool:
    """Posisi pekerja memakai titik kakinya, yaitu tengah bawah kotak."""
    pts = np.array([[x * width, y * height] for x, y in polygon], np.float32)
    foot = (float((person.box[0] + person.box[2]) / 2), float(person.box[3]))
    return cv2.pointPolygonTest(pts, foot, False) >= 0


def find(dets: list[Detection], zones: list[dict], width: int, height: int) -> list[Hazard]:
    people = [d for d in dets if d.label == "person"]
    out = []
    for d in dets:
        # Label tanpa APD yang tidak menempel ke pekerja dibuang. Contoh:
        # tumpukan tali terbaca sebagai pekerja tanpa helmet.
        if d.label in PPE and any(_inside(d, p) for p in people):
            out.append(Hazard(d.label, d.confidence, d.box))
    for z in zones:
        out += [Hazard(z["hazard"], p.confidence, p.box) for p in people if in_zone(p, z["polygon"], width, height)]
    return out


def ppe_counts(dets: list[Detection]) -> dict[str, tuple[int, int]]:
    """Jumlah APD dipakai dan tidak dipakai, hanya yang menempel ke pekerja."""
    people = [d for d in dets if d.label == "person"]
    near = [d.label for d in dets if any(_inside(d, p) for p in people)]
    return {worn: (near.count(worn), near.count(missing)) for missing, worn in PPE.items()}


def likelihood(count: int, matrix: dict) -> int:
    return max(v for floor, v in matrix["likelihood_bands"] if count >= floor)


def weigh(kind: str, count: int, matrix: dict) -> tuple[int, int | None, int | None]:
    """(L, S, L x S). S dan bobot None kalau severity belum ditetapkan HSE."""
    lk, sv = likelihood(count, matrix), matrix["severity"].get(kind)
    return lk, sv, None if sv is None else lk * sv


def route(confidence: float, weight: int | None, det: dict, matrix: dict) -> str:
    if confidence < det["alert_confidence"] or weight is None:
        return "review"
    return "alert" if weight >= matrix["alert_threshold"] else "logged"


def shift_of(local: time, shifts: list[dict]) -> str | None:
    for s in shifts:
        a, b = time.fromisoformat(s["start"]), time.fromisoformat(s["end"])
        if (a <= local < b) if a < b else (local >= a or local < b):
            return s["name"]
    return None


@dataclass
class Smoother:
    """Hazard baru dicatat kalau terlihat di beberapa frame, lalu diam selama cooldown."""

    persist: int
    window: int
    cooldown: float
    seen: dict[str, deque] = field(default_factory=dict)
    last: dict[str, datetime] = field(default_factory=dict)

    def update(self, hazards: list[Hazard], at: datetime) -> list[Hazard]:
        best: dict[str, Hazard] = {}
        for h in hazards:
            if h.kind not in best or h.confidence > best[h.kind].confidence:
                best[h.kind] = h
        out = []
        for kind in set(self.seen) | set(best):
            q = self.seen.setdefault(kind, deque(maxlen=self.window))
            q.append(kind in best)
            if kind not in best or sum(q) < self.persist:
                continue
            if kind in self.last and (at - self.last[kind]).total_seconds() < self.cooldown:
                continue
            self.last[kind] = at
            out.append(best[kind])
        return out
