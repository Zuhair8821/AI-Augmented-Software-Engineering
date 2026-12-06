"""Automated test suite for the Data Explorer MCP server."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

import httpx

import server

SAMPLE_DATASET = [
    {
        "name": {"common": "Japan", "official": "Japan"},
        "cca2": "JP",
        "cca3": "JPN",
        "capital": ["Tokyo"],
        "region": "Asia",
        "subregion": "Eastern Asia",
        "area": 377930,
        "currencies": {"JPY": {"name": "Japanese yen", "symbol": "¥"}},
        "languages": {"jpn": "Japanese"},
        "borders": [],
        "flag": "🇯🇵",
        "altSpellings": ["JP", "Nippon", "Nihon"],
    },
    {
        "name": {"common": "Switzerland", "official": "Swiss Confederation"},
        "cca2": "CH",
        "cca3": "CHE",
        "capital": ["Bern"],
        "region": "Europe",
        "subregion": "Western Europe",
        "area": 41284,
        "currencies": {"CHF": {"name": "Swiss franc", "symbol": "Fr."}},
        "languages": {
            "fra": "French",
            "gsw": "Swiss German",
            "ita": "Italian",
            "roh": "Romansh",
        },
        "borders": ["AUT", "FRA", "ITA", "LIE", "DEU"],
        "flag": "🇨🇭",
        "altSpellings": ["CH", "Schweiz", "Suisse"],
    },
    {
        "name": {"common": "Germany", "official": "Federal Republic of Germany"},
        "cca2": "DE",
        "cca3": "DEU",
        "capital": ["Berlin"],
        "region": "Europe",
        "subregion": "Western Europe",
        "area": 357114,
        "currencies": {"EUR": {"name": "Euro", "symbol": "€"}},
        "languages": {"deu": "German"},
        "borders": ["CHE"],
        "flag": "🇩🇪",
        "altSpellings": ["DE", "Deutschland"],
    },
    {
        "name": {"common": "United States", "official": "United States of America"},
        "cca2": "US",
        "cca3": "USA",
        "capital": ["Washington, D.C."],
        "region": "Americas",
        "subregion": "North America",
        "area": 9372610,
        "currencies": {"USD": {"name": "United States dollar", "symbol": "$"}},
        "languages": {"eng": "English"},
        "borders": ["CAN", "MEX"],
        "flag": "🇺🇸",
        "altSpellings": ["US", "USA"],
    },
    {
        "name": {
            "common": "United Kingdom",
            "official": "United Kingdom of Great Britain and Northern Ireland",
        },
        "cca2": "GB",
        "cca3": "GBR",
        "capital": ["London"],
        "region": "Europe",
        "subregion": "Northern Europe",
        "area": 242900,
        "currencies": {"GBP": {"name": "British pound", "symbol": "£"}},
        "languages": {"eng": "English"},
        "borders": ["IRL"],
        "flag": "🇬🇧",
        "altSpellings": ["GB", "UK"],
    },
    {
        "name": {"common": "Antarctica", "official": "Antarctica"},
        "cca2": "AQ",
        "cca3": "ATA",
        "capital": [],
        "region": "Antarctic",
        "subregion": "",
        "area": 14000000,
        "currencies": {},
        "languages": {},
        "borders": [],
        "flag": "🇦🇶",
        "altSpellings": ["AQ"],
    },
]


def _mock_ok_response(payload):
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = 200
    resp.raise_for_status.return_value = None
    resp.json.return_value = payload
    return resp


class TestDataExplorerUnit(unittest.TestCase):
    def setUp(self) -> None:
        server._COUNTRIES_CACHE = None

    def tearDown(self) -> None:
        server._COUNTRIES_CACHE = None

    # --- search_countries happy paths ---

    @patch("server.httpx.get")
    def test_search_countries_valid_query(self, mock_get) -> None:
        mock_get.return_value = _mock_ok_response(SAMPLE_DATASET)
        res = server.search_countries("Japan")
        self.assertEqual(res["count"], 1)
        self.assertEqual(res["results"][0]["name"], "Japan")
        self.assertEqual(res["results"][0]["capital"], "Tokyo")
        self.assertEqual(res["results"][0]["region"], "Asia")
        self.assertEqual(res["results"][0]["code"], "JPN")

    @patch("server.httpx.get")
    def test_search_countries_multiple_and_limit(self, mock_get) -> None:
        mock_get.return_value = _mock_ok_response(SAMPLE_DATASET)
        res = server.search_countries("United", limit=1)
        self.assertEqual(res["count"], 1)
        self.assertEqual(res["total_matches"], 2)

    @patch("server.httpx.get")
    def test_search_countries_no_matches(self, mock_get) -> None:
        mock_get.return_value = _mock_ok_response(SAMPLE_DATASET)
        res = server.search_countries("Atlantis")
        self.assertEqual(res["count"], 0)
        self.assertEqual(res["results"], [])
        self.assertIn("No countries found", res["message"])

    # --- get_country_details happy paths ---

    @patch("server.httpx.get")
    def test_get_country_details_switzerland(self, mock_get) -> None:
        mock_get.return_value = _mock_ok_response(SAMPLE_DATASET)
        res = server.get_country_details("Switzerland")
        self.assertEqual(res["name"], "Switzerland")
        self.assertEqual(
            res["currencies"],
            [{"code": "CHF", "name": "Swiss franc", "symbol": "Fr."}],
        )
        self.assertEqual(
            res["languages"],
            ["French", "Swiss German", "Italian", "Romansh"],
        )
        # DEU resolves to Germany from the dataset; others keep ISO code
        border_map = {b["code"]: b["name"] for b in res["borders"]}
        self.assertEqual(border_map["DEU"], "Germany")
        self.assertEqual(
            res["flag_url"],
            "https://raw.githubusercontent.com/mledoze/countries/master/data/che.svg",
        )
        self.assertEqual(res["flag_emoji"], "🇨🇭")

    @patch("server.httpx.get")
    def test_get_country_details_iso_code_and_empty_fields(self, mock_get) -> None:
        mock_get.return_value = _mock_ok_response(SAMPLE_DATASET)
        res = server.get_country_details("AQ")
        self.assertEqual(res["name"], "Antarctica")
        self.assertEqual(res["currencies"], [])
        self.assertEqual(res["languages"], [])
        self.assertEqual(res["borders"], [])
        self.assertTrue(res["flag_url"].endswith("/ata.svg"))

    @patch("server.httpx.get")
    def test_get_country_details_ambiguous(self, mock_get) -> None:
        mock_get.return_value = _mock_ok_response(SAMPLE_DATASET)
        res = server.get_country_details("United")
        self.assertEqual(res["error"], "ambiguous_country")
        self.assertIn("United Kingdom", res["suggestions"])
        self.assertIn("United States", res["suggestions"])

    @patch("server.httpx.get")
    def test_get_country_details_not_found(self, mock_get) -> None:
        mock_get.return_value = _mock_ok_response(SAMPLE_DATASET)
        res = server.get_country_details("Wakanda")
        self.assertEqual(res["error"], "country_not_found")

    # --- Input validation ---

    def test_invalid_inputs_both_tools(self) -> None:
        bad_inputs = [
            "",
            "   \t\n ",
            "a" * 101,
            "Japan\x00",
            "../../etc/passwd",
            "12345",
            "!!!",
            None,
            42,
        ]
        for bad in bad_inputs:
            with self.subTest(bad_input=bad):
                r1 = server.search_countries(bad)  # type: ignore[arg-type]
                r2 = server.get_country_details(bad)  # type: ignore[arg-type]
                self.assertEqual(r1.get("error"), "invalid_input")
                self.assertEqual(r2.get("error"), "invalid_input")

    def test_invalid_limit_values(self) -> None:
        for bad_limit in (0, -5, 51, True, "5", None):
            with self.subTest(bad_limit=bad_limit):
                res = server.search_countries("Japan", limit=bad_limit)  # type: ignore[arg-type]
                self.assertEqual(res.get("error"), "invalid_input")

    # --- Upstream HTTP, timeout, network, and JSON errors ---

    @patch("server.httpx.get")
    def test_http_status_error_both_tools(self, mock_get) -> None:
        req = httpx.Request("GET", server.DATASET_URL)
        resp = httpx.Response(503, request=req)
        mock_get.side_effect = httpx.HTTPStatusError(
            "Service Unavailable", request=req, response=resp
        )
        r1 = server.search_countries("Japan")
        r2 = server.get_country_details("Japan")
        self.assertEqual(r1["error"], "upstream_http_error")
        self.assertEqual(r1["status_code"], 503)
        self.assertEqual(r2["error"], "upstream_http_error")
        self.assertEqual(r2["status_code"], 503)

    @patch("server.httpx.get")
    def test_timeout_error_both_tools(self, mock_get) -> None:
        mock_get.side_effect = httpx.ReadTimeout("timed out")
        r1 = server.search_countries("Japan")
        r2 = server.get_country_details("Japan")
        self.assertEqual(r1["error"], "upstream_timeout")
        self.assertEqual(r2["error"], "upstream_timeout")

    @patch("server.httpx.get")
    def test_network_error_both_tools(self, mock_get) -> None:
        mock_get.side_effect = httpx.ConnectError("DNS lookup failed")
        r1 = server.search_countries("Japan")
        r2 = server.get_country_details("Japan")
        self.assertEqual(r1["error"], "upstream_network_error")
        self.assertEqual(r2["error"], "upstream_network_error")

    @patch("server.httpx.get")
    def test_malformed_json_both_tools(self, mock_get) -> None:
        resp = MagicMock(spec=httpx.Response)
        resp.raise_for_status.return_value = None
        resp.json.side_effect = ValueError("Expecting value")
        mock_get.return_value = resp
        r1 = server.search_countries("Japan")
        r2 = server.get_country_details("Japan")
        self.assertEqual(r1["error"], "invalid_upstream_data")
        self.assertEqual(r2["error"], "invalid_upstream_data")

    @patch("server.httpx.get")
    def test_unexpected_json_shape_both_tools(self, mock_get) -> None:
        mock_get.return_value = _mock_ok_response({"not": "a list"})
        r1 = server.search_countries("Japan")
        r2 = server.get_country_details("Japan")
        self.assertEqual(r1["error"], "invalid_upstream_data")
        self.assertEqual(r2["error"], "invalid_upstream_data")


if __name__ == "__main__":
    unittest.main(verbosity=2)
