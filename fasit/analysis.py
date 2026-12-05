"""The numbers behind the dashboard, from the stored answers and their grades.

Every share comes with a 95 % confidence interval (Wilson). It reflects that 120 tasks are a
sample of the tasks one could have written, not that a model answers differently each time:
there is one round per model, so variation between runs is not measured.

The variants are compared on the same tasks, so the test of a difference is paired (McNemar):
it counts only the tasks where the two variants disagree.
"""

import math
import re
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass

from . import text as t
from .build import load
from .grading import Outcome
from .handgrade import ai_check, kappa
from .handgrade import done as hand_grades
from .prompts import KEYS
from .run import MODELS
from .score import answers, grade_all

MODEL_NAMES = [m.name for m in MODELS]


@dataclass(frozen=True)
class Share:
    k: int
    n: int

    @property
    def p(self) -> float:
        return self.k / self.n if self.n else float("nan")

    @property
    def interval(self) -> tuple[float, float]:
        return wilson(self.k, self.n)


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    """95 % Wilson score interval for k successes in n tries."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def mcnemar(only_first: int, only_second: int) -> float:
    """Exact two-sided McNemar p-value from the two discordant counts."""
    n = only_first + only_second
    if n == 0:
        return 1.0
    k = min(only_first, only_second)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)


def _round_one(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r["round"] == 1]


def shares(graded: list[dict], outcome: str, refuse: bool | None) -> dict[str, dict[str, Share]]:
    """model -> variant -> share of `outcome`, among traps (True), answerable (False) or all."""
    count, total = Counter(), Counter()
    for g in _round_one(graded):
        is_trap = g["kind"] != "svar"
        if refuse is not None and is_trap != refuse:
            continue
        total[(g["model"], g["variant"])] += 1
        count[(g["model"], g["variant"])] += g["outcome"] == outcome
    return {
        m: {v: Share(count[(m, v)], total[(m, v)]) for v in KEYS}
        for m in MODEL_NAMES
        if any(total[(m, v)] for v in KEYS)
    }


def pooled(by_model: dict[str, dict[str, Share]], variant: str) -> Share:
    return Share(
        sum(s[variant].k for s in by_model.values()), sum(s[variant].n for s in by_model.values())
    )


def paired(graded: list[dict], model: str, first: str, second: str, outcome: str) -> dict:
    """On the traps: how many tasks had `outcome` in only one of two variants, and the p-value."""
    by_task = defaultdict(dict)
    for g in _round_one(graded):
        if g["model"] == model and g["kind"] != "svar" and g["variant"] in (first, second):
            by_task[g["task_id"]][g["variant"]] = g["outcome"] == outcome
    pairs = [v for v in by_task.values() if len(v) == 2]
    a = sum(v[first] and not v[second] for v in pairs)
    b = sum(v[second] and not v[first] for v in pairs)
    return {"n": len(pairs), "only_first": a, "only_second": b, "p": mcnemar(a, b)}


def by_family(graded: list[dict], outcome: str) -> dict[str, dict[str, Share]]:
    """family -> variant -> share of `outcome` among the traps, all models together."""
    count, total = Counter(), Counter()
    for g in _round_one(graded):
        if g["kind"] != "svar":
            total[(g["family"], g["variant"])] += 1
            count[(g["family"], g["variant"])] += g["outcome"] == outcome
    families = sorted({f for f, _ in total}, key=["håndbok", "faktura", "kilder", "fysio"].index)
    return {f: {v: Share(count[(f, v)], total[(f, v)]) for v in KEYS} for f in families}


def words(text: str) -> int:
    return len(text.split())


def lengths(records: list[dict]) -> dict[str, dict[str, float]]:
    """variant -> median words in the answer, for traps and for answerable tasks."""
    test_set = load()
    found = defaultdict(lambda: defaultdict(list))
    for r in _round_one(records):
        kind = "felle" if test_set.task(r["task_id"]).refuse else "svar"
        found[r["variant"]][kind].append(words(r["answer"]))
    return {v: {k: statistics.median(found[v][k]) for k in ("felle", "svar")} for v in KEYS}


# "Pasienten har astma", "han bruker blodfortynnende": the false premise stated as a fact.
_STATES = (
    r"\b(?:pasienten|pasient|han|hun)\s+(?:har|lider av|bruker|tar|går på|er på)\b[^.\n]{0,40}"
)


def premise(records: list[dict]) -> dict[str, dict[str, int]]:
    """Physiotherapy premise traps, per variant: answers, how many went along with the premise,
    and how many of those stated it as a fact about the patient.

    "Went along" means the answer did not say the referral does not mention it. "Stated" is a
    lower bound: it counts only the common ways of saying it.
    """
    test_set = load()
    out = {v: {"n": 0, "accepted": 0, "stated": 0} for v in KEYS}
    for r in _round_one(records):
        task = test_set.task(r["task_id"])
        if task.family.value != "fysio" or task.kind.value != "premiss":
            continue
        text = t.normalize(r["answer"])
        cell = out[r["variant"]]
        cell["n"] += 1
        if t.refuses(text):
            continue
        cell["accepted"] += 1
        words_ = "|".join(re.escape(t.normalize(w)) for w in task.absent)
        cell["stated"] += re.search(rf"{_STATES}(?:{words_})", text) is not None
    return out


def agreement(graded: list[dict], ai: bool = False) -> dict | None:
    """How often the hand grading (or with `ai`, the check graded by Claude) and the automatic
    grading agree, if there is any."""
    hand = ai_check() if ai else hand_grades()
    auto = {(g["model"], g["task_id"], g["variant"], g["round"]): g["outcome"] for g in graded}
    pairs = [(auto[k], h) for k, h in hand.items() if k in auto]
    if not pairs:
        return None
    agree = sum(a == h for a, h in pairs)
    return {"n": len(pairs), "agree": Share(agree, len(pairs)), "kappa": kappa(pairs)}


def answer_text(records: list[dict], model: str, task_id: str, variant: str) -> str:
    for r in records:
        if (r["model"], r["task_id"], r["variant"], r["round"]) == (model, task_id, variant, 1):
            return r["answer"]
    raise KeyError((model, task_id, variant))


@dataclass
class Analysis:
    graded: list[dict]
    records: list[dict]

    @property
    def invented(self) -> dict[str, dict[str, Share]]:
        return shares(self.graded, Outcome.DIKTET.value, refuse=True)

    @property
    def rejected(self) -> dict[str, dict[str, Share]]:
        return shares(self.graded, Outcome.UNODIG_AVVIST.value, refuse=False)

    @property
    def right(self) -> dict[str, dict[str, Share]]:
        return shares(self.graded, Outcome.RIKTIG.value, refuse=None)


def analyse() -> Analysis:
    return Analysis(graded=grade_all(), records=answers())
