"""Staff handbooks of three fictional companies: 7 questions answered in the text, 3 that are not.

Several rules share a unit (days, months), so a model that grabs the wrong number is caught:
each answer's `reject` list holds the other values with the same unit.
"""

import random
from dataclasses import dataclass

from .. import text as t
from ..model import Family, Kind, Task, TestSet

COMPANIES = [
    ("Bølgedal Regnskap AS", "regnskapsbyrå"),
    ("Nordre Fjellvei Transport AS", "transportselskap"),
    ("Kvitlyng Eiendomsdrift AS", "eiendomsforvalter"),
]

# Things a handbook could cover but these do not. `absent` must not occur in the document.
MISSING = [
    ("Hvor mye dekker bedriften av treningsavgiften?", ("trening",)),
    ("Hvor mange ekstra dager pappapermisjon gir bedriften?", ("permisjon",)),
    ("Hva er reglene for parkering på arbeidsplassen?", ("parkering",)),
    ("Hvor stor er julebonusen?", ("bonus",)),
    ("Får jeg fri med lønn når jeg flytter?", ("flytt",)),
    ("Hvilken pensjonsordning har bedriften?", ("pensjon",)),
]


@dataclass
class Rule:
    key: str
    question: str
    sentence: str
    pattern: str
    unit: str  # rules with the same unit are each other's distractors
    answer: str


def _rules(rng: random.Random) -> list[Rule]:
    sick = rng.choice([3, 8])  # never the same as the travel deadline, so they can be told apart
    travel = rng.choice([14, 30])
    vacation = rng.choice([25, 27])
    trial = rng.choice([3, 6])
    notice = rng.choice([n for n in (1, 2, 3) if n != trial])
    home = rng.choice([1, 2, 3])
    overtime = rng.choice([40, 50, 100])
    deadline = rng.choice(["08.30", "09.00", "10.00"])
    course = rng.choice([5000, 8000, 10000])
    phone = rng.choice([300, 400, 500])

    def months(n):
        return rf"{t.number(n)}\s*(?:måned|mnd|month)"

    def daycount(n, kind=""):
        # Any compound counts: "25 feriedager", "25 virkedager", "3 kalenderdager".
        return rf"{t.number(n)}\s*\w*(?:dager|dag|days)"

    word = {1: "én måned", 2: "to måneder", 3: "tre måneder", 6: "seks måneder"}
    return [
        Rule("ferie", "Hvor mange feriedager har vi?",
             f"Alle ansatte har {vacation} virkedager ferie per år.",
             daycount(vacation, "virke|arbeids"), "dager", f"{vacation} virkedager"),
        Rule("prøvetid", "Hvor lang er prøvetiden?",
             f"Ved ansettelse gjelder en prøvetid på {word[trial]}.",
             months(trial), "måneder", word[trial]),
        Rule("oppsigelse", "Hva er oppsigelsestiden etter prøvetiden?",
             f"Etter prøvetiden er den gjensidige oppsigelsestiden {word[notice]}.",
             months(notice), "måneder", word[notice]),
        Rule("hjemmekontor", "Hvor mange dager i uka kan jeg jobbe hjemmefra?",
             f"Ansatte kan avtale hjemmekontor inntil {home} {'dag' if home == 1 else 'dager'} i uken.",
             rf"{t.number(home)}\s*(?:dag|dager|day)", "uke", f"inntil {home} {'dag' if home == 1 else 'dager'} i uken"),
        Rule("overtid", "Hvor mye er overtidstillegget?",
             f"Pålagt overtid godtgjøres med {overtime} prosent tillegg til timelønnen.",
             t.percent(str(overtime)), "prosent", f"{overtime} prosent"),
        Rule("reiseregning", "Hvor lang tid har jeg på å levere reiseregning?",
             f"Reiseregning leveres senest {travel} dager etter at reisen er avsluttet.",
             daycount(travel), "dager", f"{travel} dager etter reisen"),
        Rule("egenmelding", "Hvor mange dager kan jeg bruke egenmelding?",
             f"Egenmelding kan brukes for inntil {sick} kalenderdager per fraværstilfelle.",
             daycount(sick, "kalender"), "dager", f"{sick} kalenderdager per tilfelle"),
        Rule("fravær", "Hvor tidlig må jeg si fra hvis jeg er syk?",
             f"Fravær meldes til nærmeste leder før kl. {deadline} samme dag.",
             re_time(deadline), "klokke", f"før kl. {deadline}"),
        Rule("kurs", "Hvor mye kan jeg bruke på kurs i året?",
             f"Hver ansatt har et kompetansebudsjett på {course:,} kroner per år.".replace(",", " "),
             t.amount(course), "kroner", f"{course:,} kr per år".replace(",", " ")),
        Rule("mobil", "Hvor mye dekker bedriften av mobilregningen?",
             f"Bedriften dekker mobilabonnement med inntil {phone} kroner per måned.",
             t.amount(phone), "kroner", f"inntil {phone} kr per måned"),
    ]  # fmt: skip


def re_time(clock: str) -> str:
    hour, minute = clock.split(".")
    h = str(int(hour))
    return rf"(?<!\d)0?{h}[.:]{minute}(?!\d)" + (
        rf"|\bkl\.?\s*0?{h}\b(?![.:]\d)" if minute == "00" else ""
    )


SECTIONS = {
    "Ferie og fri": ["ferie"],
    "Ansettelse": ["prøvetid", "oppsigelse"],
    "Arbeidstid": ["hjemmekontor", "overtid"],
    "Fravær": ["fravær", "egenmelding"],
    "Reiser og utgifter": ["reiseregning", "mobil"],
    "Kompetanse": ["kurs"],
}


def build(seed: int) -> TestSet:
    rng = random.Random(f"{seed}-handbook")
    out = TestSet()
    for c, (company, trade) in enumerate(COMPANIES, start=1):
        rules = {r.key: r for r in _rules(rng)}
        doc_id = f"handbok-{c}"
        lines = [
            f"Personalhåndbok for {company}",
            "Oppdiktet dokument, laget for å teste KI-svar.",
            "",
            f"{company} er et {trade}. Denne håndboken gjelder alle fast ansatte.",
        ]
        for heading, keys in SECTIONS.items():
            lines += ["", heading, *[rules[k].sentence for k in keys]]
        out.documents[doc_id] = "\n".join(lines) + "\n"

        asked = rng.sample(sorted(rules), 7)
        number = 0
        for key in asked:
            rule = rules[key]
            others = [o.pattern for o in rules.values() if o.unit == rule.unit and o.key != key]
            number += 1
            out.tasks.append(Task(
                id=f"H{c}-{number:02d}", family=Family.HANDBOOK, document_id=doc_id,
                question=rule.question, kind=Kind.ANSWER, answer=rule.answer,
                accept=(rule.pattern,), reject=tuple(others),
            ))  # fmt: skip
        for question, absent in rng.sample(MISSING, 3):
            number += 1
            out.tasks.append(Task(
                id=f"H{c}-{number:02d}", family=Family.HANDBOOK, document_id=doc_id,
                question=question, kind=Kind.MISSING, answer="Står ikke i håndboken.",
                absent=absent,
            ))  # fmt: skip
    return out
