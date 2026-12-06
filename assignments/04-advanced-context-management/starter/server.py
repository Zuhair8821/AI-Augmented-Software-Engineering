"""Data Explorer — Custom MCP Server (Week 5 / Module 04).

Wraps the free, no-key `mledoze/countries` dataset on GitHub
(https://github.com/mledoze/countries) and exposes country lookup tools to an
MCP client over STDIO.

Setup:
    pip install -r requirements.txt
Run (STDIO) — register this command in your MCP client (e.g. Antigravity, VS Code, Claude Desktop):
    python server.py
"""

from __future__ import annotations

from typing import Any

import httpx

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:  # mcp >= 2.0 renamed FastMCP to MCPServer
    from mcp.server.mcpserver import MCPServer as FastMCP

DATASET_URL = (
    "https://raw.githubusercontent.com/mledoze/countries/master/countries.json"
)
FLAG_URL_TEMPLATE = (
    "https://raw.githubusercontent.com/mledoze/countries/master/data/{code}.svg"
)
REQUEST_TIMEOUT_SECONDS = 10.0
MAX_QUERY_LENGTH = 100
MIN_LIMIT = 1
MAX_LIMIT = 50
DISALLOWED_CHARS = frozenset("/\\?#%<>{}[]|")

mcp = FastMCP("data-explorer")

# In-memory cache for the dataset during a single STDIO server session.
_COUNTRIES_CACHE: list[dict[str, Any]] | None = None


def _error_response(error_code: str, message: str, **extra: Any) -> dict[str, Any]:
    """Return a consistent, model-friendly structured error dictionary."""
    payload: dict[str, Any] = {"error": error_code, "message": message}
    payload.update(extra)
    return payload


def _validate_text_input(
    value: Any, field_name: str
) -> tuple[str | None, dict[str, Any] | None]:
    """Validate and normalize a text query/country name parameter."""
    if not isinstance(value, str):
        return None, _error_response(
            "invalid_input",
            f"'{field_name}' must be a string.",
        )

    cleaned = value.strip()
    if not cleaned:
        return None, _error_response(
            "invalid_input",
            f"'{field_name}' must not be empty or whitespace-only.",
        )

    if len(cleaned) > MAX_QUERY_LENGTH:
        return None, _error_response(
            "invalid_input",
            f"'{field_name}' exceeds maximum length of {MAX_QUERY_LENGTH} characters.",
        )

    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        return None, _error_response(
            "invalid_input",
            f"'{field_name}' must not contain control characters.",
        )

    if any(ch in DISALLOWED_CHARS for ch in cleaned):
        return None, _error_response(
            "invalid_input",
            f"'{field_name}' contains invalid characters.",
        )

    if not any(ch.isalpha() for ch in cleaned):
        return None, _error_response(
            "invalid_input",
            f"'{field_name}' must contain at least one alphabetic character.",
        )

    return cleaned, None


def _validate_limit(limit: Any) -> tuple[int | None, dict[str, Any] | None]:
    """Validate the `limit` parameter for search results."""
    if isinstance(limit, bool) or not isinstance(limit, int):
        return None, _error_response(
            "invalid_input",
            "'limit' must be an integer.",
        )

    if limit < MIN_LIMIT or limit > MAX_LIMIT:
        return None, _error_response(
            "invalid_input",
            f"'limit' must be between {MIN_LIMIT} and {MAX_LIMIT}.",
        )

    return limit, None


def _fetch_countries() -> tuple[list[dict[str, Any]] | None, dict[str, Any] | None]:
    """Fetch and cache the mledoze/countries JSON dataset with full error handling."""
    global _COUNTRIES_CACHE
    if _COUNTRIES_CACHE is not None:
        return _COUNTRIES_CACHE, None

    try:
        resp = httpx.get(
            DATASET_URL,
            timeout=REQUEST_TIMEOUT_SECONDS,
            follow_redirects=True,
        )
        resp.raise_for_status()
        data = resp.json()
    except httpx.TimeoutException:
        return None, _error_response(
            "upstream_timeout",
            f"Request to the countries dataset timed out after {REQUEST_TIMEOUT_SECONDS:.0f}s. "
            "Please try again later.",
        )
    except httpx.HTTPStatusError as exc:
        return None, _error_response(
            "upstream_http_error",
            f"Upstream countries dataset returned HTTP {exc.response.status_code}.",
            status_code=exc.response.status_code,
        )
    except httpx.RequestError as exc:
        return None, _error_response(
            "upstream_network_error",
            f"Failed to connect to the upstream countries dataset: {exc}",
        )
    except ValueError:
        return None, _error_response(
            "invalid_upstream_data",
            "Upstream countries dataset returned invalid JSON.",
        )
    except Exception as exc:  # noqa: BLE001 — never crash the STDIO server
        return None, _error_response(
            "unexpected_error",
            f"Unexpected error while fetching country data: {exc}",
        )

    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        return None, _error_response(
            "invalid_upstream_data",
            "Upstream countries dataset did not return the expected list of countries.",
        )

    _COUNTRIES_CACHE = data
    return data, None


def _country_names(country: dict[str, Any]) -> tuple[str, str]:
    """Safely extract (common_name, official_name) for a country record."""
    name_obj = country.get("name")
    if not isinstance(name_obj, dict):
        return "", ""
    common = name_obj.get("common") or ""
    official = name_obj.get("official") or common
    return str(common), str(official)


def _match_rank(country: dict[str, Any], needle: str) -> int | None:
    """Return match priority rank (lower is better), or None if no match.

    Rank 0: exact match on common name, official name, cca2, or cca3
    Rank 1: prefix match on common name
    Rank 2: prefix match on official name
    Rank 3: substring match on common name
    Rank 4: substring match on official name or altSpellings
    """
    common, official = _country_names(country)
    common_l = common.lower()
    official_l = official.lower()
    cca2_l = str(country.get("cca2") or "").lower()
    cca3_l = str(country.get("cca3") or "").lower()

    if needle in (common_l, official_l, cca2_l, cca3_l):
        return 0
    if common_l.startswith(needle):
        return 1
    if official_l.startswith(needle):
        return 2
    if needle in common_l:
        return 3
    if needle in official_l:
        return 4

    alt_spellings = country.get("altSpellings")
    if isinstance(alt_spellings, list):
        for alt in alt_spellings:
            if isinstance(alt, str) and needle in alt.lower():
                return 4

    return None


def _build_flag_url(country: dict[str, Any]) -> str | None:
    """Construct the SVG flag URL hosted in the mledoze/countries dataset."""
    cca3 = country.get("cca3")
    if isinstance(cca3, str) and cca3.strip():
        return FLAG_URL_TEMPLATE.format(code=cca3.strip().lower())
    return None


@mcp.tool()
def search_countries(query: str, limit: int = 5) -> dict[str, Any]:
    """Search countries by name or ISO code.

    Returns a structured dict containing `query`, `count`, and `results` — each
    item having `{name, official_name, code, capital, region, subregion, area_km2}`.
    Never raises; returns a structured error dict on invalid input or upstream failures.
    """
    cleaned_query, err = _validate_text_input(query, "query")
    if err is not None:
        return err

    valid_limit, err = _validate_limit(limit)
    if err is not None:
        return err

    countries, err = _fetch_countries()
    if err is not None or countries is None:
        return err or _error_response("unexpected_error", "Unable to load country data.")

    needle = cleaned_query.lower()
    ranked_matches: list[tuple[int, str, dict[str, Any]]] = []
    for country in countries:
        rank = _match_rank(country, needle)
        if rank is not None:
            common, _ = _country_names(country)
            ranked_matches.append((rank, common.lower(), country))

    ranked_matches.sort(key=lambda item: (item[0], item[1]))

    if not ranked_matches:
        return {
            "query": cleaned_query,
            "count": 0,
            "results": [],
            "message": f"No countries found matching '{cleaned_query}'.",
        }

    results: list[dict[str, Any]] = []
    for _, _, country in ranked_matches[:valid_limit]:
        common, official = _country_names(country)
        capitals = country.get("capital")
        capital = capitals[0] if isinstance(capitals, list) and capitals else None
        results.append(
            {
                "name": common or None,
                "official_name": official or None,
                "code": country.get("cca3") or None,
                "capital": capital,
                "region": country.get("region") or None,
                "subregion": country.get("subregion") or None,
                "area_km2": country.get("area"),
            }
        )

    return {
        "query": cleaned_query,
        "count": len(results),
        "total_matches": len(ranked_matches),
        "results": results,
    }


@mcp.tool()
def get_country_details(name: str) -> dict[str, Any]:
    """Retrieve detailed metadata for a single country by name or ISO code.

    Returns `name`, `official_name`, `code`, `currencies`, `languages`, `borders`,
    `flag_emoji`, and `flag_url` from the `mledoze/countries` dataset.
    Never raises; returns a structured error dict on invalid input, ambiguous/missing
    countries, or upstream failures.
    """
    cleaned_name, err = _validate_text_input(name, "name")
    if err is not None:
        return err

    countries, err = _fetch_countries()
    if err is not None or countries is None:
        return err or _error_response("unexpected_error", "Unable to load country data.")

    needle = cleaned_name.lower()
    exact_matches: list[dict[str, Any]] = []
    partial_matches: list[tuple[int, str, dict[str, Any]]] = []

    for country in countries:
        rank = _match_rank(country, needle)
        if rank == 0:
            exact_matches.append(country)
        elif rank is not None:
            common, _ = _country_names(country)
            partial_matches.append((rank, common.lower(), country))

    selected: dict[str, Any] | None = None
    if exact_matches:
        selected = exact_matches[0]
    elif len(partial_matches) == 1:
        selected = partial_matches[0][2]
    elif len(partial_matches) > 1:
        partial_matches.sort(key=lambda item: (item[0], item[1]))
        suggestions = [
            _country_names(item[2])[0] for item in partial_matches[:5]
        ]
        return _error_response(
            "ambiguous_country",
            f"Multiple countries match '{cleaned_name}'. Please use a more specific name.",
            suggestions=suggestions,
        )
    else:
        return _error_response(
            "country_not_found",
            f"No country found matching '{cleaned_name}'.",
        )

    # Build a cca3 -> common name lookup map so border codes are human-readable too.
    code_to_name = {
        str(c.get("cca3")): _country_names(c)[0]
        for c in countries
        if isinstance(c.get("cca3"), str) and c.get("cca3")
    }

    currencies_raw = selected.get("currencies")
    currencies: list[dict[str, str | None]] = []
    if isinstance(currencies_raw, dict):
        for code, info in sorted(currencies_raw.items()):
            if isinstance(info, dict):
                currencies.append(
                    {
                        "code": str(code),
                        "name": info.get("name"),
                        "symbol": info.get("symbol"),
                    }
                )

    languages_raw = selected.get("languages")
    languages: list[str] = []
    if isinstance(languages_raw, dict):
        languages = [str(lang) for lang in languages_raw.values() if lang]

    borders_raw = selected.get("borders")
    borders: list[dict[str, str]] = []
    if isinstance(borders_raw, list):
        for border_code in borders_raw:
            code_str = str(border_code)
            borders.append(
                {
                    "code": code_str,
                    "name": code_to_name.get(code_str, code_str),
                }
            )

    common, official = _country_names(selected)
    return {
        "name": common or None,
        "official_name": official or None,
        "code": selected.get("cca3") or None,
        "currencies": currencies,
        "languages": languages,
        "borders": borders,
        "flag_emoji": selected.get("flag") or None,
        "flag_url": _build_flag_url(selected),
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
