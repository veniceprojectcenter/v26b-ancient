"""Vercel serverless entry point for every /api/* request.

vercel.json rewrites /api/<name> here. The request is handled by the same
VeniceRequestHandler that `python server.py` uses locally, so the deployed API
and the local server cannot drift apart: an endpoint added to server.py works
on Vercel with no change in this file.
"""

import sys
from pathlib import Path
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import server  # noqa: E402


class handler(server.VeniceRequestHandler):
    def do_GET(self):
        if not urlparse(self.path).path.startswith("/api/"):
            return self.handle_unmatched_get()
        return super().do_GET()

    def do_HEAD(self):
        return self.send_json({"error": "Method not allowed."}, 405)

    def handle_unmatched_get(self):
        # Static files are served by Vercel's CDN; this function answers only the API.
        return self.send_json({"error": "Not found."}, 404)
