# Habit Tracker

A tiny FastAPI + SQLite service for habits and daily check-ins.

## Setup
```bash
pip install -r requirements-dev.txt
pytest                      # run the test suite
uvicorn main:app --reload   # http://localhost:8000  (docs at /docs)
```

## Guardrails
Run all deterministic checks from `starter/` before committing or opening a PR:

```bash
ruff check .       # lint: syntax errors, unused imports/vars, import order, bugbear patterns
black --check .    # formatting: verifies consistent 88-char Black formatting without modifying files
pytest             # tests: runs unit & API tests (exits non-zero on any failure)
```

To auto-format before re-checking:
```bash
black . && ruff check --fix .
```

## Endpoints
- `POST /habits` `{ "name": ... }` — trims whitespace; rejects empty/blank, control-char, or >100-char names with HTTP `422`
- `GET /habits`
- `POST /habits/{id}/checkin` `{ "day": "2026-09-22" }` — requires a valid canonical `YYYY-MM-DD` calendar date; rejects malformed/impossible dates with HTTP `422`
- `GET /habits/{id}/checkins`
- `GET /habits/{id}/streak` — returns `{ "habit_id": id, "streak": count, "as_of": "YYYY-MM-DD" }`

## Files
- `main.py` — FastAPI application and SQLite persistence
- `test_main.py` — pytest unit and API test suite
- `pyproject.toml` — `black` and `ruff` configuration
- `requirements-dev.txt` — runtime + lint/format dev dependencies
- `docs/TASKS.md` — feature task list
- `writeup.md` — Week 6 guardrails and human-vs-AI code review writeup
