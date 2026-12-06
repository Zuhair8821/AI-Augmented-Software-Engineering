import pytest
from fastapi.testclient import TestClient

import main

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """Give every test a fresh temporary SQLite database."""
    db_file = tmp_path / "test_habits.db"
    monkeypatch.setattr(main, "DB_PATH", db_file)
    main.init_db()


def test_create_and_list_habit():
    r = client.post("/habits", json={"name": "Read 20 minutes"})
    assert r.status_code == 200
    hid = r.json()["id"]
    r2 = client.get("/habits")
    assert r2.status_code == 200
    assert any(h["id"] == hid for h in r2.json())


def test_checkin_flow():
    hid = client.post("/habits", json={"name": "Stretch"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": "2026-09-22"})
    assert r.status_code == 200
    r2 = client.get(f"/habits/{hid}/checkins")
    assert r2.json() == ["2026-09-22"]


def test_checkin_unknown_habit_404():
    r = client.post("/habits/99999/checkin", json={"day": "2026-09-22"})
    assert r.status_code == 404


# --- Habit name validation tests ---


@pytest.mark.parametrize("bad_name", ["", "   ", "\t\n"])
def test_create_habit_rejects_empty_or_whitespace_name(bad_name):
    r = client.post("/habits", json={"name": bad_name})
    assert r.status_code == 422
    messages = [err["msg"] for err in r.json()["detail"]]
    assert any("habit name must not be empty" in msg for msg in messages)


def test_create_habit_trims_surrounding_whitespace():
    r = client.post("/habits", json={"name": "  Drink water  "})
    assert r.status_code == 200
    assert r.json()["name"] == "Drink water"


def test_create_habit_accepts_max_length_and_rejects_over_limit():
    ok = client.post("/habits", json={"name": "a" * 100})
    assert ok.status_code == 200
    assert len(ok.json()["name"]) == 100

    bad = client.post("/habits", json={"name": "a" * 101})
    assert bad.status_code == 422
    messages = [err["msg"] for err in bad.json()["detail"]]
    assert any("at most 100 characters" in msg for msg in messages)


@pytest.mark.parametrize("bad_name", ["Read\nbooks", "Read\n", "Read\x00"])
def test_create_habit_rejects_control_characters(bad_name):
    r = client.post("/habits", json={"name": bad_name})
    assert r.status_code == 422
    messages = [err["msg"] for err in r.json()["detail"]]
    assert any("control characters" in msg for msg in messages)


def test_create_habit_rejected_input_does_not_persist():
    r = client.post("/habits", json={"name": "   "})
    assert r.status_code == 422
    assert client.get("/habits").json() == []


# --- Check-in day validation tests ---


@pytest.mark.parametrize(
    "bad_day",
    [
        "",
        "   ",
        "not-a-date",
        "09/22/2026",
        "2026-9-2",
        "20260922",
        "2026-09-22T10:00:00",
        " 2026-09-22 ",
        "2026-09-22\n",
        "٢٠٢٦-٠٩-٢٢",
    ],
)
def test_checkin_rejects_malformed_day_format(bad_day):
    hid = client.post("/habits", json={"name": "Walk"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": bad_day})
    assert r.status_code == 422
    messages = [err["msg"] for err in r.json()["detail"]]
    assert any("YYYY-MM-DD" in msg for msg in messages)
    assert client.get(f"/habits/{hid}/checkins").json() == []


@pytest.mark.parametrize("impossible_day", ["2026-02-30", "2026-13-01", "2025-02-29"])
def test_checkin_rejects_impossible_calendar_date(impossible_day):
    hid = client.post("/habits", json={"name": "Walk"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": impossible_day})
    assert r.status_code == 422
    messages = [err["msg"] for err in r.json()["detail"]]
    assert any("not a valid calendar date" in msg for msg in messages)


def test_checkin_accepts_valid_leap_day():
    hid = client.post("/habits", json={"name": "Walk"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": "2024-02-29"})
    assert r.status_code == 200
    assert r.json() == {"habit_id": hid, "day": "2024-02-29"}
