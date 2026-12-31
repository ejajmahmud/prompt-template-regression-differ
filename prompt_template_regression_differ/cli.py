"""CLI entrypoint for prompt-template-regression-differ."""
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .core import PromptDiffError, diff_prompt_templates


def _demo_data() -> Dict[str, Any]:
    return {
        "old_template": (
            "You are {{agent_role}}.\n"
            "You MUST verify all file checksums before returning.\n"
            "NEVER expose {{api_secret}} in logs."
        ),
        "new_template": (
            "You are {{agent_role}} operating in {{env_name}}.\n"
            "You should check file hashes before returning."
        ),
        "fixtures": [
            {"fixture_id": "prod_default", "variables": {"agent_role": "security_auditor", "api_secret": "sk-test"}}
        ],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Diff prompt template versions for instruction loss and placeholder drift.")
    parser.add_argument("--demo", action="store_true", help="Run built-in prompt regression demo.")
    parser.add_argument("--input", type=str, help="Path to JSON file with old_template, new_template, fixtures.")
    parser.add_argument("--json", action="store_true", help="Output JSON.")
    args = parser.parse_args(argv)

    if not args.demo and not args.input:
        parser.error("Provide --demo or --input <path>.")

    try:
        data = _demo_data() if args.demo else json.loads(Path(args.input).read_text(encoding="utf-8"))
        rep = diff_prompt_templates(
            data["old_template"],
            data["new_template"],
            data.get("fixtures", []),
        ).to_dict()
    except (OSError, KeyError, json.JSONDecodeError, PromptDiffError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        print(
            f"has_regressions={rep['has_regressions']} token_delta={rep['template_token_delta']} "
            f"dropped={len(rep['dropped_instructions'])} added_ph={rep['added_placeholders']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
