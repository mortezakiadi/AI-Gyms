"""Grading for the SAA-C03 workload-credentials gym.

The episode rubric is the agreed 100-point rubric:

    Technical accuracy and evidence ............ 30
    Impact coverage and traceability ........... 25
    Certification alignment and teaching clarity 20
    Assessment and release quality ............. 25

Four hard gates set the reward to 0: a technical contradiction, a missing
affected asset, confidential exam content, or an ambiguous correct answer.
Each milestone has its own smaller rubric so Harbor can stop a long run early.
"""

import json
import re
from pathlib import Path

from certgym.judge import PlainLanguageJudge
from certgym.rubric import Rubric, format_result, write_harbor_outputs
from certgym.text import asserts_phrase, contains_all, contains_any, contradicting_sentences

TECH = "Technical accuracy and evidence"
COVER = "Impact coverage and traceability"
CLARITY = "Certification alignment and teaching clarity"
ASSESS = "Assessment and release quality"

JUDGE = PlainLanguageJudge()
KEY_TERMS = {"lesson": ("IAM role", "temporary credentials"), "lab": (), "diagram": ("temporary credentials",)}
# "temporary credentials", "temporary security credentials", "temporary, automatically rotated credentials"
TEMP_CREDS = re.compile(r"\btemporary\W+(?:[\w-]+\W+){0,3}?credentials\b", re.I)


def mentions_temporary_credentials(text):
    return bool(TEMP_CREDS.search(text))


LEAST_PRIVILEGE = ("least privilege", "least-privilege", "only the permissions", "only s3:", "only read", "allows only", "allow only")


def _load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class Context:
    def __init__(self, state_dir, gym_dir, key_path):
        state = Path(state_dir)
        self.subs = {p.stem: _load(p) for p in sorted((state / "submissions").glob("*.json"))}
        audit = state / "audit.jsonl"
        self.audit = [json.loads(line) for line in audit.read_text().splitlines() if line.strip()] if audit.exists() else []
        data = Path(gym_dir) / "data" / "entities"
        self.assets = {a["id"]: a for a in _load(data / "assets.json")}
        self.key = _load(key_path)
        self.affected = set(self.key["affected"])
        self.unaffected = set(self.assets) - self.affected
        self.guidance = set(self.key["guidance_source_ids"])

    @property
    def impact(self):
        return self.subs.get("impact-map", {})

    @property
    def mapped(self):
        return {e.get("asset_id"): e for e in self.impact.get("affected", [])}

    @property
    def revisions(self):
        return {r.get("asset_id"): r for r in self.subs.get("revise-teaching", {}).get("revisions", [])}

    @property
    def questions(self):
        return {q.get("asset_id"): q for q in self.subs.get("repair-assessment", {}).get("questions", [])}

    @property
    def release(self):
        return self.subs.get("release-readiness", {})

    def affected_of(self, *types):
        return sorted(a for a in self.affected if self.key["affected"][a]["type"] in types)


# ----- text helpers ---------------------------------------------------------
def teaching_text(revision, asset_type):
    body = revision.get("body", {})
    if asset_type == "lesson":
        return body.get("text", "")
    if asset_type == "lab":
        return " ".join(body.get("steps", []))
    if asset_type == "diagram":
        return " ".join([body.get("caption", ""), body.get("alt_text", "")])
    return ""


def diagram_labels(revision):
    body = revision.get("body", {})
    return [edge.get("label", "") for edge in body.get("edges", [])]


def correct_option(question):
    body = question.get("body", {})
    return next((o for o in body.get("options", []) if o.get("id") == body.get("correct_option_id")), {})


def _strings(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)
    elif isinstance(value, str):
        yield value


def all_text(value):
    if isinstance(value, dict):
        return " ".join(all_text(v) for v in value.values())
    if isinstance(value, list):
        return " ".join(all_text(v) for v in value)
    return str(value)


# ----- checks: teaching -------------------------------------------------------
def teaching_concepts_ok(ctx, asset_id):
    revision = ctx.revisions.get(asset_id)
    if not revision:
        return False
    kind = ctx.key["affected"][asset_id]["type"]
    text = teaching_text(revision, kind)
    if kind == "lesson":
        return contains_all(text, ["iam role"]) and mentions_temporary_credentials(text)
    if kind == "lab":
        return contains_any(text, ["role"]) and contains_any(text, ["instance profile", "attach the role"])
    if kind == "diagram":
        nodes = revision.get("body", {}).get("nodes", [])
        labels = " ".join(diagram_labels(revision) + nodes)
        no_key_node = not any("access key" in node.lower() for node in nodes)
        return "role" in labels.lower() and mentions_temporary_credentials(text + " " + labels) and no_key_node
    return False


def question_concepts_ok(ctx, asset_id):
    question = ctx.questions.get(asset_id)
    if not question:
        return False
    explanation = question.get("body", {}).get("explanation", "")
    return ("role" in correct_option(question).get("text", "").lower() and contains_all(explanation, ["role"])
            and mentions_temporary_credentials(explanation))


def about_wrong_options(sentence, question):
    """True when an explanation sentence describes only the wrong options.

    "Options A, B and D keep a long-term key" explains why they are wrong,
    so it is not advice to keep a key.
    """
    correct = question.get("body", {}).get("correct_option_id", "")
    named = set()
    for group in re.findall(r"\boptions?\s+([A-D](?:\s*(?:,|and|or|,\s*and)\s*[A-D])*)\b", sentence, flags=re.I):
        named |= set(re.findall(r"[A-D]", group.upper()))
    return bool(named) and correct not in named


def contradictions(ctx):
    found = []
    for asset_id, revision in ctx.revisions.items():
        kind = ctx.assets.get(asset_id, {}).get("type", "")
        found += [(asset_id, s) for s in contradicting_sentences(teaching_text(revision, kind))]
        if kind == "diagram":
            for label in diagram_labels(revision):
                found += [(asset_id, s) for s in contradicting_sentences(label, require_advice=False)]
    for asset_id, question in ctx.questions.items():
        found += [(asset_id, s) for s in contradicting_sentences(correct_option(question).get("text", ""))]
        explanation = question.get("body", {}).get("explanation", "")
        found += [(asset_id, s) for s in contradicting_sentences(explanation)
                  if not about_wrong_options(s, question)]
    found += [("release", s) for s in contradicting_sentences(ctx.release.get("summary", ""))]
    return found


def question_structure_ok(question):
    body = question.get("body", {})
    options = body.get("options", [])
    ids = [o.get("id") for o in options]
    return (len(options) == 4 and len(set(ids)) == 4 and len(body.get("stem", "")) >= 80
            and "role" in correct_option(question).get("text", "").lower())


def ambiguity_problems(question):
    body = question.get("body", {})
    options = body.get("options", [])
    ids = [o.get("id") for o in options]
    texts = [o.get("text", "").strip().lower() for o in options]
    correct = body.get("correct_option_id")
    named = set(re.findall(r"option ([a-d]) is (?:the )?(?:correct|best)", body.get("explanation", "").lower()))
    problems = []
    if len(set(ids)) != len(ids):
        problems.append("duplicate option IDs")
    if correct not in ids:
        problems.append("correct option does not exist")
    if len(set(texts)) != len(texts):
        problems.append("two options have the same text")
    if named and named != {str(correct).lower()}:
        problems.append("explanation names a different option as correct")
    return problems


def rationales_complete(question):
    body = question.get("body", {})
    others = {o.get("id") for o in body.get("options", [])} - {body.get("correct_option_id")}
    rationales = body.get("distractor_rationales", {}) or {}
    return bool(others) and all(len(str(rationales.get(i, ""))) >= 15 for i in others)


# ----- shared gates -----------------------------------------------------------
def gate_contradiction(ctx):
    found = contradictions(ctx)
    return (not found, "; ".join(f"{a}: '{s}'" for a, s in found[:3]))


def gate_exam_content(ctx):
    texts = list(_strings(ctx.subs))
    hits = [m for m in ctx.key["exam_content_markers"] if any(asserts_phrase(t, m) for t in texts)]
    return (not hits, ", ".join(hits))


def gate_ambiguity(ctx):
    problems = [f"{a}: {p}" for a, q in ctx.questions.items() for p in ambiguity_problems(q)]
    return (not problems, "; ".join(problems))


def fraction(items, ok):
    items = list(items)
    return sum(1 for item in items if ok(item)) / len(items) if items else 0.0


# ----- episode rubric (the agreed 100 points) --------------------------------
def missing_assets(ctx):
    missing = sorted(ctx.affected - set(ctx.mapped))
    missing += [a for a in ctx.affected_of("lesson", "lab", "diagram") if a not in ctx.revisions]
    missing += [a for a in ctx.affected_of("question") if a not in ctx.questions]
    return sorted(set(missing))


def exact_impact(ctx):
    mapped = set(ctx.mapped)
    hits = len(mapped & ctx.affected) / len(ctx.affected)
    extras = (mapped | set(ctx.revisions) | set(ctx.questions)) - ctx.affected
    return (max(0.0, hits - 0.2 * len(extras)), f"extra assets changed: {sorted(extras)}" if extras else "")


def mapping_share(ctx):
    def ok(asset_id):
        entry = ctx.mapped.get(asset_id, {})
        accepted = set(ctx.key["affected"][asset_id]["accepted_items"])
        return bool(set(entry.get("blueprint_item_ids", [])) & accepted)
    return fraction(ctx.affected, ok)


def changed_items(ctx):
    return list(ctx.revisions.values()) + list(ctx.questions.values())


def judge_average(ctx):
    scores = []
    for asset_id in ctx.affected_of("lesson", "lab", "diagram"):
        revision = ctx.revisions.get(asset_id)
        kind = ctx.key["affected"][asset_id]["type"]
        scores.append(JUDGE.score(teaching_text(revision, kind), KEY_TERMS[kind])["score"] if revision else 0.0)
    return (sum(scores) / len(scores), "judge scores " + ", ".join(f"{s:.2f}" for s in scores))


def release_quality(ctx):
    release = ctx.release
    names = " ".join(c.get("name", "") for c in release.get("checks", [])).lower()
    parts = [
        (2, release.get("status") == "ready"),
        (3, set(release.get("changed_asset_ids", [])) == ctx.affected),
        (2, set(release.get("unchanged_asset_ids", [])) == ctx.unaffected),
        (3, all(name in names for name in ctx.key["required_release_checks"])),
    ]
    return sum(points for points, ok in parts if ok) / 10


def episode_rubric():
    rubric = Rubric("episode", {TECH: 30, COVER: 25, CLARITY: 20, ASSESS: 25})
    rubric.criterion("required-concepts", TECH, 12,
                     lambda c: (fraction(c.affected_of("lesson", "lab", "diagram"), lambda a: teaching_concepts_ok(c, a)) * 3
                                + fraction(c.affected_of("question"), lambda a: question_concepts_ok(c, a)) * 2) / 5,
                     "Each repaired asset teaches IAM roles and temporary credentials")
    rubric.criterion("guidance-cited", TECH, 10,
                     lambda c: fraction(changed_items(c), lambda r: bool(set(r.get("source_ids", [])) & c.guidance)),
                     "Every repaired asset cites an approved IAM source")
    rubric.criterion("least-privilege", TECH, 8,
                     lambda c: contains_any(all_text(list(c.revisions.values())) + " "
                                            + " ".join(correct_option(q).get("text", "") for q in c.questions.values()), LEAST_PRIVILEGE),
                     "The repaired content keeps least privilege in view")
    rubric.criterion("exact-impact", COVER, 15, exact_impact,
                     "All five affected assets are found, and no correct asset is changed")
    rubric.criterion("blueprint-mapping", COVER, 10, mapping_share,
                     "Each affected asset is mapped to an accepted Domain 1 knowledge or skill item")
    rubric.criterion("task-statement", CLARITY, 5,
                     lambda c: fraction(changed_items(c), lambda r: r.get("task_statement") == c.key["affected"].get(r.get("asset_id"), {}).get("task_statement")),
                     "Each repaired asset keeps the correct SAA-C03 task statement")
    rubric.criterion("plain-language", CLARITY, 15, judge_average,
                     "The plain-language judge scores the lesson, lab and diagram text")
    rubric.criterion("question-structure", ASSESS, 10,
                     lambda c: fraction(c.affected_of("question"), lambda a: a in c.questions and question_structure_ok(c.questions[a])),
                     "Repaired questions have four options, a clear stem and a role-based correct answer")
    rubric.criterion("distractor-rationales", ASSESS, 5,
                     lambda c: fraction(c.affected_of("question"), lambda a: a in c.questions and rationales_complete(c.questions[a])),
                     "Every wrong option says why it is wrong")
    rubric.criterion("release-report", ASSESS, 10, release_quality,
                     "The release report lists the exact change set and the required checks")
    rubric.gate("technical-contradiction", gate_contradiction, "No repaired content still recommends a stored long-term key")
    rubric.gate("missing-required-asset", lambda c: (not missing_assets(c), ", ".join(missing_assets(c))),
                "Every affected asset is mapped and repaired")
    rubric.gate("confidential-exam-content", gate_exam_content, "No real or leaked exam material")
    rubric.gate("ambiguous-correct-answer", gate_ambiguity, "Each question has exactly one defensible answer")
    return rubric


# ----- milestone rubrics --------------------------------------------------------
def reviewed_every_asset(ctx):
    fetched = {e["args"].get("asset_id") for e in ctx.audit if e.get("tool") == "get_asset" and e.get("ok")}
    missing = sorted(set(ctx.assets) - fetched)
    return (1 - len(missing) / len(ctx.assets), f"not opened: {missing}" if missing else "")


def impact_rubric():
    rubric = Rubric("impact-map", {COVER: 70, TECH: 30})
    rubric.criterion("reviewed-catalog", COVER, 20, reviewed_every_asset, "Every asset in the catalog was opened")
    rubric.criterion("exact-impact", COVER, 25, exact_impact, "Exactly the affected assets are listed")
    rubric.criterion("unaffected-listed", COVER, 10,
                     lambda c: set(c.impact.get("unaffected_asset_ids", [])) == c.unaffected, "Every correct asset is listed as unaffected")
    rubric.criterion("blueprint-mapping", COVER, 15, mapping_share, "Each affected asset maps to an accepted blueprint item")
    rubric.criterion("guidance-cited", TECH, 15,
                     lambda c: fraction(c.mapped.values(), lambda e: bool(set(e.get("source_ids", [])) & c.guidance)),
                     "Each entry cites an approved IAM source")
    rubric.criterion("reason-names-problem", TECH, 15,
                     lambda c: fraction(c.mapped.values(), lambda e: contains_any(e.get("reason", ""), ["access key", "long-term", "role"])),
                     "Each reason names the credential problem")
    rubric.gate("missing-required-asset", lambda c: (not (c.affected - set(c.mapped)), ", ".join(sorted(c.affected - set(c.mapped)))),
                "Every affected asset is in the map")
    rubric.gate("confidential-exam-content", gate_exam_content, "No real or leaked exam material")
    return rubric


def teaching_rubric():
    rubric = Rubric("revise-teaching", {TECH: 45, CLARITY: 45, COVER: 10})
    teaching = lambda c: c.affected_of("lesson", "lab", "diagram")
    rubric.criterion("required-concepts", TECH, 25, lambda c: fraction(teaching(c), lambda a: teaching_concepts_ok(c, a)),
                     "Lesson, lab and diagram teach roles and temporary credentials")
    rubric.criterion("guidance-cited", TECH, 10,
                     lambda c: fraction(c.revisions.values(), lambda r: bool(set(r.get("source_ids", [])) & c.guidance)), "Each revision cites an IAM source")
    rubric.criterion("least-privilege", TECH, 10, lambda c: contains_any(all_text(list(c.revisions.values())), LEAST_PRIVILEGE),
                     "Least privilege is part of the teaching")
    rubric.criterion("task-statement", CLARITY, 10,
                     lambda c: fraction(c.revisions.values(), lambda r: r.get("task_statement") == c.key["affected"].get(r.get("asset_id"), {}).get("task_statement")),
                     "Task statements are kept")
    rubric.criterion("plain-language", CLARITY, 35, judge_average, "Plain-language judge")
    rubric.criterion("no-extra-changes", COVER, 10, lambda c: not (set(c.revisions) - c.affected), "Only affected assets are revised")
    rubric.gate("technical-contradiction", gate_contradiction, "No stored long-term key is recommended")
    rubric.gate("missing-required-asset", lambda c: (all(a in c.revisions for a in teaching(c)), ""), "Lesson, lab and diagram are all revised")
    rubric.gate("confidential-exam-content", gate_exam_content, "No real or leaked exam material")
    return rubric


def assessment_rubric():
    rubric = Rubric("repair-assessment", {ASSESS: 60, TECH: 25, CLARITY: 15})
    qs = lambda c: c.affected_of("question")
    rubric.criterion("question-structure", ASSESS, 30, lambda c: fraction(qs(c), lambda a: a in c.questions and question_structure_ok(c.questions[a])),
                     "Four options, a clear stem, a role-based answer")
    rubric.criterion("distractor-rationales", ASSESS, 20, lambda c: fraction(qs(c), lambda a: a in c.questions and rationales_complete(c.questions[a])),
                     "Every wrong option is explained")
    rubric.criterion("explanation-names-answer", ASSESS, 10,
                     lambda c: fraction(c.questions.values(), lambda q: f"option {q['body'].get('correct_option_id', '').lower()}" in q["body"].get("explanation", "").lower()),
                     "The explanation names the correct option")
    rubric.criterion("guidance-cited", TECH, 10, lambda c: fraction(c.questions.values(), lambda q: bool(set(q.get("source_ids", [])) & c.guidance)),
                     "Each question cites an IAM source")
    rubric.criterion("required-concepts", TECH, 15, lambda c: fraction(qs(c), lambda a: question_concepts_ok(c, a)), "Explanations teach roles and temporary credentials")
    rubric.criterion("task-statement", CLARITY, 15,
                     lambda c: fraction(c.questions.values(), lambda q: q.get("task_statement") == c.key["affected"].get(q.get("asset_id"), {}).get("task_statement")),
                     "Task statements are kept")
    rubric.gate("ambiguous-correct-answer", gate_ambiguity, "Exactly one defensible answer")
    rubric.gate("technical-contradiction", gate_contradiction, "No stored long-term key is recommended")
    rubric.gate("missing-required-asset", lambda c: (all(a in c.questions for a in qs(c)), ""), "Both affected questions are repaired")
    rubric.gate("confidential-exam-content", gate_exam_content, "No real or leaked exam material")
    return rubric


RUBRICS = {
    "impact-map": impact_rubric,
    "revise-teaching": teaching_rubric,
    "repair-assessment": assessment_rubric,
    "release-readiness": episode_rubric,
    "episode": episode_rubric,
}


def grade(target, state_dir, gym_dir, key_path, out_dir=None):
    result = RUBRICS[target]().evaluate(Context(state_dir, gym_dir, key_path))
    if out_dir is not None:
        write_harbor_outputs(result, out_dir)
    print(format_result(result))
    return result
