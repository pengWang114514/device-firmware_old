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
│   ├── led/             LED: GET /api/led, POST /api/led/on, POST /api/led/off
│   └── light/           Photoresistor on GPIO2: GET /api/light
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
4. In the PC virtual environment run `python -m pip install -r src/requirements.txt`.
5. Put the board URL (for example `http://192.168.1.42`) on one line in
   `src/ai/mcp/board.url`. This local file is ignored by Git. Update it if DHCP changes the address.
6. With Ollama running and the model installed, start
   `ollmcp --mcp-server src/ai/mcp/mcp_server.py --model qwen2.5:3b`.

To test without hardware, run `python src/ai/mcp/mock_esp32.py` in another terminal
and use `http://127.0.0.1:8000` in `board.url`. Restore the board URL after testing.
Run `python -m unittest discover -s tests` (Python 3.11+) for isolated tests with a temporary mock.
See the [HTTP contract and MCP actions](src/readme.md#12-contrat-http).

## Git tags

| Tag | Last commit of |
|---|---|
| `http` | part 1: LAN, HTTP server, manual requests, AI + MCP, sensor (1bis) |
| `coap` | part 2: CoAP, energy and transmission comparison with HTTP |
| `mqtt` | part 3: MQTT, comparison |
