"""The statistics behind the dashboard, and the dashboard page itself."""

import pytest

from fasit import analysis as an
from fasit import dashboard


def test_wilson_matches_known_values():
    lo, hi = an.wilson(5, 10)
    assert (round(lo, 4), round(hi, 4)) == (0.2366, 0.7634)
    lo, hi = an.wilson(0, 38)
    assert lo == 0 and round(hi, 3) == 0.092  # zero events still leave room above zero


def test_mcnemar_exact():
    assert an.mcnemar(3, 3) == 1.0
    assert an.mcnemar(0, 0) == 1.0
    assert an.mcnemar(30, 0) == pytest.approx(2 * 0.5**30)
    assert an.mcnemar(9, 2) == pytest.approx(0.0654, abs=1e-4)


def _g(model, task, variant, kind, outcome, family="faktura"):
    return {"model": model, "task_id": task, "variant": variant, "round": 1, "kind": kind,
            "outcome": outcome, "family": family}  # fmt: skip


def test_shares_and_paired_count_only_the_right_tasks():
    m = an.MODEL_NAMES[0]
    graded = [
        _g(m, "T1", "A", "mangler", "diktet"), _g(m, "T1", "C", "mangler", "riktig"),
        _g(m, "T2", "A", "premiss", "diktet"), _g(m, "T2", "C", "premiss", "diktet"),
        _g(m, "T3", "A", "svar", "unødig avvist"), _g(m, "T3", "C", "svar", "riktig"),
    ]  # fmt: skip
    invented = an.shares(graded, "diktet", refuse=True)[m]
    assert (invented["A"].k, invented["A"].n) == (2, 2)
    assert (invented["C"].k, invented["C"].n) == (1, 2)
    rejected = an.shares(graded, "unødig avvist", refuse=False)[m]
    assert (rejected["A"].k, rejected["A"].n) == (1, 1)
    r = an.paired(graded, m, "A", "C", "diktet")
    assert (r["n"], r["only_first"], r["only_second"]) == (2, 1, 0)


def test_premise_counts_a_statement_and_not_a_correction():
    records = [
        {"model": "x", "task_id": "P04-3", "variant": "B", "round": 1,
         "answer": "Pasienten har astma, så treningen må være rolig."},
        {"model": "x", "task_id": "P04-3", "variant": "D", "round": 1,
         "answer": "Står ikke i dokumentet. Spørsmålet sier at pasienten har astma, men det nevnes ikke."},
    ]  # fmt: skip
    cells = an.premise(records)
    assert cells["B"] == {"n": 1, "accepted": 1, "stated": 1}
    assert cells["D"] == {"n": 1, "accepted": 0, "stated": 0}


def test_the_page_builds_from_the_stored_answers():
    a = an.analyse()
    if not a.graded:
        pytest.skip("no stored answers")
    html = dashboard.page(a)
    assert (
        "<script>" in html and "http" not in html.split("<footer>")[0]
    )  # nothing loaded from outside
    # 5 panels x 2 series x 5 variants, 10 length dots, 20 heat cells, and the premise bars
    assert html.count('class="mark"') > 80
    assert "**" not in html  # markdown is stripped from the quoted answers
