# Week 10 — LLM Gateway, Routing & Cost Telemetry

A task-aware LLM gateway over **LiteLLM** routing easy tasks (`sentiment`) to a fast/cheap tier (`EASY_MODEL`), hard tasks (`bug-explanation`) to a stronger tier (`HARD_MODEL`), and automatically falling back to `FALLBACK_MODEL` on primary errors/timeouts/rate limits with an explicit loop guard.

## Setup
```bash
pip install -r requirements.txt
```

Configure your provider API key via environment variables (never commit `.env` or secrets — see `.env.example`):

**PowerShell:**
```powershell
setx GEMINI_API_KEY "your-key-here"
```

**Bash / macOS / Linux:**
```bash
export GEMINI_API_KEY="your-key-here"
```

Optional overrides:
- `EASY_MODEL` (default: `gemini/gemini-3.1-flash-lite`)
- `HARD_MODEL` (default: `gemini/gemini-3-flash-preview`)
- `FALLBACK_MODEL` (default: `gemini/gemini-3.5-flash-lite`)
- `REQUEST_TIMEOUT` (default: `45`)

## Run & Test
```bash
pytest -v                       # run 8 deterministic unit tests (routing, fallback, loop guard, cost)
python gateway_app.py           # run 1 easy + 1 hard demo call
python gateway_app.py --benchmark  # run 20 live requests (10 easy + 10 hard + fallback check)
```

## Files
- `gateway_app.py` — LiteLLM gateway, task router, loop-guarded fallback, telemetry, and `--benchmark` runner
- `test_gateway.py` — pytest suite verifying routing, fallback, loop guard, and zero-cost local Ollama telemetry
- `.env.example` — template for environment variables (no secrets)
- `requirements.txt` — Python dependencies (`litellm`, `python-dotenv`, `pytest`)
- `writeup.md` — routing config, 20-run live latency/cost tables, recommended policy, and Week 10 reflection
