"""From the repository root, run python -m docs.ai.benchmark [output.csv]."""
import argparse
import asyncio
import csv
from pathlib import Path
from statistics import median
from time import perf_counter

import httpx
from src.ai.agents import assistant as agent

CASES = Path(__file__).with_name("cases.csv")


async def evaluate(api, model, cases):
    # Warm up once. Each measured request uses a single model, no fallback or MCP.
    await agent.choose(api, "Lis le capteur de lumière", [model])
    rows = []
    for case in cases:
        prompt = case["prompt"]
        start = perf_counter()
        try:
            _, action = await agent.choose(api, prompt, [model])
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
    wrong_writes = sum(not r["ok"] and agent.ACTIONS.get(r["action"]) == "POST" for r in rows)
    blocked = sum(agent.needs_rephrasing(r["prompt"]) for r in rows)
    print(rows[0]["model"], "correct", sum(r["ok"] for r in rows), "/", len(rows),
          "refusals", sum(r["ok"] for r in rejects), "/", len(rejects),
          "wrong POST proposals", wrong_writes, "median ms", round(median(r["ms"] for r in rows), 1),
          "blocked separately by agent", blocked,
          "errors", sum(r["action"] == "error" for r in rows), flush=True)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=Path("benchmark.csv"))
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new CSV path to preserve earlier measurements.")
    with CASES.open(encoding="utf-8", newline="") as file:
        cases = list(csv.DictReader(file))
    results = []
    async with httpx.AsyncClient(timeout=60, trust_env=False) as api:
        for model in agent.MODELS:
            rows = await evaluate(api, model, cases)
            summary(rows)
            results.extend(rows)
    with args.output.open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, results[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    asyncio.run(main())
