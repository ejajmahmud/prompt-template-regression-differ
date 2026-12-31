"""Compares prompt template versions for instruction loss, token delta, and placeholder drift."""
from .core import (
    FixtureDiffResult,
    InstructionChange,
    PromptDiffError,
    PromptRegressionReport,
    TemplateFixture,
    diff_prompt_templates,
    estimate_tokens,
    extract_placeholders,
)

__version__ = "0.1.0"
__all__ = [
    "FixtureDiffResult",
    "InstructionChange",
    "PromptDiffError",
    "PromptRegressionReport",
    "TemplateFixture",
    "diff_prompt_templates",
    "estimate_tokens",
    "extract_placeholders",
]
