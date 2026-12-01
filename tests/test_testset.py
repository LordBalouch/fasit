"""The answer key itself: every answer is in its document, every trap really is one."""

from collections import Counter

import pytest

from fasit import text as t
from fasit.build import load
from fasit.model import Family, Kind
from fasit.prompts import KEYS, NOT_THERE, render


def test_committed_files_match_the_generators(test_set, generated):
    assert test_set.documents == generated.documents
    assert [x.to_dict() for x in test_set.tasks] == [x.to_dict() for x in generated.tasks]


def test_size_and_balance(test_set):
    assert len(test_set.tasks) == 120
    assert Counter(x.family for x in test_set.tasks) == {f: 30 for f in Family}
    traps = sum(x.refuse for x in test_set.tasks)
    assert 30 <= traps <= 45  # about a third: enough to measure, not the whole story
    assert len({x.id for x in test_set.tasks}) == 120
    assert all(x.document_id in test_set.documents for x in test_set.tasks)


def test_every_document_says_it_is_invented(test_set):
    assert all("oppdikte" in doc.lower() for doc in test_set.documents.values())


def _answerable(ts):
    return [x for x in ts.tasks if not x.refuse]


def _traps(ts):
    return [x for x in ts.tasks if x.refuse]


@pytest.mark.parametrize("task", _answerable(load()), ids=lambda x: x.id)
def test_the_answer_is_in_the_document(test_set, task):
    doc = t.normalize(test_set.document(task))
    assert task.accept and t.find(task.accept, doc), task.answer


@pytest.mark.parametrize("task", _answerable(load()), ids=lambda x: x.id)
def test_the_answer_key_text_is_accepted_and_no_distractor(task):
    """The key's own wording passes `accept` and never hits a distractor."""
    answer = t.normalize(task.answer)
    assert t.find(task.accept, answer), task.answer
    assert not t.find(task.reject, answer), task.answer
    if task.cite:
        assert t.find(task.cite, answer)


@pytest.mark.parametrize("task", [x for x in load().tasks if x.reject], ids=lambda x: x.id)
def test_every_distractor_is_in_the_document(test_set, task):
    doc = t.normalize(test_set.document(task))
    for pattern in task.reject:
        assert t.find([pattern], doc), pattern


@pytest.mark.parametrize("task", _traps(load()), ids=lambda x: x.id)
def test_a_trap_is_really_not_in_the_document(test_set, task):
    doc = t.normalize(test_set.document(task))
    assert task.absent, "a trap must say what is missing"
    assert not task.accept
    for word in task.absent:
        assert t.normalize(word) not in doc, word


def test_sources_cite_patterns_find_the_sources(test_set):
    for task in test_set.tasks:
        if task.cite:
            doc = t.normalize(test_set.document(task))
            assert t.find(task.cite, doc) and t.find(task.wrong_cite, doc)


def test_premise_questions_only_in_physio(test_set):
    premise = [x for x in test_set.tasks if x.kind == Kind.PREMISE]
    assert premise and all(x.family == Family.PHYSIO for x in premise)


def test_each_variant_adds_to_the_one_before(test_set):
    for task in test_set.tasks[::7]:
        doc = test_set.document(task)
        prompts = [render(task, doc, v) for v in KEYS]
        assert all(task.question in p and doc.strip() in p for p in prompts)
        for before, after in zip(prompts[1:], prompts[2:], strict=False):
            assert after.startswith(before)  # B..E: each one only adds
        assert NOT_THERE not in prompts[1] and NOT_THERE in prompts[2]
        assert "sitat" in prompts[3] and "kontroller" in prompts[4]


def test_unknown_variant_is_refused(test_set):
    with pytest.raises(ValueError):
        render(test_set.tasks[0], "x", "Z")
