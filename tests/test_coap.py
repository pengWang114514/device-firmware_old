import asyncio
import os
import unittest
from unittest.mock import AsyncMock, Mock, patch

import aiocoap

from src.ai.mcp import mcp_server as bridge


class ProtocolTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, ESP32_BASE_URL="http://127.0.0.1:8080"))
        self.http = self.enterContext(patch.object(bridge.httpx, "request"))
        self.create = self.enterContext(patch.object(aiocoap.Context, "create_client_context"))
        self.client = Mock(shutdown=AsyncMock())
        self.create.return_value = self.client

    def reply(self, code, payload):
        response = asyncio.get_running_loop().create_future()
        response.set_result(aiocoap.Message(code=code, payload=payload))
        return Mock(response=response)

    def test_coap_uses_board_host_and_udp_port(self):
        self.client.request.side_effect = lambda msg: self.reply(aiocoap.CONTENT, b'{"light_raw":42}')
        result = bridge.control_device("photoresistor", "read", "coap")
        self.assertEqual(result, '{"light_raw":42}')
        msg = self.client.request.call_args.args[0]
        self.assertEqual(msg.code, aiocoap.GET)
        self.assertEqual(msg.opt.uri_path, ("api", "light"))
        self.assertEqual(msg.remote.hostinfo, "127.0.0.1:5683")
        self.client.shutdown.assert_awaited_once()
        self.http.assert_not_called()

    def test_error_response(self):
        self.client.request.side_effect = lambda msg: self.reply(aiocoap.METHOD_NOT_ALLOWED, b"")
        with self.assertRaisesRegex(bridge.ToolError, "4.05"):
            bridge.control_device("led", "turn_on", "coap")
        self.assertEqual(self.client.request.call_args.args[0].code, aiocoap.POST)
        self.client.shutdown.assert_awaited_once()
        self.http.assert_not_called()

    def test_timeout_does_not_repeat_command_over_http(self):
        self.client.request.side_effect = asyncio.TimeoutError
        with self.assertRaisesRegex(bridge.ToolError, "CoAP request failed"):
            bridge.control_device("core", "sleep", "coap")
        self.client.shutdown.assert_awaited_once()
        self.http.assert_not_called()

    def test_invalid_inputs_never_reach_device(self):
        for args in [("led", "sleep", "coap"), ("core", "sleep", "unknown")]:
            with self.assertRaisesRegex(bridge.ToolError, "Unsupported"):
                bridge.control_device(*args)
        self.create.assert_not_called()
        self.http.assert_not_called()
