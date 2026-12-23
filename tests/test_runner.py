"""Tests for the runner: execution, error capture, serialization."""

from evalforge import check
from evalforge.case import AgentResult, Case, Step
from evalforge.judges import CheckSpec
from evalforge.runner import run, results_from_dicts, results_to_dicts


def good_agent(prompt):
    return AgentResult(output="ok output", trace=[Step(tool="t", args={}, ok=True)])


def raising_agent(prompt):
    raise ValueError("boom")


def plain_agent(prompt):
    return "plain string output"


def test_run_collects_results_in_case_order():
    cases = [
        Case(id="b", input="p2", checks=[check.no_error()]),
        Case(id="a", input="p1", checks=[check.no_error()]),
    ]
    results = run(agent=good_agent, cases=cases, max_workers=2)
    assert [r.case_id for r in results] == ["b", "a"]
    assert all(r.passed for r in results)


def test_agent_exception_is_captured():
    cases = [Case(id="x", input="p", checks=[check.no_error()])]
    results = run(agent=raising_agent, cases=cases)
    r = results[0]
    assert not r.passed
    assert "boom" in r.checks[0].detail


def test_plain_string_is_wrapped():
    cases = [Case(id="s", input="p", checks=[check.min_length(min_chars=5)])]
    results = run(agent=plain_agent, cases=cases)
    assert results[0].passed


def test_unknown_judge_fails_the_check():
    cases = [Case(id="u", input="p", checks=[CheckSpec(judge="does_not_exist")])]
    results = run(agent=good_agent, cases=cases)
    r = results[0]
    assert not r.passed
    assert "judge error" in r.checks[0].detail


def test_serialization_roundtrip():
    cases = [Case(id="r", input="p", checks=[check.no_error(), check.max_length(max_chars=100)])]
    results = run(agent=good_agent, cases=cases)
    dicts = results_to_dicts(results)
    import json
    reloaded = results_from_dicts(json.loads(json.dumps(dicts)))
    assert reloaded[0].case_id == "r"
    assert reloaded[0].passed is True
    assert len(reloaded[0].checks) == 2
    assert reloaded[0].checks[0].judge == "no_error"