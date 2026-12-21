"""evalforge: a lightweight, framework-agnostic evaluation harness for LLM agents."""

__version__ = "0.1.0"

from .case import (
    AgentResult,
    Case,
    CaseResult,
    CheckResult,
    Step,
    build_cases,
    case,
    get_registered_ids,
)
from .judges import Judge, check, get_judge_names, register_judge

__all__ = [
    "AgentResult", "Case", "CaseResult", "CheckResult", "Step",
    "build_cases", "case", "get_registered_ids",
    "Judge", "check", "get_judge_names", "register_judge",
]
