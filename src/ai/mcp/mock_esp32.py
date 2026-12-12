"""Local HTTP double of the ESP32 core, LED and light sensor."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

HOST = "127.0.0.1"
PORT = 8000


class MockESP32(HTTPServer):
    status = "active"
    led = "off"


class MockESP32Handler(BaseHTTPRequestHandler):
    def _send(self, code, content_type, body):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _handle(self):
        path = urlsplit(self.path).path
        if path in ("/api/core/sleep", "/api/core/wakeup"):
            if self.command == "POST":
                self.server.status = "inactive" if path.endswith("/sleep") else "active"
            payload = {"status": self.server.status}
        elif self.command == "GET" and path == "/api/light":
            payload = {"light_raw": 1808}  # fixed sample for offline tests
        elif self.command == "GET" and path == "/api/led":
            payload = {"led": self.server.led}
        elif self.command == "POST" and path in ("/api/led/on", "/api/led/off"):
            self.server.led = path.rsplit("/", 1)[1]
            payload = {"led": self.server.led}
        else:
            self._send(404, "text/html", f"Not found: {path}")
            return
        self._send(200, "application/json", json.dumps(payload, separators=(",", ":")))

    do_GET = do_POST = _handle


if __name__ == "__main__":
    with MockESP32((HOST, PORT), MockESP32Handler) as server:
        print(f"[Mock ESP32] Listening on http://{HOST}:{PORT}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
