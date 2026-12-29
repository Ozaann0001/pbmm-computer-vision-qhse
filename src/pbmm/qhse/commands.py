"""Perintah CLI QHSE."""

import json
from pathlib import Path

from ..core import db


def _camera(a) -> None:
    from .pipeline import run_camera

    print({"frame_diproses": run_camera(a.id)})


def _purge(_) -> None:
    from .pipeline import purge_expired

    with db.session() as s:
        print({"gambar_dihapus": purge_expired(s)})


def _import(a) -> int:
    from .job_risk import import_csv

    with db.session() as s:
        r = import_csv(s, a.kind, a.file)
    print(json.dumps(r, indent=2, ensure_ascii=False))
    return 1 if r["ditolak"] else 0


def add(sub) -> dict:
    c = sub.add_parser("camera", help="jalankan deteksi hazard untuk satu kamera")
    c.add_argument("id")
    sub.add_parser("purge", help="hapus gambar QHSE yang lewat masa simpan")
    c = sub.add_parser("import", help="CSV sesuai data/templates")
    c.add_argument("kind", choices=["pekerjaan", "insiden"])
    c.add_argument("file", type=Path)
    return {"camera": _camera, "purge": _purge, "import": _import}
