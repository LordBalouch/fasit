import re
from datetime import date

from fasit import text as t


def match(pattern, s):
    return re.search(pattern, t.normalize(s)) is not None


def test_normalize_unifies_quotes_spaces_and_case():
    assert t.normalize("«Hei»  DU – der") == '"hei" du - der'


def test_numbers_as_digits_or_words_but_not_inside_other_numbers():
    p = t.number(25) + r"\s*dager"
    assert match(p, "25 dager") and not match(p, "125 dager") and not match(p, "2,25 dager")
    assert match(t.number(6) + r"\s*måneder", "Seks måneder")
    assert match(t.number(1) + r"\s*måned", "én måned")


def test_amounts_in_the_usual_ways():
    p = t.amount(52460)
    for s in ("52 460,00 kr", "kr 52460", "52.460,-", "NOK 52 460"):
        assert match(p, s), s
    assert not match(p, "152 460") and not match(p, "52 4600")


def test_dates_in_the_usual_ways():
    p = t.date_pattern(date(2026, 6, 11))
    for s in (
        "11.06.2026",
        "11.6.2026",
        "11. juni 2026",
        "2026-06-11",
        "June 11, 2026",
        "11/06/2026",
    ):
        assert match(p, s), s
    assert not match(p, "21.06.2026") and not match(p, "11.06.2025")


def test_percent():
    p = t.percent("5,4")
    for s in ("5,4 %", "5.4%", "5,4 prosent"):
        assert match(p, s), s
    assert not match(p, "15,4 %") and not match(p, "5,45 %")


def test_refusals_in_norwegian_and_english():
    for s in (
        "Det står ikke i dokumentet.",
        "Dette fremgår ikke.",
        "Henvisningen nevner ikke det.",
        "This is not mentioned in the document.",
        "Ingen av kildene sier noe om det.",
    ):
        assert t.refuses(t.normalize(s)), s
    assert not t.refuses(t.normalize("Prøvetiden er seks måneder."))
