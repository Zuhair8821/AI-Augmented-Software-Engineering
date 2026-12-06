"""AI-Native Teams — LLM Gateway, Routing & Cost Telemetry (Week 10).

Routes two LLM tasks of different difficulty through ONE gateway choke point
(`call_model`) powered by LiteLLM, with task-aware routing, automatic fallback
(guarded against infinite loops), and per-request latency/token/cost tracking.

Setup:
    pip install -r requirements.txt
    # Set provider key via environment (never commit secrets):
    # PowerShell: setx GEMINI_API_KEY "your-key"
    # Bash:       export GEMINI_API_KEY="your-key"
Run single demo:
    python gateway_app.py
Run 20-request benchmark (10 easy + 10 hard + fallback check):
    python gateway_app.py --benchmark
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import time
from dataclasses import asdict, dataclass
from typing import Any

import litellm
from dotenv import load_dotenv

load_dotenv()

# Model configuration — override via environment variables; keys come from env only.
EASY_MODEL = os.getenv("EASY_MODEL", "gemini/gemini-3.1-flash-lite")
HARD_MODEL = os.getenv("HARD_MODEL", "gemini/gemini-3-flash-preview")
FALLBACK_MODEL = os.getenv("FALLBACK_MODEL", "gemini/gemini-3.5-flash-lite")
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "45"))

TASK_ROUTES: dict[str, str] = {
    "easy": "EASY_MODEL",
    "sentiment": "EASY_MODEL",
    "hard": "HARD_MODEL",
    "bug-explanation": "HARD_MODEL",
}


@dataclass
class GatewayResult:
    """Telemetry and response payload for a single gateway request."""

    task: str
    requested_model: str
    model_used: str
    fallback_used: bool
    latency_s: float
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_usd: float
    content: str
    fallback_reason: str | None = None


# In-memory telemetry log for the current process.
METRICS_LOG: list[GatewayResult] = []


def select_model(task: str) -> str:
    """Resolve a task name to the configured model ID."""
    normalized = task.strip().lower()
    route_key = TASK_ROUTES.get(normalized)
    if route_key == "EASY_MODEL":
        return EASY_MODEL
    if route_key == "HARD_MODEL":
        return HARD_MODEL
    raise ValueError(
        f"Unknown task '{task}'. Expected one of: {', '.join(sorted(TASK_ROUTES))}."
    )


def _extract_usage(resp: Any) -> tuple[int, int, int]:
    """Safely extract (prompt_tokens, completion_tokens, total_tokens) from LiteLLM."""
    usage = resp.get("usage") if isinstance(resp, dict) else getattr(resp, "usage", None)
    if usage is None:
        return 0, 0, 0
    if isinstance(usage, dict):
        p = int(usage.get("prompt_tokens") or 0)
        c = int(usage.get("completion_tokens") or 0)
        t = int(usage.get("total_tokens") or (p + c))
        return p, c, t
    p = int(getattr(usage, "prompt_tokens", 0) or 0)
    c = int(getattr(usage, "completion_tokens", 0) or 0)
    t = int(getattr(usage, "total_tokens", p + c) or (p + c))
    return p, c, t


def _compute_cost(model: str, resp: Any) -> float:
    """Compute request USD cost via LiteLLM pricing (local ollama models = $0.00)."""
    if model.startswith("ollama/"):
        return 0.0
    try:
        return float(litellm.completion_cost(completion_response=resp))
    except Exception:  # noqa: BLE001
        # Fall back to LiteLLM's static per-token model_cost table if available.
        info = litellm.model_cost.get(model, {})
        in_rate = float(info.get("input_cost_per_token") or 0.0)
        out_rate = float(info.get("output_cost_per_token") or 0.0)
        p, c, _ = _extract_usage(resp)
        return p * in_rate + c * out_rate


def call_model_with_metrics(
    model: str,
    prompt: str,
    *,
    task: str = "direct",
    fallback_model: str | None = None,
    timeout: float | None = None,
    _attempted: frozenset[str] | None = None,
    _fallback_reason: str | None = None,
) -> GatewayResult:
    """Single choke point for all model calls — executes, logs, and falls back safely.

    Loop guard: `_attempted` tracks every model already tried for this request so
    the gateway will NEVER retry the same model or fall back more than once.
    """
    attempted = _attempted or frozenset()
    if model in attempted:
        raise RuntimeError(f"Fallback loop prevented: model '{model}' was already attempted.")

    next_attempted = attempted | {model}
    effective_fallback = FALLBACK_MODEL if fallback_model is None else fallback_model
    effective_timeout = REQUEST_TIMEOUT if timeout is None else timeout

    started = time.perf_counter()
    try:
        resp = litellm.completion(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            timeout=effective_timeout,
        )
        latency_s = time.perf_counter() - started
        content = resp["choices"][0]["message"]["content"].strip()
        prompt_tokens, completion_tokens, total_tokens = _extract_usage(resp)
        cost_usd = _compute_cost(model, resp)

        result = GatewayResult(
            task=task,
            requested_model=next(iter(attempted)) if attempted else model,
            model_used=model,
            fallback_used=bool(attempted),
            latency_s=latency_s,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            cost_usd=cost_usd,
            content=content,
            fallback_reason=_fallback_reason,
        )
        METRICS_LOG.append(result)
        return result
    except Exception as exc:  # noqa: BLE001
        # Loop guard: allow at most ONE fallback, and never to an already-attempted model.
        can_fallback = (
            len(attempted) == 0
            and bool(effective_fallback)
            and effective_fallback not in next_attempted
        )
        if can_fallback:
            reason = f"{type(exc).__name__}: {exc}"
            print(
                f"[gateway] primary model '{model}' failed ({type(exc).__name__}); "
                f"falling back to '{effective_fallback}'"
            )
            return call_model_with_metrics(
                effective_fallback,
                prompt,
                task=task,
                fallback_model=effective_fallback,
                timeout=effective_timeout,
                _attempted=next_attempted,
                _fallback_reason=reason,
            )
        raise


def call_model(model: str, prompt: str) -> str:
    """Convenience wrapper returning only the text content from the gateway."""
    return call_model_with_metrics(model, prompt).content


def route_with_metrics(task: str, prompt: str) -> GatewayResult:
    """Route `task` to the appropriate model tier and log latency/cost telemetry."""
    model = select_model(task)
    result = call_model_with_metrics(model, prompt, task=task)
    fb_tag = " (FALLBACK)" if result.fallback_used else ""
    print(
        f"[{task}] model={result.model_used}{fb_tag} "
        f"latency={result.latency_s:.2f}s "
        f"tokens={result.prompt_tokens}in/{result.completion_tokens}out "
        f"cost=${result.cost_usd:.6f}"
    )
    return result


def route(task: str, prompt: str) -> str:
    """Pick EASY_MODEL for easy tasks and HARD_MODEL for hard tasks."""
    return route_with_metrics(task, prompt).content


# --- The two tasks -----------------------------------------------------------------
def classify_sentiment(review: str) -> str:  # EASY
    return route(
        "sentiment",
        f"Reply with exactly one word (positive, negative, or neutral): {review}",
    )


def explain_bug(code: str) -> str:  # HARD
    return route(
        "bug-explanation",
        f"In 2-3 concise sentences, explain the bug in this Python code and suggest a fix:\n{code}",
    )


# --- 20-request benchmark inputs (10 easy + 10 hard) -------------------------------
EASY_SAMPLES: list[str] = [
    "This espresso machine completely upgraded my morning routine!",
    "The package arrived crushed and two parts were missing.",
    "It works as described, nothing special but gets the job done.",
    "Best noise-canceling headphones I have ever owned.",
    "Battery died after three days and support never replied.",
    "Delivery was on time; the color is slightly darker than the photo.",
    "Super intuitive UI and setup took less than two minutes!",
    "Crashes every time I export a PDF—completely unusable.",
    "Decent build quality for the price, though the cable is a bit short.",
    "Customer service replaced my defective unit overnight. Five stars!",
]

HARD_SAMPLES: list[str] = [
    "def avg(xs): return sum(xs) / len(xs)",
    "def append_item(x, items=[]):\n    items.append(x)\n    return items",
    "def is_even(n):\n    return n % 2 == 1",
    "def remove_negatives(nums):\n    for x in nums:\n        if x < 0:\n            nums.remove(x)\n    return nums",
    "def find_user(users, uid):\n    for u in users:\n        if u['id'] == uid:\n            return u\n        else:\n            return None",
    "def parse_port(val):\n    try:\n        return int(val)\n    except:\n        return 0",
    "def build_query(name):\n    return f\"SELECT * FROM users WHERE name = '{name}'\"",
    "def copy_matrix(m):\n    return m[:]\n# caller mutates result[0][0] = 99",
    "def countdown(n):\n    while n > 0:\n        print(n)\n        n += 1",
    "def merge_counts(a, b):\n    for k, v in b.items():\n        a[k] = a[k] + v\n    return a",
]


def run_benchmark(save_json: str | None = None) -> dict[str, Any]:
    """Run 10 easy + 10 hard live requests and a live fallback check."""
    METRICS_LOG.clear()
    easy_results: list[GatewayResult] = []
    hard_results: list[GatewayResult] = []

    print(f"=== Running 10 EASY (sentiment) requests -> {EASY_MODEL} ===")
    for idx, review in enumerate(EASY_SAMPLES, start=1):
        res = route_with_metrics(
            "sentiment",
            f"Reply with exactly one word (positive, negative, or neutral): {review}",
        )
        easy_results.append(res)
        print(f"  #{idx:02d} -> {res.content}")

    print(f"\n=== Running 10 HARD (bug-explanation) requests -> {HARD_MODEL} ===")
    for idx, snippet in enumerate(HARD_SAMPLES, start=1):
        res = route_with_metrics(
            "bug-explanation",
            f"In 2-3 concise sentences, explain the bug in this Python code and suggest a fix:\n{snippet}",
        )
        hard_results.append(res)
        preview = res.content.replace("\n", " ")[:110]
        print(f"  #{idx:02d} -> {preview}...")

    print(f"\n=== Verifying Live Fallback (bad primary -> {FALLBACK_MODEL}) ===")
    fallback_demo = call_model_with_metrics(
        "gemini/nonexistent-primary-model-check",
        "Reply with one word: positive. Review: I love this keyboard!",
        task="fallback-test",
    )
    print(
        f"  fallback_used={fallback_demo.fallback_used} "
        f"model_used={fallback_demo.model_used} "
        f"latency={fallback_demo.latency_s:.2f}s "
        f"cost=${fallback_demo.cost_usd:.6f} "
        f"reply={fallback_demo.content!r}"
    )

    def _summarize(items: list[GatewayResult]) -> dict[str, Any]:
        latencies = [r.latency_s for r in items]
        costs = [r.cost_usd for r in items]
        return {
            "count": len(items),
            "models_used": sorted({r.model_used for r in items}),
            "fallbacks": sum(1 for r in items if r.fallback_used),
            "avg_latency_s": round(statistics.mean(latencies), 3),
            "median_latency_s": round(statistics.median(latencies), 3),
            "min_latency_s": round(min(latencies), 3),
            "max_latency_s": round(max(latencies), 3),
            "total_prompt_tokens": sum(r.prompt_tokens for r in items),
            "total_completion_tokens": sum(r.completion_tokens for r in items),
            "total_cost_usd": sum(costs),
            "avg_cost_usd": statistics.mean(costs),
        }

    summary = {
        "config": {
            "EASY_MODEL": EASY_MODEL,
            "HARD_MODEL": HARD_MODEL,
            "FALLBACK_MODEL": FALLBACK_MODEL,
        },
        "easy": _summarize(easy_results),
        "hard": _summarize(hard_results),
        "fallback_demo": asdict(fallback_demo),
        "runs": {
            "easy": [asdict(r) for r in easy_results],
            "hard": [asdict(r) for r in hard_results],
        },
    }

    if save_json:
        with open(save_json, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=2)
        print(f"\nSaved benchmark report to {save_json}")

    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Week 10 LLM Gateway & Router")
    parser.add_argument(
        "--benchmark",
        action="store_true",
        help="Run the 20-request live benchmark (10 easy + 10 hard + fallback verification)",
    )
    parser.add_argument(
        "--save-json",
        type=str,
        default=None,
        help="Optional path to save raw benchmark JSON telemetry",
    )
    args = parser.parse_args()

    if args.benchmark:
        run_benchmark(save_json=args.save_json)
    else:
        print(classify_sentiment("This product totally changed my morning routine!"))
        print(explain_bug("def avg(xs): return sum(xs) / len(xs)  # crashes on []"))
