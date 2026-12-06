"""Habit Tracker — starter app for Week 6.

A tiny FastAPI service for habits and daily check-ins. You'll add features on
branches, open PRs, and compare your manual review with an AI reviewer.

Run:
    pip install -r requirements.txt
    uvicorn main:app --reload
Test:
    pytest
"""

import re
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, field_validator

DB_PATH = Path(__file__).parent / "habits.db"
MAX_HABIT_NAME_LENGTH = 100
ISO_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)

app = FastAPI(title="Habit Tracker")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(get_db()) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS habits (
                id   INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL
            )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS checkins (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                habit_id INTEGER NOT NULL,
                day      TEXT NOT NULL,
                FOREIGN KEY (habit_id) REFERENCES habits (id)
            )""")
        conn.commit()


init_db()


class HabitIn(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("habit name must not be empty")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
            raise ValueError("habit name must not contain control characters")
        if len(cleaned) > MAX_HABIT_NAME_LENGTH:
            raise ValueError(
                f"habit name must be at most {MAX_HABIT_NAME_LENGTH} characters"
            )
        return cleaned


class CheckinIn(BaseModel):
    day: str  # ISO date, e.g. "2026-09-22"

    @field_validator("day")
    @classmethod
    def validate_day(cls, value: str) -> str:
        if not ISO_DATE_RE.fullmatch(value):
            raise ValueError(
                "day must be a valid ISO date in YYYY-MM-DD format (e.g. 2026-09-22)"
            )
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"day is not a valid calendar date: '{value}'") from exc
        return value


class StreakOut(BaseModel):
    habit_id: int
    streak: int
    as_of: str


def get_today() -> date:
    """Return today's date (isolated for deterministic testing)."""
    return date.today()


def calculate_streak(days: Iterable[str], today: date | None = None) -> int:
    """Count consecutive days with a check-in ending on `today` (inclusive).

    Duplicate check-ins on the same day count once. Future dates and malformed
    or non-canonical (non-YYYY-MM-DD) date strings are ignored so corrupt rows
    never break the calculation.
    """
    reference_day = today if today is not None else get_today()
    valid_days: set[date] = set()
    for raw_day in days:
        if not isinstance(raw_day, str) or not ISO_DATE_RE.fullmatch(raw_day):
            continue
        try:
            parsed = date.fromisoformat(raw_day)
        except ValueError:
            continue
        if parsed <= reference_day:
            valid_days.add(parsed)

    streak = 0
    cursor = reference_day
    while cursor in valid_days:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


@app.post("/habits")
def create_habit(habit: HabitIn):
    with closing(get_db()) as conn:
        cur = conn.execute("INSERT INTO habits (name) VALUES (?)", (habit.name,))
        conn.commit()
        return {"id": cur.lastrowid, "name": habit.name}


@app.get("/habits")
def list_habits():
    with closing(get_db()) as conn:
        rows = conn.execute("SELECT id, name FROM habits ORDER BY id").fetchall()
    return [dict(r) for r in rows]


@app.post("/habits/{habit_id}/checkin")
def add_checkin(habit_id: int, checkin: CheckinIn):
    with closing(get_db()) as conn:
        habit = conn.execute(
            "SELECT id FROM habits WHERE id = ?", (habit_id,)
        ).fetchone()
        if habit is None:
            raise HTTPException(status_code=404, detail="unknown habit")
        conn.execute(
            "INSERT INTO checkins (habit_id, day) VALUES (?, ?)",
            (habit_id, checkin.day),
        )
        conn.commit()
    return {"habit_id": habit_id, "day": checkin.day}


@app.get("/habits/{habit_id}/checkins")
def list_checkins(habit_id: int):
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT day FROM checkins WHERE habit_id = ? ORDER BY day", (habit_id,)
        ).fetchall()
    return [r["day"] for r in rows]


@app.get("/habits/{habit_id}/streak", response_model=StreakOut)
def get_streak(habit_id: int) -> StreakOut:
    with closing(get_db()) as conn:
        habit = conn.execute(
            "SELECT id FROM habits WHERE id = ?", (habit_id,)
        ).fetchone()
        if habit is None:
            raise HTTPException(status_code=404, detail="unknown habit")
        rows = conn.execute(
            "SELECT DISTINCT day FROM checkins WHERE habit_id = ?", (habit_id,)
        ).fetchall()

    today = get_today()
    streak = calculate_streak((r["day"] for r in rows), today=today)
    return StreakOut(habit_id=habit_id, streak=streak, as_of=today.isoformat())
