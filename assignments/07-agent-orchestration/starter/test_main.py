import pytest
from fastapi.testclient import TestClient

import main

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """Give every test an isolated temporary SQLite database."""
    db_file = tmp_path / "test_recipes.db"
    monkeypatch.setattr(main, "DB_PATH", db_file)
    main.init_db()


def test_create_and_get_recipe():
    r = client.post(
        "/recipes",
        json={"title": "Pancakes", "ingredients": ["flour", "milk"], "tags": ["breakfast"]},
    )
    assert r.status_code == 200
    rid = r.json()["id"]
    r2 = client.get(f"/recipes/{rid}")
    assert r2.status_code == 200
    assert r2.json()["title"] == "Pancakes"
    assert r2.json()["tags"] == ["breakfast"]


def test_list_recipes():
    client.post("/recipes", json={"title": "Toast"})
    r = client.get("/recipes")
    assert r.status_code == 200
    assert any(rec["title"] == "Toast" for rec in r.json())


def test_unknown_recipe_404():
    r = client.get("/recipes/99999")
    assert r.status_code == 404


# --- Task A: Shopping list tests ---


def test_shopping_list_merges_and_deduplicates():
    r1 = client.post(
        "/recipes",
        json={"title": "Pancakes", "ingredients": ["Flour", "milk", "eggs"]},
    ).json()["id"]
    r2 = client.post(
        "/recipes",
        json={"title": "Waffles", "ingredients": [" flour ", "butter", "MILK"]},
    ).json()["id"]

    res = client.get("/shopping-list", params={"ids": f"{r1},{r2}"})
    assert res.status_code == 200
    assert res.json() == {
        "recipe_ids": [r1, r2],
        "ingredients": ["Flour", "milk", "eggs", "butter"],
    }


def test_shopping_list_deduplicates_duplicate_ids_and_empty_ingredients():
    r1 = client.post("/recipes", json={"title": "Plain", "ingredients": []}).json()["id"]
    r2 = client.post(
        "/recipes", json={"title": "Tea", "ingredients": ["water", "tea bag"]}
    ).json()["id"]

    res = client.get("/shopping-list", params={"ids": f"{r1},{r2},{r2}"})
    assert res.status_code == 200
    assert res.json() == {
        "recipe_ids": [r1, r2],
        "ingredients": ["water", "tea bag"],
    }


def test_shopping_list_unknown_id_404():
    r1 = client.post("/recipes", json={"title": "Toast", "ingredients": ["bread"]}).json()["id"]
    res = client.get("/shopping-list", params={"ids": f"{r1},99999"})
    assert res.status_code == 404
    assert "99999" in res.json()["detail"]


@pytest.mark.parametrize("bad_ids", ["", "   ", "1,,2", "abc", "0", "-3"])
def test_shopping_list_rejects_invalid_ids(bad_ids):
    res = client.get("/shopping-list", params={"ids": bad_ids})
    assert res.status_code == 400


# --- Task B: Tag filter tests ---


def test_list_recipes_filters_by_tag():
    client.post("/recipes", json={"title": "Pancakes", "tags": ["breakfast", "sweet"]})
    client.post("/recipes", json={"title": "Omelette", "tags": ["Breakfast", "savory"]})
    client.post("/recipes", json={"title": "Pasta", "tags": ["dinner"]})

    r = client.get("/recipes", params={"tag": "breakfast"})
    assert r.status_code == 200
    titles = [rec["title"] for rec in r.json()]
    assert titles == ["Pancakes", "Omelette"]


def test_list_recipes_tag_filter_trims_and_ignores_case():
    client.post("/recipes", json={"title": "Smoothie", "tags": [" Vegan ", "quick"]})
    r = client.get("/recipes", params={"tag": "  VEGAN  "})
    assert r.status_code == 200
    assert [rec["title"] for rec in r.json()] == ["Smoothie"]


def test_list_recipes_tag_no_match_returns_empty():
    client.post("/recipes", json={"title": "Salad", "tags": ["lunch"]})
    r = client.get("/recipes", params={"tag": "dessert"})
    assert r.status_code == 200
    assert r.json() == []


def test_list_recipes_blank_tag_returns_all():
    client.post("/recipes", json={"title": "A", "tags": ["one"]})
    client.post("/recipes", json={"title": "B", "tags": ["two"]})
    r = client.get("/recipes", params={"tag": "   "})
    assert r.status_code == 200
    assert [rec["title"] for rec in r.json()] == ["A", "B"]
