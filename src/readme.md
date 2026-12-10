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

### 1.2 HTTP server on the ESP32

| Method | Route | Effect | Response |
|---|---|---|---|
| GET | `/api/core/sleep`, `/api/core/wakeup` | read status | `{"status":"active"}` |
| POST | `/api/core/sleep` | status → inactive | `{"status":"inactive"}` |
| POST | `/api/core/wakeup` | status → active | `{"status":"active"}` |
| GET | `/api/led` | read LED | `{"led":"on"}` |
| POST | `/api/led/on`, `/api/led/off` | switch LED | `{"led":"on"}` / `{"led":"off"}` |

### 1.3 Manual requests

```
curl.exe http://192.168.43.37/api/core/sleep               -> {"status":"active"}
curl.exe -X POST http://192.168.43.37/api/core/sleep       -> {"status":"inactive"}
curl.exe -X POST http://192.168.43.37/api/core/wakeup      -> {"status":"active"}
```

TODO: why GET for reading and POST for changing the state.

### 1.4 Natural language → LLM → MCP → HTTP

- LLM: Ollama `qwen2.5:3b` (local, works without Internet)
- MCP client: `ollmcp`; MCP server: `src/ai/mcp/mcp_server.py`
- Example: "turn on the light" → tool `turn_on_led` → `POST /api/led/on`

TODO: our design for the most flexible MCP solution, and why.

### 1bis. Sensor
TODO: sensor, bus (I2C / analog …), wiring, route, MCP tool.

## 2. CoAP (tag `coap`)
TODO: implementation; energy estimation method (per board state);
transmission comparison (packets, bytes) with HTTP; results table.

## 3. MQTT (tag `mqtt`)
TODO: broker, topics, role inversion compared with HTTP/CoAP; comparison.

## 4. Summary: HTTP vs CoAP vs MQTT
TODO
