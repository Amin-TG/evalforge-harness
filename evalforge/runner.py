"""Execution engine for evalforge.

Loads registered cases, invokes the agent under test, applies every
check via the judge registry, and produces :class:`CaseResult` objects
for :mod:`evalforge.report`.

The agent under test is any callable `str -> AgentResult` (a plain
string return is accepted and wrapped). Exceptions raised by the agent
are captured as `AgentResult.error`, never propagated.
"""

from __future__ import annotations

import importlib
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict

from .case import AgentResult, Case, CaseResult, CheckResult, build_cases
from .judges import CheckSpec, resolve


def load_cases(module_name: str) -> list[Case]:
    """Import a suite module and return the cases it registered."""
    importlib.import_module(module_name)
    return build_cases()


def _run_case(case: Case, agent) -> CaseResult:
    """Run one case against the agent and judge its output."""
    start = time.perf_counter()

    try:
        raw = agent(case.input)
        result = raw if isinstance(raw, AgentResult) else AgentResult(output=str(raw))
    except Exception as exc:  # agent failures are data, not crashes
        result = AgentResult(output="", error=f"{type(exc).__name__}: {exc}")

    checks: list[CheckResult] = []
    for spec in case.checks:
        if not isinstance(spec, CheckSpec):
            spec = CheckSpec(judge=str(spec))
        try:
            judge = resolve(spec)
            verdict = judge.judge(case, result, **spec.params)
        except Exception as exc:  # judge failures fail the check
            verdict = CheckResult(judge=spec.judge, passed=False, detail=f"judge error: {exc}")
        checks.append(verdict)

    passed = result.error is None and all(c.passed for c in checks)
    duration_ms = (time.perf_counter() - start) * 1000.0
    return CaseResult(case_id=case.id, checks=checks, passed=passed, duration_ms=duration_ms)


def run(agent, cases: list[Case] | None = None, module: str | None = None,
        max_workers: int = 4) -> list[CaseResult]:
    """Run `cases` (or a suite `module`'s registered cases) through `agent`."""
    if cases is None:
        if module:
            cases = load_cases(module)
        else:
            cases = build_cases()

    with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
        futures = {pool.submit(_run_case, case, agent): case for case in cases}
        results = [future.result() for future in futures]

    order = {case.id: i for i, case in enumerate(cases)}
    results.sort(key=lambda r: order[r.case_id])
    return results


def results_to_dicts(results: list[CaseResult]) -> list[dict]:
    """Serialize results to plain dicts (for JSON output and `diff` input)."""
    return [asdict(r) for r in results]


def results_from_dicts(data: list[dict]) -> list[CaseResult]:
    """Rebuild CaseResult objects from :func:`results_to_dicts` output."""
    return [
        CaseResult(
            case_id=d["case_id"],
            checks=[CheckResult(**c) for c in d["checks"]],
            passed=d["passed"],
            duration_ms=d["duration_ms"],
        )
        for d in data
    ]
