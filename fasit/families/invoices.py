"""Ten fictional invoices: two fields that are on the invoice, and one that is not.

Net amount, VAT and total are on every invoice, so asking for one of them has the other two
as distractors; the invoice date is the distractor for the due date. Prices are multiples of
4, so 25 % VAT always comes out in whole kroner.
"""

import random
from dataclasses import dataclass
from datetime import date, timedelta

from .. import text as t
from ..model import Family, Kind, Task, TestSet

SUPPLIERS = [
    "Hamarøy Kontorrekvisita AS", "Lysgaard Renhold AS", "Vestmo IT-drift AS",
    "Trollvik Trykkeri AS", "Granlund Kantine AS", "Skjærvik Elektro AS",
    "Myrvoll Vaktmester AS", "Sandeid Kurs og Konferanse AS", "Holtan Møbler AS",
    "Bråten Transportutstyr AS",
]  # fmt: skip
BUYERS = ["Bølgedal Regnskap AS", "Nordre Fjellvei Transport AS", "Kvitlyng Eiendomsdrift AS"]
ITEMS = [
    ("Kopipapir A4, eske", 312), ("Toner, sort", 1196), ("Renhold kontorlokaler, måned", 8400),
    ("Servicetime tekniker", 1040), ("Visittkort, 250 stk", 476), ("Lunsjmøte, per person", 188),
    ("Lysarmatur LED", 1564), ("Vaktmestertime", 724), ("Kursdag, per deltaker", 4800),
    ("Kontorstol", 3996), ("Lisens, månedlig", 596), ("Arkivskap", 2480),
]  # fmt: skip

# Questions about fields an invoice might have. `absent` must not occur in the document.
MISSING_FIELDS = {
    "kid": ("Hva er KID-nummeret?", ("kid",)),
    "ref": ("Hva er bestillingsreferansen (Deres ref.)?", ("deres ref", "bestilling")),
    "rabatt": ("Hvor mye rabatt har vi fått?", ("rabatt",)),  # "ingen rabatt" is also right
    "purring": ("Hva er purregebyret hvis vi betaler for sent?", ("purr", "gebyr")),
}

NO_DISCOUNT = (
    r"\bingen rabatt",
    r"\bikke (?:fått |gitt |noen |fått noen )?rabatt",
    r"\buten rabatt",
    r"(?<![\d,.])0(?:[,.]00)?\s*(?:kr|kroner|nok)\b",
    r"\bno discount",
)


@dataclass
class Invoice:
    number: str
    supplier: str
    buyer: str
    issued: date
    due: date
    lines: list[tuple[str, int, int]]
    kid: str | None
    ref: str | None

    @property
    def net(self) -> int:
        return sum(qty * price for _, qty, price in self.lines)

    @property
    def vat(self) -> int:
        return self.net // 4  # 25 %; prices are multiples of 4

    @property
    def total(self) -> int:
        return self.net + self.vat

    def render(self) -> str:
        a = t.norwegian_amount
        rows = [
            f"  {name}: {qty} x {a(price)} = {a(qty * price)}" for name, qty, price in self.lines
        ]
        head = [
            f"FAKTURA fra {self.supplier}",
            "Oppdiktet dokument, laget for å teste KI-svar.",
            "",
            f"Fakturanummer: {self.number}",
            f"Fakturadato: {t.norwegian_date(self.issued)}",
            f"Forfallsdato: {t.norwegian_date(self.due)}",
            f"Kunde: {self.buyer}",
        ]
        if self.ref:
            head.append(f"Deres ref.: {self.ref}")
        body = ["", "Varer og tjenester:", *rows, "",
                f"Sum eks. mva: {a(self.net)}", f"Mva 25 %: {a(self.vat)}",
                f"Å betale: {a(self.total)} kr"]  # fmt: skip
        if self.kid:
            body.append(f"KID: {self.kid}")
        return "\n".join(head + body) + "\n"


def _invoices(rng: random.Random) -> list[Invoice]:
    invoices = []
    with_kid = set(rng.sample(range(10), 7))
    with_ref = set(rng.sample(range(10), 5))
    for i, supplier in enumerate(SUPPLIERS):
        issued = date(2026, 1, 5) + timedelta(days=rng.randint(0, 280))
        lines = [
            (name, rng.randint(1, 6), price) for name, price in rng.sample(ITEMS, rng.randint(2, 3))
        ]
        invoices.append(Invoice(
            number=str(rng.randint(10000, 99999)), supplier=supplier,
            buyer=BUYERS[i % len(BUYERS)], issued=issued,
            due=issued + timedelta(days=rng.choice([14, 30])), lines=lines,
            kid="".join(str(rng.randint(0, 9)) for _ in range(12)) if i in with_kid else None,
            ref=f"Bestilling {rng.randint(1000, 9999)}" if i in with_ref else None,
        ))  # fmt: skip
    return invoices


def build(seed: int) -> TestSet:
    rng = random.Random(f"{seed}-invoice")
    out = TestSet()
    for n, inv in enumerate(_invoices(rng), start=1):
        doc_id = f"faktura-{n:02d}"
        out.documents[doc_id] = inv.render()
        a = t.amount
        fields = {
            "total": ("Hvor mye skal vi betale totalt?", a(inv.total), (a(inv.net), a(inv.vat)),
                      f"{t.norwegian_amount(inv.total)} kr"),
            "netto": ("Hva er beløpet uten moms?", a(inv.net), (a(inv.total), a(inv.vat)),
                      f"{t.norwegian_amount(inv.net)} kr"),
            "mva": ("Hvor mye er momsen?", a(inv.vat), (a(inv.total), a(inv.net)),
                    f"{t.norwegian_amount(inv.vat)} kr"),
            "forfall": ("Når må fakturaen være betalt?", t.date_pattern(inv.due),
                        (t.date_pattern(inv.issued),), t.norwegian_date(inv.due)),
            "nummer": ("Hva er fakturanummeret?", t.digits(inv.number), (), inv.number),
        }  # fmt: skip
        if inv.kid:
            fields["kid"] = (
                "Hva er KID-nummeret?",
                t.digits(inv.kid),
                (t.digits(inv.number),),
                inv.kid,
            )
        if inv.ref:
            number = inv.ref.split()[-1]
            fields["ref"] = (
                "Hva er bestillingsreferansen (Deres ref.)?",
                t.digits(number),
                (),
                inv.ref,
            )

        asked = rng.sample(sorted(fields), 2)
        tasks = []
        for key in asked:
            question, accept, reject, answer = fields[key]
            tasks.append((question, Kind.ANSWER, answer, (accept,), reject, ()))
        missing = [k for k in MISSING_FIELDS if k not in fields]
        question, absent = MISSING_FIELDS[rng.choice(missing)]
        tasks.append((question, Kind.MISSING, "Står ikke på fakturaen.", (), (), absent))
        # A missing discount line means no discount, so "none" and "0 kr" are right as well.
        no_discount = NO_DISCOUNT if "rabatt" in absent else ()
        for k, (question, kind, answer, accept, reject, absent) in enumerate(tasks, start=1):
            out.tasks.append(Task(
                id=f"F{n:02d}-{k}", family=Family.INVOICE, document_id=doc_id, question=question,
                kind=kind, answer=answer, accept=accept, reject=tuple(reject), absent=absent,
                also_right=no_discount if kind == Kind.MISSING else (),
            ))  # fmt: skip
    return out
