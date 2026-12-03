"""Tests for the Vercel serverless entry point, api/[endpoint].py."""

import importlib.util
import json
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from test_server import mock_router_response, mocked_router_response
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("vercel_endpoint", ROOT / "api" / "[endpoint].py")
vercel_endpoint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vercel_endpoint)

GET_ENDPOINTS = [
    "/api/health",
    "/api/sites",
    "/api/fountains",
    "/api/churches",
    "/api/confraternities",
    "/api/doges",
    "/api/inscriptions",
    "/api/tassini-heritage",
    "/api/wellheads",
    "/api/industrial-giudecca-heritage",
    "/api/lagoon-archaeology",
    "/api/geojson",
    "/api/venice-history-timeline",
    "/api/history-facts",
    "/api/today-in-venice-history?date=01-01",
    "/api/atlante-storico-pre1945-daily?date=01-01",
    "/api/civic-addresses?districtCode=CN&number=18",
]


class VercelEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), vercel_endpoint.handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def fetch(self, path, data=None):
        request = Request(
            self.base + path,
            data=data,
            headers={"Content-Type": "application/json"} if data else {},
            method="POST" if data else "GET",
        )
        try:
            with urlopen(request, timeout=30) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            return error.code, json.load(error)

    def test_every_api_endpoint_is_served(self):
        for path in GET_ENDPOINTS:
            with self.subTest(path=path):
                status, payload = self.fetch(path)
                self.assertEqual(status, 200, payload)

    def test_does_not_serve_source_or_static_files(self):
        for path in ("/api/[endpoint].py", "/api/../server.py", "/server.py", "/index.html", "/api/missing"):
            with self.subTest(path=path):
                status, payload = self.fetch(path)
                self.assertEqual(status, 404)
                self.assertEqual(payload, {"error": "Not found."})

    def test_routes_pass_the_direction_language_to_the_router(self):
        self.addCleanup(patch.stopall)
        mock_urlopen = mock_router_response(mocked_router_response(leg_count=1))
        body = json.dumps({
            "routePoints": [
                {"kind": "landmark", "id": "st-marks-basilica"},
                {"kind": "landmark", "id": "calle-dei-fuseri"},
            ],
            "language": "it",
        }).encode("utf-8")

        status, payload = self.fetch("/api/routes", body)

        self.assertEqual(status, 200, payload)
        router_payload = json.loads(mock_urlopen.call_args.args[0].data)
        self.assertEqual(router_payload["directions_options"]["language"], "it-IT")

    def test_rejects_unsupported_route_language(self):
        body = json.dumps({"stopIds": ["st-marks-basilica"], "language": ["it"]}).encode("utf-8")
        status, payload = self.fetch("/api/routes", body)
        self.assertEqual(status, 400)
        self.assertEqual(payload, {"error": "Invalid route request."})


if __name__ == "__main__":
    unittest.main()
