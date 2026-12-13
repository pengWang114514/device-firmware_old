"""MCP bridge for one ESP32 (HTTP or CoAP) or its HTTP mock."""

import asyncio
import json
import os
from pathlib import Path
from typing import Literal

import aiocoap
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


async def request_coap(method: str, path: str) -> str:
    target = httpx.URL(board_url()).copy_with(scheme="coap", port=5683, path=path)
    code = {"GET": aiocoap.GET, "POST": aiocoap.POST}[method]
    client = await aiocoap.Context.create_client_context()
    try:
        message = aiocoap.Message(code=code, uri=str(target))
        response = await asyncio.wait_for(client.request(message).response, timeout=5.0)
        if not response.code.is_successful():
            raise ToolError(f"ESP32 returned CoAP {response.code} for {method} {path}")
        return response.payload.decode("utf-8")
    finally:
        await client.shutdown()


@mcp.tool(description=(
    "Control the ESP32. Use device 'core' for the board and 'led' for the light. "
    "Use protocol='coap' when requested, otherwise default to 'http'. "
    "For ambient light (luminosité), use device 'photoresistor', action 'read'. "
    "Report light_raw as a 12-bit ADC reading (0-4095), not lux. "
    "Choose exactly one action for that device. Allowed pairs: " + CAPABILITIES
))
def control_device(device: str, action: str, protocol: Literal["http", "coap"] = "http") -> str:
    route = ROUTES.get(device, {}).get(action)
    if route is None:
        raise ToolError(f"Unsupported device/action. Allowed pairs: {CAPABILITIES}")
    method, path = route
    if protocol == "coap":
        try:
            return asyncio.run(request_coap(method, path))
        except (aiocoap.error.Error, OSError, asyncio.TimeoutError) as exc:
            raise ToolError(f"CoAP request failed for {method} {path}. Check UDP 5683 and Wi-Fi.") from exc
    if protocol != "http":
        raise ToolError("Unsupported protocol. Use http or coap.")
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
