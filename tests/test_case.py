"""Tests for evalforge.case: registration and data model."""

import pytest

from evalforge import case, build_cases, get_registered_ids
from evalforge.case import AgentResult, Case, CaseResult, CheckResult, Step


def test_case_decorator_registers_a_case():
    @case(id="ut-register", description="d")
    def c():
        return dict(input="hello", checks=[])

    assert "ut-register" in get_registered_ids()
    built = [x for x in build_cases() if x.id == "ut-register"]
    assert len(built) == 1
    assert built[0].input == "hello"
    assert built[0].description == "d"


def test_duplicate_case_id_raises():
    @case(id="ut-dup")
    def a():
        return dict(input="x")

    with pytest.raises(ValueError):

        @case(id="ut-dup")
        def b():
            return dict(input="y")


def test_case_defaults():
    @case(id="ut-defaults")
    def c():
        return dict(input="only input")

    built = [x for x in build_cases() if x.id == "ut-defaults"][0]
    assert built.checks == []
    assert built.description == ""


def test_dataclass_defaults():
    r = AgentResult(output="out")
    assert r.trace == [] and r.error is None
    s = Step(tool="t")
    assert s.ok is True and s.args == {}
    cr = CheckResult(judge="j", passed=True)
    assert cr.detail == ""
    c = Case(id="i", input="in")
    assert c.checks == []