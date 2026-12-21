"""Start the local-only demo on a loopback HTTP server."""
import argparse
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
import webbrowser

from oper.store import Desk, Problem

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
FILES = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
}


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, content_type="application/json"):
        if content_type == "application/json":
            data = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(data)

    def payload(self):
        if self.headers.get_content_type() != "application/json":
            raise Problem(415, "Send application/json.")
        size = self.headers.get("Content-Length", "")
        if not re.fullmatch("[0-9]{1,6}", size) or int(size) > 16384:
            raise Problem(413, "Expected a JSON body of at most 16 KiB.")
        try:
            data = json.loads(self.rfile.read(int(size)).decode("utf-8"))
        except (ValueError, RecursionError):
            raise Problem(400, "Invalid JSON.") from None
        if not isinstance(data, dict):
            raise Problem(400, "Expected a JSON object.")
        return data

    def handle_request(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if self.headers.get("Host") not in hosts:
            raise Problem(403, "Use the local address printed at startup.")
        try:
            path = urlsplit(self.path).path
        except ValueError:
            raise Problem(400, "Invalid path.") from None
        desk = self.server.desk
        if self.command == "GET":
            if path in FILES:
                name, mime = FILES[path]
                return self.reply(200, (WEB / name).read_bytes(), mime)
            if path == "/api/board":
                return self.reply(200, desk.board())
        elif self.command == "POST":
            origin = self.headers.get("Origin")
            if origin and origin != "http://" + self.headers["Host"]:
                raise Problem(403, "Only same-origin changes are allowed.")
            data = self.payload()
            if path == "/api/tickets":
                return self.reply(201, desk.create(data))
            if path == "/api/dispatch":
                return self.reply(200, desk.dispatch(data))
            if found := re.fullmatch(r"/api/agents/([0-9]{1,10})", path):
                return self.reply(200, desk.availability(int(found[1]), data))
            if found := re.fullmatch(r"/api/tickets/([0-9]{1,10})/resolve", path):
                return self.reply(200, desk.resolve(int(found[1]), data))
        raise Problem(404, "Not found.")

    def do_GET(self):
        try:
            self.handle_request()
        except Problem as error:
            self.reply(error.status, {"error": str(error)})
        except sqlite3.Error:
            self.log_error("Database operation failed")
            self.reply(503, {"error": "Database unavailable. Refresh to check the latest state."})

    do_POST = do_GET


def make_server(port, desk):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.desk = desk
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--engine", choices=["auto", "native", "python"], default="auto")
    parser.add_argument("--open", action="store_true", help="Open the default browser")
    storage = parser.add_mutually_exclusive_group()
    storage.add_argument("--db", type=Path, default=ROOT / "desk.sqlite3")
    storage.add_argument("--temporary", action="store_true", help="Start with fresh fictional tickets")
    args = parser.parse_args()
    with ExitStack() as stack:
        path = args.db
        if args.temporary:
            path = Path(stack.enter_context(TemporaryDirectory())) / "demo.sqlite3"
        desk = Desk(path, args.engine)
        server = stack.enter_context(make_server(args.port, desk))
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Oper Assist | {desk.engine} | {url} | Ctrl+C to stop", flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
