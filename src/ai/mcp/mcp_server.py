"""MCP bridge for one ESP32 (HTTP, CoAP or MQTT) or its HTTP mock."""

import asyncio
import json
import os
from time import monotonic
from pathlib import Path
from typing import Literal

import aiocoap
import httpx
import paho.mqtt.client as mqtt
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

if __package__:
    from .catalog import ROUTES, MQTT, capabilities
else:  # Direct execution by an MCP client
    from catalog import ROUTES, MQTT, capabilities

HERE = Path(__file__).resolve().parent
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


def request_mqtt(device: str, action: str) -> str:
    """One local subscriber per call. The board keeps its own connection."""
    if f"{device}/{action}" not in MQTT:
        raise ToolError("MQTT supports " + ", ".join(sorted(MQTT)))
    command = {"turn_on": "ON", "turn_off": "OFF"}.get(action)
    if (device, action) == ("photoresistor", "read"):
        topic, qos = "esp32_01/light", 0
    else:
        topic, qos = "esp32_01/led/status", 1

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    result = None
    ready = False

    def subscribed(c, userdata, mid, codes, properties):
        nonlocal ready
        if not codes or codes[0].is_failure:
            raise ToolError("MQTT subscription refused.")
        ready = True
        if command and c.publish("esp32_01/led/command", command, qos=1).rc:
            raise ToolError("MQTT publish failed.")

    def received(c, userdata, msg):
        nonlocal result
        if not ready or msg.retain or msg.topic != topic:
            return
        try:
            body = json.loads(msg.payload)
        except (ValueError, UnicodeError):
            return
        if not isinstance(body, dict):
            return
        if command:
            if body == {"led": command.lower()}:
                result = body
        else:
            raw = body.get("light_raw")
            if type(raw) is int and 0 <= raw <= 4095:
                result = {"light_raw": raw}

    client.on_subscribe = subscribed
    client.on_message = received
    try:
        client.connect("127.0.0.1", 1883)
        if client.subscribe(topic, qos=qos)[0]:
            raise ToolError("MQTT subscription failed.")
        deadline = monotonic() + 5
        while result is None and monotonic() < deadline:
            if client.loop(timeout=0.2):
                raise ToolError("MQTT connection lost.")
        if result is None:
            raise ToolError("No matching MQTT feedback within 5 seconds.")
        return json.dumps(result, separators=(",", ":"))
    except OSError as exc:
        raise ToolError("Check the local MQTT broker on TCP 1883.") from exc
    finally:
        client.disconnect()


@mcp.tool(description="List configured device/action pairs and their protocols without contacting the board.")
def list_capabilities() -> str:
    return json.dumps(capabilities())


@mcp.tool(description=(
    "Control the ESP32. Use device 'core' for the board and 'led' for the light. "
    "Default to HTTP. Use coap or mqtt when requested. MQTT only supports photoresistor/read and led/turn_on or turn_off. "
    "For ambient light (luminosité), use device 'photoresistor', action 'read'. "
    "Report light_raw as a 12-bit ADC reading (0-4095), not lux. "
    "Choose exactly one action for that device. Allowed pairs: " + CAPABILITIES
))
def control_device(device: str, action: str, protocol: Literal["http", "coap", "mqtt"] = "http") -> str:
    route = ROUTES.get(device, {}).get(action)
    if route is None:
        raise ToolError(f"Unsupported device/action. Allowed pairs: {CAPABILITIES}")
    method, path = route
    if protocol == "mqtt":
        return request_mqtt(device, action)
    if protocol == "coap":
        try:
            return asyncio.run(request_coap(method, path))
        except (aiocoap.error.Error, OSError, asyncio.TimeoutError) as exc:
            raise ToolError(f"CoAP request failed for {method} {path}. Check UDP 5683 and Wi-Fi.") from exc
    if protocol != "http":
        raise ToolError("Unsupported protocol. Use http, coap or mqtt.")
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
