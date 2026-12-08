"""Turn real Harbor trials of the episode task into a HarborRL training batch.

Usage:
    python labs/04_harborrl_batch_from_trials.py <episode task> <out dir> <policy>=<trial dir> ...

What is real: the Harbor trials, their verifier rewards, HarborRL's task
inspection, reward receipts, grouping and advantages.

What is a stand-in: the model tokens. Scripted policies have no tokens, so each
turn carries fixed placeholder tokens. HarborRL marks such records
CONTRACT_READY, not RL_READY, and they must never train a real model.
"""

import json
import sys
from dataclasses import asdict
from pathlib import Path

from harborrl.data.harbor.native_inspector import inspect_native
from harborrl.export.native import export_training_batch
from harborrl.rollout.harbor_job.collector import collect
from harborrl.trajectories.native import Identity, RewardProfile, assemble, digest, publish

PROFILE = {"agent": "certgym scripted policies", "max_turns": 1}
SAMPLING = {"temperature": 0.0, "top_p": 1.0, "top_k": -1, "max_new_tokens": 8, "stop": []}


def placeholder_turn(identity, trial_id, slot):
    turn = {
        "identity": identity.to_dict(), "harbor_trial_id": trial_id,
        "request_id": f"request-{slot}", "response_id": f"response-{slot}", "engine_id": "placeholder",
        "input_ids": [1, 2, 3], "output_ids": [4, 5], "logprobs": [-0.2, -0.3],
        "logprob_semantics": "raw_model", "policy_version": identity.policy_version,
        "tokenizer_digest": digest("placeholder-tokenizer"), "template_digest": digest("placeholder-template"),
        "delivery": "consumed_confirmed", "consumption_ref": "placeholder#consumed", "role": "policy",
        "sampling": SAMPLING, "client_request": {"model": "scripted-policy"},
        "serving_input": {"input_ids": [1, 2, 3]}, "response": {"content": [{"type": "text", "text": "scripted"}]},
        "finish_reason": "end_turn", "evidence_kind": "placeholder_tokens",
    }
    for key in ("client_request", "serving_input", "response"):
        turn[key + "_digest"] = digest(turn[key])
    return turn


def main(task, out, pairs):
    out = Path(out)
    report = inspect_native(task)
    print(f"HarborRL task inspection: {report['status']} {report.get('reasons') or ''}")
    if report["status"] != "NEEDS_PROBE":
        raise SystemExit("HarborRL cannot collect this task shape")
    group = []
    for slot, (policy, trial_dir) in enumerate(pairs):
        trial_dir = Path(trial_dir)
        trial_id = json.loads((trial_dir / "result.json").read_text())["id"]
        identity = Identity(run_id="saa-c03-episode", batch_id="local-demo", group_id="workload-credentials",
                            slot_id=str(slot), attempt_id=f"attempt-{slot}", trajectory_id=f"{policy}-{slot}",
                            task_digest=report["task_digest"], policy_version="scripted-policies-v1",
                            harness_digest=digest(PROFILE), reward_digest=RewardProfile().digest,
                            sampling_digest=digest(SAMPLING))
        receipt = collect(identity, trial_id, trial_dir / "result.json", trial_dir / "verifier", RewardProfile(),
                          evidence_kind="harbor")
        turn = placeholder_turn(identity, trial_id, slot)
        seal = {"identity": identity.to_dict(), "harbor_trial_id": trial_id, "pending_requests": 0, "status": "sealed",
                "request_ids": [turn["request_id"]], "turns_digest": digest([turn]), "errors": []}
        record = assemble(identity, trial_id, [turn], seal, receipt)
        publish(out / policy / "reward-receipt.json", receipt)
        publish(out / policy / "trajectory-record.json", record)
        group.append((policy, record))
    batch = export_training_batch([[record for _, record in group]], allow_synthetic=True)
    data = asdict(batch)
    data["policy_versions"] = sorted(data["policy_versions"])
    publish(out / "training-batch.json", data)
    trained = batch.groups[0]
    print(f"\nGroup of {trained.group_size} Harbor trials on one task   mean reward {trained.reward_mean:.4f}")
    print(f"{'policy':<10} {'Harbor trial':<38} {'reward':>7} {'advantage':>10}  record")
    for (policy, record), unit in zip(group, trained.trajectories):
        print(f"{policy:<10} {record['harbor_trial_id']:<38} {unit.reward:>7.4f} {unit.advantage:>+10.4f}  {record['readiness']}")
    print(f"\nexported {out / 'training-batch.json'}")
    print("tokens are placeholders: records are CONTRACT_READY, not RL_READY")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], [arg.split("=", 1) for arg in sys.argv[3:]])
