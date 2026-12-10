# device-firmware

Modular ESP32 firmware (tested on ESP32-C6) and its AI/MCP layer, for the M2 CNS SR
Internet of Things course (LLMThings).
Our approach, measurements and comparisons are in [`src/readme.md`](src/readme.md).

## Layout

```
device-firmware.ino      Arduino entry point (setup / loop)
secrets.example.h        template for secrets.h (Wi-Fi credentials, not committed)
src/
├── core/                shared foundation, used by every device
│   ├── wifi/            Wi-Fi connection
│   ├── http/            HTTP server, core REST services /api/core/sleep, /api/core/wakeup
│   ├── power/           light sleep helper
│   ├── coap/            part 2
│   └── mqtt/            part 3
├── sensors/             device-specific code
│   └── led/             LED: GET /api/led, POST /api/led/on, POST /api/led/off
├── ai/
│   └── mcp/             MCP server (PC side) + mock ESP32 to test without the board
├── readme.md            approach and results
└── requirements.txt     Python dependencies (PC side)
```

## Build and run

1. Copy `secrets.example.h` to `secrets.h` and fill in the Wi-Fi of the LAN (2.4 GHz).
2. Open `device-firmware.ino` in the Arduino IDE, board *ESP32C6 Dev Module*, upload.
   The IDE compiles every `.cpp` under `src/`.
3. Serial monitor at 115200 baud: note the IP address of the board.
4. PC side: `pip install -r src/requirements.txt`, set `ESP32_BASE_URL` in
   `src/ai/mcp/mcp_server.py`, then `ollmcp --mcp-server src/ai/mcp/mcp_server.py --model qwen2.5:3b`.

## Git tags

| Tag | Last commit of |
|---|---|
| `http` | part 1: LAN, HTTP server, manual requests, AI + MCP, sensor (1bis) |
| `coap` | part 2: CoAP, energy and transmission comparison with HTTP |
| `mqtt` | part 3: MQTT, comparison |
