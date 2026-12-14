"""Run from the repository root with python -m unittest discover -s tests."""

import asyncio
import os
import threading
import unittest
from unittest.mock import patch

import httpx

from src.ai.mcp import mcp_server as bridge
from src.ai.mcp.mock_esp32 import MockESP32, MockESP32Handler


class ContractTest(unittest.TestCase):
    def setUp(self):
        server = MockESP32(("127.0.0.1", 0), MockESP32Handler)
        self.addCleanup(server.server_close)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 2)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}"
        self.enterContext(patch.dict(os.environ, ESP32_BASE_URL=self.url))

    def test_agent_stdio_reads_mock(self):
        from src.ai.agents.assistant import call_mcp

        plan = dict(device="photoresistor", action="read", protocol="http")
        self.assertEqual(asyncio.run(call_mcp("control_device", plan)), '{"light_raw":1808}')

    def test_control(self):
        for device, action, result in [
            ("core", "sleep", '{"status":"inactive"}'),
            ("core", "get_status", '{"status":"inactive"}'),
            ("led", "turn_on", '{"led":"on"}'),
            ("core", "wakeup", '{"status":"active"}'),
            ("led", "get_status", '{"led":"on"}'),
            ("led", "turn_off", '{"led":"off"}'),
        ]:
            self.assertEqual(bridge.control_device(device, action), result)

    def test_light_read_does_not_change_led(self):
        bridge.control_device("led", "turn_on")
        self.assertEqual(bridge.control_device("photoresistor", "read"), '{"light_raw":1808}')
        self.assertEqual(bridge.control_device("led", "get_status"), '{"led":"on"}')

    def test_unsupported_pairs_never_reach_http(self):
        with patch.object(httpx, "request") as request:
            for pair in [("photoresistor", "turn_on"), ("led", "sleep"), ("unknown", "get_status"), ("core", "/api/led")]:
                with self.assertRaisesRegex(bridge.ToolError, "Unsupported"):
                    bridge.control_device(*pair)
            request.assert_not_called()

    def test_missing_route_and_wrong_method(self):
        for method, path in [("POST", "/api/light"), ("GET", "/api/status"), ("GET", "/api/led/on"), ("POST", "/api/led")]:
            response = httpx.request(method, self.url + path, timeout=2, trust_env=False)
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.headers["Content-Type"], "text/html")
            self.assertEqual(response.text, "Not found: " + path)
