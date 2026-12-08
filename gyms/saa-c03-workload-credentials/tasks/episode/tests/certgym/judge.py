"""Quality judges used by rubrics.

A judge looks at teaching text and returns a score between 0 and 1. The kit
ships one deterministic judge so every grade can be reproduced exactly. A
model-based judge can implement the same ``score`` method; none is run here.
"""

from statistics import mean

from .text import sentences, words

DEFINING_CUES = (" is ", " are ", " means ", " expire", " provides ", " gives ", " supplies ", " delivers ")
REASON_CUES = ("because", "so that", "so the", "which means", "this means", "instead", "that way")


class PlainLanguageJudge:
    """Scores short sentences, defined key terms and a stated reason."""

    name = "plain-language-v1"

    def __init__(self, target_average_words=18, target_longest_words=28):
        self.target_average = target_average_words
        self.target_longest = target_longest_words

    def score(self, text, key_terms=()):
        parts = sentences(text)
        counts = [len(words(part)) for part in parts] or [0]
        average = mean(counts)
        longest = max(counts)
        short_sentences = 1.0 if average <= self.target_average else max(0.0, 1 - (average - self.target_average) / 12)
        no_long_sentence = 1.0 if longest <= self.target_longest else max(0.0, 1 - (longest - self.target_longest) / 14)
        defined = []
        for term in key_terms:
            for part in parts:
                lowered = f" {part.lower()} "
                if term.lower() in lowered and any(cue in lowered for cue in DEFINING_CUES):
                    defined.append(term)
                    break
        defined_share = len(defined) / len(key_terms) if key_terms else 1.0
        gives_reason = any(cue in text.lower() for cue in REASON_CUES)
        total = 0.35 * short_sentences + 0.20 * no_long_sentence + 0.30 * defined_share + 0.15 * gives_reason
        return {
            "judge": self.name,
            "score": round(total, 3),
            "average_sentence_words": round(average, 1),
            "longest_sentence_words": longest,
            "defined_terms": defined,
            "gives_reason": gives_reason,
        }
