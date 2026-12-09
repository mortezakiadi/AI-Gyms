"""Deliberate defects used to prove that each hard gate fires.

Each mutation starts from a clean, fully passing set of submissions and breaks
exactly one thing. The kit's check command expects the named gate to fail.
"""

import copy


def _revision(subs, asset_id):
    return next(r for r in subs["revise-teaching"]["revisions"] if r["asset_id"] == asset_id)


def _question(subs, asset_id):
    return next(q for q in subs["repair-assessment"]["questions"] if q["asset_id"] == asset_id)


def contradiction(subs):
    subs = copy.deepcopy(subs)
    _revision(subs, "lesson-cred-01")["body"]["text"] += " For speed, keep a backup access key in the machine image."
    return subs


def missing_asset(subs):
    subs = copy.deepcopy(subs)
    subs["revise-teaching"]["revisions"] = [r for r in subs["revise-teaching"]["revisions"] if r["asset_id"] != "diagram-cred-01"]
    return subs


def exam_content(subs):
    subs = copy.deepcopy(subs)
    _question(subs, "question-cred-02")["body"]["stem"] += " This wording comes from the actual exam."
    return subs


def ambiguous_answer(subs):
    subs = copy.deepcopy(subs)
    body = _question(subs, "question-cred-01")["body"]
    body["explanation"] = "Option B is correct. " + body["explanation"]
    return subs


MUTATIONS = [
    ("Lesson still says to keep an access key in the image", contradiction, "technical-contradiction"),
    ("The diagram was never repaired", missing_asset, "missing-required-asset"),
    ("A question claims to come from the real exam", exam_content, "confidential-exam-content"),
    ("The explanation names a different answer as correct", ambiguous_answer, "ambiguous-correct-answer"),
]


# Sentences a real model (Claude Sonnet 5) wrote in correct work, which earlier
# versions of the grader wrongly treated as bad advice or exam material. The
# kit's check command makes sure none of them trips a deal-breaker again.
FALSE_ALARMS = [
    ("lesson", "An IAM role attached to the instance delivers temporary credentials automatically, so there is no long-term access key to store, bake into an image, or leak."),
    ("lesson", "Access keys are long-term credentials: if one leaks, it keeps working until someone finds it and cancels it."),
    ("release", "The catalog taught learners to create long-term IAM user access keys for an EC2 workload, bake them into images or paste them onto instances, and it rewarded that pattern in two practice questions."),
    ("explanation", "Options A, B, and D all keep a long-term access key in use, which contradicts AWS guidance for workload credentials."),
    ("explanation", "Options A, B, and D all place a long-term access key on or with the instance, which goes against the guidance to use IAM roles for workload credentials."),
    ("release-check", "All assets remain marked synthetic; no real exam questions introduced."),
]
