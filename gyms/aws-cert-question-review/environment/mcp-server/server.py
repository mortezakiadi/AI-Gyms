# /// script
# requires-python = ">=3.12"
# dependencies = ["fastmcp==2.13.1"]
# ///
"""MCP environment for a synthetic AWS certification-content review task."""

import json
from datetime import datetime, timezone
from pathlib import Path

from fastmcp import FastMCP

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
STATE_DIR = Path("/shared")
AUDIT_PATH = STATE_DIR / "audit.jsonl"
SUBMISSION_PATH = STATE_DIR / "submission.json"

STATE_DIR.mkdir(parents=True, exist_ok=True)
AUDIT_PATH.write_text("", encoding="utf-8")
SUBMISSION_PATH.unlink(missing_ok=True)

mcp = FastMCP("certification-content-gym")


def _load(name: str) -> dict:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def _record(tool: str, details: dict | None = None) -> None:
    event = {
        "time": datetime.now(timezone.utc).isoformat(),
        "tool": tool,
        "details": details or {},
    }
    with AUDIT_PATH.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, sort_keys=True) + "\n")


@mcp.tool()
def get_draft_question() -> dict:
    """Return the synthetic draft question and its current answer explanation."""
    _record("get_draft_question")
    return _load("draft_question.json")


@mcp.tool()
def get_review_rules() -> dict:
    """Return the editorial and safety rules for this certification review."""
    _record("get_review_rules")
    return _load("review_rules.json")


@mcp.tool()
def get_learner_feedback() -> dict:
    """Return feedback from a synthetic learner who found the draft confusing."""
    _record("get_learner_feedback")
    return _load("learner_feedback.json")


@mcp.tool()
def get_public_source_card() -> dict:
    """Return the approved public AWS documentation fact and citation."""
    _record("get_public_source_card")
    return _load("source_card.json")


@mcp.tool()
def submit_review(
    decision: str,
    correct_option_id: str,
    revised_stem: str,
    explanation: str,
    source_url: str,
) -> dict:
    """Submit the final review after reading every source tool."""
    submission = {
        "decision": decision,
        "correct_option_id": correct_option_id,
        "revised_stem": revised_stem,
        "explanation": explanation,
        "source_url": source_url,
        "submitted_at": datetime.now(timezone.utc).isoformat(),
    }
    SUBMISSION_PATH.write_text(
        json.dumps(submission, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    _record(
        "submit_review",
        {"decision": decision, "correct_option_id": correct_option_id},
    )
    return {"accepted": True, "review_id": "synthetic-iam-001-review"}


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)
