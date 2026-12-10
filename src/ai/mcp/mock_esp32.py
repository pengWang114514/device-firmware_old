"""Mock of the ESP32 HTTP server, to test the MCP server without the board.

Same routes as src/core/http/HttpManage.cpp (only the core services, not the LED):
- GET  /api/core/sleep   -> current status as JSON
- POST /api/core/sleep   -> status becomes "inactive"
- GET  /api/core/wakeup  -> current status as JSON
- POST /api/core/wakeup  -> status becomes "active"
"""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer

HOST = "127.0.0.1"
PORT = 8000

current_status = "active"  # mirrors enum DeviceStatus { ACTIVE, INACTIVE } in HttpManage.cpp


class MockESP32Handler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path in ("/api/core/sleep", "/api/core/wakeup"):
            self._send_json(200, {"status": current_status})
        else:
            self._send_json(404, {"error": "Not Found", "path": self.path})

    def do_POST(self) -> None:
        global current_status
        if self.path == "/api/core/sleep":
            current_status = "inactive"
            self._send_json(200, {"status": current_status})
        elif self.path == "/api/core/wakeup":
            current_status = "active"
            self._send_json(200, {"status": current_status})
        else:
            self._send_json(404, {"error": "Not Found", "path": self.path})


if __name__ == "__main__":
    server = HTTPServer((HOST, PORT), MockESP32Handler)
    print(f"[Mock ESP32] Listening on http://{HOST}:{PORT} (initial status: {current_status})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Mock ESP32] Stopped.")
        server.server_close()
