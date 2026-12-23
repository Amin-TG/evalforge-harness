"""Tests for the built-in judges, including llm_rubric with a fake grader."""

import pytest

import evalforge.llm_judge as llm_judge
from evalforge.case import AgentResult, Case, CheckResult
from evalforge.judges import (
    check,
    get_judge_names,
    resolve,
)
from evalforge.runner import _run_case


def make_case(checks):
    return Case(id="c", input="in", checks=checks)


def run_judge(spec, output, trace=None, error=None):
    result = AgentResult(output=output, trace=trace or [], error=error)
    judge = resolve(spec)
    return judge.judge(make_case([spec]), result, **spec.params)


def test_registry_contains_builtins():
    names = get_judge_names()
    for expected in ["max_length", "min_length", "matches", "contains",
                     "not_contains", "json_valid", "no_error",
                     "tool_called", "not_called", "llm_rubric"]:
        assert expected in names


def test_max_length():
    assert run_judge(check.max_length(max_chars=5), "abcde").passed
    assert not run_judge(check.max_length(max_chars=5), "abcdef").passed


def test_min_length():
    assert run_judge(check.min_length(min_chars=3), "abcd").passed
    assert not run_judge(check.min_length(min_chars=3), "ab").passed


def test_matches():
    assert run_judge(check.matches(pattern=r"\d+"), "123").passed
    assert not run_judge(check.matches(pattern=r"\d+"), "12a").passed


def test_contains_and_not_contains():
    assert run_judge(check.contains(all_of=["a", "b"]), "a-b").passed
    assert not run_judge(check.contains(all_of=["z"]), "a-b").passed
    assert run_judge(check.not_contains(none_of=["bad"]), "good").passed
    assert not run_judge(check.not_contains(none_of=["bad"]), "a bad word").passed


def test_json_valid():
    ok = run_judge(check.json_valid(required_keys=["a"]), '{"a": 1}')
    assert ok.passed
    missing = run_judge(check.json_valid(required_keys=["b"]), '{"a": 1}')
    assert not missing.passed
    bad = run_judge(check.json_valid(), "not json")
    assert not bad.passed and "invalid JSON" in bad.detail


def test_no_error():
    assert run_judge(check.no_error(), "out").passed
    assert not run_judge(check.no_error(), "", error="ValueError: boom").passed
    assert not run_judge(check.no_error(), "   ").passed


def test_tool_called_and_not_called():
    trace = lambda: None  # placeholder replaced below

def _trace():
    from evalforge.case import Step
    return [Step(tool="calculator", args={"expression": "1+1"}, ok=True)]

def test_tool_called_positive():
    assert run_judge(check.tool_called(tool="calculator"), "2", trace=_trace()).passed

def test_tool_called_with_args():
    spec = check.tool_called(tool="calculator", args_contain={"expression": "1+1"})
    assert run_judge(spec, "2", trace=_trace()).passed
    spec2 = check.tool_called(tool="calculator", args_contain={"expression": "2+2"})
    assert not run_judge(spec2, "2", trace=_trace()).passed

def test_tool_called_negative():
    assert not run_judge(check.tool_called(tool="search"), "2", trace=_trace()).passed

def test_not_called():
    assert run_judge(check.not_called(tools=["delete_file"]), "2", trace=_trace()).passed
    assert not run_judge(check.not_called(tools=["calculator"]), "2", trace=_trace()).passed


def fake_grader(output, criteria):
    return 4.5, "looks good"

def low_grader(output, criteria):
    return 2.0, "weak"

def broken_grader(output, criteria):
    raise RuntimeError("grader down")


def test_llm_rubric_with_grader_param():
    r = run_judge(check.llm_rubric(criteria="good", threshold=4, grader=fake_grader), "text")
    assert r.passed and "4.5" in r.detail
    r2 = run_judge(check.llm_rubric(criteria="good", threshold=4, grader=low_grader), "text")
    assert not r2.passed and "2" in r2.detail


def test_llm_rubric_no_criteria_fails():
    r = run_judge(check.llm_rubric(grader=fake_grader), "text")
    assert not r.passed


def test_llm_rubric_without_grader_fails_cleanly():
    llm_judge.set_grader(None)
    try:
        r = run_judge(check.llm_rubric(criteria="good"), "text")
        assert not r.passed
        assert "grader error" in r.detail and "no grader configured" in r.detail
    finally:
        llm_judge.set_grader(None)


def test_llm_rubric_global_grader():
    llm_judge.set_grader(fake_grader)
    try:
        r = run_judge(check.llm_rubric(criteria="good"), "text")
        assert r.passed
    finally:
        llm_judge.set_grader(None)


def test_llm_rubric_grader_error_is_data():
    r = run_judge(check.llm_rubric(criteria="good", grader=broken_grader), "text")
    assert not r.passed and "grader down" in r.detail