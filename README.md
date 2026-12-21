# evalforge-harness

A lightweight, framework-agnostic evaluation harness for LLM agents:
test cases written as plain Python functions, pluggable judges, and
Markdown reports with run-to-run regression diffing.

The agent under test is any callable `str -> AgentResult`. The harness
never imports an LLM SDK, so it works with any framework.

## Installation

```bash
pip install -e .
```

## Quickstart

Define cases in a plain Python module:

```python
# my_cases.py
from evalforge import case, check

@case(id="summarize-short")
def summarize_short():
    return dict(
        input="Summarize this article: ...",
        checks=[
            check.max_length(max_chars=500),
            check.tool_called(tool="summarizer"),
        ],
    )
```

Point the CLI at your suite and your agent:

```bash
evalforge run my_cases --agent my_agent:run
```

A runnable, dependency-free demo ships with the project:

```bash
evalforge run examples.demo_cases --agent examples.toy_agent:run
```

`run` prints a Markdown report (score, per-case verdicts, failure
reasons) and exits nonzero when any case fails, so it can gate a CI
pipeline.

## Comparing runs

Save results as JSON, then diff two runs:

```bash
evalforge run my_cases --agent my_agent:run --save results_old.json
# ... change your prompt or agent ...
evalforge run my_cases --agent my_agent:run --save results_new.json
evalforge diff results_old.json results_new.json
```

The diff classifies every case as Regressed, Fixed, Changed, Added, or
Removed, and stays silent about cases that did not change.

## Built-in judges

Deterministic, no LLM required:

| Judge | Passes when |
|---|---|
| `max_length` | output is at most `max_chars` |
| `min_length` | output is at least `min_chars` |
| `matches` | output fully matches `pattern` (regex) |
| `contains` | every string in `all_of` appears |
| `not_contains` | no string in `none_of` appears |
| `json_valid` | output parses as JSON, with `required_keys` |
| `no_error` | the agent did not raise and produced output |
| `tool_called` | the trace shows a call to `tool` (matching `args_contain`) |
| `not_called` | the trace shows no call to any tool in `tools` |

Custom judges are one class away:

```python
from evalforge.judges import Judge, register_judge

@register_judge("no_shouting")
class NoShouting(Judge):
    def judge(self, case, result, upper_ratio=0.5):
        letters = [c for c in result.output if c.isalpha()]
        ratio = sum(c.isupper() for c in letters) / max(len(letters), 1)
        return self.result(ratio <= upper_ratio, f"uppercase ratio {ratio:.2f}")
```

An `llm_rubric` judge for fuzzy criteria is planned; see the issue
tracker.

## Project layout

- `evalforge/case.py`: data model and the `@case` decorator.
- `evalforge/judges.py`: judge base class, registry, built-in judges.
- `evalforge/runner.py`: execution engine (concurrency, error capture).
- `evalforge/report.py`: Markdown report and run diffing.
- `evalforge/cli.py`: the `evalforge` command.
- `examples/`: a dependency-free demo suite and toy agent.

## License

Apache-2.0
