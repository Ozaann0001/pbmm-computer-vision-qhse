from conftest import key

from pbmm.core import db
from pbmm.core.db import now
from pbmm.qhse.tables import HazardEvent


def test_hazard_images_are_restricted(web):
    with db.session() as s:
        s.add(HazardEvent(camera="C", hazard="no_helmet", at=now(), confidence=0.9, route="review", snapshot="../rahasia"))
    assert web.get("/api/images/hazard/1", headers=key("mekanik")).status_code == 403
    assert web.get("/api/qhse/events", headers=key("mekanik")).status_code == 403
    assert web.post("/api/qhse/events/1/verify", headers=key("qhse"), json={"correct": False}).status_code == 200
    assert web.get("/api/qhse/summary", headers=key("qhse")).json()["false_alarms"] == 1


def test_image_path_cannot_leave_storage(web):
    with db.session() as s:
        s.add(HazardEvent(camera="C", hazard="no_helmet", at=now(), confidence=0.9, route="review", snapshot="../../etc/hostname"))
    assert web.get("/api/images/hazard/1", headers=key("qhse")).status_code == 404


def test_setup_never_shows_camera_address(web):
    r = web.get("/api/qhse/setup", headers=key("qhse"))
    cam = r.json()["cameras"][0]
    assert cam["problem"] and cam["zones"][0]["label"]
    assert "source" not in cam and "sample.mp4" not in r.text
    assert web.get("/api/qhse/setup", headers=key("mekanik")).status_code == 403


def test_summary_counts_hazards_per_shift(web):
    with db.session() as s:
        for correct in (True, None, False):
            s.add(HazardEvent(camera="C", hazard="no_helmet", at=now(), shift="Siang", confidence=0.9, route="review", correct=correct))
    hazards = web.get("/api/qhse/summary", headers=key("spv")).json()["hazards"]
    assert [(h["shift"], h["count"]) for h in hazards] == [("Siang", 2)]
