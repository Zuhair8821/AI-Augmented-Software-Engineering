# Week 6 Writeup — AI Code Review & Testing: The Habit Tracker

**AI Reviewer Used:** **CodeRabbit** (`coderabbitai[bot]`) installed on the public GitHub repository `Zuhair8821/AI-Augmented-Software-Engineering`.

---

## 1. Pull Requests & Commits

Both features from `docs/TASKS.md` were developed on separate branches off `main`, reviewed manually line-by-line, opened as PRs, and reviewed by CodeRabbit (both PRs remain open with CodeRabbit's comments intact):

- **PR #1 — Task 1: Habit Streak (`GET /habits/{habit_id}/streak`)**
  - **PR:** https://github.com/Zuhair8821/AI-Augmented-Software-Engineering/pull/1
  - **Branch / Commit:** `week6-task1-Zuhair8821` ([`775ef49`](https://github.com/Zuhair8821/AI-Augmented-Software-Engineering/commit/775ef49))
  - **CodeRabbit Review:** https://github.com/Zuhair8821/AI-Augmented-Software-Engineering/pull/1#pullrequestreview-6212547356
- **PR #2 — Task 2: Input Validation (`POST /habits` & `POST /habits/{habit_id}/checkin`)**
  - **PR:** https://github.com/Zuhair8821/AI-Augmented-Software-Engineering/pull/2
  - **Branch / Commit:** `week6-task2-Zuhair8821` ([`1efa3eb`](https://github.com/Zuhair8821/AI-Augmented-Software-Engineering/commit/1efa3eb))
  - **CodeRabbit Review:** https://github.com/Zuhair8821/AI-Augmented-Software-Engineering/pull/2#pullrequestreview-6212560627

---

## 2. Deterministic Guardrail Setup

Guardrails were configured in `pyproject.toml` (Black line length `88`, Ruff rule sets `E, F, I, W, B, UP`) and `requirements-dev.txt` (`black`, `ruff`, plus `-r requirements.txt`). All commands are run from `assignments/06-agentic-code-review-and-testing/starter/`:

| Command | What It Catches | Verification |
| :--- | :--- | :--- |
| `ruff check .` | Syntax errors, unused imports/variables (`F`), import sorting (`I`), style errors/warnings (`E`/`W`), common Python bug patterns (`B` bugbear), and outdated idioms (`UP`). | Caught an `E501` (>88 char) line in an initial Task 1 test; exits `0` on the merged codebase. |
| `black --check .` | Any formatting drift from canonical 88-character Black style without modifying files. | Flagged the unmodified starter `main.py` (`exit 1`); exits `0` after formatting (`2 files would be left unchanged`). |
| `pytest -v` | Unit and API behavioral regressions across an isolated per-test temporary SQLite database (`isolated_db` fixture). | Verified failure detection by adding a temporary failing test (`test_temporary_guardrail_failure`), confirming `pytest` exited with status **`1`** (`1 failed, 3 passed`), then reverting it to green (`exit 0`). All **37 combined tests** pass on `week6-Zuhair8821`. |

---

## 3. Human vs. AI Review Comparison

### PR #1 — Task 1: Habit Streak (`week6-task1-Zuhair8821`)

| Reviewer | Findings | Concrete Examples |
| :--- | :--- | :--- |
| **Manual Line-by-Line Review** *(performed before opening PR)* | 1. Strict `YYYY-MM-DD` date parsing<br>2. Typed API response schema<br>3. Missing test coverage<br>4. Line-length lint error | • Python 3.11+ `date.fromisoformat()` accepts compact (`"20260923"`) and week-date (`"2026-W39-3"`) formats; added regex filtering before `fromisoformat()`.<br>• Replaced untyped dict return in `get_streak` with Pydantic `StreakOut` (`response_model=StreakOut`) so OpenAPI docs reflect `{habit_id, streak, as_of}`.<br>• Added leap-day boundary (`2024-02-28` → `2024-03-01`) and cross-habit isolation tests.<br>• Fixed `E501` line length caught by `ruff check .`. |
| **CodeRabbit AI Review** *(on PR #1)* | 1. Minor Functional Correctness bug (`date.min` underflow)<br>2. Architecture & resilience analysis | • **`main.py:95`** ([`#discussion_r4818301521`](https://github.com/Zuhair8821/AI-Augmented-Software-Engineering/pull/1#discussion_r4818301521)): For `calculate_streak(["0001-01-01"], today=date(1, 1, 1))`, the loop increments `streak` and then runs `cursor -= timedelta(days=1)` below `date.min`, raising `OverflowError` instead of returning `1`.<br>• Noted in its security architecture review that filtering malformed/future dates in Python after `SELECT DISTINCT day` does not bound database/memory work if a habit accumulates many bogus rows. |

### PR #2 — Task 2: Input Validation (`week6-task2-Zuhair8821`)

| Reviewer | Findings | Concrete Examples |
| :--- | :--- | :--- |
| **Manual Line-by-Line Review** *(performed before opening PR)* | 1. Regex `$` trailing-newline pitfall<br>2. Non-ASCII Unicode digits in `\d`<br>3. `.strip()` hiding trailing control characters<br>4. Negative persistence & boundary test gaps | • `re.compile(r"^\d{4}-\d{2}-\d{2}$")` with `.match()` matched `"2026-09-22\n"` (triggering the wrong error message); switched to `re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)` + `.fullmatch()`.<br>• Default `\d` matched Arabic-Indic digits (`"٢٠٢٦-٠٩-٢٢"`); `re.ASCII` restricted strictly to ASCII `0-9`.<br>• Stripping `value` before checking control chars silently accepted `"Read\n"`; moved the control-char check onto raw `value` after the empty check.<br>• Added tests asserting rejected `422` writes leave SQLite unchanged and verifying the exact 100-char boundary. |
| **CodeRabbit AI Review** *(on PR #2)* | 1. Minor Functional Correctness bug (Unicode C1 control chars)<br>2. Minor Stability / Architecture finding (unpinned Pydantic v2)<br>3. Cross-PR overlap & contract shift analysis | • **`main.py:62`** ([`#discussion_r4818313508`](https://github.com/Zuhair8821/AI-Augmented-Software-Engineering/pull/2#discussion_r4818313508)): `ord(ch) < 32 or ord(ch) == 127` misses Unicode C1 control characters (`U+0080`–`U+009F`, e.g., `U+0085` NEXT LINE); recommended `unicodedata.category(ch) == "Cc"` plus a regression test.<br>• **`requirements-dev.txt:1`** ([`#discussion_r4818313514`](https://github.com/Zuhair8821/AI-Augmented-Software-Engineering/pull/2#discussion_r4818313514)): `main.py` now imports Pydantic v2's `field_validator`, but `requirements.txt` does not pin `pydantic>=2` or a compatible FastAPI minimum, risking an import-time crash in an environment still on Pydantic v1.<br>• Automatically linked PR #1 as overlapping in `pyproject.toml`, `requirements-dev.txt`, `README.md`, and `isolated_db`, and noted that invalid check-in dates for an unknown habit ID now return `422` before the `404` habit lookup runs. |

### Where CodeRabbit Was Better vs. Where Manual Review Was Better

- **Where CodeRabbit was better:** CodeRabbit excelled at spotting **subtle boundary and environment-level risks** that are easy for humans to overlook once happy-path and common edge cases pass—specifically the `date.min` `OverflowError` (`0001-01-01`), Unicode C1 control characters (`U+0085`) slipping past ASCII `< 32` checks, the unpinned Pydantic v2 dependency in `requirements.txt` that could break older environments at import time, and automatic cross-PR overlap detection between PR #1 and PR #2.
- **Where manual human review was better:** Manual review was stronger on **intent, API ergonomics, and domain-specific Python traps during implementation**—catching Python 3.11+ `fromisoformat()` accepting compact/week ISO strings, upgrading `get_streak` to a typed `StreakOut` OpenAPI contract, catching the regex `$` trailing-newline and Unicode `\d` pitfalls, noticing `.strip()` masking trailing `\n` control characters, and designing realistic behavioral tests like cross-habit isolation and negative SQLite persistence checks.

---

## 4. What I Learned

Deterministic guardrails (`ruff`, `black`, and `pytest`) and LLM-based PR reviewers play complementary roles: guardrails provide fast, zero-flakiness enforcement for style, syntax, and tested invariants, while an AI reviewer like CodeRabbit acts as a tireless second pair of eyes for rare boundary conditions, Unicode quirks, and dependency-compatibility risks. I am comfortable trusting AI review comments as **high-signal leads**, provided I verify every finding against actual code, project scope, and tests rather than accepting suggestions blindly—for instance, `date.min` is real but theoretical for a habit tracker, whereas Unicode C1 controls and Pydantic v2 version pinning are genuinely practical catches. My heuristic going forward is simple: let deterministic tools gate every commit automatically, do a focused human pass for architecture, contracts, and test design, and then use AI review to catch the blind spots both missed.
