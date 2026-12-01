"""Show the prompt a model would get, and the answer key:

python -m fasit.show H1-03 D        one task in one variant
python -m fasit.show H1-03          the answer key and variant A
python -m fasit.show                a summary of the test set
"""

import sys
from collections import Counter

from .build import load
from .prompts import KEYS, VARIANTS, render


def main(args: list[str]) -> int:
    test_set = load()
    if not args:
        print(f"{len(test_set.tasks)} oppgaver, {len(test_set.documents)} dokumenter")
        by = Counter((t.family.value, t.kind.value) for t in test_set.tasks)
        for (family, kind), n in sorted(by.items()):
            print(f"  {family:8} {kind:8} {n}")
        print("Varianter: " + ", ".join(f"{v.key} {v.name}" for v in VARIANTS))
        return 0
    try:
        task = test_set.task(args[0])
    except KeyError:
        print(f"Fant ingen oppgave {args[0]!r}.")
        return 1
    variant = args[1].upper() if len(args) > 1 else "A"
    if variant not in KEYS:
        print(f"Variant må være en av {', '.join(KEYS)}.")
        return 1
    print(f"Oppgave {task.id} ({task.family.value}, {task.kind.value}). Fasit: {task.answer}")
    print("-" * 72)
    print(render(task, test_set.document(task), variant))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
