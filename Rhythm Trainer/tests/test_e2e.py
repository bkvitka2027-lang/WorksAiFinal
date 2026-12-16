import pytest
from app.db import _connect


def _clear_sessions():
    with _connect() as conn:
        conn.execute("DELETE FROM sessions")
        conn.commit()


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_generate_and_save(client):
    r = client.post("/api/exercises/generate", json={"difficulty": "medium", "time_signature": "4/4"})
    assert r.status_code == 200
    ex = r.json()
    assert ex["time_signature"] == "4/4"
    assert 40 <= ex["bpm"] <= 200
    bars = ex.get("bars") or [ex["pattern"]]
    for bar in bars:
        total = sum(n["duration"] for n in bar)
        assert abs(total - 4.0) < 0.01
    r2 = client.post("/api/sessions", json={
        "exercise_id": ex["exercise_id"],
        "accuracy": 85.5,
        "time_signature": ex["time_signature"],
        "bpm": ex["bpm"],
        "duration_seconds": 30.0,
    })
    assert r2.status_code == 200
    assert r2.json()["accuracy"] == 85.5
    r3 = client.get("/api/sessions")
    assert r3.status_code == 200
    assert any(s["exercise_id"] == ex["exercise_id"] for s in r3.json())


def test_invalid_input(client):
    r = client.post("/api/exercises/generate", json={"difficulty": "medium", "time_signature": "5/4"})
    assert r.status_code == 422


def test_invalid_session_accuracy(client):
    r = client.post("/api/sessions", json={
        "exercise_id": "x",
        "accuracy": 150,
        "time_signature": "4/4",
        "bpm": 90,
        "duration_seconds": 30.0,
    })
    assert r.status_code == 422


def test_next_adaptive_no_history(client):
    _clear_sessions()
    r = client.get("/api/exercises/next")
    assert r.status_code == 200
    ex = r.json()
    assert ex["adapted"] is False
    assert ex["difficulty"] == "medium"


def test_chords_guitar(client):
    r = client.get("/api/chords?instrument=guitar")
    assert r.status_code == 200
    chords = r.json()
    assert len(chords) > 0
    assert any(c["name"] == "C" for c in chords)


def test_chords_ukulele(client):
    r = client.get("/api/chords?instrument=ukulele")
    assert r.status_code == 200
    chords = r.json()
    assert len(chords) > 0
    assert any(c["name"] == "C" for c in chords)


def test_ui_config(client):
    r = client.get("/api/ui-config")
    assert r.status_code == 200
    cfg = r.json()
    assert "time_signatures" in cfg
    assert "guitar" in cfg["instruments"]


def test_guide_terms(client):
    r = client.get("/api/guide")
    assert r.status_code == 200
    terms = r.json()
    assert len(terms) > 0
    assert any(t["term"] == "Такт" for t in terms)


def test_guide_search(client):
    r = client.get("/api/guide?q=акорд")
    assert r.status_code == 200
    terms = r.json()
    assert any(t["term"] == "Акорд" for t in terms)


def test_tunings(client):
    r = client.get("/api/tuner/tunings")
    assert r.status_code == 200
    data = r.json()
    instruments = {t["instrument"] for t in data}
    assert "guitar" in instruments
    assert "ukulele" in instruments
    assert "flute" in instruments
    assert "trumpet" in instruments


def test_tuning_guitar(client):
    r = client.get("/api/tuner/tuning/guitar")
    assert r.status_code == 200
    data = r.json()
    assert data["instrument"] == "guitar"
    assert len(data["strings"]) == 6


def test_tuner_note(client):
    r = client.get("/api/tuner/note", params={"freq": 440.0})
    assert r.status_code == 200
    data = r.json()
    assert data["note"] == "A"
    assert data["octave"] == 4
    assert abs(data["cents"]) < 1


def test_tuner_note_zero(client):
    r = client.get("/api/tuner/note", params={"freq": 0})
    assert r.status_code == 200
    data = r.json()
    assert data["note"] == "?"