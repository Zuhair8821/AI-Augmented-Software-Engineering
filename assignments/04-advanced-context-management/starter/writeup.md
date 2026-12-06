# Week 5 Writeup — Build a Custom MCP Server: The Data Explorer

## 1. MCP Client Transcript (STDIO)

The transcript below was captured by launching `server.py` over **STDIO** via the official Python MCP client (`stdio_client` + `ClientSession`) against the live `mledoze/countries` dataset. Both tools (`search_countries` and `get_country_details`) were invoked with valid queries, non-existent queries, ambiguous queries, and malformed inputs.

### Session Initialization & Tool Discovery

```text
Server: data-explorer
Registered tools:
- search_countries(query: string, limit: integer = 5)
    "Search countries by name or ISO code."
- get_country_details(name: string)
    "Retrieve detailed metadata for a single country by name or ISO code."
```

### Tool Calls & Responses

#### Call 1 — `search_countries` (Valid Query)
**Request:**
```json
{
  "tool": "search_countries",
  "arguments": { "query": "United", "limit": 3 }
}
```
**Response (`isError=False`):**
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

#### Call 2 — `get_country_details` (Valid Country with Borders, Multi-Language)
**Request:**
```json
{
  "tool": "get_country_details",
  "arguments": { "name": "Switzerland" }
}
```
**Response (`isError=False`):**
```json
{
  "name": "Switzerland",
  "official_name": "Swiss Confederation",
  "code": "CHE",
  "currencies": [
    { "code": "CHF", "name": "Swiss franc", "symbol": "Fr." }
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

#### Call 3 — `get_country_details` (Valid Island Nation, Empty Borders)
**Request:**
```json
{
  "tool": "get_country_details",
  "arguments": { "name": "Japan" }
}
```
**Response (`isError=False`):**
```json
{
  "name": "Japan",
  "official_name": "Japan",
  "code": "JPN",
  "currencies": [
    { "code": "JPY", "name": "Japanese yen", "symbol": "¥" }
  ],
  "languages": ["Japanese"],
  "borders": [],
  "flag_emoji": "🇯🇵",
  "flag_url": "https://raw.githubusercontent.com/mledoze/countries/master/data/jpn.svg"
}
```

#### Call 4 — Bad Input Tests (`search_countries` & `get_country_details`)
**Request A (whitespace query):**
```json
{ "tool": "search_countries", "arguments": { "query": "   " } }
```
**Response A:**
```json
{
  "error": "invalid_input",
  "message": "'query' must not be empty or whitespace-only."
}
```

**Request B (invalid limit):**
```json
{ "tool": "search_countries", "arguments": { "query": "Japan", "limit": 0 } }
```
**Response B:**
```json
{
  "error": "invalid_input",
  "message": "'limit' must be between 1 and 50."
}
```

**Request C (path-traversal / disallowed characters):**
```json
{ "tool": "get_country_details", "arguments": { "name": "../../etc/passwd" } }
```
**Response C:**
```json
{
  "error": "invalid_input",
  "message": "'name' contains invalid characters."
}
```

#### Call 5 — No-Result & Ambiguous Country Tests
**Request A (no matches in `search_countries`):**
```json
{ "tool": "search_countries", "arguments": { "query": "Atlantis" } }
```
**Response A:**
```json
{
  "query": "Atlantis",
  "count": 0,
  "results": [],
  "message": "No countries found matching 'Atlantis'."
}
```

**Request B (ambiguous name in `get_country_details`):**
```json
{ "tool": "get_country_details", "arguments": { "name": "United" } }
```
**Response B:**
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

**Request C (non-existent country in `get_country_details`):**
```json
{ "tool": "get_country_details", "arguments": { "name": "Wakanda" } }
```
**Response C:**
```json
{
  "error": "country_not_found",
  "message": "No country found matching 'Wakanda'."
}
```

---

## 2. How Errors Are Handled

Both `search_countries` and `get_country_details` share centralized validation (`_validate_text_input`, `_validate_limit`) and fetching (`_fetch_countries`) helpers so every failure mode produces a predictable, model-friendly JSON object (`{"error": "<code>", "message": "<explanation>"}`) without raising unhandled exceptions or terminating the STDIO process:

- **Invalid, empty, or unsafe input (`invalid_input`)**: Rejects non-strings, empty or whitespace-only strings, inputs over 100 characters, control characters, path/URL-injection characters (`/ \ ? # % < > { } [ ] |`), inputs with no alphabetic characters (e.g., `"12345"` or `"!!!"`), and out-of-range or non-integer `limit` values (must be `1..50`, rejecting booleans).
- **Upstream HTTP errors (`upstream_http_error`)**: Calls `resp.raise_for_status()` and catches `httpx.HTTPStatusError`, returning the numeric `status_code` alongside a clear message.
- **Request timeouts (`upstream_timeout`)**: Enforces a 10-second timeout on `httpx.get(...)` and catches `httpx.TimeoutException`, returning a retryable timeout error.
- **Network failures (`upstream_network_error`)**: Catches `httpx.RequestError` (DNS failures, connection refused, TLS issues) cleanly.
- **Malformed upstream payloads (`invalid_upstream_data`)**: Catches JSON decode errors (`ValueError`) and validates that the parsed body is a list of dicts before caching or querying it.
- **No-result and ambiguous matches**: `search_countries` returns `count: 0`, `results: []`, and an explanatory `message` when nothing matches; `get_country_details` returns `country_not_found` when nothing matches and `ambiguous_country` with up to 5 concrete `suggestions` when a partial name matches multiple countries.
- **Defensive catch-all (`unexpected_error`)**: A final exception guard ensures no unexpected failure can crash the STDIO JSON-RPC loop.

All error paths—including mocked HTTP 503 responses, read timeouts, connection errors, malformed JSON, unexpected JSON shapes, and invalid inputs—are verified by the 14 automated tests in `test_server.py`.

---

## 3. Reflection

Building a custom MCP server made it clear that controlling what context an agent can reach is an engineering design decision, not just a plumbing detail. By wrapping the `mledoze/countries` dataset behind two narrowly scoped, strongly typed tools (`search_countries` and `get_country_details`), the server filters a 1.4 MB raw JSON file down to only the compact, high-signal fields the model actually needs—protecting the context window from noise and preventing arbitrary network access. Returning structured, actionable error objects (such as `invalid_input` messages and `ambiguous_country` suggestions) also turns failure cases into useful context that helps the agent self-correct instead of hallucinating or crashing. Ultimately, MCP turns context boundaries into explicit contracts: the agent gets reliable, live external facts on demand while the developer retains full control over validation, data shape, and failure modes.
