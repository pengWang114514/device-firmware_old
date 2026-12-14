"""Operations configured on the PC, independent of the board's availability."""
import json
from pathlib import Path

ROUTES = json.loads(Path(__file__).with_name("routes.json").read_text(encoding="utf-8"))
ACTIONS = {f"{d}/{a}": route[0] for d, group in ROUTES.items() for a, route in group.items()}
# MQTT only carries light samples and LED commands in this firmware.
MQTT = {"photoresistor/read", "led/turn_on", "led/turn_off"}


def capabilities():
    return {key: (["http", "coap", "mqtt"] if key in MQTT else ["http", "coap"])
            for key in ACTIONS}
