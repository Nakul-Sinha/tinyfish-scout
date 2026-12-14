"""Local preview: serves web/ and routes /api/hackathons to the Vercel function.

    python web/dev_server.py   ->  http://localhost:8787
"""

import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "api"))
from hackathons import handler as api_handler  # noqa: E402


class Dev(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=HERE, **kwargs)

    def do_GET(self):
        if self.path.startswith("/api/hackathons"):
            return api_handler.do_GET(self)
        return super().do_GET()


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8787), Dev).serve_forever()
