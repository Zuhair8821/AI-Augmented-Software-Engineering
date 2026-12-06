# Week 10 Writeup — AI-Native Teams: Gateway, Routing & Cost

## 1. Routing & Fallback Configuration

All model invocations flow through a single LiteLLM gateway choke point (`call_model_with_metrics` / `call_model` in `gateway_app.py`), with model selection controlled by `select_model(task)` and API credentials supplied exclusively via environment variables (`GEMINI_API_KEY`; see `.env.example`, no secrets committed).

| Role / Env Var | Default Model ID (LiteLLM) | Provider Rate (Input / Output per 1M tokens) | Purpose |
| :--- | :--- | :--- | :--- |
| `EASY_MODEL` | `gemini/gemini-3.1-flash-lite` | \$0.25 / \$1.50 | Fast, low-cost tier for `easy` / `sentiment` classification |
| `HARD_MODEL` | `gemini/gemini-3-flash-preview` | \$0.50 / \$3.00 | Stronger reasoning tier for `hard` / `bug-explanation` |
| `FALLBACK_MODEL` | `gemini/gemini-3.5-flash-lite` | \$0.30 / \$2.50 | Distinct backup model invoked on primary error, rate limit (`429`), or timeout |

### Routing & Loop-Guard Rules
- **Task-aware routing (`select_model`):** `"easy"` / `"sentiment"` → `EASY_MODEL`; `"hard"` / `"bug-explanation"` → `HARD_MODEL`; any unknown task raises `ValueError`.
- **Single-hop fallback with loop guard (`call_model_with_metrics`):** Maintains an immutable `_attempted: frozenset[str]` set per request. On any primary exception (timeout, `429 RateLimitError`, `404 NotFoundError`, `503 ServiceUnavailableError`), it falls back **at most once** (`len(attempted) == 0`) and **never** to a model already in `_attempted`—preventing infinite retries when `primary == FALLBACK_MODEL` or when both models fail.
- **Verified by unit tests (`pytest -v`):** All **8/8** tests in `test_gateway.py` pass, verifying task routing, timeout/error fallback, single-hop loop guards, unknown-task rejection, and `$0.00` local Ollama cost calculation.

---

## 2. Live 20-Request Benchmark Results (Latency & Cost)

Executed `python gateway_app.py --benchmark` live against the Google Gemini API through LiteLLM (10 easy sentiment reviews + 10 hard Python bug explanations + 1 explicit fallback test).

### Summary Table by Route

| Route / Task | Model(s) Used | Runs (Fallbacks) | Avg Latency | Median Latency | Min / Max Latency | Total Tokens (In / Out) | Avg Cost / Req | Total Cost (10 Reqs) | Cost / 1,000 Reqs |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Easy (`sentiment`)** | `gemini/gemini-3.1-flash-lite` | 10 (0) | 1.330 s | 0.757 s | 0.409 s / 6.104 s | 257 / 10 | \$0.0000079 | \$0.000079 | \$0.0079 |
| **Hard (`bug-explanation`) — All 10** | `gemini-3-flash-preview` (8) + `gemini-3.5-flash-lite` (2 fallback) | 10 (2) | 2.083 s | 2.298 s | 0.543 s / 3.130 s | 486 / 3,637 | \$0.0011066 | \$0.011066 | \$1.1066 |
| ↳ *Hard primary only (8 runs)* | `gemini/gemini-3-flash-preview` | 8 (0) | 2.463 s | 2.509 s | 1.752 s / 3.130 s | 390 / 3,499 | \$0.0013365 | \$0.010692 | \$1.3365 |
| ↳ *Hard live 429 fallbacks (2 runs)* | `gemini/gemini-3.5-flash-lite` | 2 (2) | 0.562 s | 0.562 s | 0.543 s / 0.582 s | 96 / 138 | \$0.0001869 | \$0.000374 | \$0.1869 |

### Per-Request Measurements (All 20 Live Calls)

| # | Route | Model Used | Fallback? | Latency | Tokens (In/Out) | Cost (USD) | Quality Check |
| :-: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | `sentiment` | `gemini/gemini-3.1-flash-lite` | No | 1.78 s | 23 / 1 | \$0.0000073 | `Positive` (accurate) |
| 2 | `sentiment` | `gemini/gemini-3.1-flash-lite` | No | 0.62 s | 24 / 1 | \$0.0000075 | `Negative` (accurate) |
| 3 | `sentiment` | `gemini/gemini-3.1-flash-lite` | No | 0.87 s | 27 / 1 | \$0.0000083 | `Neutral` (accurate) |
| 4 | `sentiment` | `gemini/gemini-3.1-flash-lite` | No | 6.10 s | 25 / 1 | \$0.0000078 | `Positive` (accurate) |
| 5 | `sentiment` | `gemini/gemini-3.1-flash-lite` | No | 0.88 s | 24 / 1 | \$0.0000075 | `Negative` (accurate) |
| 6 | `sentiment` | `gemini/gemini-3.1-flash-lite` | No | 0.62 s | 28 / 1 | \$0.0000085 | `Neutral` (accurate) |
| 7 | `sentiment` | `gemini/gemini-3.1-flash-lite` | No | 0.91 s | 25 / 1 | \$0.0000078 | `Positive` (accurate) |
| 8 | `sentiment` | `gemini/gemini-3.1-flash-lite` | No | 0.41 s | 26 / 1 | \$0.0000080 | `Negative` (accurate) |
| 9 | `sentiment` | `gemini/gemini-3.1-flash-lite` | No | 0.65 s | 30 / 1 | \$0.0000090 | `Neutral` (accurate) |
| 10 | `sentiment` | `gemini/gemini-3.1-flash-lite` | No | 0.48 s | 25 / 1 | \$0.0000078 | `Positive` (accurate) |
| 11 | `bug-explanation` | `gemini/gemini-3-flash-preview` | No | 2.15 s | 37 / 419 | \$0.0012755 | `ZeroDivisionError` + fix |
| 12 | `bug-explanation` | `gemini/gemini-3-flash-preview` | No | 2.15 s | 44 / 383 | \$0.0011710 | Mutable default `[]` + fix |
| 13 | `bug-explanation` | `gemini/gemini-3-flash-preview` | No | 1.75 s | 39 / 261 | \$0.0008025 | Inverted parity `% 2 == 1` + fix |
| 14 | `bug-explanation` | `gemini/gemini-3-flash-preview` | No | 2.44 s | 57 / 431 | \$0.0013215 | Mutating list during iteration + fix |
| 15 | `bug-explanation` | `gemini/gemini-3-flash-preview` | No | 2.82 s | 60 / 523 | \$0.0015990 | Early `return None` in loop + fix |
| 16 | `bug-explanation` | `gemini/gemini-3-flash-preview` | No | 3.13 s | 49 / 533 | \$0.0016235 | Bare `except:` clause + fix |
| 17 | `bug-explanation` | `gemini/gemini-3-flash-preview` | No | 2.69 s | 45 / 413 | \$0.0012615 | SQL injection f-string + fix |
| 18 | `bug-explanation` | `gemini/gemini-3.5-flash-lite` | **Yes (`429`)** | 0.54 s | 49 / 77 | \$0.0002072 | Shallow copy `m[:]` + fix |
| 19 | `bug-explanation` | `gemini/gemini-3.5-flash-lite` | **Yes (`429`)** | 0.58 s | 47 / 61 | \$0.0001666 | Infinite loop `n += 1` + fix |
| 20 | `bug-explanation` | `gemini/gemini-3-flash-preview` | No | 2.57 s | 59 / 536 | \$0.0016375 | Missing key `KeyError` + fix |

### Live Fallback Verification
- **Real production-style fallback (#18 & #19):** `gemini/gemini-3-flash-preview` hit its free-tier 5 RPM quota (`429 RateLimitError`), and `call_model_with_metrics` transparently fell back to `gemini/gemini-3.5-flash-lite` in `0.54 s` and `0.58 s`, delivering accurate bug explanations with zero failed user requests.
- **Explicit error-injection test:** Calling `gemini/nonexistent-primary-model-check` raised `404 NotFoundError` and cleanly fell back to `gemini/gemini-3.5-flash-lite` (`fallback_used=True`, `latency=0.75 s`, `cost=$0.000007`, `reply='positive'`).

---

## 3. Recommended Routing Policy & Projected Savings

### Recommended Policy
1. **Tier 1 — High-volume / deterministic tasks (`sentiment`, tagging, classification, simple extraction):** Route to **`gemini/gemini-3.1-flash-lite`** (or a local Ollama model for \$0 marginal cost). It achieved **10/10 accuracy** at **0.76 s median latency** and **\$0.0079 / 1,000 requests**—avoiding the thinking-token overhead of stronger reasoning models.
2. **Tier 2 — Standard code explanation & single-function triage (plus automatic fallback):** Route to **`gemini/gemini-3.5-flash-lite`**. During the live `429` fallbacks on `#18` and `#19`, it diagnosed shallow copies and infinite loops accurately in **0.56 s** for **\$0.187 / 1,000 requests** (**7.2× cheaper** and **4.4× faster** than `gemini-3-flash-preview`).
3. **Tier 3 — Complex multi-file debugging, architecture & security reasoning:** Reserve **`gemini/gemini-3-flash-preview`** (with automatic single-hop fallback to `gemini/gemini-3.5-flash-lite` on `429`/timeout/5xx so user traffic never drops).

### Projected Savings vs. "Always Use the Strong Model"
Using our live measured averages—where even a 1-word prompt on `gemini-3-flash-preview` cost **\$0.0001215** (because of reasoning tokens + 2× per-token rates) vs. **\$0.00000793** on `gemini-3.1-flash-lite`, and hard bug explanations averaged **\$0.0013365** on `gemini-3-flash-preview` vs. **\$0.0001869** on `gemini-3.5-flash-lite`—for **100,000 requests/month** (80% easy, 20% hard):

| Strategy | Easy (80k reqs) | Hard (20k reqs) | Monthly Total (100k reqs) | Savings vs. Always-Strong |
| :--- | :---: | :---: | :---: | :---: |
| **Baseline: Always `gemini-3-flash-preview`** | \$9.72 | \$26.73 | **\$36.45** | — |
| **2-Tier Policy** (`3.1-flash-lite` easy + `3-flash-preview` hard) | \$0.63 | \$26.73 | **\$27.36** | **24.9% total** (**93.5%** on easy tasks) |
| **3-Tier Policy** (80% `3.1-flash-lite`, 15% `3.5-flash-lite`, 5% `3-flash-preview`) | \$0.63 | \$9.48 | **\$10.11** | **72.3% total** |

*(Even ignoring reasoning-token overhead and comparing pure list token prices alone, routing easy requests to `gemini-3.1-flash-lite` cuts easy-task spend by **50%** immediately, and pointing `EASY_MODEL` at local Ollama cuts easy-task spend by **100%**.)*

---

## 4. What I Learned

Treating model calls as team infrastructure—routed through a single gateway choke point rather than scattered SDK calls—turns cost control, reliability, and observability into central configuration instead of ad-hoc code changes. Measuring 20 live requests revealed how drastically hidden reasoning tokens amplify the cost gap between model tiers (`gemini-3-flash-preview` was over 15× pricier on simple replies and 7× pricier on bug explanations than Flash-Lite), proving that routing decisions should be grounded in real telemetry rather than list prices alone. Having a loop-guarded fallback paid off immediately during the live benchmark itself when `gemini-3-flash-preview` hit a `429 RateLimitError` and requests `#18`–`#19` still completed accurately in under 0.6 seconds. On an AI-native engineering team, a thin gateway with task-aware routing, structured latency/cost logs, and tested fallback boundaries is the foundation for shipping fast without letting token bills or provider rate limits derail production.
