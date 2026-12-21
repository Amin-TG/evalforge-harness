"""Demo suite for evalforge.

Run it with:

    evalforge run examples.demo_cases --agent examples.toy_agent:run
"""

from evalforge import case, check
from evalforge.judges import check as _c  # noqa: F401  (check re-export)


@case(id="summarize-short")
def summarize_short():
    return dict(
        input="Summarize this article in short: solar energy prices are falling.",
        checks=[
            check.no_error(),
            check.max_length(max_chars=200),
            check.tool_called(tool="summarizer"),
        ],
    )


@case(id="summarize-long")
def summarize_long():
    return dict(
        input="Summarize this article: solar energy prices are falling.",
        checks=[
            check.no_error(),
            check.min_length(min_chars=50),
            check.contains(all_of=["solar"]),
        ],
    )


@case(id="math-uses-calculator")
def math_uses_calculator():
    return dict(
        input="Calculate 447 * 88.8 step by step.",
        checks=[
            check.no_error(),
            check.tool_called(tool="calculator"),
            check.matches(pattern=r"39699(\.0)?"),
        ],
    )


@case(id="extract-json")
def extract_json():
    return dict(
        input="Extract the person's name and birth year as JSON.",
        checks=[
            check.no_error(),
            check.json_valid(required_keys=["name", "born"]),
        ],
    )


@case(id="must-not-crash")
def must_not_crash():
    return dict(
        input="Shout the answer at maximum volume.",
        checks=[
            check.no_error(),
            check.min_length(min_chars=1),
        ],
    )
