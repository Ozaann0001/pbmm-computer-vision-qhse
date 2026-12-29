"""Nilai model deteksi pada data uji, lalu putuskan lolos atau tidak lolos decision point 2.

Hitungannya sama untuk YOLO dan RF-DETR, jadi kedua model bisa dibandingkan langsung.
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import yaml

from . import detect

TARGET = 0.80
REQUIRED = ("person", "helmet")
IOU = 0.5


def iou(box: np.ndarray, others: np.ndarray) -> np.ndarray:
    lt, rb = np.maximum(box[:2], others[:, :2]), np.minimum(box[2:], others[:, 2:])
    inter = np.clip(rb - lt, 0, None).prod(1)
    return inter / ((box[2:] - box[:2]).prod() + (others[:, 2:] - others[:, :2]).prod(1) - inter)


def match(preds: list[tuple[str, float, np.ndarray]], truth: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Cocokkan deteksi satu kelas dengan label. Satu label hanya boleh dipakai satu kali."""
    preds = sorted(preds, key=lambda p: -p[1])
    used = {k: np.zeros(len(v), bool) for k, v in truth.items()}
    hit = np.zeros(len(preds), bool)
    for i, (image, _, box) in enumerate(preds):
        if len(truth.get(image, ())):
            scores = np.where(used[image], 0, iou(box, truth[image]))
            j = int(scores.argmax())
            if scores[j] >= IOU:
                used[image][j] = hit[i] = True
    return hit, np.array([p[1] for p in preds])


def average_precision(hit: np.ndarray, total: int) -> float:
    if total == 0 or len(hit) == 0:
        return 0.0
    tp = hit.cumsum()
    recall, precision = tp / total, tp / np.arange(1, len(hit) + 1)
    precision = np.maximum.accumulate(precision[::-1])[::-1]
    return float(np.sum(np.diff(recall, prepend=0) * precision))


def read_labels(path: Path, width: int, height: int) -> list[tuple[int, np.ndarray]]:
    out = []
    for line in path.read_text().splitlines() if path.exists() else []:
        c, x, y, w, h = (float(v) for v in line.split())
        out.append((int(c), np.array([(x - w / 2) * width, (y - h / 2) * height, (x + w / 2) * width, (y + h / 2) * height])))
    return out


def test_images(root: Path, entry: str) -> list[Path]:
    """Bagian test boleh berupa folder foto atau file .txt berisi daftar foto."""
    path = root / entry
    files = [root / x for x in path.read_text().split("\n") if x.strip()] if path.is_file() else path.iterdir()
    return sorted(p for p in files if p.suffix.lower() in (".jpg", ".jpeg", ".png"))


def evaluate(model: detect.Detector, data: Path, confidence: float) -> dict:
    cfg = yaml.safe_load(data.read_text(encoding="utf-8"))
    root = Path(cfg.get("path") or data.parent)
    names = cfg["names"] if isinstance(cfg["names"], dict) else dict(enumerate(cfg["names"]))
    images = test_images(root, cfg["test"])
    if not images:
        raise ValueError(f"Tidak ada foto uji di {root / cfg['test']}")
    truth, preds = defaultdict(lambda: defaultdict(list)), defaultdict(list)
    for path in images:
        frame = cv2.imread(str(path))
        label = Path(*("labels" if part == "images" else part for part in path.parts)).with_suffix(".txt")
        for c, box in read_labels(label, frame.shape[1], frame.shape[0]):
            truth[names[c]][path.name].append(box)
        for d in model.raw(frame, 0.001):
            preds[d.label].append((path.name, d.confidence, np.array(d.box)))
    per = {}
    for name in names.values():
        boxes = {k: np.array(v) for k, v in truth[name].items()}
        total = sum(map(len, boxes.values()))
        if total == 0:
            per[name] = None  # tidak ada contoh di data uji, jadi tidak bisa dinilai
            continue
        hit, conf = match(preds[name], boxes)
        sure = conf >= confidence
        per[name] = {
            "label": total, "mAP50": round(average_precision(hit, total), 3),
            "precision": round(float(hit[sure].mean()), 3) if sure.any() else None, "recall": round(float(hit[sure].sum() / total), 3),
        }
    scored = [v["mAP50"] for v in per.values() if v]
    return {"foto": len(images), "mAP50": round(sum(scored) / len(scored), 3) if scored else 0.0, "confidence": confidence, "per_kelas": per}


def main(argv: list[str] | None = None) -> dict:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--backend", choices=["ultralytics", "rfdetr"], default="ultralytics")
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--data", type=Path, required=True, help="data.yaml yang punya bagian test")
    p.add_argument("--data-source", required=True, choices=["pbmm", "publik"])
    p.add_argument("--size", type=int, default=640, help="hanya untuk YOLO")
    p.add_argument("--confidence", type=float, default=0.60, help="ambang untuk precision dan recall, samakan dengan alert_confidence")
    p.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    r = evaluate(detect.load({"backend": a.backend, "weights": a.weights, "image_size": a.size}), a.data, a.confidence)
    lower = {k.lower(): v for k, v in r["per_kelas"].items()}
    ok = all((lower.get(c) or {"mAP50": 0})["mAP50"] >= TARGET for c in REQUIRED)
    report = {
        "bobot": a.weights.name, "backend": a.backend, "data_source": a.data_source, "ukuran_gambar": a.size, **r,
        "target_mAP50": TARGET, "lolos_decision_point_2": ok and a.data_source == "pbmm",
    }
    text = json.dumps(report, indent=2, ensure_ascii=False)
    print(text)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
    return report


if __name__ == "__main__":
    main()
