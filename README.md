# device-firmware

Modular ESP32 firmware (tested on ESP32-C6) and its AI/MCP layer, for the M2 CNS SR
Internet of Things course (LLMThings).
Our approach, measurements and comparisons are in [`src/readme.md`](src/readme.md).
See the [French report](docs/coap/rapport.pdf) and [measurement tables](docs/coap/).

## PC setup on Linux and Windows

Run `python3 install.py` on Linux or `python install.py` on Windows with Python
3.11+ from this directory. Use `--python-only` for MCP and tests without models.
See [installation and demo without hardware (FR)](docs/ollama.md).
The fallback and write confirmation belong to `assistant.py`. The original
interactive `ollmcp` command below is still available.

| Goal | Guide |
|---|---|
| Reproduce the 30-prompt comparison | [Local models](docs/ai/README.md) |
| Try a local broker without an ESP32 | [Mosquitto](docs/mqtt/README.md) |

## Layout

```
install.py               Linux / Windows installer for the PC
device-firmware.ino      Arduino entry point (setup / loop)
secrets.example.h        template for secrets.h (Wi-Fi credentials, not committed)
src/
├── core/                shared foundation, used by every device
│   ├── wifi/            Wi-Fi connection
│   ├── http/            HTTP server, core REST services /api/core/sleep, /api/core/wakeup
│   ├── power/           shared device status and separate light sleep helper
│   ├── coap/            CoAP server on UDP 5683
│   └── mqtt/            ESP-MQTT client for light and LED control
├── sensors/             device-specific code
│   ├── led/             LED: GET /api/led, POST /api/led/on, POST /api/led/off
│   └── light/           Photoresistor on GPIO2: GET /api/light
├── ai/
│   ├── agents/          assistant.py, Ollama client and model fallback
│   └── mcp/             MCP server (PC side) + mock ESP32 to test without the board
├── readme.md            approach and results
└── requirements.txt     Python dependencies (PC side)
```

## Optional MQTT setup

Before uploading, copy `mqtt.local.example.h` to `mqtt.local.h` beside the sketch.
Replace the example address with the broker's reachable LAN IPv4 address.
The local header is ignored by Git. Without it MQTT stays disabled.
ESP-MQTT comes with the ESP32 board package. For this isolated lab use a
Mosquitto listener restricted to the board and loopback. Traffic on port
1883 is unencrypted. Do not retain commands. The examples below run on
the broker PC, with the subscriber in a separate terminal.

```sh
mosquitto_sub -h 127.0.0.1 -q 1 -v -t esp32_01/light -t esp32_01/led/status
mosquitto_pub -h 127.0.0.1 -q 1 -t esp32_01/led/command -m ON
mosquitto_pub -h 127.0.0.1 -q 1 -t esp32_01/led/command -m OFF
```

## Build and run

1. Copy `secrets.example.h` to `secrets.h` and fill in the Wi-Fi of the LAN (2.4 GHz).
2. Install **CoAP simple library** (tested with 1.4.0) in Arduino Library Manager.
   Install the ESP32 board package (tested with 3.3.12). Open `device-firmware.ino`
   in the Arduino IDE, select *ESP32C6 Dev Module*, enable USB CDC On Boot
   for the native USB port, then upload.
   The IDE compiles every `.cpp` under `src/`.
3. Serial monitor at 115200 baud: note the IP address of the board.
4. Follow [PC setup](docs/ollama.md) and activate the environment with
   `source .venv/bin/activate` (Linux) or `.\.venv\Scripts\Activate.ps1` (PowerShell).
5. Put the board URL (for example `http://192.168.1.42`) on one line in
   `src/ai/mcp/board.url`. This local file is ignored by Git. Update it if DHCP changes the address.
6. With Ollama running and the model installed, start
   `ollmcp --mcp-server src/ai/mcp/mcp_server.py --model qwen2.5:3b`.

The MCP tool defaults to HTTP. Ask for CoAP explicitly, e.g. “Read the
photoresistor using CoAP.” Check that the tool call includes `protocol="coap"`.
The Python mock only serves HTTP.

For MQTT, start the broker on the MCP host before using `protocol="mqtt"`.
The tool connects to loopback TCP 1883 and waits up to five seconds for
the next light sample or matching LED state. Test one controller at a time.
Only `photoresistor/read`, `led/turn_on` and `led/turn_off` support MQTT.
Use HTTP or CoAP to query core or LED state. No fallback repeats a command.

```powershell
python -c "from src.ai.mcp.mcp_server import control_device as c; print(c('photoresistor','read','mqtt'))"
```

[MQTT results (FR)](docs/mqtt/rapport.pdf) · [Capture and analysis](docs/mqtt/)

To check the real board without Ollama, run the following in the same environment.
Both calls should return a JSON object with a fresh `light_raw` value.

```powershell
python -c "from src.ai.mcp.mcp_server import control_device as c; print(c('photoresistor','read')); print(c('photoresistor','read','coap'))"
```

To test without hardware, run `python src/ai/mcp/mock_esp32.py` in another terminal
and [set the temporary HTTP target](docs/ollama.md#essai-sans-esp32) in the client terminal.
Run `python -m unittest discover -s tests` (Python 3.11+) for isolated tests with a temporary mock.
See the [HTTP contract and MCP actions](src/readme.md#12-contrat-http).

## Git tags

| Tag | Last commit of |
|---|---|
| `http` | part 1: LAN, HTTP server, manual requests, AI + MCP, sensor (1bis) |
| `coap` | part 2: CoAP, energy and transmission comparison with HTTP |
| `mqtt` | part 3: MQTT, comparison |
