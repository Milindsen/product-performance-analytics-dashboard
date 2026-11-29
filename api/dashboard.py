"""Vercel Python function. Only aggregate metrics leave the bundled SQLite file."""
from http.server import BaseHTTPRequestHandler
import json
from urllib.parse import parse_qs, urlsplit

from src.web_metrics import dashboard


class handler(BaseHTTPRequestHandler):
    def respond(self, status, result):
        body = json.dumps(result,ensure_ascii=True,allow_nan=False,separators=(",",":")).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Cache-Control","public, max-age=60, s-maxage=3600" if self.command=="GET" and status==200 else "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            if len(self.path)>4096:
                raise ValueError("Query is too long.")
            params = parse_qs(urlsplit(self.path).query,max_num_fields=35,keep_blank_values=True)
            self.respond(200,dashboard(params))
        except ValueError as err:
            self.respond(400,{"error":str(err)})

    def do_POST(self):
        try:
            if self.headers.get_content_type()!="application/json":
                self.respond(415,{"error":"Send a JSON question."})
                return
            length = int(self.headers.get("Content-Length","0"))
            if not 0<length<=4096:
                self.respond(413,{"error":"Invalid request size."})
                return
            params = json.loads(self.rfile.read(length))
            if not isinstance(params,dict) or params.get("report")!="assistant":
                raise ValueError("POST is available for assistant questions.")
            self.respond(200,dashboard(params,allow_question=True))
        except (ValueError,UnicodeError) as err:
            self.respond(400,{"error":str(err)})
