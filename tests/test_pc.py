"""PC-only checks. No board, model or live MQTT broker needed."""
import json
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from src.ai.agents import assistant as agent


class DiscoveryTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_stdio_discovery(self):
        # Even with an invalid board address, discovery is local.
        with patch.dict(os.environ, ESP32_BASE_URL="invalid"):
            result = json.loads(await agent.call_mcp("list_capabilities", {}))
        self.assertEqual(set(result), set(agent.ACTIONS))
        self.assertEqual({k for k, v in result.items() if "mqtt" in v},
                         {"led/turn_on", "led/turn_off", "photoresistor/read"})
        self.assertTrue(all({"http", "coap"} <= set(v) for v in result.values()))

    async def test_discovery_in_natural_language(self):
        args = SimpleNamespace(prompt="Quels capteurs sont disponibles ?", primary="a",
                               fallback="b", dry_run=False)
        with patch.object(agent, "choose", return_value=("a", agent.DISCOVER)), \
                patch.object(agent, "call_mcp", return_value="{}") as call:
            await agent.execute(args)
            call.assert_awaited_once_with("list_capabilities", {})

    async def test_negations_and_multiple_requests(self):
        with patch.object(agent, "choose") as choose, patch.object(agent, "call_mcp") as call:
            for prompt in ("Ne réveille pas la carte", "Don’t turn on the LED",
                           "Lis puis éteins", "Read the light and wake the board"):
                with self.assertRaisesRegex(ValueError, "No device action"):
                    await agent.execute(SimpleNamespace(prompt=prompt))
            choose.assert_not_called()
            call.assert_not_called()

    async def test_dry_run_never_executes(self):
        args = SimpleNamespace(prompt="Allume la LED", primary="a", fallback="b", dry_run=True)
        with patch.object(agent, "choose", return_value=("a", "led/turn_on")), \
                patch.object(agent, "call_mcp") as call, patch("builtins.input") as confirm:
            await agent.execute(args)
            call.assert_not_called()
            confirm.assert_not_called()

    async def test_mqtt_invalid_action_rejected_before_mcp(self):
        args = SimpleNamespace(prompt="État de la carte via MQTT", primary="a", fallback="b")
        with patch.object(agent, "choose", return_value=("a", "core/get_status")), \
                patch.object(agent, "call_mcp") as call:
            with self.assertRaisesRegex(ValueError, "Unsupported"):
                await agent.execute(args)
            call.assert_not_called()
