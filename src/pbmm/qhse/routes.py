"""API QHSE: antrean hazard, verifikasi, dan rekap APD."""

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..api.auth import User, need
from ..api.deps import get_session, image_file, row_dict
from ..core import config, db
from . import job_risk, recommend
from .pipeline import NotAllowed, check_permit
from .tables import HazardEvent, PpeCount

router = APIRouter()


@router.get("/api/qhse/events")
def events(
    route: str | None = Query(None, pattern="^(review|logged|alert)$"), pending: bool = False, limit: int = Query(100, le=500),
    s: Session = Depends(get_session), _: User = Depends(need("qhse", "foreman", "spv")),
) -> list[dict]:
    q = select(HazardEvent).order_by(HazardEvent.at.desc()).limit(limit)
    if route:
        q = q.where(HazardEvent.route == route)
    if pending:
        q = q.where(HazardEvent.correct.is_(None))
    fields = ("id", "camera", "hazard", "at", "shift", "confidence", "likelihood", "severity", "weight", "route", "correct", "verified_by")
    return [row_dict(e, *fields) | {"has_snapshot": bool(e.snapshot), "advice": recommend.for_hazard(e.hazard)} for e in s.scalars(q)]


class EventIn(BaseModel):
    correct: bool
    note: str = Field(default="", max_length=500)


@router.post("/api/qhse/events/{event_id}/verify")
def verify_event(event_id: int, body: EventIn, s: Session = Depends(get_session), user: User = Depends(need("qhse", "foreman"))) -> dict:
    e = s.get(HazardEvent, event_id)
    if e is None:
        raise HTTPException(404, "Kejadian tidak ada")
    e.correct, e.verified_by, e.note = body.correct, user.name, body.note.strip() or None
    return {"ok": True}


@router.get("/api/qhse/setup")
def setup(s: Session = Depends(get_session), _: User = Depends(need("qhse", "foreman", "spv"))) -> dict:
    """Aturan dan kamera untuk dashboard. Alamat kamera tidak dikirim, karena bisa berisi password."""
    cfg = config.load("qhse")
    cams = []
    for c in cfg["cameras"]:
        try:
            check_permit(c, date.today())
            problem = None
        except NotAllowed as e:
            problem = str(e).split(": ", 1)[-1]
        last = s.scalars(select(HazardEvent.at).where(HazardEvent.camera == c["id"]).order_by(HazardEvent.at.desc())).first()
        permit = c.get("permit") or {}
        cams.append({
            "id": c["id"], "name": c["name"], "permit": permit.get("number"), "valid_until": permit.get("valid_until"), "problem": problem,
            "zones": [{"label": recommend.for_hazard(z["hazard"])["label"], **z} for z in c["zones"]], "last_event": last,
        })
    m, d = cfg["matrix"], cfg["detection"]
    return {
        "mode": cfg["mode"], "matrix": m, "shifts": cfg["shifts"], "retention_days": cfg["retention_days"], "cameras": cams, "jobs": cfg["jobs"],
        "alert_confidence": d["alert_confidence"], "model": f"{d['backend']}, {d['weights'].rsplit('/', 1)[-1]}",
        "labels": {k: recommend.for_hazard(k)["label"] for k in m["severity"]},
    }


@router.get("/api/qhse/summary")
def qhse_summary(days: int = Query(30, ge=1, le=365), s: Session = Depends(get_session), _: User = Depends(need("qhse", "foreman", "spv"))) -> dict:
    since = db.now() - timedelta(days=days)
    ppe: dict = defaultdict(lambda: [0, 0])
    for c in s.scalars(select(PpeCount).where(PpeCount.hour >= since)):
        ppe[(c.shift, c.item)][0] += c.worn
        ppe[(c.shift, c.item)][1] += c.missing
    rows = s.scalars(select(HazardEvent).where(HazardEvent.at >= since)).all()
    checked = [e for e in rows if e.correct is not None]
    cfg = config.load("qhse")
    return {
        "mode": cfg["mode"], "matrix_approved_by": cfg["matrix"]["approved_by"],
        "events": len(rows), "checked": len(checked), "false_alarms": sum(not e.correct for e in checked),
        "hazards": [
            {"shift": sh, "hazard": hz, "label": recommend.for_hazard(hz)["label"], "count": n}
            for (sh, hz), n in sorted(Counter((e.shift or "-", e.hazard) for e in rows if e.correct is not False).items())
        ],
        "ppe": [{"shift": k[0], "item": k[1], "worn": v[0], "missing": v[1], "rate": v[0] / (v[0] + v[1])} for k, v in sorted(ppe.items())],
    }


@router.get("/api/qhse/job-risk")
def get_job_risk(s: Session = Depends(get_session), _: User = Depends(need("qhse", "foreman", "spv"))) -> dict:
    return job_risk.summary(s)


class JobIn(BaseModel):
    job: str = Field(max_length=64)
    camera: str = Field(max_length=32)
    started: datetime
    ended: datetime


@router.post("/api/qhse/jobs")
def add_job(body: JobIn, s: Session = Depends(get_session), user: User = Depends(need("qhse", "foreman"))) -> dict:
    try:
        return {"id": job_risk.add_job(s, body.job, body.camera, body.started, body.ended, user.name).id}
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


class IncidentIn(BaseModel):
    number: str = Field(max_length=64)
    job: str = Field(max_length=64)
    day: date
    kind: str


@router.post("/api/qhse/incidents")
def add_incident(body: IncidentIn, s: Session = Depends(get_session), user: User = Depends(need("qhse"))) -> dict:
    try:
        job_risk.add_incident(s, body.number, body.job, body.day, body.kind, user.name)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    return {"ok": True}


@router.get("/api/images/hazard/{row_id}")
def hazard_image(row_id: int, s: Session = Depends(get_session), _: User = Depends(need("qhse", "foreman", "spv"))) -> FileResponse:
    row = s.get(HazardEvent, row_id)
    return image_file(row and row.snapshot)
