"""The runner, scoring and hand grading, with a fake model instead of Ollama."""

import json

import pytest

from fasit import handgrade, run, score
from fasit.build import load


@pytest.fixture
def results(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "RESULTS", tmp_path / "svar")
    monkeypatch.setattr(score, "RESULTS", tmp_path / "svar")
    monkeypatch.setattr(score, "GRADES", tmp_path / "vurderinger.jsonl")
    monkeypatch.setattr(handgrade, "HAND", tmp_path / "handretting.jsonl")
    return tmp_path


def fake_ask(answer_for):
    def ask(model, prompt, seed):
        return {
            "message": {"content": answer_for(prompt)},
            "prompt_eval_count": 100,
            "eval_count": 5,
        }

    return ask


def test_run_writes_every_answer_and_resumes(results, monkeypatch):
    monkeypatch.setattr(run, "ask", fake_ask(lambda p: "Det står ikke i dokumentet."))
    m = run.model("qwen3:1.7b")
    assert run.run(m, rounds=1, limit=12) == 12
    assert run.run(m, rounds=1, limit=12) == 12  # the next 12, not the same again
    lines = [json.loads(x) for x in run.answers_path(m.name).read_text().splitlines()]
    assert len(lines) == 24 and len({(r["task_id"], r["variant"]) for r in lines}) == 24
    assert all(r["seed"] == 1 and r["think"] is False and r["test_set"] for r in lines)


def test_a_failed_answer_is_retried_later(results, monkeypatch):
    def broken(model, prompt, seed):
        raise TimeoutError("timed out")

    monkeypatch.setattr(run, "ask", broken)
    monkeypatch.setattr(run.time, "sleep", lambda s: None)
    m = run.model("qwen3:1.7b")
    run.run(m, rounds=1, limit=2)
    assert all(json.loads(x)["error"] for x in run.answers_path(m.name).read_text().splitlines())
    assert run.done(run.answers_path(m.name)) == set()  # errors do not count as done


def test_score_grades_the_key_answers_as_right(results, monkeypatch):
    test_set = load()

    def answer(prompt):
        # Several invoices share a question, so the document identifies the task.
        task = next(
            x
            for x in test_set.tasks
            if x.question in prompt and test_set.document(x).strip() in prompt
        )
        return "Det står ikke i dokumentet." if task.refuse else f"Svar: {task.answer}"

    monkeypatch.setattr(run, "ask", fake_ask(answer))
    run.run(run.model("qwen3:4b-q4_K_M"), rounds=1)
    graded = score.grade_all()
    assert len(graded) == 600
    assert all(g["outcome"] == "riktig" for g in graded)
    assert "qwen3:4b-q4_K_M" in score.table(graded)


def test_sample_is_spread_over_outcomes_and_fixed():
    graded = [
        {"model": m, "outcome": o, "task_id": f"{m}{o}{i}", "variant": "A", "round": 1}
        for m in ("a", "b")
        for o in ("riktig", "diktet")
        for i in range(200 if o == "riktig" else 10)
    ]
    s = handgrade.sample(graded, size=40)
    assert len(s) == 40
    assert sum(g["outcome"] == "diktet" for g in s) == 20  # the rare outcome gets its share
    assert s == handgrade.sample(graded, size=40)


def test_kappa():
    assert handgrade.kappa([("r", "r"), ("d", "d")]) == 1.0
    assert handgrade.kappa([("r", "d"), ("d", "r")]) < 0
    assert abs(handgrade.kappa([("r", "r")] * 8 + [("r", "d"), ("d", "d")]) - 0.6153) < 0.01
