from datetime import date, datetime, timedelta

import pytest
from conftest import key

from pbmm.core import db
from pbmm.qhse import job_risk
from pbmm.qhse.tables import HazardEvent, PpeCount

JOB = "Periodic Service"


def work(s, i, correct=(), active=True, job=JOB):
    """Pekerjaan jam 08.00 sampai 10.00 WITA, yaitu 00.00 sampai 02.00 UTC."""
    day = datetime(2026, 1, 1) + timedelta(days=i)
    job_risk.add_job(s, job, "CAM-01", day.replace(hour=8), day.replace(hour=10), "uji")
    if active:
        s.add(PpeCount(camera="CAM-01", hour=day, shift="Siang", item="helmet", worn=1))
    for n, c in enumerate(correct):
        s.add(HazardEvent(camera="CAM-01", hazard="no_helmet", at=day + timedelta(minutes=10 + n), confidence=0.9, route="review", correct=c))
    s.flush()


def pick(s, job=JOB):
    return next(j for j in job_risk.summary(s)["jobs"] if j["job"] == job)


def test_dihitung_per_pekerjaan_bukan_per_kejadian(s):
    for i in range(12):
        work(s, i, (True,) * 5 if i < 3 else (False,) if i == 3 else ())
    r = pick(s)
    assert r["ready"] and (r["unsafe"]["hit"], r["unsafe"]["n"]) == (3, 12)
    assert r["unsafe"]["low"] < 3 / 12 < r["unsafe"]["high"] and r["incident"] is None


def test_kamera_mati_dan_hazard_belum_dicek_tidak_dianggap_aman(s):
    work(s, 0, active=False)
    work(s, 1, (None,))
    r = pick(s)
    assert (r["counted"], r["no_camera"], r["unchecked"], r["ready"], r["unsafe"]) == (0, 1, 1, False, None)


def test_insiden_menaikkan_peluang_pekerjaan_yang_sering_tidak_aman(s):
    for i in range(20):
        work(s, i, (True,) if i % 2 else ())
        work(s, i + 40, (True,) if i == 1 else (), job="Bongkar muat")
    job_risk.add_incident(s, "HSE-1", JOB, date(2026, 1, 2), "near_miss", "uji")
    s.flush()
    r = job_risk.summary(s)
    assert (r["follow"]["hit"], r["follow"]["n"]) == (1, 11)
    assert 0 < pick(s, "Bongkar muat")["incident"] < pick(s)["incident"] < 1


def test_rentang_menyempit_saat_data_bertambah():
    a, b = job_risk.chance(2, 10), job_risk.chance(20, 100)
    assert b["high"] - b["low"] < a["high"] - a["low"]


def test_catatan_ganda_dan_jam_terbalik_ditolak(s):
    work(s, 0)
    with pytest.raises(ValueError, match="sudah dicatat"):
        work(s, 0)
    with pytest.raises(ValueError, match="setelah jam mulai"):
        job_risk.add_job(s, JOB, "CAM-01", datetime(2026, 1, 1, 9), datetime(2026, 1, 1, 8), "uji")


def test_import_csv(s, tmp_path):
    f = tmp_path / "p.csv"
    f.write_text(f"pekerjaan,kamera,mulai,selesai\n{JOB},CAM-01,2026-01-01T08:00,2026-01-01T09:00\nLain,CAM-01,2026-01-01T08:00,2026-01-01T09:00\n")
    r = job_risk.import_csv(s, "pekerjaan", f)
    assert r["tersimpan"] == 1 and "baris 3" in r["ditolak"][0]
    f.write_text(f"nomor,pekerjaan,tanggal,jenis\nHSE-1,{JOB},2026-01-01,insiden\n")
    assert job_risk.import_csv(s, "insiden", f)["tersimpan"] == 1


def test_api_dan_hak_akses(web):
    job = {"job": JOB, "camera": "CAM-01", "started": "2026-01-01T08:00", "ended": "2026-01-01T09:00"}
    assert web.post("/api/qhse/jobs", headers=key("mekanik"), json=job).status_code == 403
    assert web.post("/api/qhse/jobs", headers=key("foreman"), json=job).status_code == 200
    assert web.post("/api/qhse/jobs", headers=key("foreman"), json={**job, "camera": "X"}).status_code == 422
    inc = {"number": "HSE-1", "job": JOB, "day": "2026-01-01", "kind": "near_miss"}
    assert web.post("/api/qhse/incidents", headers=key("foreman"), json=inc).status_code == 403
    assert web.post("/api/qhse/incidents", headers=key("qhse"), json=inc).status_code == 200
    r = web.get("/api/qhse/job-risk", headers=key("spv")).json()
    assert r["incidents"] == 1 and all(j["unsafe"] is None for j in r["jobs"])
    with db.session() as s:
        assert s.get(job_risk.Incident, "HSE-1").kind == "near_miss"
