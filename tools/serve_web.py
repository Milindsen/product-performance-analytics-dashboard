"""Serve Fieldnote locally with the same GET and POST handlers used on Vercel."""
import argparse
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from api.dashboard import handler as DashboardHandler


class LocalSite(DashboardHandler, SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "public"), **kwargs)

    def do_GET(self):
        if urlsplit(self.path).path == "/api/dashboard":
            return DashboardHandler.do_GET(self)
        return SimpleHTTPRequestHandler.do_GET(self)

    def do_POST(self):
        if urlsplit(self.path).path == "/api/dashboard":
            return DashboardHandler.do_POST(self)
        self.send_error(405)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8502)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), LocalSite) as server:
        print(f"Fieldnote is available at http://127.0.0.1:{args.port}", flush=True)
        server.serve_forever()
