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
