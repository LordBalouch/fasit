"""The report's numbers are typed by hand, so check them against the analysis."""

from pathlib import Path

import pytest

from fasit import analysis as an
from fasit.dashboard import short

REPORT = Path(__file__).resolve().parent.parent / "docs" / "rapport.md"


def pct(x: float) -> str:
    return f"{100 * x:.0f} %"  # the dashboard's rounding, with an ordinary space


@pytest.fixture(scope="module")
def setup():
    a = an.analyse()
    if not a.graded:
        pytest.skip("no stored answers")
    return a, " ".join(REPORT.read_text(encoding="utf-8").split())  # line breaks do not matter


def test_the_invented_table(setup):
    a, report = setup
    for m in an.MODEL_NAMES:
        row = " | ".join(pct(a.invented[m][v].p) for v in an.KEYS)
        assert f"| {short(m)} | {row} |" in report, m


def test_the_right_table(setup):
    a, report = setup
    for m in an.MODEL_NAMES:
        row = " | ".join(pct(a.right[m][v].p) for v in "ACE")
        assert f"| {short(m)} | {row} |" in report, m


def test_the_headline_numbers(setup):
    a, report = setup
    naive, clear, allowed = (an.pooled(a.invented, v) for v in "ABC")
    assert f"i {pct(naive.p)} av disse tilfellene" in report
    assert f"fortsatt i {pct(clear.p)} av tilfellene" in report
    assert f"0 % ({allowed.k} av {allowed.n} svar)" in report
    lengths = an.lengths(a.records)
    assert f"median {lengths['A']['felle']:.0f} mot {lengths['A']['svar']:.0f} ord" in report
    p = an.premise(a.records)
    assert f"godtatt i {p['A']['accepted']} av {p['A']['n']} naive svar" in report
    assert f"Minst {p['A']['stated']} av dem" in report
    for m in ("qwen3:1.7b", "qwen3:4b-q4_K_M"):
        r = a.rejected[m]["C"]
        assert f"({r.k} av {r.n})" in report, m


def test_the_ai_check(setup):
    a, report = setup
    ai = an.agreement(a.graded, ai=True)
    if ai is None:
        pytest.skip("no AI check")
    k = ai["agree"].k
    assert (
        f"enige om {k} av {ai['n']} svar ({pct(ai['agree'].p)}, Cohens kappa {ai['kappa']:.2f}".replace(
            ".", ","
        )
        in report
    )
    # The report says every disagreement on dikting went one way: rules said diktet, the check did not.
    auto = {(g["model"], g["task_id"], g["variant"], g["round"]): g["outcome"] for g in a.graded}
    pairs = [(auto[key], v) for key, v in an.ai_check().items()]
    assert not [p for p in pairs if p[1] == "diktet" and p[0] != "diktet"]
