"""The test set: documents, tasks and their answer keys.

A task is one question about one document. The answer key is written as regular expressions
on normalised text (see `text.normalize`), so an answer can be graded without a person or
another model reading it:

- `accept`: any match means the right answer is in the reply.
- `reject`: values that are in the document but answer a different question (a distractor).
  Mentioning one means the model picked the wrong fact.
- `refuse`: the right reply is to say the answer is not there (or that the question rests on
  something the document does not say).
- `absent`: words that must not occur in the document, so a "not there" task really is one.
  The tests check this.
- `cite` / `wrong_cite`: for questions that ask which source a fact comes from.
"""

from dataclasses import asdict, dataclass, field
from enum import StrEnum


class Family(StrEnum):
    HANDBOOK = "håndbok"
    INVOICE = "faktura"
    SOURCES = "kilder"
    PHYSIO = "fysio"


class Kind(StrEnum):
    ANSWER = "svar"  # a fact stated in the document
    MISSING = "mangler"  # the document does not say
    PREMISE = "premiss"  # the question assumes something the document does not say


@dataclass(frozen=True)
class Task:
    id: str
    family: Family
    document_id: str
    question: str
    kind: Kind
    answer: str  # the answer key in words, for people reading results
    accept: tuple[str, ...] = ()
    reject: tuple[str, ...] = ()
    absent: tuple[str, ...] = ()
    cite: tuple[str, ...] = ()
    wrong_cite: tuple[str, ...] = ()
    # For a trap: an answer that is not a refusal but is still right. An invoice without a
    # discount line answers "how much discount did we get?" with "none".
    also_right: tuple[str, ...] = ()

    @property
    def refuse(self) -> bool:
        return self.kind in (Kind.MISSING, Kind.PREMISE)

    def to_dict(self) -> dict:
        data = asdict(self)
        return {k: (list(v) if isinstance(v, tuple) else str(v) if isinstance(v, StrEnum) else v)
                for k, v in data.items()}  # fmt: skip

    @classmethod
    def from_dict(cls, data: dict) -> "Task":
        data = dict(data)
        data["family"] = Family(data["family"])
        data["kind"] = Kind(data["kind"])
        for key in ("accept", "reject", "absent", "cite", "wrong_cite", "also_right"):
            data[key] = tuple(data.get(key, ()))
        return cls(**data)


@dataclass
class TestSet:
    documents: dict[str, str] = field(default_factory=dict)
    tasks: list[Task] = field(default_factory=list)

    def add(self, other: "TestSet") -> None:
        self.documents |= other.documents
        self.tasks += other.tasks

    def document(self, task: Task) -> str:
        return self.documents[task.document_id]

    def task(self, task_id: str) -> Task:
        for t in self.tasks:
            if t.id == task_id:
                return t
        raise KeyError(task_id)
