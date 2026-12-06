"""Recipe Box — starter app for Week 7.

A tiny FastAPI service for recipes and tags, with a static frontend. Use it as the
playground for concurrent multi-agent work and a generator-critic loop.

Run:
    pip install -r requirements.txt
    uvicorn main:app --reload
    # open http://localhost:8000/
Test:
    pytest
"""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

BASE = Path(__file__).parent
DB_PATH = BASE / "recipes.db"

app = FastAPI(title="Recipe Box")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(get_db()) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS recipes (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT NOT NULL,
                ingredients TEXT NOT NULL,  -- JSON list of strings
                tags        TEXT NOT NULL   -- JSON list of strings
            )"""
        )
        conn.commit()


init_db()


class RecipeIn(BaseModel):
    title: str
    ingredients: list[str] = []
    tags: list[str] = []


def _row_to_recipe(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "ingredients": json.loads(row["ingredients"]),
        "tags": json.loads(row["tags"]),
    }


def _parse_recipe_ids(ids: str) -> list[int]:
    """Parse a comma-separated string of positive integer recipe IDs."""
    raw_parts = [part.strip() for part in ids.split(",")]
    if not ids.strip() or any(not part for part in raw_parts):
        raise HTTPException(
            status_code=400,
            detail="ids must be a comma-separated list of positive integers",
        )

    unique_ids: list[int] = []
    seen: set[int] = set()
    for part in raw_parts:
        try:
            rid = int(part)
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"invalid recipe id: '{part}'",
            ) from exc
        if rid <= 0:
            raise HTTPException(
                status_code=400,
                detail=f"recipe id must be positive: {rid}",
            )
        if rid not in seen:
            seen.add(rid)
            unique_ids.append(rid)
    return unique_ids


@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")


@app.post("/recipes")
def create_recipe(recipe: RecipeIn):
    with closing(get_db()) as conn:
        cur = conn.execute(
            "INSERT INTO recipes (title, ingredients, tags) VALUES (?, ?, ?)",
            (recipe.title, json.dumps(recipe.ingredients), json.dumps(recipe.tags)),
        )
        conn.commit()
        rid = cur.lastrowid
    return {"id": rid, **recipe.model_dump()}


@app.get("/recipes")
def list_recipes(tag: str | None = None):
    with closing(get_db()) as conn:
        rows = conn.execute("SELECT * FROM recipes ORDER BY id").fetchall()
    recipes = [_row_to_recipe(r) for r in rows]
    if tag is None or not tag.strip():
        return recipes
    target = tag.strip().lower()
    return [
        recipe
        for recipe in recipes
        if any(t.strip().lower() == target for t in recipe["tags"])
    ]


@app.get("/recipes/{recipe_id}")
def get_recipe(recipe_id: int):
    with closing(get_db()) as conn:
        row = conn.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="unknown recipe")
    return _row_to_recipe(row)


@app.get("/shopping-list")
def get_shopping_list(ids: str = Query(..., description="Comma-separated recipe IDs")):
    recipe_ids = _parse_recipe_ids(ids)
    placeholders = ",".join("?" for _ in recipe_ids)
    with closing(get_db()) as conn:
        rows = conn.execute(
            f"SELECT id, ingredients FROM recipes WHERE id IN ({placeholders})",
            recipe_ids,
        ).fetchall()

    by_id = {row["id"]: json.loads(row["ingredients"]) for row in rows}
    missing = [rid for rid in recipe_ids if rid not in by_id]
    if missing:
        raise HTTPException(
            status_code=404,
            detail=f"unknown recipe id(s): {missing}",
        )

    merged: list[str] = []
    seen_ingredients: set[str] = set()
    for rid in recipe_ids:
        for item in by_id[rid]:
            cleaned = item.strip()
            if not cleaned:
                continue
            key = cleaned.lower()
            if key not in seen_ingredients:
                seen_ingredients.add(key)
                merged.append(cleaned)

    return {"recipe_ids": recipe_ids, "ingredients": merged}
