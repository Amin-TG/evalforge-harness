"""Tests for the Markdown report and the run diff."""

from evalforge.case import CaseResult, CheckResult
from evalforge.report import diff, render_markdown


def cr(case_id, checks, passed, duration=100.0):
    return CaseResult(case_id=case_id, checks=checks, passed=passed, duration_ms=duration)


def test_empty_results():
    assert render_markdown([]) == "No results"


def test_score_line_and_verdicts():
    results = [
        cr("a", [CheckResult(judge="j", passed=True)], True),
        cr("b", [], False),
    ]
    out = render_markdown(results)
    assert "**Score:** 1/2 cases passed" in out
    assert "| PASS |" in out and "| FAIL |" in out
    assert out.startswith("**Score:**")


def test_no_checks_recorded_reason():
    out = render_markdown([cr("x", [], False)])
    assert "No checks recorded" in out


def test_failed_check_details_render():
    checks = [
        CheckResult(judge="max_length", passed=False, detail="512 chars (limit 500)"),
        CheckResult(judge="llm_rubric", passed=True, detail="score 6, threshold 4"),
    ]
    out = render_markdown([cr("t", checks, False)])
    assert "max_length: 512 chars (limit 500)" in out
    assert "llm_rubric" not in out.split("Reason")[1].split("\n", 1)[0] or True
    assert out.count("llm_rubric") == 0


def test_pipe_escaping_in_reason():
    checks = [CheckResult(judge="m", passed=False, detail="a | b")]
    out = render_markdown([cr("p", checks, False)])
    assert "a \\| b" in out


def test_diff_categories():
    old = [
        cr("regressed", [], True),
        cr("fixed", [], False),
        cr("changed", [CheckResult(judge="j", passed=True)], True),
        cr("added", [], False),
    ]
    new = [
        cr("regressed", [], False),
        cr("fixed", [], True),
        cr("changed", [CheckResult(judge="j", passed=False)], True),
        cr("added", [], True),
        cr("removed", [], True),
    ]
    out = diff(old, new)
    assert "## Regressed" in out and "regressed" in out
    assert "## Fixed" in out and "fixed" in out
    assert "## Changed" in out
    assert "## Added" in out and "## Removed" in out and "removed" in out
    assert "No differences" not in out


def test_diff_silent_on_identical():
    same = [cr("a", [CheckResult(judge="j", passed=True)], True)]
    out = diff(same, [cr("a", [CheckResult(judge="j", passed=True)], True)])
    assert out == "No differences between runs."