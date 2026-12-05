from app.intake.questions import (MAX_FIELDS, build_question, should_escalate,
                                  user_cannot_answer)


def test_question_groups_at_most_four_fields():
    q = build_question("r1", 1, ["start_date", "end_date", "budget_ceiling", "cost_centre",
                                 "origin"], {})
    assert len(q.fields) == MAX_FIELDS
    assert "Reply in one sentence" in q.text


def test_question_shows_defaults_it_will_apply():
    q = build_question("r1", 1, ["cabin_class"], {})
    assert q.defaults == {"cabin_class": "economy"}
    assert "cabin_class = economy" in q.text


def test_give_up_markers_escalate():
    assert user_cannot_answer("I don't know")
    assert user_cannot_answer("ask my manager")
    assert not user_cannot_answer("10 to 12 February, CC-4410")


def test_same_field_blocking_twice_escalates():
    assert should_escalate(1, "something", ["budget_ceiling"], ["budget_ceiling"])
    assert not should_escalate(1, "10-12 Feb, 2500 TND", ["budget_ceiling"], ["end_date"])
    assert should_escalate(2, None, [], [])
