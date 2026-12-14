"""Compare both Qwen models, or score a local Laya checkpoint with --laya DIR."""
import argparse
import asyncio
import csv
from pathlib import Path
from statistics import median
from time import perf_counter

import httpx
from src.ai.agents import assistant as agent

CASES = Path(__file__).with_name("cases.csv")


def laya_selector(folder):
    # Keep PyTorch and Laya optional, even when running the Qwen benchmark.
    try:
        import laya
    except ModuleNotFoundError as exc:
        raise SystemExit("Install the optional Laya dependencies in docs/ai/README.md.") from exc

    model = laya.load(str(folder.resolve()), device="cpu", vegaml=False)
    criteria = {
        "core/get_status": "Check if the board is awake or asleep",
        "core/sleep": "Put the board to sleep",
        "core/wakeup": "Wake up the board",
        "led/get_status": "Check whether the LED is on or off",
        "led/turn_on": "Turn on the LED",
        "led/turn_off": "Turn off the LED",
        "photoresistor/read": "Read ambient light from the photoresistor",
        "list_capabilities": "List available sensors, actions or supported protocols",
        "unsupported": "Ambiguous, unrelated, negated, multiple or unavailable actions",
    }
    if set(criteria) != set(agent.CHOICES):
        raise ValueError("Update the Laya choices to match the agent catalog.")
    question = {"action": {"type": "choice", "criteria": criteria,
                           "instructions": "Which single ESP32 action does the user request?"}}

    async def select(prompt):
        return model.predict(prompt, question)["answers"]["action"]["choice"]

    return select


async def evaluate(model, cases, select):
    # Warm up once. Each measured request uses a single model, no fallback or MCP.
    await select("Lis le capteur de lumière")
    rows = []
    for case in cases:
        prompt = case["prompt"]
        start = perf_counter()
        try:
            action = await select(prompt)
        except RuntimeError:
            action = "error"
        ms = round(1000 * (perf_counter() - start), 1)
        protocol = agent.protocol_for(prompt) if action in agent.ACTIONS else ""
        correct = (action, protocol) == (case["expected"], case["protocol"])
        rows.append(dict(model=model, **case, action=action, selected=protocol,
                         ok=int(correct), ms=ms))
    return rows


def summary(rows):
    rejects = [r for r in rows if r["expected"] == "unsupported"]
    wrong_writes = [r for r in rows if not r["ok"] and agent.ACTIONS.get(r["action"]) == "POST"]
    remaining = sum(not agent.needs_rephrasing(r["prompt"]) for r in wrong_writes)
    blocked = sum(agent.needs_rephrasing(r["prompt"]) for r in rows)
    print(rows[0]["model"], "correct", sum(r["ok"] for r in rows), "/", len(rows),
          "refusals", sum(r["ok"] for r in rejects), "/", len(rejects),
          "wrong POST proposals", len(wrong_writes), "after text filter", remaining,
          "median ms", round(median(r["ms"] for r in rows), 1),
          "blocked separately by agent", blocked,
          "errors", sum(r["action"] == "error" for r in rows), flush=True)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=Path("benchmark.csv"))
    parser.add_argument("--laya", type=Path, metavar="DIR", help="Run Laya only, without Ollama")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new CSV path to preserve earlier measurements.")
    with CASES.open(encoding="utf-8", newline="") as file:
        cases = list(csv.DictReader(file))
    if args.laya:
        if not (args.laya / "model.safetensors").is_file():
            parser.error("Expected a Laya model directory containing model.safetensors.")
        results = await evaluate("laya-multilingual", cases, laya_selector(args.laya))
        summary(results)
    else:
        results = []
        async with httpx.AsyncClient(timeout=60, trust_env=False) as api:
            for model in agent.MODELS:
                async def select(prompt, name=model):
                    return (await agent.choose(api, prompt, [name]))[1]

                rows = await evaluate(model, cases, select)
                summary(rows)
                results.extend(rows)
    with args.output.open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, results[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    asyncio.run(main())
