"""Print a short, readable summary of one Harbor trial result (single or multi-step)."""

import json
import sys
from datetime import datetime
from pathlib import Path

path = Path(sys.argv[1])
result = json.loads(path.read_text(encoding="utf-8"))
label = sys.argv[2] if len(sys.argv) > 2 else result["config"]["agent"].get("import_path") or result["agent_info"]["name"]


def seconds(start, end):
    parse = lambda value: datetime.fromisoformat(value.replace("Z", "+00:00"))
    return int((parse(end) - parse(start)).total_seconds())


print(f"Harbor trial   {result['task_name']}   agent: {label}")
steps = result.get("step_results") or []
if steps:
    print()
    for number, step in enumerate(steps, start=1):
        rewards = (step.get("verifier_result") or {}).get("rewards", {})
        status = "PASS" if rewards.get("reward") == 1.0 else "STOP"
        print(f"  {number}. {step['step_name']:<22} {rewards.get('points', 0):>6.1f} points   reward {rewards.get('reward', 0):.2f}   {status}")
    declared = 4
    if len(steps) < declared:
        print(f"     Harbor stopped after milestone {len(steps)}: its reward was below the gate")
rewards = (result.get("verifier_result") or {}).get("rewards", {})
print()
print(f"  final reward   {rewards.get('reward')}   ({rewards.get('points')} of 100 points)")
print(f"  exceptions     {'none' if result.get('exception_info') is None else result['exception_info']['exception_type']}")
print(f"  elapsed        {seconds(result['started_at'], result['finished_at'])}s")
