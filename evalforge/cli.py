"""Command-line interface for evalforge.

Usage:

    evalforge run examples.demo_cases --agent examples.toy_agent:run
    evalforge run my_cases --agent my_agent:run --grader my_graders:grade
    evalforge run my_cases --agent my_agent:run --json --save results.json
    evalforge diff results_old.json results_new.json

`run` exits nonzero when any case fails, so it can gate CI pipelines.
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys

from . import runner
from .report import diff, render_markdown


def _load_callable(spec: str):
    """Resolve a `module:function` string into a callable."""
    module_name, _, attr = spec.partition(":")
    module = importlib.import_module(module_name)
    return getattr(module, attr) if attr else module


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="evalforge",
        description="A lightweight evaluation harness for LLM agents.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="Run a case suite against an agent.")
    run_parser.add_argument("suite", help="Module path containing @case definitions, e.g. examples.demo_cases")
    run_parser.add_argument("--agent", required=True, help="Agent callable as module:function")
    run_parser.add_argument("--workers", type=int, default=4, help="Concurrent cases (default 4)")
    run_parser.add_argument("--grader", metavar="SPEC",
                            help="module:function grader for llm_rubric checks (output, criteria) -> (score, explanation)")
    run_parser.add_argument("--json", dest="as_json", action="store_true", help="Print results as JSON")
    run_parser.add_argument("--save", metavar="FILE", help="Also write JSON results to FILE")

    diff_parser = sub.add_parser("diff", help="Compare two saved JSON result files.")
    diff_parser.add_argument("old", help="JSON results of the old run")
    diff_parser.add_argument("new", help="JSON results of the new run")

    args = parser.parse_args(argv)

    if args.command == "run":
        agent = _load_callable(args.agent)
        if args.grader:
            from .llm_judge import configure
            configure(args.grader)
        results = runner.run(module=args.suite, agent=agent, max_workers=args.workers)
        if args.as_json:
            print(json.dumps(runner.results_to_dicts(results), indent=2))
        else:
            print(render_markdown(results))
        if args.save:
            with open(args.save, "w", encoding="utf-8") as fh:
                json.dump(runner.results_to_dicts(results), fh, indent=2)
        return 0 if all(r.passed for r in results) else 1

    if args.command == "diff":
        with open(args.old, encoding="utf-8") as fh:
            old = runner.results_from_dicts(json.load(fh))
        with open(args.new, encoding="utf-8") as fh:
            new = runner.results_from_dicts(json.load(fh))
        print(diff(old, new))
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
