"""Weighted rubrics with hard gates, written in the reward format Harbor reads.

A rubric has categories with point budgets. Criteria earn a share of their
points. Gates are pass/fail; if any gate fails, the reward is 0 no matter how
many points were earned. Harbor needs numeric rewards, so the reward file holds
only numbers and a separate report holds the explanations.
"""

import json
import re
from pathlib import Path


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


class Rubric:
    def __init__(self, name, categories):
        self.name = name
        self.categories = dict(categories)
        self.criteria = []
        self.gates = []

    def criterion(self, criterion_id, category, points, check, description):
        if category not in self.categories:
            raise ValueError(f"unknown category {category}")
        self.criteria.append((criterion_id, category, points, check, description))
        return self

    def gate(self, gate_id, check, description):
        self.gates.append((gate_id, check, description))
        return self

    def evaluate(self, context):
        budget = {name: 0 for name in self.categories}
        for _, category, points, _, _ in self.criteria:
            budget[category] += points
        for name, expected in self.categories.items():
            if budget[name] != expected:
                raise ValueError(f"category {name} has {budget[name]} points, expected {expected}")

        criteria, earned = [], {name: 0.0 for name in self.categories}
        for criterion_id, category, points, check, description in self.criteria:
            fraction, note = _run(check, context)
            fraction = max(0.0, min(1.0, float(fraction)))
            got = round(points * fraction, 2)
            earned[category] += got
            criteria.append({"id": criterion_id, "category": category, "points": points,
                             "earned": got, "description": description, "note": note})

        gates = []
        for gate_id, check, description in self.gates:
            passed, note = _run(check, context)
            gates.append({"id": gate_id, "passed": bool(passed), "description": description, "note": note})

        total = sum(self.categories.values())
        points = round(sum(earned.values()), 2)
        all_gates = all(gate["passed"] for gate in gates)
        return {
            "rubric": self.name,
            "reward": round(points / total, 4) if all_gates else 0.0,
            "points": points,
            "max_points": total,
            "gates_passed": all_gates,
            "categories": {name: {"earned": round(earned[name], 2), "max": self.categories[name]}
                           for name in self.categories},
            "criteria": criteria,
            "gates": gates,
        }


def _run(check, context):
    try:
        value = check(context)
    except Exception as exc:  # a crashing check earns nothing and says why
        return 0, f"check failed: {type(exc).__name__}: {exc}"
    if isinstance(value, tuple):
        return value[0], value[1]
    return value, ""


def write_harbor_outputs(result, out_dir):
    """Write reward.json (numbers only), reward.txt and report.json."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rewards = {"reward": float(result["reward"]), "points": float(result["points"]),
               "gates_passed": float(result["gates_passed"])}
    for name, value in result["categories"].items():
        rewards[f"cat_{_slug(name)}"] = float(value["earned"])
    for gate in result["gates"]:
        rewards[f"gate_{_slug(gate['id'])}"] = float(gate["passed"])
    (out / "reward.json").write_text(json.dumps(rewards, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "reward.txt").write_text(f"{result['reward']}\n", encoding="utf-8")
    (out / "report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return rewards


def format_result(result):
    """A short, readable summary for terminals and logs."""
    lines = [f"{result['rubric']}: {result['points']}/{result['max_points']} points, reward {result['reward']}"]
    for name, value in result["categories"].items():
        lines.append(f"  {name:<44} {value['earned']:>6} / {value['max']}")
    for gate in result["gates"]:
        mark = "pass" if gate["passed"] else "FAIL"
        note = f"  ({gate['note']})" if gate["note"] and not gate["passed"] else ""
        lines.append(f"  gate {gate['id']:<39} {mark}{note}")
    return "\n".join(lines)
