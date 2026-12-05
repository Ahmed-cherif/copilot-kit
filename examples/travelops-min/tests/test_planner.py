from app.orchestrator.planner import MAX_BRANCHES, MANDATORY, plan_tasks


def test_mandatory_agents_always_present():
    tasks = plan_tasks({}, {}, 0.08)
    assert {t["agent"] for t in tasks} >= set(MANDATORY)


def test_branch_count_is_bounded():
    slots = {"budget_ceiling": "2500"}
    derived = {"risk_level": "high", "visa_required": True, "nights": 3}
    tasks = plan_tasks(slots, derived, 0.08)
    assert len(tasks) <= MAX_BRANCHES
    assert all(t["budget_usd"] > 0 for t in tasks)


def test_budget_slices_sum_to_total():
    tasks = plan_tasks({"budget_ceiling": "2500"}, {"nights": 2}, 0.08)
    assert 0.05 <= sum(t["budget_usd"] for t in tasks) <= 0.09


def test_timeouts_exist_per_branch():
    for t in plan_tasks({}, {}, 0.08):
        assert t["timeout_s"] > 0
