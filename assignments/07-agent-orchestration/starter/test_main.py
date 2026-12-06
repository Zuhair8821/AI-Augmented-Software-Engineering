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


# --- Task C: Ingredient scaling tests (Round 3 final) ---


def test_scaled_recipe_doubles_integers_decimals_fractions_and_mixed_numbers():
    rid = client.post(
        "/recipes",
        json={
            "title": "Bread",
            "ingredients": [
                "200 g flour",
                "200g sugar",
                "1.5 cups water",
                "1/2 tsp salt",
                "1 1/2 cups oats",
                "1/0 tsp invalid",
                "pinch of cinnamon",
            ],
            "tags": ["baking"],
        },
    ).json()["id"]

    r = client.get(f"/recipes/{rid}/scaled", params={"factor": 2})
    assert r.status_code == 200
    assert r.json() == {
        "id": rid,
        "title": "Bread",
        "ingredients": [
            "400 g flour",
            "400g sugar",
            "3 cups water",
            "1 tsp salt",
            "3 cups oats",
            "1/0 tsp invalid",
            "pinch of cinnamon",
        ],
        "tags": ["baking"],
        "scale_factor": 2.0,
    }


def test_scaled_recipe_handles_ranges_and_leaves_malformed_tokens_unchanged():
    rid = client.post(
        "/recipes",
        json={
            "title": "Garlic Pasta",
            "ingredients": [
                "2-3 cloves garlic",
                "1 - 2 tbsp olive oil",
                "1/2-1 tsp chili flakes",
                "1/2/3 cups malformed",
                "1.2.3 cups malformed",
                "1/2.5 cups malformed",
                "1 1/0 cups malformed",
            ],
        },
    ).json()["id"]

    r = client.get(f"/recipes/{rid}/scaled", params={"factor": 2})
    assert r.status_code == 200
    assert r.json()["ingredients"] == [
        "4-6 cloves garlic",
        "2 - 4 tbsp olive oil",
        "1-2 tsp chili flakes",
        "1/2/3 cups malformed",
        "1.2.3 cups malformed",
        "1/2.5 cups malformed",
        "1 1/0 cups malformed",
    ]


def test_scaled_recipe_fractional_factor_and_small_fixed_point_quantities():
    rid = client.post(
        "/recipes",
        json={
            "title": "Saffron Rice",
            "ingredients": ["0.25 tsp salt", "0.01 tsp saffron", "1 cup rice"],
        },
    ).json()["id"]

    r = client.get(f"/recipes/{rid}/scaled", params={"factor": 0.25})
    assert r.status_code == 200
    assert r.json()["ingredients"] == [
        "0.0625 tsp salt",
        "0.0025 tsp saffron",
        "0.25 cup rice",
    ]

    r_tiny = client.get(f"/recipes/{rid}/scaled", params={"factor": 0.001})
    assert r_tiny.status_code == 200
    assert r_tiny.json()["ingredients"][1] == "0.00001 tsp saffron"


def test_scaled_recipe_identity_and_empty_ingredients():
    rid = client.post("/recipes", json={"title": "Empty", "ingredients": []}).json()["id"]
    r = client.get(f"/recipes/{rid}/scaled", params={"factor": 1})
    assert r.status_code == 200
    assert r.json()["ingredients"] == []

    rid2 = client.post(
        "/recipes", json={"title": "Soup", "ingredients": ["2 cups broth"]}
    ).json()["id"]
    r2 = client.get(f"/recipes/{rid2}/scaled", params={"factor": 1})
    assert r2.status_code == 200
    assert r2.json()["ingredients"] == ["2 cups broth"]


def test_scaled_recipe_rejects_overflow_and_underflow():
    rid = client.post(
        "/recipes",
        json={"title": "Extreme", "ingredients": ["200 g flour", "0.001 tsp saffron"]},
    ).json()["id"]

    r_over = client.get(f"/recipes/{rid}/scaled", params={"factor": "1e308"})
    assert r_over.status_code == 400
    assert "out of supported range" in r_over.json()["detail"]

    r_under = client.get(f"/recipes/{rid}/scaled", params={"factor": "1e-320"})
    assert r_under.status_code == 400
    assert "out of supported range" in r_under.json()["detail"]


def test_scale_ingredient_helper_validates_factor():
    with pytest.raises(ValueError, match="finite"):
        main.scale_ingredient("200 g flour", 0)
    with pytest.raises(ValueError, match="finite"):
        main.scale_ingredient("200 g flour", float("nan"))


def test_scaled_recipe_does_not_mutate_stored_recipe():
    original_ingredients = ["200 g flour", "1/2 tsp salt"]
    rid = client.post(
        "/recipes",
        json={"title": "Flatbread", "ingredients": original_ingredients, "tags": ["bread"]},
    ).json()["id"]

    scaled = client.get(f"/recipes/{rid}/scaled", params={"factor": 3})
    assert scaled.status_code == 200
    assert scaled.json()["ingredients"] == ["600 g flour", "1.5 tsp salt"]

    fetched = client.get(f"/recipes/{rid}")
    assert fetched.status_code == 200
    assert fetched.json()["ingredients"] == original_ingredients
    assert "scale_factor" not in fetched.json()


def test_scaled_recipe_unknown_404():
    r = client.get("/recipes/99999/scaled", params={"factor": 2})
    assert r.status_code == 404


@pytest.mark.parametrize("bad_factor", ["0", "-1", "-0.5", "nan", "inf", "-inf"])
def test_scaled_recipe_rejects_non_positive_or_non_finite_factor(bad_factor):
    rid = client.post("/recipes", json={"title": "Tea", "ingredients": ["1 cup water"]}).json()["id"]
    r = client.get(f"/recipes/{rid}/scaled", params={"factor": bad_factor})
    assert r.status_code == 400
    assert "finite" in r.json()["detail"]


def test_scaled_recipe_rejects_missing_or_non_numeric_factor():
    rid = client.post("/recipes", json={"title": "Tea"}).json()["id"]
    assert client.get(f"/recipes/{rid}/scaled").status_code == 422
    assert client.get(f"/recipes/{rid}/scaled", params={"factor": "twice"}).status_code == 422
