"""certgym command line.

    python -m certgym validate <gym>   check data, schemas, references and files
    python -m certgym build <gym>      write Harbor task packages to <gym>/tasks
    python -m certgym check <gym>      run every scripted policy and defect locally
    python -m certgym new <dir>        scaffold an empty gym
"""

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from .build import build, validate_gym


def _module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cmd_validate(gym):
    problems = validate_gym(gym)
    config = json.loads((Path(gym) / "gym.json").read_text())
    if problems:
        print("INVALID")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    data = Path(gym) / "data" / "entities"
    assets = json.loads((data / "assets.json").read_text())
    counts = {}
    for asset in assets:
        counts[asset["type"]] = counts.get(asset["type"], 0) + 1
    print(f"VALID  {config['name']}")
    print(f"  certification  {config['certification']['code']}, {config['certification']['domain']}")
    print(f"  assets         {len(assets)} ({', '.join(f'{n} {t}' for t, n in sorted(counts.items()))})")
    print(f"  sources        {len(json.loads((data / 'sources.json').read_text()))} public AWS documentation pages")
    print(f"  milestones     {', '.join(m['id'] for m in config['milestones'])}")
    print("  all assets are marked synthetic; every reference resolves")
    return 0


def cmd_build(gym):
    for path in build(gym):
        files = sum(1 for p in path.rglob("*") if p.is_file())
        print(f"built {path.relative_to(Path(gym).resolve().parent.parent)} ({files} files)")
    return 0


def _run_policy(server, state, policy):
    env = dict(os.environ, CERTGYM_STATE=str(state))
    script = Path(server).parents[2] / "solution" / "oracle.py"
    result = subprocess.run([sys.executable, str(script), "--milestone", "all", "--policy", policy,
                             "--transport", "stdio", "--server", str(server)], env=env, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"{policy} policy failed:\n{result.stderr[-2000:]}")


def cmd_check(gym):
    root = Path(gym).resolve()
    tasks = build(root)
    episode = tasks[1]
    server = episode / "environment" / "certgym-server" / "server.py"
    tests = episode / "tests"
    sys.path.insert(0, str(tests))
    checks = _module(tests / "grading" / "checks.py", "grading_checks")
    key = tests / "grading" / "answer_key.json"
    print(f"certgym check  {root.name}\n")
    print("Scripted policies, graded with the 100-point episode rubric")
    states = {}
    with tempfile.TemporaryDirectory() as scratch:
        for policy in ("careful", "hasty", "careless"):
            state = Path(scratch) / policy
            _run_policy(server, state, policy)
            context = checks.Context(state, tests / "gym", key)
            result = checks.episode_rubric().evaluate(context)
            failed = [g["id"] for g in result["gates"] if not g["passed"]]
            print(f"  {policy:<9} {result['points']:>6}/100  reward {result['reward']:<6}  "
                  f"{'gates pass' if not failed else 'gate failed: ' + ', '.join(failed)}")
            states[policy] = state
        print("\nOne defect at a time on the careful submissions")
        mutations = _module(root / "grading" / "mutations.py", "grading_mutations")
        ok = True
        for description, mutate, gate in mutations.MUTATIONS:
            context = checks.Context(states["careful"], tests / "gym", key)
            context.subs = mutate(context.subs)
            result = checks.episode_rubric().evaluate(context)
            fired = [g["id"] for g in result["gates"] if not g["passed"]]
            hit = gate in fired
            ok &= hit and result["reward"] == 0.0
            print(f"  {'caught' if hit else 'MISSED':<7} {gate:<27} reward {result['reward']}  {description}")
        alarms = getattr(mutations, "FALSE_ALARMS", [])
        if alarms:
            print("\nReal sentences from correct work that must not trip a deal-breaker")
            for place, sentence in alarms:
                context = checks.Context(states["careful"], tests / "gym", key)
                subs = context.subs
                if place == "lesson":
                    rev = next(r for r in subs["revise-teaching"]["revisions"] if r["asset_id"] == "lesson-cred-01")
                    rev["body"]["text"] += " " + sentence
                elif place == "explanation":
                    q = next(q for q in subs["repair-assessment"]["questions"] if q["asset_id"] == "question-cred-02")
                    q["body"]["explanation"] += " " + sentence
                elif place == "release":
                    subs["release-readiness"]["summary"] += " " + sentence
                else:
                    subs["release-readiness"]["checks"][0]["note"] = sentence
                result = checks.episode_rubric().evaluate(context)
                fired = [g["id"] for g in result["gates"] if not g["passed"]]
                ok &= not fired
                print(f"  {'passes' if not fired else 'FIRED ' + ','.join(fired):<8} {place:<13} {sentence[:70]}...")
    print("\nall gates fired as expected" if ok else "\nsome defects were not caught")
    return 0 if ok else 1


def cmd_new(target):
    root = Path(target)
    for folder in ("data/entities", "data/schemas/entities", "data/schemas/bodies", "data/schemas/submissions",
                   "grading", "solutions", "instructions"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    config = {"name": root.name, "title": "Describe the job", "certification": {"code": "", "name": "", "domain": ""},
              "entities": ["blueprint", "sources", "change_request", "assets"],
              "milestones": [{"id": "first-milestone", "step": "01-first-milestone", "title": "Describe it"}],
              "packaging": {"milestones": {"profile": "sidecar", "reward_strategy": "final"}, "episode": {"profile": "single-container"}}}
    (root / "gym.json").write_text(json.dumps(config, indent=2) + "\n")
    for name in config["entities"]:
        (root / "data" / "entities" / f"{name}.json").write_text("[]\n")
    (root / "instructions" / "_context.md").write_text("Describe the role, the MCP tools and the rules.\n")
    print(f"scaffolded {root}. Fill in data, schemas, grading and solutions, then run validate.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="certgym")
    parser.add_argument("command", choices=["validate", "build", "check", "new"])
    parser.add_argument("path")
    args = parser.parse_args(argv)
    commands = {"validate": cmd_validate, "build": cmd_build, "check": cmd_check, "new": cmd_new}
    return commands[args.command](args.path)


if __name__ == "__main__":
    raise SystemExit(main())
