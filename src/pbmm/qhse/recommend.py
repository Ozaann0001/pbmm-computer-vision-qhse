"""Rekomendasi tindakan yang selalu menyebut dokumen rujukannya.

Tindakan diambil dari configs/hazard_actions.yaml, bukan dibuat AI. Kalau nanti memakai LLM untuk
merangkum, jawabannya wajib lolos check_summary() sebelum ditampilkan ke QHSE.
"""

import re

from ..core import config

ESCALATE = "Eskalasi ke HSE"


def for_hazard(kind: str) -> dict:
    cfg = config.load("hazard_actions")
    h = cfg["hazards"].get(kind)
    if not h or not h["actions"]:
        return {"label": h["label"] if h else kind, "immediate": cfg["immediate"], "actions": [], "escalate": ESCALATE, "video": None}
    actions = []
    for a in h["actions"]:
        refs = []
        for r in a["refs"]:
            d = cfg["documents"][r["doc"]]
            refs.append(f"{d['number']} {d['title']} ({d['year']}) butir {r['item']}")
        actions.append({"text": a["text"], "refs": refs})
    return {"label": h["label"], "immediate": cfg["immediate"], "actions": actions, "escalate": None, "video": h["video"]}


def check_summary(text: str, kind: str) -> list[str]:
    """Masalah pada rangkuman LLM. Daftar kosong berarti boleh diteruskan ke QHSE untuk diperiksa."""
    rec = for_hazard(kind)
    if rec["escalate"]:
        return [] if text.strip().rstrip(".") == ESCALATE else ["Tidak ada dokumen rujukan, jawaban harus 'Eskalasi ke HSE'"]
    allowed = " ".join(a["text"] + " " + " ".join(a["refs"]) for a in rec["actions"]) + " " + rec["immediate"]
    problems = []
    if not any(r.split(" (")[0] in text for a in rec["actions"] for r in a["refs"]):
        problems.append("Tidak menyebut nomor dan judul dokumen")
    extra = set(re.findall(r"\d+(?:[.,]\d+)*", text)) - set(re.findall(r"\d+(?:[.,]\d+)*", allowed))
    if extra:
        problems.append(f"Ada angka yang tidak ada di dokumen: {', '.join(sorted(extra))}")
    return problems
