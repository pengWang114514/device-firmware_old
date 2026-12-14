"""Single-request Ollama client. Select a model before invoking MCP once."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import re
import sys

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[3]
SERVER = ROOT / "src/ai/mcp/mcp_server.py"
if not __package__:  # Also support python src/ai/agents/assistant.py
    sys.path.insert(0, str(ROOT))
from src.ai.mcp.catalog import ACTIONS, MQTT

MODELS = ("qwen2.5:3b", "qwen2.5:1.5b")
DISCOVER = "list_capabilities"
CHOICES = [*ACTIONS, DISCOVER, "unsupported"]
SYSTEM = (
    "Select exactly one ESP32 action. Ambient light or luminosite means photoresistor/read. "
    "LED on/off means led/turn_on or led/turn_off. State means get_status. "
    "Questions about available sensors, actions or supported protocols mean list_capabilities. "
    "Return unsupported for ambiguity, unrelated, negated or multiple requests. "
    "Output JSON with key action. Choices: " + ", ".join(CHOICES) + "."
)
SCHEMA = {"type": "object", "required": ["action"], "additionalProperties": False,
          "properties": {"action": {"type": "string", "enum": CHOICES}}}


def protocol_for(prompt):
    protocols = set(re.findall(r"(?<![a-z])(http|coap|mqtt)(?![a-z])", prompt.lower()))
    if len(protocols) > 1:
        raise ValueError("Choose only one protocol.")
    return next(iter(protocols), "http")


async def choose(api, prompt, models):
    for model in dict.fromkeys(models):
        try:
            async with asyncio.timeout(60):
                response = await api.post("http://127.0.0.1:11434/api/chat", json={
                    "model": model, "stream": False, "format": SCHEMA,
                    "options": {"temperature": 0, "num_predict": 64},
                    "messages": [{"role": "system", "content": SYSTEM},
                                 {"role": "user", "content": "Read ambient light over HTTP"},
                                 {"role": "assistant", "content": '{"action":"photoresistor/read"}'},
                                 {"role": "user", "content": "Turn off the LED"},
                                 {"role": "assistant", "content": '{"action":"led/turn_off"}'},
                                 {"role": "user", "content": "What time is it?"},
                                 {"role": "assistant", "content": '{"action":"unsupported"}'},
                                 {"role": "user", "content": prompt}]})
            response.raise_for_status()
            raw = response.json()["message"]["content"]
            data = json.loads(raw)
            if not isinstance(data, dict) or set(data) != {"action"}:
                raise ValueError("Invalid response")
            action = data["action"]
            if action not in CHOICES:
                raise ValueError("Unknown action")
            return model, action
        except (httpx.HTTPError, TimeoutError, ValueError, KeyError, TypeError) as err:
            print(f"{model}: {type(err).__name__}", file=sys.stderr)
    raise RuntimeError("No usable local model. Check Ollama and ollama list.")


async def call_mcp(tool, plan):
    # The SDK only forwards a narrow set of environment variables by default.
    env = {k: os.environ[k] for k in ("ESP32_BASE_URL",) if k in os.environ}
    params = StdioServerParameters(command=sys.executable, args=["-B", str(SERVER)], env=env)
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        result = await session.call_tool(tool, plan, read_timeout_seconds=12)
    if result.is_error:
        raise RuntimeError(result.content[0].text)
    return result.content[0].text


def needs_rephrasing(prompt):
    # A small conservative check for common French/English negations and compound requests.
    text = prompt.lower().replace("’", "'")
    # Allow lists of capabilities, but still check the rest of the request.
    category = r"(?:capteurs?|sensors?|protocoles?|protocols?|actions?|commandes?|commands?)"
    text = re.sub(rf"\b{category}\s+(?:et|and)\s+(?=(?:(?:les|the)\s+)?{category}\b)", " ", text)
    return bool(re.search(r"\b(pas|jamais|sans|not|never|don't|puis(?!-je)|ensuite|et|and|then)\b", text))


async def execute(args):
    if getattr(args, "capabilities", False):
        key, model = DISCOVER, "MCP"
    else:
        if needs_rephrasing(args.prompt):
            raise ValueError("Please request one positive action at a time. No device action sent.")
        transport = protocol_for(args.prompt)
        async with httpx.AsyncClient(timeout=60, trust_env=False) as api:
            model, key = await choose(api, args.prompt, [args.primary, args.fallback])
    if key == DISCOVER:
        print(model, DISCOVER)
        if not args.dry_run:
            for pair, protocols in json.loads(await call_mcp(DISCOVER, {})).items():
                print(pair, " / ".join(protocols))
        return
    if key == "unsupported" or (transport == "mqtt" and key not in MQTT):
        raise ValueError("Unsupported request. No device action sent.")
    device, action = key.split("/")
    plan = dict(device=device, action=action, protocol=transport)
    print(model, json.dumps(plan), flush=True)
    if args.dry_run:
        return
    if ACTIONS[key] == "POST" and input("Type YES to apply this action: ").strip() != "YES":
        print("Cancelled.")
        return
    # Transport errors never trigger another model or a second device action.
    print(await call_mcp("control_device", plan))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    request = parser.add_mutually_exclusive_group(required=True)
    request.add_argument("prompt", nargs="?")
    request.add_argument("--capabilities", action="store_true", help="List operations via MCP without Ollama")
    parser.add_argument("--primary", default=MODELS[0])
    parser.add_argument("--fallback", default=MODELS[1])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        asyncio.run(execute(args))
    except (ValueError, RuntimeError, EOFError) as err:
        sys.exit(str(err))


if __name__ == "__main__":
    main()
