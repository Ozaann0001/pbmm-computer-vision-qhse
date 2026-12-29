"""Latih ulang model deteksi pekerja dan APD.

  python -m pbmm.qhse.train yolo   --data datasets/ppe/data.yaml --weights yolo11s.pt
  python -m pbmm.qhse.train rfdetr --data datasets/ppe/data.yaml --out models/ppe_pbmm.pth

YOLO memakai AGPL-3.0 atau Enterprise License. RF-DETR Small memakai Apache-2.0. Baca docs/LICENSES.md.
"""

import argparse
import shutil
from pathlib import Path


def yolo(a: argparse.Namespace) -> Path:
    from ultralytics import YOLO, settings

    settings.update({"sync": False})
    model = YOLO(a.weights)
    r = model.train(
        data=str(a.data), epochs=a.epochs, imgsz=a.size, batch=a.batch, patience=a.patience, seed=0, workers=a.workers,
        project=str(a.out.resolve().parent / "runs"), name=a.out.stem, exist_ok=True,
        # Foto laut dan dek banyak yang silau, jadi variasi terang diperbesar. Gambar tidak dibalik atas bawah.
        hsv_v=0.5, flipud=0.0,
    )
    return Path(r.save_dir) / "weights" / "best.pt"


def rfdetr(a: argparse.Namespace) -> Path:
    from rfdetr import RFDETRSmall

    run = a.out.resolve().parent / "runs" / a.out.stem
    RFDETRSmall().train(
        dataset_dir=str(a.data.parent), epochs=a.epochs, batch_size=a.batch, grad_accum_steps=max(1, 16 // a.batch),
        output_dir=str(run), early_stopping=True, early_stopping_patience=a.patience, num_workers=a.workers, tensorboard=False,
    )
    return run / "checkpoint_best_total.pth"


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("backend", choices=["yolo", "rfdetr"])
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--weights", default="yolo11s.pt")
    p.add_argument("--out", type=Path, default=Path("models/ppe_pbmm.pt"))
    p.add_argument("--epochs", type=int, default=100)
    p.add_argument("--size", type=int, default=640)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--patience", type=int, default=20)
    p.add_argument("--workers", type=int, default=4)
    a = p.parse_args(argv)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    best = {"yolo": yolo, "rfdetr": rfdetr}[a.backend](a)
    shutil.copy(best, a.out)
    print(f"Bobot terbaik: {a.out}")


if __name__ == "__main__":
    main()
