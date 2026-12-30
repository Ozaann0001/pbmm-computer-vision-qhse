"""Nilai tepat di batas aturan. Kesalahan < dan <= tidak terlihat dari nilai yang jauh dari batas."""

from datetime import date, datetime, time, timedelta

import pytest

from pbmm.core import config, db
from pbmm.qhse import hazards, job_risk, pipeline
from pbmm.qhse.detect import Detection
from pbmm.qhse.tables import HazardEvent

DET, MATRIX = {"alert_confidence": 0.6}, {"alert_threshold": 10}


@pytest.mark.parametrize("confidence,weight,route", [(0.6, 10, "alert"), (0.59, 10, "review"), (0.6, 9, "logged"), (0.9, None, "review")])
def test_route_at_the_threshold(confidence, weight, route):
    assert hazards.route(confidence, weight, DET, MATRIX) == route


def test_foot_on_the_zone_line_counts():
    zone = [{"hazard": "person_in_machine_zone", "polygon": [[0, 0.5], [0.5, 0.5], [0.5, 1], [0, 1]]}]
    on_line = Detection("person", 0.9, (100, 100, 200, 360))
    assert len(hazards.find([on_line], zone, 1280, 720)) == 1


def test_cooldown_ends_exactly_on_time():
    h, at = hazards.Hazard("no_helmet", 0.8, (0, 0, 1, 1)), datetime(2026, 12, 1)
    sm = hazards.Smoother(persist=1, window=5, cooldown=120)
    assert [len(sm.update([h], at + timedelta(seconds=t))) for t in (0, 119, 120)] == [1, 0, 1]


def test_permit_is_valid_on_its_last_day():
    cam = {"id": "CAM-01", "permit": {"number": "A", "valid_until": "2026-12-31"}}
    pipeline.check_permit(cam, date(2026, 12, 31))
    with pytest.raises(pipeline.NotAllowed, match="habis"):
        pipeline.check_permit(cam, date(2027, 1, 1))


def test_recent_count_window(s):
    at = datetime(2026, 12, 31)
    for when in (at - timedelta(days=30, seconds=1), at - timedelta(days=30), at):
        s.add(HazardEvent(camera="CAM-01", hazard="no_helmet", at=when, confidence=0.9, route="logged"))
    s.flush()
    assert pipeline.recent_count(s, "CAM-01", "no_helmet", at, 30) == 1


def test_camera_stops_at_max_frames(tmp_path, monkeypatch):
    import copy

    import cv2
    import numpy as np

    c = copy.deepcopy(config.load("qhse"))
    path = tmp_path / "v.mp4"
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
    for _ in range(30):
        out.write(np.zeros((240, 320, 3), np.uint8))
    out.release()
    c["cameras"][0] |= {"source": str(path), "permit": {"number": "A", "valid_until": "2999-01-01"}}
    monkeypatch.setattr(pipeline.config, "load", lambda _: c)
    monkeypatch.setattr(pipeline, "load", lambda _: type("D", (), {"version": "x", "detect": lambda *_: []})())
    assert pipeline.run_camera("CAM-01", sample_fps=2, max_frames=3) == 3


def test_jobs_may_touch_but_not_overlap(s):
    job, day = config.load("qhse")["jobs"][0], datetime(2026, 12, 1)
    add = lambda a, b: job_risk.add_job(s, job, "CAM-01", day + timedelta(hours=a), day + timedelta(hours=b), "uji")  # noqa: E731
    add(8, 10)
    add(10, 12)
    add(6, 8)
    with pytest.raises(ValueError, match="sudah dicatat"):
        add(11, 13)


def test_incident_today_is_accepted(s):
    job = config.load("qhse")["jobs"][0]
    assert job_risk.add_incident(s, "1", job, db.today(), "insiden", "uji").number == "1"
    with pytest.raises(ValueError, match="masa depan"):
        job_risk.add_incident(s, "2", job, db.today() + timedelta(days=1), "insiden", "uji")


def test_chance_appears_at_the_minimum_number_of_jobs(s):
    first, other = config.load("qhse")["jobs"][:2]
    need = config.load("qhse")["job_risk"]["min_jobs"]

    def add(i):
        at = datetime(2026, 11, 1, 8) + timedelta(days=i)
        job_risk.add_job(s, first, "CAM-01", at, at + timedelta(hours=1), "uji")
        s.add(HazardEvent(camera="CAM-01", hazard="no_helmet", at=at - timedelta(hours=8), confidence=0.9, route="logged", correct=True))
        s.flush()

    def ready():
        return {r["job"]: r["ready"] for r in job_risk.summary(s)["jobs"]}

    for i in range(need - 1):
        add(i)
    assert not ready()[first]
    add(need)
    job_risk.add_incident(s, "1", other, date(2026, 11, 2), "insiden", "uji")
    assert ready()[first] and not ready()[other]
    assert {r["job"]: r["incidents"] for r in job_risk.summary(s)["jobs"]}[other] == 1


@pytest.mark.parametrize("clock,shift", [("06:59", "Malam"), ("07:00", "Siang"), ("18:59", "Siang"), ("19:00", "Malam")])
def test_shift_changes_exactly_on_the_hour(clock, shift):
    assert hazards.shift_of(time.fromisoformat(clock), config.load("qhse")["shifts"]) == shift
