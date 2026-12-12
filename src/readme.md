# Agentic IoT on ESP32: approach and results

- Team (binôme): Zhipeng WANG, Rayan TODO
- Board: ESP32-C6 (onboard RGB LED on IO8), Wi-Fi 2.4 GHz only
- PC: Windows, Arduino IDE, Python 3, Ollama

> TODO: every section below says *what* we did; the *why* and the analysis are written by us.

## 0. Architecture

| Layer | Client | Server |
|---|---|---|
| Wi-Fi | ESP32 (`WiFi.begin`) | access point (hotspot) |
| HTTP | PC (curl, then the MCP server) | ESP32 (`WebServer` on port 80) |

TODO: one paragraph on why the roles are swapped between the two layers.

## 1. LAN, HTTP server, manual requests, natural language → AI → MCP (tag `http`)

### 1.1 LAN
TODO: which access point (PC hotspot / phone hotspot), how the ESP32 gets its IP (DHCP),
why 2.4 GHz.

### HTTP contract

The board listens on port 80. Requests below have no body. A successful response
is HTTP 200 with `Content-Type: application/json`. After boot the board is active and
the LED is off. Sleep and wakeup change a software flag. HTTP stays available.

| Method | Path | MCP device / action | Response body |
|---|---|---|---|
| GET | `/api/core/sleep` | core / get_status | `{"status":"active"}` or `{"status":"inactive"}` |
| GET | `/api/core/wakeup` | Alternate HTTP read | Same status as above |
| POST | `/api/core/sleep` | core / sleep | `{"status":"inactive"}` |
| POST | `/api/core/wakeup` | core / wakeup | `{"status":"active"}` |
| GET | `/api/led` | led / get_status | `{"led":"on"}` or `{"led":"off"}` |
| POST | `/api/led/on` | led / turn_on | `{"led":"on"}` |
| POST | `/api/led/off` | led / turn_off | `{"led":"off"}` |

For an unregistered GET or POST combination the board and mock return HTTP 404
with `Content-Type: text/html`. For example, `GET /api/led/on` returns
`Not found: /api/led/on`. The mock implements the GET and POST contract above.

### 1.3 Manual requests

From the repository root in PowerShell, after setting [board.url](../README.md#build-and-run):

```powershell
$base = (Get-Content src/ai/mcp/board.url -Raw).Trim()
curl.exe -X POST "$base/api/core/sleep"
curl.exe "$base/api/core/wakeup"
curl.exe -X POST "$base/api/core/wakeup"
curl.exe -X POST "$base/api/led/on"
curl.exe "$base/api/led"
curl.exe -X POST "$base/api/led/off"
```

Expected states in order: inactive, inactive, active, on, on, off.

TODO: why GET for reading and POST for changing the state.

### 1.4 Natural language → LLM → MCP → HTTP

- LLM: Ollama `qwen2.5:3b` (local, works without Internet)
- MCP client: `ollmcp`; MCP server: `src/ai/mcp/mcp_server.py`
- Example: "turn on the light" → `control_device(device="led", action="turn_on")` → `POST /api/led/on`.

The server loads [routes.json](ai/mcp/routes.json) at startup. Each device maps
actions to HTTP method/path pairs. The tool description lists the available pairs.
Unsupported combinations such as `led / sleep` return an MCP tool error before any
HTTP request. A timeout or HTTP error also returns a tool error.

For a new bodyless HTTP operation, implement the route on the board and mock,
add its mapping, then restart the MCP server. The target is read from
`src/ai/mcp/board.url` on each call. If the server process receives
`ESP32_BASE_URL`, that value takes precedence.

TODO: explain our MCP design choices.

### 1bis. Sensor
TODO: sensor, bus (I2C / analog …), wiring, route, MCP tool.

## 2. CoAP (tag `coap`)
TODO: implementation; energy estimation method (per board state);
transmission comparison (packets, bytes) with HTTP; results table.

## 3. MQTT (tag `mqtt`)
TODO: broker, topics, role inversion compared with HTTP/CoAP; comparison.

## 4. Summary: HTTP vs CoAP vs MQTT
TODO
