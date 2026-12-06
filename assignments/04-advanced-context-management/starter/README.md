# Data Explorer — Custom MCP Server

A local **Model Context Protocol (MCP)** server speaking **STDIO** that wraps the free, no-key [`mledoze/countries`](https://github.com/mledoze/countries) dataset over HTTPS and exposes two typed, hardened country-lookup tools to an MCP-compatible agent or IDE.

> **Data source note:** The legacy `restcountries.com/v3.1` endpoint is deprecated (`countries.version_deprecated`). This server fetches the canonical JSON dataset (`countries.json`) and SVG flag assets directly from `mledoze/countries` on GitHub, caching the dataset in memory for the lifetime of the STDIO session.
>
> **SDK compatibility note:** `server.py` supports both `mcp` 1.x (`FastMCP`) and `mcp` 2.x (`MCPServer`) automatically.

---

## Installation

From the `starter/` directory:

```bash
pip install -r requirements.txt
```

Dependencies (`requirements.txt`):
- `mcp` — official Python Model Context Protocol SDK
- `httpx` — HTTP client used to fetch the `mledoze/countries` dataset

---

## Running the Server (STDIO)

```bash
python server.py
```

The server communicates over **standard input/output (STDIO)** using JSON-RPC as defined by MCP. It is designed to be launched and managed by an MCP client rather than called directly from a browser or shell.

To run the unit test suite:

```bash
python -m unittest discover -v
```

---

## Registering in an MCP Client

Replace the Python executable path and script path below with the absolute paths on your machine if they differ.

### Antigravity (`~/.gemini/config/mcp_config.json`) & Claude Desktop

```json
{
  "mcpServers": {
    "data-explorer": {
      "command": "C:/Users/zuhai/AppData/Local/Python/pythoncore-3.14-64/python.exe",
      "args": [
        "C:/Users/zuhai/AI-Augmented-Software-Engineering/assignments/04-advanced-context-management/starter/server.py"
      ]
    }
  }
}
```

### VS Code (`.vscode/mcp.json`)

```json
{
  "servers": {
    "data-explorer": {
      "type": "stdio",
      "command": "C:/Users/zuhai/AppData/Local/Python/pythoncore-3.14-64/python.exe",
      "args": [
        "C:/Users/zuhai/AI-Augmented-Software-Engineering/assignments/04-advanced-context-management/starter/server.py"
      ]
    }
  }
}
```

*(If `python` with `mcp` and `httpx` installed is already on your system `PATH`, you may use `"command": "python"` instead of the full interpreter path.)*

---

## Tool Reference

Both tools validate all inputs, catch upstream HTTP/timeout/network/JSON errors, and always return a clean JSON object without crashing the STDIO process.

### 1. `search_countries`

Search countries by common name, official name, alternative spelling, or ISO code (`cca2` / `cca3`). Results are ranked by match quality (exact match → common-name prefix → official-name prefix → substring).

#### Parameters

| Name | Type | Required | Default | Validation |
| :--- | :--- | :--- | :--- | :--- |
| `query` | `string` | Yes | — | Non-empty, ≤ 100 chars, at least one alphabetic character, no control or path/URL-injection characters (`/ \ ? # % < > { } [ ] |`). |
| `limit` | `integer` | No | `5` | Integer between `1` and `50` inclusive. |

#### Example Input

```json
{
  "query": "United",
  "limit": 3
}
```

#### Example Output (Success)

```json
{
  "query": "United",
  "count": 3,
  "total_matches": 7,
  "results": [
    {
      "name": "United Arab Emirates",
      "official_name": "United Arab Emirates",
      "code": "ARE",
      "capital": "Abu Dhabi",
      "region": "Asia",
      "subregion": "Western Asia",
      "area_km2": 83600
    },
    {
      "name": "United Kingdom",
      "official_name": "United Kingdom of Great Britain and Northern Ireland",
      "code": "GBR",
      "capital": "London",
      "region": "Europe",
      "subregion": "Northern Europe",
      "area_km2": 242900
    },
    {
      "name": "United States",
      "official_name": "United States of America",
      "code": "USA",
      "capital": "Washington D.C.",
      "region": "Americas",
      "subregion": "North America",
      "area_km2": 9372610
    }
  ]
}
```

#### Example Output (No Matches)

```json
{
  "query": "Atlantis",
  "count": 0,
  "results": [],
  "message": "No countries found matching 'Atlantis'."
}
```

#### Example Output (Invalid Input)

```json
{
  "error": "invalid_input",
  "message": "'query' must not be empty or whitespace-only."
}
```

---

### 2. `get_country_details`

Retrieve detailed metadata for a single country by name or ISO code (`cca2` / `cca3`), including currencies, languages, bordering countries (with resolved names), flag emoji, and the SVG flag URL from the `mledoze/countries` dataset.

#### Parameters

| Name | Type | Required | Default | Validation |
| :--- | :--- | :--- | :--- | :--- |
| `name` | `string` | Yes | — | Non-empty, ≤ 100 chars, at least one alphabetic character, no control or path/URL-injection characters. |

#### Example Input

```json
{
  "name": "Switzerland"
}
```

#### Example Output (Success)

```json
{
  "name": "Switzerland",
  "official_name": "Swiss Confederation",
  "code": "CHE",
  "currencies": [
    {
      "code": "CHF",
      "name": "Swiss franc",
      "symbol": "Fr."
    }
  ],
  "languages": [
    "French",
    "Swiss German",
    "Italian",
    "Romansh"
  ],
  "borders": [
    { "code": "AUT", "name": "Austria" },
    { "code": "FRA", "name": "France" },
    { "code": "ITA", "name": "Italy" },
    { "code": "LIE", "name": "Liechtenstein" },
    { "code": "DEU", "name": "Germany" }
  ],
  "flag_emoji": "🇨🇭",
  "flag_url": "https://raw.githubusercontent.com/mledoze/countries/master/data/che.svg"
}
```

#### Example Output (Ambiguous Name)

```json
{
  "error": "ambiguous_country",
  "message": "Multiple countries match 'United'. Please use a more specific name.",
  "suggestions": [
    "United Arab Emirates",
    "United Kingdom",
    "United States",
    "United States Minor Outlying Islands",
    "United States Virgin Islands"
  ]
}
```

#### Example Output (Country Not Found)

```json
{
  "error": "country_not_found",
  "message": "No country found matching 'Wakanda'."
}
```

---

## Error Codes

All error responses share the shape `{"error": "<code>", "message": "<human-readable detail>"}` (plus optional metadata like `status_code` or `suggestions`):

| Error Code | Meaning |
| :--- | :--- |
| `invalid_input` | Empty, whitespace-only, non-string, overly long, invalid characters, or out-of-range `limit`. |
| `country_not_found` | No country in the dataset matched `name` in `get_country_details`. |
| `ambiguous_country` | Partial `name` matched multiple countries; includes up to 5 `suggestions`. |
| `upstream_timeout` | HTTPS request to `mledoze/countries` exceeded the 10-second timeout. |
| `upstream_http_error` | Upstream server returned a non-2xx HTTP status (includes `status_code`). |
| `upstream_network_error` | DNS, TLS, or connection error reaching GitHub. |
| `invalid_upstream_data` | Response body was malformed JSON or not a list of country objects. |
| `unexpected_error` | Fallback catch-all ensuring no unhandled exception ever terminates the STDIO server. |
