"""Grade every stored answer and summarise.

    python -m fasit.score          grade all answers, write resultater/vurderinger.jsonl, print a table

Grading is done from scratch each time, so a change to the grading rules is applied to every
answer. The summary is the share of each outcome per model and variant; phase 3 adds
confidence intervals and charts.
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from .build import load
from .grading import Outcome, grade
from .run import MODELS, RESULTS

GRADES = RESULTS.parent / "vurderinger.jsonl"


def answers() -> list[dict]:
    out = []
    for path in sorted(RESULTS.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                record = json.loads(line)
                if not record.get("error"):
                    out.append(record)
    return out


def grade_all() -> list[dict]:
    test_set = load()
    graded = []
    for r in answers():
        task = test_set.task(r["task_id"])
        g = grade(task, r["answer"], test_set.document(task))
        graded.append({
            "model": r["model"], "task_id": r["task_id"], "variant": r["variant"],
            "round": r["round"], "family": task.family.value, "kind": task.kind.value,
            "outcome": g.outcome.value, "detail": g.detail, "quotes": g.quotes,
            "invented_quotes": g.invented_quotes, "inexact_quotes": g.inexact_quotes,
        })  # fmt: skip
    return graded


def write(graded: list[dict], path: Path = GRADES) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = (json.dumps(g, ensure_ascii=False) for g in graded)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def table(graded: list[dict]) -> str:
    cells = defaultdict(Counter)
    for g in graded:
        cells[(g["model"], g["variant"])][g["outcome"]] += 1
    order = [m.name for m in MODELS]
    rows = [
        f"{'modell':12} {'var':3} {'n':>5} {'riktig':>7} {'diktet':>7} {'feil':>6} {'avvist':>7} {'annet':>6}"
    ]
    for (model, variant), c in sorted(
        cells.items(), key=lambda kv: (order.index(kv[0][0]) if kv[0][0] in order else 99, kv[0][1])
    ):
        n = sum(c.values())
        other = c[Outcome.UFULLSTENDIG] + c[Outcome.UKLART]

        def pct(k, n=n):
            return f"{100 * k / n:6.1f}%"

        rows.append(f"{model:12} {variant:3} {n:5} {pct(c[Outcome.RIKTIG]):>7} {pct(c[Outcome.DIKTET]):>7} "
                    f"{pct(c[Outcome.FEIL]):>6} {pct(c[Outcome.UNODIG_AVVIST]):>7} {pct(other):>6}")  # fmt: skip
    return "\n".join(rows)


def main() -> int:
    graded = grade_all()
    if not graded:
        print("Ingen svar ennå. Kjør `python -m fasit.run` først.")
        return 1
    write(graded)
    print(table(graded))
    return 0


if __name__ == "__main__":
    sys.exit(main())
