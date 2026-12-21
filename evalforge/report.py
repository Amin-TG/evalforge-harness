"""Markdown reporting for evalforge.

Two pure functions over lists of :class:`evalforge.case.CaseResult`:

- :func:`render_markdown` renders one run as a Markdown summary table.
- :func:`diff` compares two runs and classifies each shared case as
  regressed, fixed, or changed, and reports added and removed cases.
  Identical cases are silent by design.
"""

from __future__ import annotations

from evalforge.case import CaseResult


def render_markdown(results: list[CaseResult]) -> str:
    """Render an evaluation report as a Markdown string (score = passed/total)."""
    if not results:
        return "No results"

    lines = [
        "| # | Case ID | Duration (ms) | Result | Reason |",
        "|---|---|---|---|---|",
    ]
    correct = 0
    for i, r in enumerate(results, start=1):
        passed = bool(r.passed)

        if passed:
            reason = "-"
            correct += 1
        elif not r.checks:
            reason = "No checks recorded"
        else:
            failed = [c for c in r.checks if not c.passed]
            reason = "; ".join(f"{c.judge}: {c.detail}" for c in failed)
            reason = reason.replace("|", "\\|").replace("\n", " ")

        verdict = "PASS" if passed else "FAIL"

        duration = r.duration_ms
        duration_str = "-" if duration is None else f"{duration:.1f}"

        case_id = str(r.case_id).replace("|", "\\|").replace("\n", " ")

        lines.append(f"| {i} | {case_id} | {duration_str} | {verdict} | {reason} |")

    total = len(results)
    score_line = f"**Score:** {correct}/{total} cases passed"
    lines.insert(0, score_line + "\n")

    return "\n".join(lines)


def diff(old_results: list[CaseResult], new_results: list[CaseResult]) -> str:
    """Compare two evaluation result sets and return a Markdown report."""
    old_case_results = {r.case_id: r for r in old_results}
    new_case_results = {r.case_id: r for r in new_results}
    sections = {"Regressed": [], "Fixed": [], "Changed": [], "Added": [], "Removed": []}

    for case_id in old_case_results:
        if case_id not in new_case_results:
            sections["Removed"].append(f"- {case_id}")

    for case_id in new_case_results:
        if case_id not in old_case_results:
            sections["Added"].append(
                f"+ {case_id} ({'PASS' if new_case_results[case_id].passed else 'FAIL'})"
            )

    common_case_ids = sorted(old_case_results.keys() & new_case_results.keys())
    for case in common_case_ids:
        old_data = old_case_results[case]
        new_data = new_case_results[case]

        if old_data.passed == new_data.passed:
            old_sig = {(c.judge, c.passed) for c in old_data.checks}
            new_sig = {(c.judge, c.passed) for c in new_data.checks}

            if old_sig != new_sig:
                sections["Changed"].append(
                    f"~ {case} ({sorted(old_sig)} to {sorted(new_sig)})"
                )

        elif old_data.passed and not new_data.passed:
            sections["Regressed"].append(f"! {case}")
        else:
            sections["Fixed"].append(f"* {case}")

    parts = []
    for title in ["Regressed", "Fixed", "Changed", "Added", "Removed"]:
        if sections[title]:
            parts.append(f"## {title}\n" + "\n".join(sections[title]))

    return "\n\n".join(parts) if parts else "No differences between runs."
