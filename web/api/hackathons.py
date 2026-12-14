"""Vercel function: GET /api/hackathons returns every open and upcoming event as JSON."""

import json
import os
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..")]  # the runtime does not add the function's folder
try:
    import _radar as radar  # copy of the repo's radar.py; refresh with: cp radar.py web/api/_radar.py
except ImportError:  # running from the repo
    import radar


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        events = [asdict(h) for h in radar.collect()]
        body = json.dumps({
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "count": len(events),
            "events": events,
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        # the listings change slowly, so let the edge cache them for 30 minutes
        self.send_header("Cache-Control", "public, s-maxage=1800, stale-while-revalidate=3600")
        self.end_headers()
        self.wfile.write(body)
