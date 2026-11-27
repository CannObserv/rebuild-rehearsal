#!/usr/bin/python3 -I
"""The rehearsal's service: one writer, one state file, one health endpoint.

Every 10 seconds it adds one to the counter in /var/lib/rehearsal/state, writing it
atomically, with /run/rehearsal/busy present while it writes (the knob's inflight).
GET /health answers 200 while the state reads and the secret is there; GET /state
answers the counter. Stdlib only; it listens on localhost:8000."""

import http.server
import os
import pathlib
import threading
import time

STATE = pathlib.Path("/var/lib/rehearsal/state")
SECRET = pathlib.Path("/etc/rehearsal/token")
BUSY = pathlib.Path("/run/rehearsal/busy")


def read() -> int:
    return int(STATE.read_text().strip() or "0")


def write_forever() -> None:
    while True:
        BUSY.touch()
        try:
            tmp = STATE.with_suffix(".tmp")
            tmp.write_text(f"{read() + 1}\n")
            os.replace(tmp, STATE)
        finally:
            BUSY.unlink(missing_ok=True)
        time.sleep(10)


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        try:
            if self.path == "/health":
                ok = SECRET.read_text().strip() != "" and read() >= 0
                body, code = (b"ok\n", 200) if ok else (b"no secret\n", 503)
            elif self.path == "/state":
                body, code = f"{read()}\n".encode(), 200
            else:
                body, code = b"not found\n", 404
        except (OSError, ValueError) as exc:
            body, code = f"{type(exc).__name__}\n".encode(), 503
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


if __name__ == "__main__":
    if not STATE.exists():
        STATE.write_text("0\n")
    threading.Thread(target=write_forever, daemon=True).start()
    http.server.ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
