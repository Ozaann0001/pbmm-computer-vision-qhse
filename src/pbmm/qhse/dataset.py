"""Bagi foto berlabel YOLO menjadi latih, validasi, dan uji tanpa kebocoran.

Foto dikelompokkan per kejadian (tanggal dan lokasi), lalu satu kelompok hanya masuk satu bagian.
Foto yang hampir sama di bagian lain ikut dilaporkan.
"""

import argparse
import csv
import json
import random
import shutil
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import yaml


def dhash(path: Path) -> np.ndarray:
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError(f"{path} tidak bisa dibaca")
    g = cv2.resize(img, (9, 8), interpolation=cv2.INTER_AREA)
    return (g[:, 1:] > g[:, :-1]).ravel()


def near_duplicates(a: list[Path], b: list[Path], distance: int = 6) -> list[tuple[Path, Path]]:
    if not a or not b:
        return []
    ha, hb = np.array([dhash(p) for p in a]), np.array([dhash(p) for p in b])
    return [(a[i], b[j]) for i, j in np.argwhere((ha[:, None] != hb[None]).sum(-1) <= distance)]


def check_label(path: Path, n_classes: int) -> None:
    for i, line in enumerate(path.read_text().splitlines(), 1):
        v = line.split()
        if len(v) != 5 or not 0 <= int(v[0]) < n_classes or not all(0 <= float(x) <= 1 for x in v[1:]):
            raise ValueError(f"{path.name} baris {i} tidak sesuai format YOLO")


def build(manifest: Path, names: list[str], out: Path, seed: int = 0) -> dict:
    """manifest.csv: image, label, group. Contoh group: 2027-02-14_dek-A_siang."""
    with open(manifest, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    groups = defaultdict(list)
    for r in rows:
        groups[r["group"]].append(r)
    if len(groups) < 3:
        raise ValueError("Butuh minimal 3 kelompok kejadian yang berbeda")
    keys = sorted(groups)
    random.Random(seed).shuffle(keys)
    parts: dict[str, list[dict]] = {"test": [], "val": [], "train": []}
    for k in keys:
        name = "test" if len(parts["test"]) < 0.15 * len(rows) else "val" if len(parts["val"]) < 0.15 * len(rows) else "train"
        parts[name] += groups[k]
    if not all(parts.values()):
        raise ValueError("Ada bagian data yang kosong. Tambah foto dari kejadian lain.")
    files: dict[str, list[Path]] = {}
    for name, items in parts.items():
        for sub in ("images", "labels"):
            (out / sub / name).mkdir(parents=True, exist_ok=True)
        files[name] = []
        for r in items:
            img, lab = manifest.parent / r["image"], manifest.parent / r["label"]
            check_label(lab, len(names))
            stem = f"{r['group']}_{img.stem}"
            dst = out / "images" / name / f"{stem}{img.suffix.lower()}"
            shutil.copy(img, dst)
            shutil.copy(lab, out / "labels" / name / f"{stem}.txt")
            files[name].append(dst)
    (out / "data.yaml").write_text(
        yaml.safe_dump({"path": str(out.resolve()), "train": "images/train", "val": "images/val", "test": "images/test",
                        "names": dict(enumerate(names))}, sort_keys=False), encoding="utf-8")
    dup = near_duplicates(files["train"] + files["val"], files["test"])
    return {"foto": {k: len(v) for k, v in files.items()}, "mirip_dengan_data_uji": [[a.name, b.name] for a, b in dup]}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--names", nargs="+", required=True, help="nama kelas sesuai urutan angka label")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(build(a.manifest, a.names, a.out), indent=2, ensure_ascii=False))
