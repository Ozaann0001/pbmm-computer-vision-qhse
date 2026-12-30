import copy
from datetime import date, datetime, time, timedelta

import cv2
import numpy as np
import pytest
from sqlalchemy import select

from pbmm.core import config, db
from pbmm.core.db import Alert, now
from pbmm.qhse import dataset, evaluate, hazards, pipeline, recommend
from pbmm.qhse.detect import Detection
from pbmm.qhse.tables import HazardEvent, PpeCount

PERSON = Detection("person", 0.9, (100, 100, 200, 400))
BARE = Detection("no_helmet", 0.8, (130, 95, 170, 140))
ROPE = Detection("no_helmet", 0.9, (600, 500, 640, 540))


class Fake:
    version = "fake"

    def __init__(self, dets):
        self.dets = dets

    def detect(self, frame, min_confidence):
        return [d for d in self.dets if d.confidence >= min_confidence]


@pytest.fixture
def cfg():
    c = copy.deepcopy(config.load("qhse"))
    c["cameras"][0]["permit"] = {"number": "IZIN-1", "valid_until": "2999-01-01"}
    c["cameras"][0]["zones"] = []
    return c


FRAME = np.zeros((720, 1280, 3), np.uint8)


def play(s, cfg, dets, n=3, at=None, runner=None):
    runner = runner or pipeline.CameraRunner(cfg["cameras"][0], Fake(dets), cfg)
    at = at or datetime(2026, 12, 27, 2)
    return [e for i in range(n) for e in runner.process(s, FRAME, at + timedelta(seconds=i))]


def test_ppe_must_belong_to_a_person():
    assert [h.kind for h in hazards.find([PERSON, BARE, ROPE], [], 1280, 720)] == ["no_helmet"]
    assert hazards.find([ROPE], [], 1280, 720) == []


def test_zone_uses_feet():
    zone = [{"hazard": "person_in_machine_zone", "polygon": [[0, 0.5], [0.5, 0.5], [0.5, 1], [0, 1]]}]
    assert len(hazards.find([PERSON], zone, 1280, 720)) == 1
    assert hazards.find([Detection("person", 0.9, (100, 100, 200, 350))], zone, 1280, 720) == []


def test_needs_permit(cfg):
    cam = cfg["cameras"][0]
    for permit in ({}, {"number": "A", "valid_until": "2020-01-01"}, {"number": None, "valid_until": "2999-01-01"}):
        cam["permit"] = permit
        with pytest.raises(pipeline.NotAllowed):
            pipeline.CameraRunner(cam, Fake([]), cfg)


def test_live_needs_approved_matrix(cfg):
    cfg["mode"] = "live"
    with pytest.raises(pipeline.NotAllowed, match="matriks"):
        pipeline.CameraRunner(cfg["cameras"][0], Fake([]), cfg)


def test_shipped_config_cannot_record():
    with pytest.raises(pipeline.NotAllowed):
        pipeline.run_camera("CAM-01")


def test_event_needs_several_frames_then_cools_down(s, cfg):
    assert play(s, cfg, [PERSON, BARE], n=2) == []
    assert len(play(s, cfg, [PERSON, BARE], n=20)) == 1


def test_shadow_never_alerts_and_live_does(s, cfg):
    cfg["matrix"]["alert_threshold"] = 1
    ev = play(s, cfg, [PERSON, BARE])[0]
    assert ev.route == "alert" and ev.shift == "Siang" and s.scalars(select(Alert)).all() == []
    cfg["mode"], cfg["matrix"]["approved_by"] = "live", "HSE"
    play(s, cfg, [PERSON, BARE], at=datetime(2026, 12, 27, 5))
    assert s.scalars(select(Alert)).one().pic == "Foreman"


def test_low_confidence_goes_to_review(s, cfg):
    cfg["matrix"]["alert_threshold"] = 1
    assert play(s, cfg, [PERSON, Detection("no_helmet", 0.5, BARE.box)])[0].route == "review"


def test_weight_grows_but_false_alarms_do_not_count(s, cfg):
    start = datetime(2026, 12, 1)
    for i in range(4):
        ev = play(s, cfg, [PERSON, BARE], at=start + timedelta(hours=i))[0]
    assert (ev.likelihood, ev.severity, ev.weight, ev.route) == (3, 4, 12, "alert")
    for e in s.scalars(select(HazardEvent)):
        e.correct = False
    s.flush()
    assert play(s, cfg, [PERSON, BARE], at=start + timedelta(hours=9))[0].likelihood == 2


def test_missing_severity_is_not_guessed(s, cfg):
    cfg["matrix"]["severity"] = {}
    ev = play(s, cfg, [PERSON, BARE])[0]
    assert ev.weight is None and ev.route == "review"


def test_ppe_counts(s, cfg):
    play(s, cfg, [PERSON, BARE, ROPE], n=4)
    row = s.scalars(select(PpeCount)).one()
    assert (row.item, row.worn, row.missing) == ("helmet", 0, 4)


@pytest.mark.parametrize("t,name", [(time(7), "Siang"), (time(18, 59), "Siang"), (time(19), "Malam"), (time(3), "Malam")])
def test_shift(t, name):
    assert hazards.shift_of(t, config.load("qhse")["shifts"]) == name


def test_recommendation_always_cites_or_escalates():
    for kind in config.load("hazard_actions")["hazards"]:
        r = recommend.for_hazard(kind)
        assert r["escalate"] or all(a["refs"] for a in r["actions"])
    assert recommend.for_hazard("person_near_mooring")["escalate"] == "Eskalasi ke HSE"
    assert recommend.for_hazard("belum_dikenal")["escalate"] == "Eskalasi ke HSE"


def test_summary_guard():
    good = "Pakai safety helmet sesuai JSA-CONTOH-01 Periodic Service butir 1.1."
    assert recommend.check_summary(good, "no_helmet") == []
    assert recommend.check_summary("Pakai safety helmet.", "no_helmet")
    assert recommend.check_summary(good + " Jaga jarak 15 meter.", "no_helmet")
    assert recommend.check_summary("Jaga jarak aman.", "person_near_mooring")


def test_purge(s, cfg):
    old = play(s, cfg, [PERSON, BARE], at=now() - timedelta(days=40))[0]
    path = config.storage_dir() / old.snapshot
    assert path.exists() and pipeline.purge(s, 30) == 1
    assert not path.exists() and old.snapshot is None


def test_run_camera_reads_video(tmp_path, cfg, monkeypatch):
    path = tmp_path / "v.mp4"
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
    for _ in range(30):
        out.write(np.zeros((240, 320, 3), np.uint8))
    out.release()
    cfg["cameras"][0]["source"] = str(path)
    monkeypatch.setattr(pipeline.config, "load", lambda _: cfg)
    monkeypatch.setattr(pipeline, "load", lambda _: Fake([]))
    sends = []
    monkeypatch.setattr(pipeline.alerts, "deliver", sends.append)
    assert pipeline.run_camera("CAM-01", sample_fps=2) == 6
    assert len(sends) == 1  # webhook yang mati tidak boleh ditunggu di setiap frame


def test_dataset_split_keeps_groups_apart(tmp_path):
    rows = ["image,label,group"]
    for i in range(20):
        cv2.imwrite(str(tmp_path / f"{i}.png"), np.random.default_rng(i // 2).integers(0, 255, (64, 64, 3), np.uint8))
        (tmp_path / f"{i}.txt").write_text("0 0.5 0.5 0.2 0.2\n")
        rows.append(f"{i}.png,{i}.txt,G{i // 2}")
    (tmp_path / "m.csv").write_text("\n".join(rows))
    r = dataset.build(tmp_path / "m.csv", ["person"], tmp_path / "out")
    assert sum(r["foto"].values()) == 20 and r["mirip_dengan_data_uji"] == []
    (tmp_path / "0.txt").write_text("7 0.5 0.5 0.2 0.2\n")
    with pytest.raises(ValueError, match="format YOLO"):
        dataset.build(tmp_path / "m.csv", ["person"], tmp_path / "out2")


def test_permit_dates_accept_yaml_dates():
    pipeline.check_permit({"id": "C", "permit": {"number": "1", "valid_until": date(2999, 1, 1)}}, db.today())


def test_average_precision_known_answers():
    truth = {"a": np.array([[0, 0, 10, 10]]), "b": np.array([[0, 0, 10, 10]])}
    good, off = np.array([0, 0, 10, 10]), np.array([50, 50, 60, 60])
    hit, _ = evaluate.match([("a", 0.9, good), ("a", 0.8, good), ("b", 0.7, off)], truth)
    assert hit.tolist() == [True, False, False]  # deteksi ganda dihitung salah
    assert evaluate.average_precision(hit, 2) == 0.5
    assert evaluate.average_precision(np.array([False, True]), 1) == 0.5


def test_public_data_never_passes_the_gate(tmp_path, monkeypatch):
    for sub in ("images", "labels"):
        (tmp_path / sub / "test").mkdir(parents=True)
    cv2.imwrite(str(tmp_path / "images/test/1.png"), np.zeros((100, 100, 3), np.uint8))
    (tmp_path / "labels/test/1.txt").write_text("0 0.5 0.5 0.2 0.2\n1 0.2 0.2 0.1 0.1\n")
    (tmp_path / "data.yaml").write_text(f"path: {tmp_path}\ntest: images/test\nnames: [Person, helmet, boots]\n")

    class Perfect:
        def raw(self, frame, c):
            return [Detection("Person", 0.9, (40, 40, 60, 60)), Detection("helmet", 0.9, (15, 15, 25, 25))]

    monkeypatch.setattr(evaluate.detect, "load", lambda _: Perfect())
    args = ["--weights", "x.pt", "--data", str(tmp_path / "data.yaml"), "--data-source"]
    r = evaluate.main([*args, "pbmm"])
    assert r["mAP50"] == 1 and r["per_kelas"]["boots"] is None and r["lolos_decision_point_2"]
    assert not evaluate.main([*args, "publik"])["lolos_decision_point_2"]


def test_password_kamera_hanya_dari_env(monkeypatch):
    with pytest.raises(ValueError, match="password"):
        pipeline.camera_source({"id": "C", "source": "rtsp://user:contoh@kamera/1"})
    monkeypatch.setenv("CAM_X", "rtsp://user:contoh@kamera/1")
    assert pipeline.camera_source({"id": "C", "source": "env:CAM_X"}).endswith("kamera/1")
    assert pipeline.camera_source({"id": "C", "source": 0}) == 0
