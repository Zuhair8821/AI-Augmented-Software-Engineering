# Week 8 Writeup — Agent Orchestration: The Recipe Box Sprint

## 1. Concurrency Notes (Part I — Parallel Agents via Git Worktrees)

### Tasks Selected
From `docs/TASKS.md`, I selected two independent features to implement concurrently:
- **Task A — Shopping List (`week8-task-a`, commit `e59c609`):** `GET /shopping-list?ids=1,2,3` merges ingredients across the requested recipe IDs into an order-preserving, case- and whitespace-insensitive deduplicated list, returning `400` on invalid/empty IDs and `404` on unknown IDs (`12/12` tests passed in isolation).
- **Task B — Tag Filter (`week8-task-b`, commit `ee03519`):** `GET /recipes?tag=breakfast` filters recipes case-insensitively (trimming whitespace) while remaining backward-compatible when `tag` is omitted or blank (`7/7` tests passed in isolation).

### Git Worktree Setup & Evidence
From the repository root on `week8-Zuhair8821`:
```bash
git worktree add ../recipe-task-a -b week8-task-a
git worktree add ../recipe-task-b -b week8-task-b
```

Output of `git worktree list` while both parallel worktrees were active:
```text
C:/Users/zuhai/AI-Augmented-Software-Engineering 2c446e1 [week8-Zuhair8821]
C:/Users/zuhai/recipe-task-a                     2c446e1 [week8-task-a]
C:/Users/zuhai/recipe-task-b                     2c446e1 [week8-task-b]
```

### Collisions, Merge Risks, and Resolution
- **Runtime & filesystem isolation:** Because each worktree had its own directory, branch checkout, `.pytest_cache`, and `recipes.db` (reinforced by an `autouse` `isolated_db` pytest fixture using `tmp_path`), running both agents and both `pytest` suites concurrently never caused SQLite locking errors, dirty working trees, or overwritten edits.
- **Merge behavior (`week8-task-a` + `week8-task-b` → `week8-Zuhair8821`, commit `92f83d5`):**
  - `main.py` **auto-merged cleanly with zero conflicts** because Task A added `_parse_recipe_ids` + `GET /shopping-list` at the bottom while Task B edited `list_recipes` in the middle.
  - `test_main.py` produced an expected **content merge conflict** (lines 42–124) because both parallel agents appended their new test sections immediately after `test_unknown_recipe_404()` (their identical `isolated_db` fixtures at the top auto-merged cleanly).
- **Resolution & cleanup:** Resolved the append conflict in `test_main.py` by keeping both test blocks sequentially, verified **16/16** combined tests passed via `pytest -v`, committed the merge (`92f83d5`), and removed both temporary directories (`git worktree remove --force ../recipe-task-a` and `../recipe-task-b`).

---

## 2. Generator–Critic Transcript (Part II — Task C: Ingredient Scaling)

**Task C:** `GET /recipes/{id}/scaled?factor=2` returns the recipe with ingredient quantities scaled without mutating the stored recipe.  
**Roles:** Generator agent (implemented and revised code/tests on `week8-Zuhair8821`) paired with an independent **read-only Critic subagent** (`research` agent, zero write tools) evaluating strictly against a 3-part rubric: **Correctness**, **Tests**, and **Clarity**.

### Round 1 — Generator Draft → Critic Review #1
- **Generator Draft:** Added `LEADING_NUMBER_RE = r"^\s*(\d+(?:\.\d+)?)\s*(.*)$"`, `scale_ingredient()`, `GET /recipes/{recipe_id}/scaled`, and 2 basic tests (`test_scaled_recipe_doubles_quantities`, `test_scaled_recipe_unknown_404`). Ran `pytest -v` → **18/18 passed**.
- **Critic Review #1 Verdict:** **`CHANGES REQUESTED`** *(Correctness: Needs Work · Tests: Needs Work · Clarity: Needs Work)*
  1. **Corrupted fractions/mixed numbers (`main.py:170–181`):** `"1/2 tsp salt"` × `2` became `"2 /2 tsp salt"` and `"1 1/2 cups oats"` × `2` became `"2 1/2 cups oats"`.
  2. **Lost unit spacing (`main.py:170, 181`):** `"200g flour"` × `2` became `"400 g flour"` instead of `"400g flour"`.
  3. **`NaN`/`inf` bypass (`main.py:185–187`):** `float("nan") <= 0` and `float("inf") <= 0` evaluate to `False`, causing `500 Internal Server Error` during JSON serialization.
  4. **Vanishing small quantities (`main.py:178–180`):** `"0.01 tsp saffron"` × `0.25` formatted via `:.2f` + `.rstrip("0").rstrip(".")` into `""` → `"tsp saffron"`; `0.125` lost its 3rd decimal place.
  5. **Test gaps:** No tests for invalid `factor` (`0`, `-1`, `nan`, `inf`, missing/non-numeric), fractions/mixed numbers/`1/0`, unit-attached `"200g"`, fractional factors, or DB non-mutation.
  6. **Clarity:** `get_scaled_recipe` returned an untyped `dict` instead of a Pydantic response model; parsing and formatting were monolithic; error detail omitted `"finite"`.

### Round 2 — Generator Revision 1 → Critic Review #2
- **Generator Revision 1:** Split into `_parse_leading_quantity()` and `_format_quantity()`, added support for mixed numbers (`1 1/2`), simple fractions (`1/2`), zero-denominator guards (`1/0`), preserved separator whitespace (`200g` → `400g`), added `math.isfinite(factor)` validation, introduced `ScaledRecipeOut(BaseModel)` with `response_model=ScaledRecipeOut`, and expanded tests. Ran `pytest -v` → **27/27 passed**.
- **Critic Review #2 Verdict:** **`CHANGES REQUESTED`** *(Correctness: Needs Work · Tests: Needs Work · Clarity: Pass)* — verified all 9 Round 1 items fixed, then surfaced 6 deeper defects:
  1. **Ingredient ranges corrupted (`main.py:172–180`):** `"2-3 cloves garlic"` × `2` scaled only the lower bound into `"4-3 cloves garlic"`; `"1/2-1 tsp salt"` × `2` became `"1-1 tsp salt"`.
  2. **Malformed tokens silently mangled (`main.py:175–180`):** Missing boundary lookahead turned `"1/2/3 cups"` into `"1/3 cups"`, `"1.2.3 cups"` into `"2.4.3 cups"`, and `"1/2.5 cups"` into `"1.5 cups"`.
  3. **Multiplication overflow (`main.py:206–245`):** `factor=1e308` with `"200 g flour"` overflowed to `"inf g flour"` with HTTP `200`, and huge fractions could raise unhandled `OverflowError`.
  4. **Scientific notation & float underflow (`main.py:218–227`):** `"0.01 tsp saffron"` × `0.001` emitted `"1e-05 tsp saffron"`, while extreme underflow (`factor=1e-320`) risked silently producing `"0"`.
  5. **Missing Round 2 tests:** Needed tests for ranges, malformed tokens, overflow/underflow, small fixed-point formatting, empty `ingredients: []`, and `factor=1` identity.
  6. **Helper clarity:** `scale_ingredient` did not validate `factor` when called directly, and `_parse_leading_quantity` returned a raw 4-tuple.

### Round 3 — Generator Revision 2 → Final Critic Sign-Off
- **Generator Revision 2:**
  - Switched parsing and scaling to exact `Decimal` arithmetic with `ParsedQuantity(NamedTuple)`.
  - Added leading range support (`2-3`, `1 - 2`, `1/2-1`, hyphen & en-dash) scaling both endpoints while preserving separators, plus negative lookahead `(?![/.\d])` so malformed tokens remain untouched.
  - Formatted all small positive quantities in plain fixed-point decimal notation (`"0.00001 tsp saffron"`, never `"1e-05"`).
  - Added direct `factor` validation inside `scale_ingredient` and explicit `Decimal` bounds (`MIN_SCALED_QUANTITY = Decimal("1e-9")`, `MAX_SCALED_QUANTITY = Decimal("1e12")`) after the `1e-320` test caught an IEEE-754 subnormal float edge case (`0.001 * 1e-320` staying nonzero at `1e-323`).
  - Added all Round 2 regression tests. Ran `pytest -v` → **31/31 passed**.
- **Final Critic Review Verdict:** **`APPROVED`** *(Correctness: Pass · Tests: Pass · Clarity: Pass)* — confirmed all Round 1 and Round 2 findings were resolved cleanly across ranges, malformed tokens, overflow/underflow, fixed-point formatting, typed contracts, and test coverage.

---

## 3. Autonomy & Supervision

| Agent Role | Autonomy Granted | Supervision & Gates |
| :--- | :--- | :--- |
| **Parallel Implementers (Task A & Task B)** | Scoped write + test autonomy inside dedicated git worktrees (`../recipe-task-a`, `../recipe-task-b`) and feature branches (`week8-task-a`, `week8-task-b`). | Forbidden from touching `main`, merging branches, or pushing to `origin`; each branch had to pass `pytest -v` before merge. |
| **Generator (Task C)** | Write + test autonomy for Task C code and tests on `week8-Zuhair8821`. | Every round gated by `pytest -v` and mandatory review by the Critic before moving on. |
| **Critic (Task C)** | Strictly **read-only** (`research` subagent with no write or shell execution tools). | Enforced separation of concerns—Critic could only inspect diffs and emit structured rubric verdicts (`CHANGES REQUESTED` / `APPROVED`). |
| **Coordinator / Human** | Full git lifecycle control (worktree creation/removal, merges, conflict resolution, final commit & push). | Manually resolved the `test_main.py` append conflict, verified combined `pytest -v` (`31/31`), removed temp worktrees, and inspected final diff before pushing. |

---

## 4. What I Learned

Orchestrating multiple agents showed that **isolation and role separation** matter just as much as individual model capability. Git worktrees let two parallel implementers build and test independent features concurrently with zero working-tree or SQLite collisions, reducing coordination overhead to one clean, predictable merge conflict in `test_main.py`. In Part II, pairing a Generator with an independent read-only Critic across two revision rounds dramatically raised code quality—catching real defects like corrupted fractions, mangled ranges (`"4-3 cloves garlic"`), `NaN`/`inf` crashes, and float underflow that passed the first round's happy-path tests. Going forward, combining bounded agent autonomy (isolated branches/worktrees), deterministic test gates, and an adversarial critic loop is the most reliable pattern for scaling AI-assisted engineering without sacrificing correctness.
