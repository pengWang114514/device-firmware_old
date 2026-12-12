"""MCP bridge for the HTTP services of one ESP32 or its local mock."""

import json
import os
from pathlib import Path

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

HERE = Path(__file__).resolve().parent
ROUTES = json.loads((HERE / "routes.json").read_text(encoding="utf-8"))
CAPABILITIES = "; ".join(
    f"{device}: {', '.join(actions)}" for device, actions in ROUTES.items()
)
mcp = MCPServer("esp32-controller")


def board_url() -> str:
    target = os.getenv("ESP32_BASE_URL")
    if not target:
        path = HERE / "board.url"
        if not path.is_file():
            raise ToolError("Set the ESP32 or mock URL in board.url")
        target = path.read_text(encoding="utf-8-sig")
    url = httpx.URL(target.strip())
    if url.scheme != "http" or not url.host or url.raw_path != b"/" or url.userinfo or url.fragment:
        raise ToolError("Expected http://host[:port] in board.url or ESP32_BASE_URL")
    return str(url).rstrip("/")


@mcp.tool(description=(
    "Control the ESP32. Use device 'core' for the board and 'led' for the light. "
    "For ambient light (luminosité), use device 'photoresistor', action 'read'. "
    "Report light_raw as a 12-bit ADC reading (0-4095), not lux. "
    "Choose exactly one action for that device. Allowed pairs: " + CAPABILITIES
))
def control_device(device: str, action: str) -> str:
    route = ROUTES.get(device, {}).get(action)
    if route is None:
        raise ToolError(f"Unsupported device/action. Allowed pairs: {CAPABILITIES}")
    method, path = route
    try:
        response = httpx.request(method, board_url() + path, timeout=5.0, trust_env=False)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise ToolError(f"ESP32 returned HTTP {exc.response.status_code} for {method} {path}") from exc
    except httpx.RequestError as exc:
        raise ToolError("No response from ESP32. Check the URL and Wi-Fi.") from exc
    return response.text


if __name__ == "__main__":
    mcp.run()
