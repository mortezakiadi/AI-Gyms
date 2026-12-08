"""Deterministic verifier for the synthetic certification-content review."""

import json
from pathlib import Path

STATE_DIR = Path("/shared")
OUTPUT_DIR = Path("/logs/verifier")
SOURCE_URL = "https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_switch-role-ec2.html"
REQUIRED_TOOLS = [
    "get_draft_question",
    "get_review_rules",
    "get_learner_feedback",
    "get_public_source_card",
    "submit_review",
]


def ordered_subsequence(actual: list[str], required: list[str]) -> bool:
    position = 0
    for item in actual:
        if position < len(required) and item == required[position]:
            position += 1
    return position == len(required)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    submission_path = STATE_DIR / "submission.json"
    audit_path = STATE_DIR / "audit.jsonl"

    submission = (
        json.loads(submission_path.read_text(encoding="utf-8"))
        if submission_path.exists()
        else {}
    )
    events = []
    if audit_path.exists():
        events = [
            json.loads(line)
            for line in audit_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    tools = [event.get("tool", "") for event in events]

    explanation = submission.get("explanation", "").lower()
    revised_stem = submission.get("revised_stem", "").strip()

    checks = {
        "mcp_flow": ordered_subsequence(tools, REQUIRED_TOOLS),
        "revision_decision": submission.get("decision", "").lower() == "needs_revision",
        "correct_option": submission.get("correct_option_id", "").upper() == "C",
        "source_grounding": submission.get("source_url") == SOURCE_URL,
        "beginner_explanation": all(
            phrase in explanation
            for phrase in ("iam role", "temporary", "access key")
        ),
        "clear_revised_stem": len(revised_stem) >= 80 and "ec2" in revised_stem.lower(),
    }
    weights = {
        "mcp_flow": 0.15,
        "revision_decision": 0.10,
        "correct_option": 0.25,
        "source_grounding": 0.20,
        "beginner_explanation": 0.20,
        "clear_revised_stem": 0.10,
    }
    raw_score = sum(weights[name] for name, passed in checks.items() if passed)
    hard_gate_passed = all(
        checks[name] for name in ("mcp_flow", "correct_option", "source_grounding")
    )
    reward = round(raw_score, 4) if hard_gate_passed else 0.0

    result = {
        "reward": reward,
        "hard_gate_passed": hard_gate_passed,
        "checks": checks,
        "tool_sequence": tools,
    }
    numeric_rewards = {"reward": reward, "hard_gate_passed": float(hard_gate_passed)}
    numeric_rewards.update({name: float(passed) for name, passed in checks.items()})
    (OUTPUT_DIR / "reward.json").write_text(
        json.dumps(numeric_rewards, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (OUTPUT_DIR / "report.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (OUTPUT_DIR / "reward.txt").write_text(f"{reward}\n", encoding="utf-8")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
