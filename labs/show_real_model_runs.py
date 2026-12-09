"""Summarise real-model Harbor tries: score, deal-breakers, cost and time.

The reward is recomputed with the current grader by replaying each try's tool
calls (see regrade_real_tries.py), so every try is scored by the same rules.

    PYTHONPATH=kit uv run --no-project --with fastmcp==2.13.1 \
        python labs/show_real_model_runs.py jobs/<job> [jobs/<job> ...]
"""

import asyncio
import json
import statistics
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regrade_real_tries import TESTS, replay  # noqa: E402


def seconds(span):
    start, end = (datetime.fromisoformat(span[k].replace("Z", "+00:00")) for k in ("started_at", "finished_at"))
    return (end - start).total_seconds()


def main(jobs):
    sys.path.insert(0, str(TESTS))
    from grading.checks import Context, episode_rubric

    key = TESTS / "grading" / "answer_key.json"
    rows, lost = [], {}
    for job in jobs:
        for trial in sorted(Path(job).glob("*/")):
            if not (trial / "agent" / "trajectory.json").exists():
                continue
            result = json.loads((trial / "result.json").read_text())
            model = result["config"]["agent"]["model_name"]
            with tempfile.TemporaryDirectory() as scratch:
                asyncio.run(replay(trial, Path(scratch)))
                graded = episode_rubric().evaluate(Context(scratch, TESTS / "gym", key))
            for check in graded["criteria"]:
                lost[check["description"]] = lost.get(check["description"], 0) + check["points"] - check["earned"]
            rows.append((trial.name, graded["reward"], graded["points"],
                         [g["id"] for g in graded["gates"] if not g["passed"]],
                         result["agent_result"]["cost_usd"], seconds(result["agent_execution"])))
    print(f"Model: {model} on Amazon Bedrock, via Harbor's claude-code agent\n")
    print(f"{'try':<18}{'reward':>8}{'points':>8}{'cost':>8}{'time':>7}  deal-breakers")
    for name, reward, points, failed, cost, secs in rows:
        print(f"{name:<18}{reward:>8}{points:>8}{'$' + format(cost, '.2f'):>8}{round(secs):>6}s  {', '.join(failed) or 'none'}")
    rewards = [r[1] for r in rows]
    print(f"\n{len(rows)} tries  mean reward {statistics.mean(rewards):.3f}  "
          f"lowest {min(rewards)}  highest {max(rewards)}  "
          f"total cost ${sum(r[4] for r in rows):.2f}")
    print("\nWhere the points were lost, summed over all tries:")
    for name, points in sorted(((n, p) for n, p in lost.items() if p > 0), key=lambda kv: -kv[1])[:4]:
        print(f"  {points:6.2f}  {name}")


if __name__ == "__main__":
    main(sys.argv[1:])
