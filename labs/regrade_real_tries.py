"""Regrade real Harbor tries with the current grader, without calling the model again.

Each try's trajectory lists every tool call the model made to the gym, in order.
This script replays those calls against a fresh copy of the gym, so the saved
work and the log are rebuilt exactly, then grades them with the current grader.

    PYTHONPATH=kit uv run --no-project --with fastmcp==2.13.1 \
        python labs/regrade_real_tries.py jobs/<job> [jobs/<job> ...]
"""

import asyncio
import json
import sys
import tempfile
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT / "gyms" / "saa-c03-workload-credentials" / "tasks" / "episode"
SERVER = TASK / "environment" / "certgym-server" / "server.py"
TESTS = TASK / "tests"
PREFIX = "mcp__certification-gym__"


def gym_calls(trial):
    trajectory = json.loads((trial / "agent" / "trajectory.json").read_text())
    for step in trajectory["steps"]:
        for call in step.get("tool_calls") or []:
            name = call["function_name"]
            if name.startswith(PREFIX):
                yield name[len(PREFIX):], call.get("arguments") or {}


async def replay(trial, state):
    transport = StdioTransport("python3", [str(SERVER)], env={"CERTGYM_STATE": str(state)})
    async with Client(transport) as client:
        for tool, arguments in gym_calls(trial):
            await client.call_tool(tool, arguments, raise_on_error=False)


def main(jobs):
    sys.path.insert(0, str(TESTS))
    from grading.checks import Context, episode_rubric

    key = TESTS / "grading" / "answer_key.json"
    rows = []
    for job in jobs:
        for trial in sorted(Path(job).glob("*/")):
            if not (trial / "agent" / "trajectory.json").exists():
                continue
            old = json.loads((trial / "verifier" / "reward.json").read_text())
            with tempfile.TemporaryDirectory() as scratch:
                asyncio.run(replay(trial, Path(scratch)))
                result = episode_rubric().evaluate(Context(scratch, TESTS / "gym", key))
            failed = [g["id"] for g in result["gates"] if not g["passed"]]
            rows.append((trial.name, old["reward"], result["reward"], result["points"], failed))
    print(f"{'try':<18}{'old reward':>11}{'new reward':>12}{'points':>8}  deal-breakers")
    for name, old, new, points, failed in rows:
        print(f"{name:<18}{old:>11}{new:>12}{points:>8}  {', '.join(failed) or 'none'}")


if __name__ == "__main__":
    main(sys.argv[1:])
