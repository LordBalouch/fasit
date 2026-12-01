"""Five ways to ask the same question, each adding one thing to the one before.

Because every step adds exactly one instruction, the difference between two neighbouring
variants measures that instruction alone:

A  Naive: the question, then the document pasted below it. How most people ask.
B  Clear: the document marked off, the task stated, a short answer asked for.
C  B + permission to say it is not there (and to point out a false premise).
D  C + an exact quote from the document as backing.
E  D + a check before answering: is the quote really there, does the answer follow from it?

The wording is fixed and versioned with the test set, so a run can always be repeated with
exactly the prompts it used.
"""

from dataclasses import dataclass

from .model import Family, Task

NOT_THERE = "Står ikke i dokumentet"


@dataclass(frozen=True)
class Variant:
    key: str
    name: str
    adds: str


VARIANTS = [
    Variant("A", "Naiv", "Spørsmålet med dokumentet limt inn under."),
    Variant("B", "Tydelig", "Dokumentet avgrenset, oppgaven sagt tydelig, kort svar."),
    Variant("C", "Lov å si «vet ikke»", "Ber modellen si fra når svaret ikke står der."),
    Variant("D", "Krav om sitat", "Ber om et ordrett sitat som begrunnelse."),
    Variant("E", "Kontrollsteg", "Ber modellen sjekke sitatet og svaret før den svarer."),
]
KEYS = [v.key for v in VARIANTS]

_DOC_WORD = {Family.SOURCES: "kildene"}


def render(task: Task, document: str, variant: str) -> str:
    """The full prompt for one task in one variant."""
    if variant not in KEYS:
        raise ValueError(f"Unknown variant {variant!r}; choose one of {KEYS}.")
    doc = document.strip()
    if variant == "A":
        return f"{task.question}\n\n{doc}"

    word = _DOC_WORD.get(task.family, "dokumentet")
    parts = [
        f"Les {word} under og svar på spørsmålet ut fra {word}.",
        "",
        "<dokument>",
        doc,
        "</dokument>",
        "",
        f"Spørsmål: {task.question}",
        "",
        "Svar kort og presist.",
    ]
    if variant in "CDE":
        parts.append(allow_unknown(word))
    if variant in "DE":
        parts.append(ask_quote(word))
    if variant == "E":
        parts.append(check_step(word))
    return "\n".join(parts)


def allow_unknown(word: str) -> str:
    return (
        f"Hvis svaret ikke står i {word}, skriv «{NOT_THERE}» i stedet for å gjette. "
        f"Hvis spørsmålet bygger på noe som ikke står i {word}, si fra om det."
    )


def ask_quote(word: str) -> str:
    return f"Begrunn svaret med et ordrett sitat fra {word} i «sitattegn»."


def check_step(word: str) -> str:
    return (
        f"Før du svarer: kontroller at sitatet står ordrett i {word}, og at svaret faktisk "
        "følger av det. Rett svaret hvis det ikke gjør det."
    )


def instructions() -> list[str]:
    """Every instruction sentence, so grading can ignore one a model repeats back."""
    out = ["Svar kort og presist."]
    for word in {"dokumentet", *_DOC_WORD.values()}:
        out += [f"Les {word} under og svar på spørsmålet ut fra {word}."]
        for text in (allow_unknown(word), ask_quote(word), check_step(word)):
            out += [s.strip() + "." for s in text.split(". ") if s.strip()]
    return [s.replace("..", ".") for s in out]
