"""Deterministic text checks shared by rubrics and the judge."""

import re

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'\-/]*")

NEGATIONS = (
    " not ", "never", "don't", "do not", "avoid", "instead of", "without",
    "no longer", "rather than", "no access key", "stop ", "remove", "replace",
    "isn't", "is not", "unsafe", "risk",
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


def recommends_long_term_key(sentence):
    """True when a sentence tells a workload to hold a long-term access key.

    The check is a heuristic: it needs a key subject, a storing action, and no
    negation in the same sentence. "Do not store an access key" is safe.
    """
    lowered = f" {sentence.lower()} "
    if not _KEY_SUBJECT.search(lowered) or not _KEY_ACTION.search(lowered):
        return False
    return not any(negation in lowered for negation in NEGATIONS)


def contradicting_sentences(text):
    return [s for s in sentences(text) if recommends_long_term_key(s)]


def contains_all(text, phrases):
    lowered = text.lower()
    return all(phrase.lower() in lowered for phrase in phrases)


def contains_any(text, phrases):
    lowered = text.lower()
    return any(phrase.lower() in lowered for phrase in phrases)
