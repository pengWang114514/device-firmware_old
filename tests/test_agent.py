import json
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from src.ai.agents import assistant as agent


def response(content):
    return httpx.Response(200, request=httpx.Request("POST", "http://localhost"),
                          json={"message": {"content": content}})


class AgentTest(unittest.IsolatedAsyncioTestCase):
    async def test_empty_invalid_or_unavailable_primary(self):
        for failure in (response(""), response('{"action":"bogus"}'), httpx.ReadTimeout("slow")):
            api = AsyncMock()
            api.post.side_effect = [failure, response(json.dumps({"action": "photoresistor/read"}))]
            self.assertEqual(await agent.choose(api, "light", ["a", "b"]), ("b", "photoresistor/read"))
            self.assertEqual([x.kwargs["json"]["model"] for x in api.post.await_args_list], ["a", "b"])

    async def test_both_fail(self):
        api = AsyncMock()
        api.post.side_effect = httpx.ConnectError("offline")
        with self.assertRaises(RuntimeError):
            await agent.choose(api, "light", ["a", "b"])
        self.assertEqual(api.post.await_count, 2)

    async def test_explicit_rejection_stops(self):
        api = AsyncMock()
        api.post.return_value = response('{"action":"unsupported"}')
        self.assertEqual(await agent.choose(api, "anything", ["a", "b"]), ("a", "unsupported"))
        self.assertEqual(api.post.await_count, 1)

    def test_protocol(self):
        self.assertEqual(agent.protocol_for("light"), "http")
        self.assertEqual(agent.protocol_for("?MQTT??"), "mqtt")
        self.assertEqual(agent.protocol_for("via CoAP"), "coap")
        with self.assertRaises(ValueError):
            agent.protocol_for("http and mqtt")

    async def test_cancel_before_device_call(self):
        args = SimpleNamespace(prompt="LED MQTT", primary="a", fallback="b", dry_run=False)
        with patch.object(agent, "choose", return_value=("a", "led/turn_on")), \
                patch("builtins.input", return_value="no"), patch.object(agent, "stdio_client") as start:
            await agent.execute(args)
            start.assert_not_called()

    async def test_device_timeout_never_replays(self):
        args = SimpleNamespace(prompt="LED MQTT", primary="a", fallback="b", dry_run=False)
        session = AsyncMock()
        session.call_tool.side_effect = TimeoutError()
        with patch.object(agent, "choose", return_value=("a", "led/turn_on")) as choose, \
                patch("builtins.input", return_value="YES"), patch.object(agent, "stdio_client") as start, \
                patch.object(agent, "ClientSession") as client:
            start.return_value.__aenter__.return_value = (MagicMock(), MagicMock())
            client.return_value.__aenter__.return_value = session
            with self.assertRaises(TimeoutError):
                await agent.execute(args)
            choose.assert_awaited_once()
            session.call_tool.assert_awaited_once()
