import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import server


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._dispatch()

    def do_POST(self):
        self._dispatch()

    def _dispatch(self):
        response = handle_request(self.command, self.path, self._read_body())
        self.send_response(response["statusCode"])
        for key, value in response["headers"].items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(response["body"].encode("utf-8"))

    def _read_body(self):
        try:
            length = min(int(self.headers.get("Content-Length", "0")), 16_384)
        except ValueError:
            length = 0
        return self.rfile.read(length) if length else b""


def handle_request(method, request_url, body):
    parsed = urlparse(request_url)
    path = "/" + parsed.path.removeprefix("/api/")
    if path == "/routes":
        return _route(method, body)

    if method != "GET":
        return _json({"error": "Method not allowed."}, 405)

    if path == "/health":
        payload = {"status": "ok"}
    elif path == "/venice-history-timeline":
        payload = server.load_venice_history_timeline()
    elif path == "/today-in-venice-history":
        dates = parse_qs(parsed.query).get("date", [])
        try:
            if len(dates) != 1:
                raise ValueError
            month_text, day_text = dates[0].split("-", 1)
            from datetime import date
            target = date(2000, int(month_text), int(day_text))
        except (TypeError, ValueError):
            return _json({"error": "Provide a valid date in MM-DD format."}, 400)
        payload = server.load_today_in_venice_history(target.month, target.day)
    elif path == "/sites":
        payload = server.load_records("sites.json")
    elif path == "/fountains":
        payload = server.load_records("fountains.json")
    elif path == "/churches":
        payload = server.load_churches()
    elif path == "/confraternities":
        payload = server.load_confraternities()
    elif path == "/doges":
        payload = server.load_doges()
    elif path == "/inscriptions":
        payload = server.load_inscriptions()
    elif path == "/tassini-heritage":
        payload = server.load_tassini_heritage()
    elif path == "/wellheads":
        payload = server.load_wellheads()
    elif path == "/geojson":
        sites = server.load_records("sites.json")
        payload = {
            "type": "FeatureCollection",
            "name": "WPI_Ancient_Venice",
            "features": [
                {
                    "type": "Feature",
                    "properties": {
                        key: site[key]
                        for key in ("id", "name", "sestiere", "category", "era", "dateConstructed")
                    },
                    "geometry": {"type": "Point", "coordinates": [site["lng"], site["lat"]]},
                }
                for site in sites
            ],
        }
    else:
        return _json({"error": "Not found."}, 404)
    return _json(payload)


def _route(method, body):
    if method != "POST":
        return _json({"error": "Method not allowed."}, 405)
    try:
        body = json.loads(body.decode("utf-8"))
        if not isinstance(body, dict):
            return _json({"error": "Route request must be a JSON object."}, 400)
        stop_ids = body.get("stopIds")
        accessible_only = body.get("accessibleOnly", False)
        start_location = body.get("startLocation")
        use_boats = body.get("useBoats", True)
        language = body.get("language", "en")
        if (
            not isinstance(stop_ids, list)
            or not isinstance(accessible_only, bool)
            or not isinstance(use_boats, bool)
            or ("startLocation" in body and not isinstance(start_location, dict))
            or language not in server.ROUTE_DIRECTION_LANGUAGES
        ):
            return _json({"error": "Invalid route request."}, 400)
        return _json(server.get_walkable_route(stop_ids, accessible_only, start_location, use_boats, language))
    except (ValueError, RuntimeError) as error:
        return _json({"error": str(error)}, 400 if isinstance(error, ValueError) else 502)


def _json(payload, status=200):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store"},
        "body": json.dumps(payload, ensure_ascii=False),
    }
