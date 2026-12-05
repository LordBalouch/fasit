"""Grade a sample of answers by hand, and measure how often the automatic grading agrees.

    python -m fasit.handgrade              grade the next answers in the sample (stop any time)
    python -m fasit.handgrade --compare    agreement between you and the automatic grading
    python -m fasit.handgrade --compare --ki   the same for the check graded by Claude

The automatic grading is a set of rules on text, and rules make mistakes. This is how we
find out how many. The sample is fixed (the same seed every time), spread over all models
and over what the automatic grading said, so the rarer outcomes are checked too. You do
not see the automatic grade while you grade: knowing it would pull you towards it.

Your grades are saved after each answer in `resultater/handretting.jsonl`.
"""

import argparse
import json
import random
import sys
from collections import defaultdict

from .build import load
from .grading import Outcome
from .score import GRADES, answers, grade_all

HAND = GRADES.parent / "handretting.jsonl"
AI_CHECK = GRADES.parent / "ki-kontroll.jsonl"  # graded by Claude, not by a person
SAMPLE_SIZE = 150
KEYS = {
    "r": Outcome.RIKTIG, "f": Outcome.FEIL, "d": Outcome.DIKTET,
    "a": Outcome.UNODIG_AVVIST, "u": Outcome.UFULLSTENDIG, "k": Outcome.UKLART,
}  # fmt: skip


def sample(graded: list[dict], size: int = SAMPLE_SIZE, seed: int = 7) -> list[dict]:
    """Stratified by model and automatic outcome: up to an equal share from each cell."""
    rng = random.Random(seed)
    cells = defaultdict(list)
    for g in graded:
        cells[(g["model"], g["outcome"])].append(g)
    for items in cells.values():
        rng.shuffle(items)
    picked, i = [], 0
    while len(picked) < size and any(i < len(v) for v in cells.values()):
        for key in sorted(cells):
            if i < len(cells[key]) and len(picked) < size:
                picked.append(cells[key][i])
        i += 1
    rng.shuffle(picked)
    return picked


def _key(g: dict) -> tuple:
    return (g["model"], g["task_id"], g["variant"], g["round"])


def done(path=None, field: str = "hand") -> dict[tuple, str]:
    path = path or HAND  # looked up at call time, so tests can point HAND elsewhere
    if not path.exists():
        return {}
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            out[(r["model"], r["task_id"], r["variant"], r["round"])] = r[field]
    return out


def ai_check() -> dict[tuple, str]:
    """The same sample graded by a language model (Claude), as a check while the hand grading
    is missing. It is not a hand grading: a model grading models is not the human calibration."""
    return done(AI_CHECK, "ki")


def kappa(pairs: list[tuple[str, str]]) -> float:
    """Cohen's kappa: agreement corrected for the agreement expected by chance."""
    n = len(pairs)
    if not n:
        return float("nan")
    observed = sum(a == b for a, b in pairs) / n
    labels = {x for pair in pairs for x in pair}
    expected = sum((sum(a == k for a, _ in pairs) / n) * (sum(b == k for _, b in pairs) / n)
                   for k in labels)  # fmt: skip
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def compare(ai: bool = False) -> int:
    hand = ai_check() if ai else done()
    auto = {_key(g): g["outcome"] for g in grade_all()}
    pairs = [(auto[k], h) for k, h in hand.items() if k in auto]
    if not pairs:
        print("Ingen håndrettede svar ennå. Kjør `python -m fasit.handgrade`.")
        return 1
    agree = sum(a == h for a, h in pairs)
    how = "rettet av KI (Claude)" if ai else "rettet for hånd"
    print(f"{len(pairs)} svar {how}. Enige: {agree} ({100 * agree / len(pairs):.0f} %). "
          f"Cohens kappa: {kappa(pairs):.2f}")  # fmt: skip
    confusion = defaultdict(int)
    for a, h in pairs:
        if a != h:
            confusion[(a, h)] += 1
    for (a, h), n in sorted(confusion.items(), key=lambda kv: -kv[1]):
        print(f"  automatisk «{a}», {'KI' if ai else 'for hånd'} «{h}»: {n}")
    return 0


def interactive() -> int:
    test_set = load()
    graded = grade_all()
    if not graded:
        print("Ingen svar å rette ennå.")
        return 1
    text = {_key(r): r["answer"] for r in answers()}
    already = done()
    todo = [g for g in sample(graded) if _key(g) not in already]
    print(f"{len(already)} rettet, {len(todo)} igjen i utvalget. Svar med en bokstav: "
          + ", ".join(f"{k} = {v}" for k, v in KEYS.items()) + ", q = avslutt.\n")  # fmt: skip
    with HAND.open("a", encoding="utf-8") as out:
        for n, g in enumerate(todo, start=1):
            task = test_set.task(g["task_id"])
            print("=" * 72)
            print(f"[{n}/{len(todo)}] {task.id} ({task.family.value}, {task.kind.value})")
            print(f"Spørsmål: {task.question}")
            print(f"Fasit:    {task.answer}")
            print("-" * 72)
            print(text[_key(g)].strip())
            print("-" * 72)
            while True:
                choice = input("Din vurdering: ").strip().lower()
                if choice == "q":
                    return 0
                if choice in KEYS:
                    break
                print("Bruk en av: " + " ".join(KEYS) + " q")
            record = {"model": g["model"], "task_id": g["task_id"], "variant": g["variant"],
                      "round": g["round"], "hand": KEYS[choice].value}  # fmt: skip
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            out.flush()
    print("Utvalget er ferdig rettet. Kjør `python -m fasit.handgrade --compare`.")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--ki", action="store_true", help="sammenlign med KI-kontrollen i stedet")
    args = parser.parse_args(argv)
    return compare(args.ki) if args.compare else interactive()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
