"""Disposable loopback-only reader. Inherit an already bound socket from the fixture."""
import http.client
import json
import socket
import sqlite3
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def request(port, path="/health"):
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        client.request("GET", path)
        response = client.getresponse()
        data = json.loads(response.read())
        return data if response.status == 200 else None
    except (OSError, ValueError, http.client.HTTPException):
        return None
    finally:
        client.close()


def read_app(version):
    files = [Path(p).read_text().strip() for p in ("settings", "manifest", "generated")]
    if files != [str(version), str(version), f"api-{version}"]:
        raise ValueError("incompatible configuration")
    if Path("repo").exists():
        for name in ("api", "library", "contract"):
            if Path("repo", name).read_text().strip() != str(version):
                raise ValueError("incompatible repository")
    with sqlite3.connect("file:app.db?mode=ro", uri=True, timeout=.25) as db:
        if db.execute("pragma user_version").fetchone()[0] != version:
            raise ValueError("incompatible schema")
        query = "select tenant,id,amount from orders order by tenant,id"
        if version == 2:
            query = "select tenant,id,cents from invoices order by tenant,id"
        return db.execute(query).fetchall()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        ok = False
        try:
            ok = all(request(p, "/ready") for p in parents) if self.path != "/ready" else True
            body = dict(version=version, service=index, rows=read_app(version))
            ok = ok and not Path(f"fault{index}").exists()
        except (OSError, ValueError, sqlite3.Error):
            body = {}
        self.send_response(200 if ok else 503)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    fd, version, index, *parents = map(int, sys.argv[1:])
    with HTTPServer(("127.0.0.1", 0), Handler, bind_and_activate=False) as server:
        server.socket.close()
        server.socket = socket.socket(fileno=fd)
        server.socket.settimeout(2)
        server.serve_forever()
