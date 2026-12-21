"""A deterministic toy agent for the demo suite.

Returns canned AgentResult objects (including a trace) so the demo
suite runs with no network, no API key, and no LLM.
"""

from evalforge.case import AgentResult, Step


def run(prompt: str) -> AgentResult:
    lowered = prompt.lower()

    if "summarize" in lowered and "short" in lowered:
        return AgentResult(
            output="Solar power is renewable and increasingly cheap.",
            trace=[Step(tool="summarizer", args={"length": "short"}, ok=True, duration_ms=120.0)],
        )

    if "summarize" in lowered:
        return AgentResult(
            output="The article argues that solar energy is becoming the cheapest source of new electricity in most markets.",
        )

    if "calculate" in lowered:
        return AgentResult(
            output="39699",
            trace=[Step(tool="calculator", args={"expression": "447 * 88.8"}, ok=True, duration_ms=3.0)],
        )

    if "extract" in lowered:
        return AgentResult(output='{"name": "Ada Lovelace", "born": 1815}')

    if "shout" in lowered:
        return AgentResult(output="", error="RuntimeError: agent exploded")

    return AgentResult(output="I am not sure how to answer that.")
