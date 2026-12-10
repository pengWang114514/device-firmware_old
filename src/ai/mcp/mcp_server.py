"""MCP server (PC side): exposes the ESP32 REST services as tools for an LLM.

Chain: natural language -> LLM (Ollama) -> MCP client (ollmcp) -> MCP tool (this file)
       -> HTTP request on the LAN -> ESP32 HTTP server.
The docstring of each tool is the description the LLM reads to choose it.

Run with an Ollama model:  ollmcp --mcp-server src/ai/mcp/mcp_server.py --model qwen2.5:3b
"""

import httpx
from mcp.server.mcpserver import MCPServer

# IP printed on the serial monitor at boot; http://127.0.0.1:8000 when testing with mock_esp32.py
ESP32_BASE_URL = "http://192.168.43.37"

mcp = MCPServer("esp32-controller")


@mcp.tool()
def get_status() -> str:
    """查询 ESP32 当前状态。"""
    a = httpx.get(f"{ESP32_BASE_URL}/api/core/sleep", timeout=5.0)
    return a.text


@mcp.tool()
def sleep_device() -> str:
    """让 ESP32 进入休眠状态。"""
    r = httpx.post(f"{ESP32_BASE_URL}/api/core/sleep", timeout=5.0)
    return r.text


@mcp.tool()
def wakeup_device() -> str:
    """ESP32 当前状态改为活跃。"""
    a = httpx.post(f"{ESP32_BASE_URL}/api/core/wakeup", timeout=5.0)
    return a.text

@mcp.tool()
def turn_on_led() -> str:
    """打开 ESP32 上的灯（开灯 / turn on the light / allumer la LED）。"""
    r = httpx.post(f"{ESP32_BASE_URL}/api/led/on", timeout=5.0)
    return r.text


@mcp.tool()
def turn_off_led() -> str:
    """关闭 ESP32 上的灯（关灯 / turn off the light / éteindre la LED）。"""
    r = httpx.post(f"{ESP32_BASE_URL}/api/led/off", timeout=5.0)
    return r.text


@mcp.tool()
def get_led_status() -> str:
    """查询 ESP32 上的灯是开着还是关着（灯的状态 / light status）。"""
    r = httpx.get(f"{ESP32_BASE_URL}/api/led", timeout=5.0)
    return r.text


if __name__ == "__main__":
    mcp.run()
