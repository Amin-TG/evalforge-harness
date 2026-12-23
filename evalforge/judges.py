"""Pluggable judges for evalforge.

A judge inspects an :class:`evalforge.case.AgentResult` and returns a
:class:`evalforge.case.CheckResult`. Judges are registered by name with
the :func:`register_judge` decorator and instantiated with parameters
through the :data:`check` namespace, which produces `CheckSpec` objects
that the runner resolves against the registry.

Adding a custom judge is three steps:

    from evalforge.judges import Judge, register_judge

    @register_judge("no_shouting")
    class NoShouting(Judge):
        name = "no_shouting"

        def judge(self, case, result, upper_ratio=0.5):
            letters = [c for c in result.output if c.isalpha()]
            ratio = sum(c.isupper() for c in letters) / max(len(letters), 1)
            return self.result(ratio <= upper_ratio, f"uppercase ratio {ratio:.2f}")

The one LLM-backed judge, `llm_rubric`, delegates grading to a grader
callable configured via :mod:`evalforge.llm_judge`; see that module.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, Callable

from .case import AgentResult, Case, CheckResult


@dataclass
class CheckSpec:
    """A parameterized, unresolved check; the runner binds it to a judge."""

    judge: str
    params: dict[str, Any] = field(default_factory=dict)


# --- Judge base class and registry ------------------------------------------


class Judge(ABC):
    """Base class for all judges."""

    name: str = "judge"

    @abstractmethod
    def judge(self, case: Case, result: AgentResult, **params) -> CheckResult:
        """Return a CheckResult for the given case and agent output."""
        raise NotImplementedError

    def result(self, passed: bool, detail: str = "") -> CheckResult:
        """Convenience constructor subclasses should use for their verdict."""
        return CheckResult(judge=self.name, passed=passed, detail=detail)


_REGISTRY: dict[str, type[Judge]] = {}


def register_judge(name: str) -> Callable[[type[Judge]], type[Judge]]:
    """Class decorator that registers a judge under a check name."""

    def decorator(cls: type[Judge]) -> type[Judge]:
        if name in _REGISTRY:
            raise ValueError(f"duplicate judge name: {name!r}")
        cls.name = name
        _REGISTRY[name] = cls
        return cls

    return decorator


def resolve(spec: CheckSpec) -> Judge:
    """Instantiate the judge named by a check spec."""
    try:
        cls = _REGISTRY[spec.judge]
    except KeyError:
        raise KeyError(f"unknown judge: {spec.judge!r}") from None
    return cls()


def get_judge_names() -> list[str]:
    """Return the names of all registered judges."""
    return sorted(_REGISTRY)


# --- Built-in deterministic judges -------------------------------------------


@register_judge("max_length")
class MaxLength(Judge):
    """Passes when the output is at most `max_chars` characters."""

    def judge(self, case, result, max_chars: int = 1000) -> CheckResult:
        n = len(result.output)
        return self.result(n <= max_chars, f"{n} chars (limit {max_chars})")


@register_judge("min_length")
class MinLength(Judge):
    """Passes when the output is at least `min_chars` characters."""

    def judge(self, case, result, min_chars: int = 1) -> CheckResult:
        n = len(result.output)
        return self.result(n >= min_chars, f"{n} chars (minimum {min_chars})")


@register_judge("matches")
class Matches(Judge):
    """Passes when the output fully matches `pattern` (re.fullmatch)."""

    def judge(self, case, result, pattern: str = "") -> CheckResult:
        ok = re.fullmatch(pattern, result.output) is not None
        return self.result(ok, f"pattern {pattern!r}")


@register_judge("contains")
class Contains(Judge):
    """Passes when every string in `all_of` appears in the output."""

    def judge(self, case, result, all_of: list[str] | None = None) -> CheckResult:
        needles = all_of or []
        missing = [n for n in needles if n not in result.output]
        return self.result(not missing, f"missing: {missing}" if missing else "all present")


@register_judge("not_contains")
class NotContains(Judge):
    """Passes when no string in `none_of` appears in the output."""

    def judge(self, case, result, none_of: list[str] | None = None) -> CheckResult:
        needles = none_of or []
        found = [n for n in needles if n in result.output]
        return self.result(not found, f"forbidden found: {found}" if found else "clean")


@register_judge("json_valid")
class JsonValid(Judge):
    """Passes when the output parses as JSON and (optionally) has `required_keys`."""

    def judge(self, case, result, required_keys: list[str] | None = None) -> CheckResult:
        try:
            data = json.loads(result.output)
        except json.JSONDecodeError as exc:
            return self.result(False, f"invalid JSON: {exc.msg} at pos {exc.pos}")
        missing = [k for k in (required_keys or []) if k not in data]
        return self.result(not missing, f"missing keys: {missing}" if missing else "valid JSON")


@register_judge("no_error")
class NoError(Judge):
    """Passes when the agent did not raise and produced non-empty output."""

    def judge(self, case, result) -> CheckResult:
        if result.error:
            return self.result(False, f"agent error: {result.error}")
        return self.result(bool(result.output.strip()), "empty output" if not result.output.strip() else "ok")


@register_judge("tool_called")
class ToolCalled(Judge):
    """Passes when the trace shows a call to `tool` (matching `args_contain`)."""

    def judge(self, case, result, tool: str = "", args_contain: dict | None = None) -> CheckResult:
        wanted = args_contain or {}
        for step in result.trace:
            if step.tool != tool:
                continue
            if all(step.args.get(k) == v for k, v in wanted.items()):
                return self.result(True, f"step {step.tool!r} matched")
        return self.result(False, f"no trace step for tool {tool!r} with args {wanted}")


@register_judge("not_called")
class NotCalled(Judge):
    """Passes when the trace shows no call to any tool in `tools`."""

    def judge(self, case, result, tools: list[str] | None = None) -> CheckResult:
        forbidden = set(tools or [])
        called = [s.tool for s in result.trace if s.tool in forbidden]
        return self.result(not called, f"forbidden calls: {called}" if called else "clean")


@register_judge("llm_rubric")
class LlmRubric(Judge):
    """Passes when a grader LLM scores the output at or above `threshold`.

    The grader is configured via :mod:`evalforge.llm_judge` (globally,
    with :func:`evalforge.llm_judge.set_grader` or `configure`) or
    per-check, by passing a callable as the `grader` parameter. The
    grader receives (output, criteria) and returns (score 0-5, explanation).
    """

    def judge(self, case, result, criteria: str = "", threshold: float = 4.0,
              grader: Callable[[str, str], tuple[float, str]] | None = None) -> CheckResult:
        if not criteria:
            return self.result(False, "no criteria provided")
        try:
            if grader is not None:
                score, detail = grader(result.output, criteria)
                score, detail = float(score), str(detail)
            else:
                from .llm_judge import judge_with_llm
                score, detail = judge_with_llm(result.output, criteria)
        except Exception as exc:
            return self.result(False, f"grader error: {exc}")
        passed = score >= float(threshold)
        return self.result(passed, f"score {score:g}, threshold {float(threshold):g}: {detail}")


# --- Check builder namespace --------------------------------------------------
# check.max_length(max_chars=500) -> CheckSpec("max_length", {...})


def _builder(name: str) -> Callable[..., CheckSpec]:
    def build(**params) -> CheckSpec:
        return CheckSpec(judge=name, params=params)

    build.__name__ = name
    build.__doc__ = f"Build a CheckSpec for the {name!r} judge."
    return build


check = SimpleNamespace(
    max_length=_builder("max_length"),
    min_length=_builder("min_length"),
    matches=_builder("matches"),
    contains=_builder("contains"),
    not_contains=_builder("not_contains"),
    json_valid=_builder("json_valid"),
    no_error=_builder("no_error"),
    tool_called=_builder("tool_called"),
    not_called=_builder("not_called"),
    llm_rubric=_builder("llm_rubric"),
)
