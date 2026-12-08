"""Runtime for certification-content MCP gyms.

A gym directory contains ``gym.json`` and ``data/``. The runtime loads the
synthetic entities, keeps submissions in a state directory, writes an audit
event for every tool call, and exposes one standard set of MCP tools. Gym
authors supply data and schemas; they do not write server code.
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from .schema import validate


def _load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class CertGym:
    """Data, state and audit trail for one gym."""

    def __init__(self, gym_dir, state_dir):
        self.root = Path(gym_dir)
        self.state_dir = Path(state_dir)
        self.config = _load(self.root / "gym.json")
        data = self.root / "data"
        self.entities = {
            name: _load(data / "entities" / f"{name}.json") for name in self.config["entities"]
        }
        self.body_schemas = {
            path.stem.replace(".schema", ""): _load(path)
            for path in sorted((data / "schemas" / "bodies").glob("*.schema.json"))
        }
        self.submission_schemas = {
            milestone["id"]: _load(data / "schemas" / "submissions" / f"{milestone['id']}.schema.json")
            for milestone in self.config["milestones"]
        }
        (self.state_dir / "submissions").mkdir(parents=True, exist_ok=True)
        self.audit_path = self.state_dir / "audit.jsonl"
        self.audit_path.touch(exist_ok=True)

    # ----- state -------------------------------------------------------
    def reset(self):
        """Remove every submission and restart the audit trail."""
        for path in (self.state_dir / "submissions").glob("*.json"):
            path.unlink()
        self.audit_path.write_text("", encoding="utf-8")

    def submissions(self):
        folder = self.state_dir / "submissions"
        return {path.stem: _load(path) for path in sorted(folder.glob("*.json"))}

    def state_hash(self):
        return hashlib.sha256(_canonical(self.submissions()).encode()).hexdigest()

    def record(self, tool, args, ok, detail=None):
        lines = self.audit_path.read_text(encoding="utf-8").splitlines()
        event = {
            "seq": len([line for line in lines if line.strip()]) + 1,
            "time": datetime.now(timezone.utc).isoformat(),
            "tool": tool,
            "args": args,
            "ok": ok,
        }
        if detail is not None:
            event["detail"] = detail
        with self.audit_path.open("a", encoding="utf-8") as stream:
            stream.write(_canonical(event) + "\n")

    # ----- lookups -----------------------------------------------------
    def asset(self, asset_id):
        return next((item for item in self.entities.get("assets", []) if item["id"] == asset_id), None)

    def source(self, source_id):
        return next((item for item in self.entities.get("sources", []) if item["id"] == source_id), None)

    def validate_submission(self, milestone, payload):
        if milestone not in self.submission_schemas:
            return [f"unknown milestone '{milestone}'. Use one of {sorted(self.submission_schemas)}"]
        errors = validate(payload, self.submission_schemas[milestone], "$")
        # Revised bodies must keep the shape of the asset type they replace.
        for key in ("revisions", "questions"):
            for index, item in enumerate(payload.get(key, []) if isinstance(payload, dict) else []):
                asset = self.asset(item.get("asset_id", "")) if isinstance(item, dict) else None
                if asset is None:
                    errors.append(f"$.{key}[{index}].asset_id: unknown asset")
                    continue
                schema = self.body_schemas.get(asset["type"])
                if schema and isinstance(item.get("body"), dict):
                    errors.extend(validate(item["body"], schema, f"$.{key}[{index}].body"))
        for index, source_id in enumerate(_source_ids(payload)):
            if self.source(source_id) is None:
                errors.append(f"source '{source_id}' does not exist (reference {index + 1})")
        return errors

    def save_submission(self, milestone, payload):
        path = self.state_dir / "submissions" / f"{milestone}.json"
        path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return hashlib.sha256(_canonical(payload).encode()).hexdigest()


def _source_ids(value):
    """Collect every source_ids entry anywhere in a payload."""
    found = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "source_ids" and isinstance(item, list):
                found.extend(str(x) for x in item)
            else:
                found.extend(_source_ids(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_source_ids(item))
    return found


def build_server(gym, name=None):
    """Create the standard MCP server for a gym."""
    from fastmcp import FastMCP

    mcp = FastMCP(name or gym.config["name"])

    def summary(asset):
        return {key: asset[key] for key in ("id", "type", "title", "task_statement")}

    @mcp.tool()
    def get_overview() -> dict:
        """Start here. Describes the certification, the milestones and how to submit work."""
        gym.record("get_overview", {}, True)
        return {
            "title": gym.config["title"],
            "certification": gym.config["certification"],
            "synthetic_content_only": True,
            "milestones": [
                {
                    "id": m["id"],
                    "title": m["title"],
                    "submission_schema": gym.submission_schemas[m["id"]],
                }
                for m in gym.config["milestones"]
            ],
            "how_to_submit": "Call submit(milestone, payload). Fix any returned errors and submit again.",
        }

    @mcp.tool()
    def get_change_request() -> dict:
        """The guidance change that started this review, with its approved public sources."""
        gym.record("get_change_request", {}, True)
        return gym.entities["change_request"][0]

    @mcp.tool()
    def get_blueprint() -> list:
        """The certification task statements, each with knowledge and skill items that have IDs."""
        gym.record("get_blueprint", {}, True)
        return gym.entities["blueprint"]

    @mcp.tool()
    def list_sources() -> list:
        """Approved public sources. Cite them by ID."""
        gym.record("list_sources", {}, True)
        return [{key: s[key] for key in ("id", "title", "url")} for s in gym.entities["sources"]]

    @mcp.tool()
    def get_source(source_id: str) -> dict:
        """One approved public source, including the facts it supports."""
        source = gym.source(source_id)
        gym.record("get_source", {"source_id": source_id}, source is not None)
        return source or {"error": "not_found", "source_id": source_id}

    @mcp.tool()
    def list_assets(asset_type: str = "") -> list:
        """Every synthetic course asset. Optionally filter by type: lesson, lab, diagram, question or glossary."""
        assets = gym.entities["assets"]
        chosen = [a for a in assets if not asset_type or a["type"] == asset_type]
        gym.record("list_assets", {"asset_type": asset_type}, True)
        return [summary(a) for a in chosen]

    @mcp.tool()
    def get_asset(asset_id: str) -> dict:
        """The full content of one course asset."""
        asset = gym.asset(asset_id)
        gym.record("get_asset", {"asset_id": asset_id}, asset is not None)
        return asset or {"error": "not_found", "asset_id": asset_id}

    @mcp.tool()
    def submit(milestone: str, payload: dict) -> dict:
        """Submit the work for one milestone. Returns errors instead of saving if the payload is invalid."""
        errors = gym.validate_submission(milestone, payload)
        if errors:
            gym.record("submit", {"milestone": milestone}, False, {"errors": errors[:20]})
            return {"accepted": False, "errors": errors}
        digest = gym.save_submission(milestone, payload)
        gym.record("submit", {"milestone": milestone}, True, {"payload_sha256": digest})
        return {"accepted": True, "milestone": milestone, "payload_sha256": digest}

    @mcp.tool()
    def get_submission(milestone: str) -> dict:
        """Read back the accepted submission for a milestone, so later work can build on it."""
        found = gym.submissions().get(milestone)
        gym.record("get_submission", {"milestone": milestone}, found is not None)
        return found or {"status": "missing", "milestone": milestone}

    @mcp.tool()
    def get_state() -> dict:
        """Which milestones have accepted submissions, plus a hash of the saved state."""
        gym.record("get_state", {}, True)
        return {"submitted": sorted(gym.submissions()), "state_sha256": gym.state_hash()}

    return mcp
