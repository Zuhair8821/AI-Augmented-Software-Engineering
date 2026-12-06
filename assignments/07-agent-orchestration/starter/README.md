# Starter — Recipe Box

A tiny FastAPI + SQLite service with a static frontend. Your playground for concurrent
agents and a generator–critic loop.

## Setup
```bash
pip install -r requirements.txt
pytest                      # 3 tests should pass
uvicorn main:app --reload   # http://localhost:8000  (UI at /, docs at /docs)
```

## Endpoints
- `POST /recipes` `{ "title": ..., "ingredients": [...], "tags": [...] }`
- `GET /recipes` (optional `?tag=breakfast` case-insensitive tag filter)
- `GET /recipes/{id}`
- `GET /shopping-list?ids=1,2,3` — merges and deduplicates ingredients across recipe IDs
- `GET /recipes/{id}/scaled?factor=2` — returns a recipe with scaled ingredient quantities

## Parallel work with git worktrees
```bash
git worktree add ../recipe-task-a -b week8-task-a
git worktree add ../recipe-task-b -b week8-task-b
```

## Files
- `main.py` — the app
- `static/index.html` — minimal UI
- `test_main.py` — pytest suite
- `docs/TASKS.md` — independent tasks (safe to run in parallel)
- `writeup.md` — Week 8 concurrency notes, generator–critic transcript, and reflection
