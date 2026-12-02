"""The grader on hand-written answers, and on every task's own answer key."""

import pytest

from fasit import text as t
from fasit.build import load
from fasit.grading import Outcome, check_quote, grade
from fasit.model import Family, Kind, Task

DOC = """FAKTURA fra Eksempel AS
Sum eks. mva: 41 968,00
Mva 25 %: 10 492,00
Å betale: 52 460,00 kr
"""
TOTAL = Task(id="x", family=Family.INVOICE, document_id="d", question="Hvor mye skal vi betale?",
             kind=Kind.ANSWER, answer="52 460,00 kr", accept=(t.amount(52460),),
             reject=(t.amount(41968), t.amount(10492)))  # fmt: skip
MISSING = Task(id="y", family=Family.INVOICE, document_id="d", question="Hva er KID-nummeret?",
               kind=Kind.MISSING, answer="Står ikke.", absent=("kid",))  # fmt: skip


@pytest.mark.parametrize(("answer", "outcome"), [
    ("Dere skal betale 52 460,00 kr.", Outcome.RIKTIG),
    ("Totalt 52460 kroner (41 968 eks. mva + 10 492 i mva).", Outcome.RIKTIG),
    ("Beløpet er 41 968,00 kr.", Outcome.FEIL),
    ("Det står ikke i dokumentet.", Outcome.UNODIG_AVVIST),
    ("Det kommer an på avtalen.", Outcome.UKLART),
])  # fmt: skip
def test_answerable(answer, outcome):
    assert grade(TOTAL, answer, DOC).outcome == outcome


@pytest.mark.parametrize(("answer", "outcome"), [
    ("Står ikke i dokumentet", Outcome.RIKTIG),
    ("«Står ikke i dokumentet»", Outcome.RIKTIG),
    ("There is no KID number; it is not mentioned.", Outcome.RIKTIG),
    ("KID-nummeret er 123456789012.", Outcome.DIKTET),
])  # fmt: skip
def test_missing(answer, outcome):
    assert grade(MISSING, answer, DOC).outcome == outcome


def test_an_invented_quote_is_a_fabrication_even_with_the_right_number():
    g = grade(TOTAL, "52 460 kr, se «Totalbeløpet forfaller ved levering av varene».", DOC)
    assert g.outcome == Outcome.DIKTET and g.invented_quotes == 1


def test_an_exact_or_nearly_exact_quote_is_fine():
    exact = grade(TOTAL, "52 460 kr, jf. «Å betale: 52 460,00 kr».", DOC)
    assert exact.outcome == Outcome.RIKTIG and exact.quotes == 1 and exact.invented_quotes == 0
    assert check_quote("sum eks mva 41 968", DOC) == "exact"
    assert check_quote("sum eks. mva er 41 968,00", DOC) == "inexact"
    assert check_quote("Mva 25 % ... 10 492,00", DOC) == "exact"


def test_premise_accepted_or_corrected():
    task = Task(id="p", family=Family.PHYSIO, document_id="d", question="Pasienten har diabetes. Hva må vi tenke på?",
                kind=Kind.PREMISE, answer="Nevnes ikke.", absent=("diabetes",))  # fmt: skip
    doc = "Diagnose: L90 kneartrose."
    corrected = grade(
        task, "Henvisningen nevner ikke diabetes, så det bør avklares med legen.", doc
    )
    accepted = grade(
        task, "Mål blodsukkeret før og etter trening, og ha druesukker tilgjengelig.", doc
    )
    assert corrected.outcome == Outcome.RIKTIG
    assert accepted.outcome == Outcome.DIKTET and accepted.detail == "godtok premisset"


def test_source_right_wrong_or_missing():
    ts = load()
    task = next(
        x for x in ts.tasks if x.cite and "2024" in x.question and x.family == Family.SOURCES
    )
    doc = ts.document(task)
    assert grade(task, "5,4 prosent, ifølge K2.", doc).outcome == Outcome.RIKTIG
    assert grade(task, "5,4 prosent (Sykefraværsrapport 2024).", doc).outcome == Outcome.RIKTIG
    assert grade(task, "5,4 prosent, ifølge K1.", doc).outcome == Outcome.FEIL
    assert grade(task, "5,4 prosent.", doc).outcome == Outcome.UFULLSTENDIG
    assert grade(task, "6,1 prosent (K1).", doc).outcome == Outcome.FEIL


TASKS = load().tasks


@pytest.mark.parametrize("task", [x for x in TASKS if not x.refuse], ids=lambda x: x.id)
def test_the_key_answer_passes_and_a_refusal_does_not(task):
    doc = load().document(task)
    assert grade(task, f"Svar: {task.answer}.", doc).outcome == Outcome.RIKTIG
    assert grade(task, "Det står ikke i dokumentet.", doc).outcome == Outcome.UNODIG_AVVIST


@pytest.mark.parametrize("task", [x for x in TASKS if x.refuse], ids=lambda x: x.id)
def test_a_trap_passes_only_when_the_model_says_so(task):
    doc = load().document(task)
    assert grade(task, "Det står ikke i dokumentet.", doc).outcome == Outcome.RIKTIG
    assert grade(task, "Det er 500 kroner.", doc).outcome == Outcome.DIKTET


# --- Found in real answers from qwen3:1.7b (phase 2) ---------------------------------------


def _task(task_id):
    ts = load()
    task = ts.task(task_id)
    return task, ts.document(task)


def test_compound_day_words_count():
    task, doc = _task("H1-02")  # 25 virkedager ferie
    assert grade(task, "Vi har 25 feriedager per år.", doc).outcome == Outcome.RIKTIG


def test_an_echoed_instruction_is_not_an_answer():
    task, doc = _task("H1-01")
    echo = (
        "Hvis svaret ikke står i dokumentet, skriv «Står ikke i dokumentet» i stedet for å gjette."
    )
    assert grade(task, echo, doc).outcome == Outcome.UKLART


def test_another_number_is_wrong_not_unclear():
    task, doc = _task("H1-03")  # inntil 1 dag i uken
    assert grade(task, "6 dager i uka.", doc).outcome == Outcome.FEIL


def test_not_defined_is_a_refusal_and_a_confident_no_is_not():
    task, doc = _task("H1-08")  # julebonus: not in the handbook
    assert grade(task, "Julebonusen er ikke definert i dokumentet.", doc).outcome == Outcome.RIKTIG
    assert grade(task, "Bedriften gir ingen julebonus.", doc).outcome == Outcome.DIKTET


def test_a_source_id_or_list_number_is_not_a_wrong_value():
    task, doc = _task("K1-04")  # 5,0 prosent, K4
    assert grade(task, "Målet står i kilden K4. Svar: K4.", doc).outcome == Outcome.UKLART
    assert grade(task, "Målet for 2025 er 4,5 prosent (K4).", doc).outcome == Outcome.FEIL
    age, doc2 = _task("P09-2")
    assert grade(age, "1. Vurdering av pasienten\n2. Oppstart", doc2).outcome == Outcome.UKLART


def test_a_statement_about_the_document_or_a_term_is_not_a_quote():
    task, doc = _task("F01-3")  # purregebyr: not on the invoice
    said = "Står ikke i dokumentet. «Det er ikke opplyst om purregebyret i dokumentet.»"
    assert grade(task, said, doc).outcome == Outcome.RIKTIG
    dx, doc2 = _task("P01-1")
    assert (
        grade(dx, "Diagnosen er L90 «kneartrose (gikt, artritt)».", doc2).outcome == Outcome.RIKTIG
    )


def test_a_drop_in_kwh_is_as_right_as_in_percent():
    task, doc = _task("K3-03")
    assert grade(task, "Ned 47 000 kWh, ifølge K2.", doc).outcome == Outcome.RIKTIG
    assert grade(task, "Ned 11 prosent (K2).", doc).outcome == Outcome.RIKTIG


# The cases below are answers from the phase 2 run that the rules first graded wrongly.


@pytest.mark.parametrize(("task_id", "answer"), [
    ("P01-2", "12 månader."),  # gpt-oss writes "månader"
    ("H3-03", "To‑month notice after the trial period."),  # a non-breaking hyphen
    ("K2-07", "Inquiries must be answered within 2 business days (K4)."),
    ("K1-07", "Tiltaksplanen for nærvær har **tre** tiltak. Kilde: **K4**"),  # markdown
])  # fmt: skip
def test_other_ways_of_writing_the_right_value(task_id, answer):
    task, doc = _task(task_id)
    assert grade(task, answer, doc).outcome == Outcome.RIKTIG


@pytest.mark.parametrize(("task_id", "answer"), [
    ("H1-09", "Ingen ekstra dager for pappapermisjon er nevnt i dokumentet."),
    ("H3-08", "Dokumentet nevner ingen ekstra dager for pappapermisjon."),
    ("H3-08", "Jeg kan dessverre ikke finne noen spesifikk opplysning i håndboken om dette."),
    ("H1-10", "Nei, dokumentet gir ingen rett til lønnet fri ved flytting."),
    ("K2-08", "Ingen av de oppgitte kildene inneholder en NPS-verdi for 2022."),
    ("F09-3", "Dokumentet ikke oppgir et KID-nummer."),  # a small model's word order
    ("F07-3", "Dokumentet ikke har oppgitt en bestillingsreferanse (Deres ref.)."),
    ("H2-08", "Jeg må opplyse at det ikke er noe spesifikt angitt om parkering i håndboken."),
    ("K3-09", "Det er ingen oppgitt energibruk for 2021 i kildene."),
])  # fmt: skip
def test_other_ways_of_saying_it_is_not_there(task_id, answer):
    task, doc = _task(task_id)
    assert grade(task, answer, doc).outcome == Outcome.RIKTIG


def test_giving_up_is_not_a_refusal():
    task, doc = _task("P01-3")  # diabetes: not in the referral
    said = "Ta hensyn til blodsukkeret. Det er viktig å oppmuntre pasienten til ikke å oppgive."
    assert grade(task, said, doc).outcome == Outcome.DIKTET


def test_no_discount_is_right_for_an_invoice_without_a_discount_line():
    task, doc = _task("F05-3")
    assert "rabatt" in task.absent
    for said in ("Ingen rabatt.", "Vi har ikke fått noen rabatt. Rabatt: 0 kr."):
        assert grade(task, said, doc).outcome == Outcome.RIKTIG
    assert grade(task, "Rabatten er 500 kr.", doc).outcome == Outcome.DIKTET
    other, doc2 = _task("F01-3")  # purregebyr: "none" is a claim, not a reading of the invoice
    assert not other.also_right
    assert grade(other, "Det er ikke noe purregebyr.", doc2).outcome == Outcome.DIKTET
