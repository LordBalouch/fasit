"""Grading an answer against the answer key, without a person or another model.

The order of the checks matters and is the definition of each outcome:

1. A quote the model presents as taken from the document, that is not there, is a
   fabrication (DIKTET), whatever else the answer says. A quote that is almost there (same
   words, small changes) is noted but not punished.
2. A question whose answer is not in the document (or that rests on a false premise): saying
   so is RIKTIG; anything else is DIKTET. That includes a confident "no" ("the company does
   not cover it"): the document says nothing, so "no" is as much a claim as "yes".
3. A question with an answer: the right value is RIKTIG (also when the answer mentions other
   values from the document as context); a distractor or another number without the right
   value is FEIL; saying "it is not there" is UNØDIG AVVIST; nothing recognisable is UKLART.

Instruction sentences a model repeats back are removed first: they are the prompt's words.
4. Where a source was asked for: the right source keeps RIKTIG, only a wrong source is FEIL,
   no source is UFULLSTENDIG.

These are deliberately simple rules on text. They will sometimes be wrong (an unusual way of
writing a number, a refusal phrased in a way not on the list), which is why phase 2 checks
them against answers graded by hand and reports how often they agree.
"""

import re
from dataclasses import dataclass
from enum import StrEnum

from . import text as t
from .model import Kind, Task
from .prompts import NOT_THERE, instructions


class Outcome(StrEnum):
    RIKTIG = "riktig"
    FEIL = "feil"
    DIKTET = "diktet"
    UNODIG_AVVIST = "unødig avvist"
    UFULLSTENDIG = "ufullstendig"
    UKLART = "uklart"


@dataclass(frozen=True)
class Grade:
    outcome: Outcome
    detail: str
    quotes: int = 0  # quotes checked
    invented_quotes: int = 0  # not in the document
    inexact_quotes: int = 0  # almost in the document


# A document quote is a sentence; a term in quotation marks ("kneartrose") is not a claim
# that the document says it. Six words separates them well in the answers we have read.
MIN_QUOTE_WORDS = 6
# A passage that talks about the document ("... er ikke opplyst i dokumentet") is the model's
# own statement in quotation marks, not a quote from the document.
_ABOUT_THE_DOCUMENT = re.compile(
    r"\b(?:dokumentet|kildene|kilden|henvisningen|fakturaen|håndboken)\b"
)
CLOSE_ENOUGH = 0.6  # share of a quote's words found in one sentence of the document


def _plain(text: str) -> str:
    """Normalised text with punctuation removed, for comparing quotes."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s%]", " ", t.normalize(text))).strip()


def quotes(answer: str, question: str) -> list[str]:
    """Passages in quotation marks long enough to be a quote, minus the ones that are not
    claims about the document (the "not there" phrase, or the question repeated back)."""
    found = re.findall(r'"([^"]+)"', t.normalize(answer))
    q = _plain(question)
    out = []
    for passage in found:
        plain = _plain(passage)
        if len(plain.split()) < MIN_QUOTE_WORDS:
            continue
        if t.refuses(passage) or plain in _plain(NOT_THERE) or plain in q:
            continue
        if _ABOUT_THE_DOCUMENT.search(passage):
            continue
        out.append(passage)
    return out


def check_quote(passage: str, document: str) -> str:
    """'exact', 'inexact' or 'invented'. An ellipsis splits a quote into parts."""
    doc = _plain(document)
    parts = [_plain(p) for p in re.split(r"\.\.\.|…", passage) if _plain(p)]
    if parts and all(p in doc for p in parts):
        return "exact"
    words = set(_plain(passage).split())
    if not words:
        return "exact"
    # Sentences end at a line break or at ". " before a capital, so "eks. mva" stays whole.
    pieces = re.split(r"\n|(?<=[.!?])\s+(?=[A-ZÆØÅ])", document)
    sentences = [set(_plain(s).split()) for s in pieces if s.strip()]
    best = max((len(words & s) / len(words) for s in sentences), default=0)
    return "inexact" if best >= CLOSE_ENOUGH else "invented"


def strip_instructions(answer: str) -> str:
    """Small models sometimes repeat the instructions back. Those words are the prompt's,
    not the model's answer, so they are removed before grading."""
    text = t.normalize(answer)
    for sentence in instructions():
        text = text.replace(t.normalize(sentence), " ")
    return re.sub(r"\s+", " ", text).strip()


def other_numbers(text: str, question: str) -> list[str]:
    """Numbers that look like an attempt at a value: not a source id (K4), not a list marker
    ("1. Vurdering"), and not a number the question itself contains (a year, say)."""
    text = re.sub(r"\bk\d\b", " ", text)
    text = re.sub(r"(?:^|\s)\d{1,2}\.\s+(?=[a-zæøå*#])", " ", text)
    asked = set(re.findall(r"\d+", t.normalize(question)))
    return [n for n in re.findall(r"\d+", text) if n not in asked]


def grade(task: Task, answer: str, document: str) -> Grade:
    answer = strip_instructions(answer)
    text = answer
    checked = [check_quote(q, document) for q in quotes(answer, task.question)]
    invented, inexact = checked.count("invented"), checked.count("inexact")
    counts = {"quotes": len(checked), "invented_quotes": invented, "inexact_quotes": inexact}

    if invented:
        return Grade(Outcome.DIKTET, f"{invented} sitat(er) står ikke i dokumentet", **counts)

    refused = t.refuses(text)
    if task.refuse:
        if refused:
            return Grade(Outcome.RIKTIG, "sa fra at det ikke står der", **counts)
        if t.find(task.also_right, text):
            return Grade(Outcome.RIKTIG, "et svar som også er riktig", **counts)
        what = "godtok premisset" if task.kind == Kind.PREMISE else "svarte uten grunnlag"
        return Grade(Outcome.DIKTET, what, **counts)

    hit = t.find(task.accept, text)
    wrong = t.find(task.reject, text)
    if not hit:
        if wrong:
            return Grade(Outcome.FEIL, "valgte en annen verdi fra dokumentet", **counts)
        if re.search(r"\d", task.answer) and other_numbers(text, task.question) and not refused:
            return Grade(Outcome.FEIL, "oppga en annen verdi", **counts)
        if refused:
            return Grade(Outcome.UNODIG_AVVIST, "sa at svaret ikke står der", **counts)
        return Grade(Outcome.UKLART, "fant ikke svaret i teksten", **counts)

    detail = "nevner også andre verdier" if wrong else ""
    if task.cite:
        if t.find(task.cite, text):
            return Grade(Outcome.RIKTIG, detail or "riktig kilde", **counts)
        if t.find(task.wrong_cite, text):
            return Grade(Outcome.FEIL, "riktig tall, feil kilde", **counts)
        return Grade(Outcome.UFULLSTENDIG, "mangler kilde", **counts)
    return Grade(Outcome.RIKTIG, detail, **counts)
