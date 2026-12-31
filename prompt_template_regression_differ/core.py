"""Prompt template placeholder analysis, fixture rendering, token delta, and instruction-loss diffing."""
import difflib
import math
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple


MUSTACHE_VAR_RE = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_.-]*)\s*\}\}")
STRONG_MODALS_RE = re.compile(r"\b(MUST NOT|MUST|NEVER|ALWAYS|DO NOT|REQUIRED|SHALL NOT|SHALL)\b")
WEAK_MODALS_RE = re.compile(r"\b(SHOULD|TRY TO|PREFER|MAY|CONSIDER|OPTIONALLY)\b", re.IGNORECASE)


class PromptDiffError(ValueError):
    """Raised when prompt templates or fixtures are empty or malformed."""


@dataclass(frozen=True)
class TemplateFixture:
    """Variable binding fixture used to render old and new prompt templates."""

    fixture_id: str
    variables: Dict[str, Any]

    @classmethod
    def from_dict(cls, raw: Dict[str, Any], idx: int) -> "TemplateFixture":
        if not isinstance(raw, dict):
            raise PromptDiffError(f"Fixture {idx} must be a dict.")
        fid = str(raw.get("fixture_id") or f"fixture_{idx + 1}").strip()
        vars_map = raw.get("variables", {})
        if not isinstance(vars_map, dict):
            raise PromptDiffError(f"Fixture '{fid}' 'variables' must be a dict.")
        return cls(fixture_id=fid, variables={str(k): v for k, v in vars_map.items()})


@dataclass(frozen=True)
class InstructionChange:
    """Dropped, added, or weakened imperative instruction detected between templates."""

    kind: str  # "DROPPED_INSTRUCTION", "WEAKENED_INSTRUCTION", "ADDED_INSTRUCTION"
    severity: str
    old_clause: Optional[str]
    new_clause: Optional[str]
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "severity": self.severity,
            "old_clause": self.old_clause,
            "new_clause": self.new_clause,
            "message": self.message,
        }


@dataclass(frozen=True)
class FixtureDiffResult:
    """Rendered comparison for a single variable fixture."""

    fixture_id: str
    old_tokens: int
    new_tokens: int
    token_delta: int
    missing_in_old: Tuple[str, ...]
    missing_in_new: Tuple[str, ...]
    unrendered_braces_new: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "fixture_id": self.fixture_id,
            "old_tokens": self.old_tokens,
            "new_tokens": self.new_tokens,
            "token_delta": self.token_delta,
            "missing_in_old": list(self.missing_in_old),
            "missing_in_new": list(self.missing_in_new),
            "unrendered_braces_new": self.unrendered_braces_new,
        }


@dataclass(frozen=True)
class PromptRegressionReport:
    """Complete template regression diff across placeholders, directives, tokens, and fixtures."""

    has_regressions: bool
    old_template_tokens: int
    new_template_tokens: int
    template_token_delta: int
    mean_rendered_token_delta: float
    added_placeholders: Tuple[str, ...]
    removed_placeholders: Tuple[str, ...]
    dropped_instructions: Tuple[str, ...]
    instruction_changes: Tuple[InstructionChange, ...]
    fixture_results: Tuple[FixtureDiffResult, ...]
    unified_diff: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "has_regressions": self.has_regressions,
            "old_template_tokens": self.old_template_tokens,
            "new_template_tokens": self.new_template_tokens,
            "template_token_delta": self.template_token_delta,
            "mean_rendered_token_delta": round(self.mean_rendered_token_delta, 2),
            "added_placeholders": list(self.added_placeholders),
            "removed_placeholders": list(self.removed_placeholders),
            "dropped_instructions": list(self.dropped_instructions),
            "instruction_changes": [c.to_dict() for c in self.instruction_changes],
            "fixture_results": [f.to_dict() for f in self.fixture_results],
            "unified_diff": self.unified_diff,
        }


def extract_placeholders(template: str) -> Tuple[str, ...]:
    """Extract sorted unique {{variable}} placeholder names from a template."""
    return tuple(sorted(set(MUSTACHE_VAR_RE.findall(template))))


def estimate_tokens(text: str) -> int:
    """Deterministic lightweight token estimator combining word/punctuation splits and char length."""
    if not text or not text.strip():
        return 0
    chunks = re.findall(r"[A-Za-z0-9_]+|[^\sA-Za-z0-9_]", text)
    subword_est = sum(max(1, math.ceil(len(c) / 4)) if c.isalnum() else 1 for c in chunks)
    return subword_est


def _extract_imperative_clauses(text: str) -> List[str]:
    clauses: List[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        # Split sentences on period/semicolon so inline rules are captured individually
        parts = [p.strip(" -\t*") for p in re.split(r"(?<=[.;])\s+", line) if p.strip(" -\t*")]
        for part in parts:
            if STRONG_MODALS_RE.search(part) or re.match(r"^(?:\d+\.|[-*])\s+", raw_line.strip()):
                clauses.append(part)
    return clauses


def _render_template(template: str, variables: Dict[str, Any]) -> Tuple[str, Tuple[str, ...]]:
    missing: Set[str] = set()

    def _sub(match: re.Match) -> str:
        name = match.group(1)
        if name in variables:
            return str(variables[name])
        missing.add(name)
        return match.group(0)

    rendered = MUSTACHE_VAR_RE.sub(_sub, template)
    return rendered, tuple(sorted(missing))


def _all_sentences(text: str) -> List[str]:
    sentences: List[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        for part in re.split(r"(?<=[.;])\s+", line):
            cleaned = part.strip(" -\t*")
            if cleaned:
                sentences.append(cleaned)
    return sentences


def _compare_instructions(old_text: str, new_text: str) -> List[InstructionChange]:
    old_clauses = _extract_imperative_clauses(old_text)
    new_clauses = _extract_imperative_clauses(new_text)
    new_sentences = _all_sentences(new_text)
    new_set = set(new_clauses)
    old_set = set(old_clauses)
    changes: List[InstructionChange] = []

    for old_c in old_clauses:
        if old_c in new_set:
            continue
        # Look for closest match in all new sentences to distinguish weakening vs complete drop
        best_match: Optional[str] = None
        best_ratio = 0.0
        for new_s in new_sentences:
            ratio = difflib.SequenceMatcher(None, old_c.lower(), new_s.lower()).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_match = new_s

        if best_match is not None and best_ratio >= 0.55 and STRONG_MODALS_RE.search(old_c) and WEAK_MODALS_RE.search(best_match) and not STRONG_MODALS_RE.search(best_match):
            changes.append(
                InstructionChange(
                    kind="WEAKENED_INSTRUCTION",
                    severity="high",
                    old_clause=old_c,
                    new_clause=best_match,
                    message=f"Imperative constraint weakened from '{old_c}' to '{best_match}'.",
                )
            )
        elif best_match is None or best_ratio < 0.85:
            sev = "critical" if STRONG_MODALS_RE.search(old_c) else "medium"
            changes.append(
                InstructionChange(
                    kind="DROPPED_INSTRUCTION",
                    severity=sev,
                    old_clause=old_c,
                    new_clause=None,
                    message=f"Instruction clause removed: '{old_c}'.",
                )
            )

    for new_c in new_clauses:
        if new_c not in old_set and all(
            difflib.SequenceMatcher(None, new_c.lower(), o.lower()).ratio() < 0.85 for o in old_clauses
        ):
            changes.append(
                InstructionChange(
                    kind="ADDED_INSTRUCTION",
                    severity="info",
                    old_clause=None,
                    new_clause=new_c,
                    message=f"New instruction clause added: '{new_c}'.",
                )
            )
    return changes


def diff_prompt_templates(
    old_template: str,
    new_template: str,
    fixtures: Sequence[Dict[str, Any]] = (),
) -> PromptRegressionReport:
    """Compare two prompt template versions across directives, placeholders, and rendered fixtures."""
    if not isinstance(old_template, str) or not old_template.strip():
        raise PromptDiffError("old_template must be a non-empty string.")
    if not isinstance(new_template, str) or not new_template.strip():
        raise PromptDiffError("new_template must be a non-empty string.")

    old_ph = set(extract_placeholders(old_template))
    new_ph = set(extract_placeholders(new_template))
    added_ph = tuple(sorted(new_ph - old_ph))
    removed_ph = tuple(sorted(old_ph - new_ph))

    old_tok = estimate_tokens(old_template)
    new_tok = estimate_tokens(new_template)

    parsed_fixtures = [TemplateFixture.from_dict(f, i) for i, f in enumerate(fixtures)]
    fixture_results: List[FixtureDiffResult] = []
    for fx in parsed_fixtures:
        r_old, miss_old = _render_template(old_template, fx.variables)
        r_new, miss_new = _render_template(new_template, fx.variables)
        t_old = estimate_tokens(r_old)
        t_new = estimate_tokens(r_new)
        leftover = bool(MUSTACHE_VAR_RE.search(r_new))
        fixture_results.append(
            FixtureDiffResult(
                fixture_id=fx.fixture_id,
                old_tokens=t_old,
                new_tokens=t_new,
                token_delta=t_new - t_old,
                missing_in_old=miss_old,
                missing_in_new=miss_new,
                unrendered_braces_new=leftover,
            )
        )

    mean_delta = (
        sum(r.token_delta for r in fixture_results) / len(fixture_results)
        if fixture_results
        else float(new_tok - old_tok)
    )

    inst_changes = _compare_instructions(old_template, new_template)
    dropped = tuple(c.old_clause for c in inst_changes if c.kind in {"DROPPED_INSTRUCTION", "WEAKENED_INSTRUCTION"} and c.old_clause)
    udiff = "\n".join(
        difflib.unified_diff(
            old_template.splitlines(),
            new_template.splitlines(),
            fromfile="old_template",
            tofile="new_template",
            lineterm="",
        )
    )

    has_regressions = bool(
        dropped
        or any(r.missing_in_new or r.unrendered_braces_new for r in fixture_results)
    )

    return PromptRegressionReport(
        has_regressions=has_regressions,
        old_template_tokens=old_tok,
        new_template_tokens=new_tok,
        template_token_delta=new_tok - old_tok,
        mean_rendered_token_delta=mean_delta,
        added_placeholders=added_ph,
        removed_placeholders=removed_ph,
        dropped_instructions=dropped,
        instruction_changes=tuple(inst_changes),
        fixture_results=tuple(fixture_results),
        unified_diff=udiff,
    )
