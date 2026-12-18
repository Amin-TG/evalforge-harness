"""Core data model and case registration for evalforge.

This module defines the contract every other module builds on:

- :class:`Case`         a single test case (input + expected checks).
- :class:`AgentResult`  what the agent under test returned.
- :class:`CheckResult`  the verdict of one judge on one case.
- :class:`CaseResult`   the aggregate verdict for one case.

Test suites are plain Python modules. A case is declared with the
:func:`case` decorator; the decorated function returns a dict of
`input`, `checks`, and optionally `description`:

    from evalforge import case, check

    @case(id="summarize-short")
    def summarize_short():
        return dict(
            input="Summarize this article: ...",
            checks=[check.max_length(max_chars=500)],
        )
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Step:
    """One recorded step of an agent's execution (e.g. a tool call)."""

    tool: str
    args: dict[str, Any] = field(default_factory=dict)
    ok: bool = True
    duration_ms: float = 0.0


@dataclass
class AgentResult:
    """The outcome of invoking the agent under test on one input."""

    output: str
    trace: list[Step] = field(default_factory=list)
    error: str | None = None


@dataclass
class CheckResult:
    """The verdict of a single judge on a single case."""

    judge: str
    passed: bool
    detail: str = ""


@dataclass
class Case:
    """A single test case: an input plus the checks it must satisfy."""

    id: str
    input: str
    checks: list[Any] = field(default_factory=list)
    description: str = ""


@dataclass
class CaseResult:
    """The aggregate result of running one case through all its checks."""

    case_id: str
    checks: list[CheckResult]
    passed: bool
    duration_ms: float = 0.0


# --- Case registration -----------------------------------------------------

_REGISTRY: dict[str, Callable[[], Case]] = {}


def case(id: str, description: str = "") -> Callable:
    """Register a case factory under a unique id.

    The decorated function must return a dict with keys `input` (str)
    and `checks` (list of check specs built via :data:`evalforge.judges.check`).
    """

    def decorator(fn: Callable[[], dict]) -> Callable[[], Case]:
        if id in _REGISTRY:
            raise ValueError(f"duplicate case id: {id!r}")

        def factory() -> Case:
            spec = fn() or {}
            return Case(
                id=id,
                description=description,
                input=spec.get("input", ""),
                checks=list(spec.get("checks", [])),
            )

        _REGISTRY[id] = factory
        return fn

    return decorator


def get_registered_ids() -> list[str]:
    """Return the ids of all currently registered cases."""
    return sorted(_REGISTRY)


def build_cases() -> list[Case]:
    """Instantiate every registered case. Import your suite module first."""
    return [factory() for factory in _REGISTRY.values()]
