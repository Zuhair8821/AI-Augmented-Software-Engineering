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
import math
import re
import sqlite3
from contextlib import closing
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import NamedTuple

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


_QTY_TOKEN = (
    r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)"
    r"(?![/.\d])"
)
LEADING_QUANTITY_RE = re.compile(
    rf"^(?P<lead>\s*)"
    rf"(?P<low>{_QTY_TOKEN})"
    rf"(?:(?P<range_sep>\s*[-–]\s*)(?P<high>{_QTY_TOKEN}))?"
    rf"(?P<sep>\s*)(?P<rest>.*)$"
)


class ParsedQuantity(NamedTuple):
    lead: str
    low: Decimal
    range_sep: str | None
    high: Decimal | None
    sep: str
    rest: str


class ScaledRecipeOut(BaseModel):
    id: int
    title: str
    ingredients: list[str]
    tags: list[str]
    scale_factor: float


def _parse_single_quantity(token: str) -> Decimal | None:
    """Parse a mixed number, simple fraction, decimal, or integer into Decimal."""
    parts = token.split()
    try:
        if len(parts) == 2 and "/" in parts[1]:
            whole = Decimal(parts[0])
            num_s, den_s = parts[1].split("/", 1)
            den = Decimal(den_s)
            if den == 0:
                return None
            return whole + (Decimal(num_s) / den)
        if "/" in token:
            num_s, den_s = token.split("/", 1)
            den = Decimal(den_s)
            if den == 0:
                return None
            return Decimal(num_s) / den
        return Decimal(token)
    except (InvalidOperation, ZeroDivisionError):
        return None


def _parse_leading_quantity(ingredient: str) -> ParsedQuantity | None:
    """Parse a leading quantity or numeric range from an ingredient string.

    Supports integers, decimals, simple fractions, mixed numbers, and ranges
    such as `"2-3 cloves garlic"` or `"1/2-1 tsp salt"`. Returns `None` if there
    is no valid leading quantity or if a fraction has a zero denominator.
    """
    match = LEADING_QUANTITY_RE.match(ingredient)
    if not match:
        return None

    low = _parse_single_quantity(match.group("low"))
    if low is None:
        return None

    range_sep = match.group("range_sep")
    high: Decimal | None = None
    if match.group("high") is not None:
        high = _parse_single_quantity(match.group("high"))
        if high is None:
            return None

    return ParsedQuantity(
        lead=match.group("lead"),
        low=low,
        range_sep=range_sep,
        high=high,
        sep=match.group("sep"),
        rest=match.group("rest"),
    )


MIN_SCALED_QUANTITY = Decimal("1e-9")
MAX_SCALED_QUANTITY = Decimal("1e12")


def _scale_and_format(value: Decimal, factor_dec: Decimal) -> str:
    """Scale `value` by `factor_dec` and return plain fixed-point text."""
    scaled = value * factor_dec
    if not scaled.is_finite():
        raise ValueError("scaled quantity out of supported range")
    if value > 0 and (scaled < MIN_SCALED_QUANTITY or scaled > MAX_SCALED_QUANTITY):
        raise ValueError("scaled quantity out of supported range")

    if scaled == 0:
        return "0"

    if abs(scaled) >= Decimal("0.0001"):
        rounded = scaled.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        text = format(rounded, "f")
    else:
        # Preserve 4 significant digits in plain decimal notation (never 1e-05).
        exponent = scaled.adjusted()
        precision = max(4, -exponent + 3)
        quant = Decimal(1).scaleb(-precision)
        rounded = scaled.quantize(quant, rounding=ROUND_HALF_UP)
        text = format(rounded, "f")

    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def scale_ingredient(ingredient: str, factor: float) -> str:
    """Scale a leading quantity or numeric range in `ingredient` by `factor`."""
    if not math.isfinite(factor) or factor <= 0:
        raise ValueError("factor must be a finite number greater than 0")

    parsed = _parse_leading_quantity(ingredient)
    if parsed is None:
        return ingredient

    factor_dec = Decimal(str(factor))
    low_str = _scale_and_format(parsed.low, factor_dec)
    if parsed.high is not None and parsed.range_sep is not None:
        high_str = _scale_and_format(parsed.high, factor_dec)
        qty_str = f"{low_str}{parsed.range_sep}{high_str}"
    else:
        qty_str = low_str
    return f"{parsed.lead}{qty_str}{parsed.sep}{parsed.rest}"


@app.get("/recipes/{recipe_id}/scaled", response_model=ScaledRecipeOut)
def get_scaled_recipe(
    recipe_id: int,
    factor: float = Query(..., description="Finite positive scale multiplier (> 0)"),
) -> ScaledRecipeOut:
    if not math.isfinite(factor) or factor <= 0:
        raise HTTPException(
            status_code=400,
            detail="factor must be a finite number greater than 0",
        )
    with closing(get_db()) as conn:
        row = conn.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="unknown recipe")
    recipe = _row_to_recipe(row)
    try:
        scaled_ingredients = [
            scale_ingredient(item, factor) for item in recipe["ingredients"]
        ]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ScaledRecipeOut(
        id=recipe["id"],
        title=recipe["title"],
        ingredients=scaled_ingredients,
        tags=recipe["tags"],
        scale_factor=factor,
    )
