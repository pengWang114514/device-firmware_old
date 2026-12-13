import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src.ai.mcp import mcp_server as bridge


class MqttTest(unittest.TestCase):
    def setUp(self):
        factory = self.enterContext(patch.object(bridge.mqtt, "Client"))
        self.client = factory.return_value
        self.client.subscribe.return_value = (0, 1)
        self.client.publish.return_value.rc = 0
        self.http = self.enterContext(patch.object(bridge.httpx, "request"))

    def reply(self, messages):
        def loop(timeout):
            c = self.client
            c.publish.assert_not_called()
            c.on_subscribe(c, None, 1, [SimpleNamespace(is_failure=False)], None)
            for topic, payload, retained in messages:
                c.on_message(c, None, SimpleNamespace(topic=topic, payload=payload, retain=retained))
            return 0
        self.client.loop.side_effect = loop

    def test_wait_for_matching_led_state(self):
        topic = "esp32_01/led/status"
        self.reply([(topic, b'{"led":"off"}', False), (topic, b'{"led":"on"}', False)])
        self.assertEqual(bridge.control_device("led", "turn_on", "mqtt"), '{"led":"on"}')
        self.client.subscribe.assert_called_once_with(topic, qos=1)
        self.client.publish.assert_called_once_with("esp32_01/led/command", "ON", qos=1)
        self.client.disconnect.assert_called_once()

    def test_light_subscribes_without_command(self):
        self.reply([("esp32_01/light", b'{"light_raw":0}', False)])
        self.assertEqual(bridge.control_device("photoresistor", "read", "mqtt"), '{"light_raw":0}')
        self.client.publish.assert_not_called()

    def test_ignore_retained_invalid_or_wrong_topic(self):
        self.reply([("esp32_01/light", b'{"light_raw":1}', True),
                    ("other", b'{"light_raw":42}', False),
                    ("esp32_01/light", b'{"light_raw":4096}', False),
                    ("esp32_01/light", b'bad', False)])
        with patch.object(bridge, "monotonic", side_effect=[0, 1, 6]):
            with self.assertRaisesRegex(bridge.ToolError, "feedback"):
                bridge.control_device("photoresistor", "read", "mqtt")
        self.client.disconnect.assert_called_once()

    def test_broker_down_does_not_repeat_over_http(self):
        self.client.connect.side_effect = ConnectionRefusedError
        with self.assertRaisesRegex(bridge.ToolError, "1883"):
            bridge.control_device("led", "turn_off", "mqtt")
        self.http.assert_not_called()

    def test_no_implicit_transport_change(self):
        with self.assertRaisesRegex(bridge.ToolError, "MQTT supports"):
            bridge.control_device("core", "sleep", "mqtt")
        self.client.connect.assert_not_called()
        self.http.assert_not_called()
