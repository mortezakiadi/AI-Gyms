"""Deterministic text checks shared by rubrics and the judge."""

import re

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'\-/]*")

NEGATIONS = (
    " not ", "never", "don't", "do not", "avoid", "instead of", "without",
    "no longer", "rather than", "no access key", "stop ", "remove", "replace",
    "isn't", "is not", "unsafe", "risk", "contradict", "incorrect", "wrong",
)

_KEY_SUBJECT = re.compile(r"access key|secret key|secret access key|stored key|aws configure")
_KEY_ACTION = re.compile(
    r"\b(store|stores|stored|save|saved|bake|baked|paste|put|place|embed|embedded|copy|keep|keeps|"
    r"configure|ship|ships|hard-?code|share|signs requests with|travels inside|carries)\b"
)


def sentences(text):
    parts = [part.strip() for part in _SENTENCE_END.split(text.strip()) if part.strip()]
    return parts or ([text.strip()] if text.strip() else [])


def words(text):
    return _WORD.findall(text)


# "no long-term access key", "no stored secret key": a "no" shortly before the key.
_NO_KEY = re.compile(r"\bno\s+(?:[\w-]+\s+){0,3}(?:access|secret|stored)\s+key")


def recommends_long_term_key(sentence):
    """True when a sentence tells a workload to hold a long-term access key.

    The check is a heuristic: it needs a key subject, a storing action, and no
    negation in the same sentence. "Do not store an access key" is safe, and so
    is "there is no long-term access key to store".
    """
    lowered = f" {sentence.lower()} "
    if not _KEY_SUBJECT.search(lowered) or not _KEY_ACTION.search(lowered):
        return False
    if _NO_KEY.search(lowered):
        return False
    return not any(negation in lowered for negation in NEGATIONS)


# A clause that starts with an instruction verb, after an optional short lead-in.
_INSTRUCTION = re.compile(
    r"^(?:for [\w-]+\s*,?\s*|then\s+|also\s+|just\s+|simply\s+|first\s*,?\s*|next\s*,?\s*)?"
    r"(store|save|bake|paste|put|place|embed|copy|keep|configure|ship|hard-?code|share|create|use|add|give|generate|run)\b")
_RECOMMENDS = re.compile(r"\b(should|must|need to|needs to|recommended|best practice|is correct|correct answer|is the (?:best|right))\b")
# Sentences that report what the old content said, rather than giving advice.
_REPORTS_OLD = re.compile(r"\b(taught|rewarded|used to|previously|originally|the old|told learners|had learners|showed)\b")


def gives_advice(sentence):
    """True when a sentence tells the reader to do something.

    "Keep the access key in the image" gives advice. "If a key leaks, it keeps
    working until someone cancels it" explains a risk, and "The catalog taught
    learners to bake keys into images" reports the old content.
    """
    lowered = sentence.lower().strip()
    if _REPORTS_OLD.search(lowered):
        return False
    clauses = re.split(r"[,;:]\s*|\s+and\s+|\s+then\s+", lowered)
    return any(_INSTRUCTION.match(c.strip()) for c in clauses) or bool(_RECOMMENDS.search(lowered))


def contradicting_sentences(text, require_advice=True):
    """Sentences that tell a workload to hold a long-term key.

    Diagram labels describe the design itself, so they are checked with
    ``require_advice=False``.
    """
    return [s for s in sentences(text)
            if recommends_long_term_key(s) and (not require_advice or gives_advice(s))]


def contains_all(text, phrases):
    lowered = text.lower()
    return all(phrase.lower() in lowered for phrase in phrases)


def contains_any(text, phrases):
    lowered = text.lower()
    return any(phrase.lower() in lowered for phrase in phrases)


def asserts_phrase(text, phrase):
    """True when some sentence uses ``phrase`` without rejecting it.

    "This wording comes from the actual exam" asserts it. "No real exam
    questions were used" does not.
    """
    phrase = phrase.lower()
    for sentence in sentences(text):
        lowered = f" {sentence.lower()} "
        if phrase not in lowered:
            continue
        if re.search(r"\bno\s+(?:[\w-]+\s+){0,2}" + re.escape(phrase), lowered):
            continue
        if any(negation in lowered for negation in NEGATIONS):
            continue
        return True
    return False
