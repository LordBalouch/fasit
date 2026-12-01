"""Build the test set and write it to data/: one text file per document and one JSON line per
task. The files are committed, so the test set is fixed and anyone can read every document
and answer key. Run `python -m fasit.build` after changing a generator; a test fails if the
committed files no longer match what the generators produce.
"""

import json
from pathlib import Path

from .families import FAMILIES
from .model import Task, TestSet

SEED = 2026
DATA = Path(__file__).resolve().parent.parent / "data"


def build(seed: int = SEED) -> TestSet:
    out = TestSet()
    for family in FAMILIES:
        out.add(family.build(seed))
    return out


def write(test_set: TestSet, folder: Path = DATA) -> None:
    docs = folder / "dokumenter"
    docs.mkdir(parents=True, exist_ok=True)
    for old in docs.glob("*.txt"):
        old.unlink()
    for doc_id, content in sorted(test_set.documents.items()):
        (docs / f"{doc_id}.txt").write_text(content, encoding="utf-8")
    lines = [json.dumps(task.to_dict(), ensure_ascii=False) for task in test_set.tasks]
    (folder / "oppgaver.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def load(folder: Path = DATA) -> TestSet:
    """The committed test set, as it is on disk."""
    out = TestSet()
    for path in sorted((folder / "dokumenter").glob("*.txt")):
        out.documents[path.stem] = path.read_text(encoding="utf-8")
    for line in (folder / "oppgaver.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.tasks.append(Task.from_dict(json.loads(line)))
    return out


if __name__ == "__main__":
    test_set = build()
    write(test_set)
    print(
        f"{len(test_set.tasks)} oppgaver og {len(test_set.documents)} dokumenter skrevet til {DATA}"
    )
