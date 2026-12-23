"""LLM-as-judge configuration for evalforge.

The `llm_rubric` judge needs a grader: a callable that receives the
agent's output and the rubric criteria, and returns a (score,
explanation) pair on a 0-5 scale. evalforge ships no SDK dependency;
you plug in any grader:

    import evalforge.llm_judge as llm_judge

    def my_grader(output: str, criteria: str) -> tuple[float, str]:
        response = my_llm_client.chat(
            f"Score 0-5. Criteria: {criteria}\n\nOutput: {output}"
        )
        return response.score, response.reasoning

    llm_judge.set_grader(my_grader)

or, from the command line:

    evalforge run my_cases --agent my_agent:run --grader my_graders:grade
"""

from __future__ import annotations

import importlib
from typing import Callable

# A Grader maps (output, criteria) -> (score in 0-5, explanation).
Grader = Callable[[str, str], tuple[float, str]]

_active_grader: Grader | None = None


def set_grader(fn: Grader) -> None:
    """Register the grader used by the `llm_rubric` judge."""
    global _active_grader
    _active_grader = fn


def get_grader() -> Grader | None:
    """Return the currently registered grader, or None."""
    return _active_grader


def grader_from_spec(spec: str) -> Grader:
    """Resolve a `module:function` string into a grader callable."""
    module_name, _, attr = spec.partition(":")
    module = importlib.import_module(module_name)
    fn = getattr(module, attr) if attr else module
    if not callable(fn):
        raise TypeError(f"grader spec {spec!r} did not resolve to a callable")
    return fn


def configure(spec: str) -> None:
    """Resolve and register a grader from a `module:function` spec."""
    set_grader(grader_from_spec(spec))


def judge_with_llm(output: str, criteria: str) -> tuple[float, str]:
    """Ask the active grader to score `output` against `criteria`."""
    if _active_grader is None:
        raise RuntimeError(
            "no grader configured for llm_rubric; "
            "call evalforge.llm_judge.set_grader(fn) "
            "or pass --grader module:function to the CLI"
        )
    score, explanation = _active_grader(output, criteria)
    return float(score), str(explanation)
