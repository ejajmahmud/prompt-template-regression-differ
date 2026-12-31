# Prompt Template Regression Differ ⚡

<p align="center">
  <img src="assets/architecture.svg" alt="Prompt Template Regression Differ Architecture" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ejajmahmud/prompt-template-regression-differ/releases"><img src="https://img.shields.io/github/v/release/ejajmahmud/prompt-template-regression-differ?color=blue&label=version" alt="GitHub release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.9+-3776AB.svg?style=flat&logo=python&logoColor=white" alt="Python 3.9+"></a>
  <a href="https://github.com/ejajmahmud/prompt-template-regression-differ/actions"><img src="https://img.shields.io/badge/tests-passing-brightgreen.svg" alt="Tests"></a>
</p>

**Prompt Template Regression Differ** is a production-ready developer tool and connector: Compares two versions of system/skill prompt templates across rendered variable fixtures, reporting token delta, instruction-loss diffs, and placeholder mismatches.

---

## 🚀 Problem Statement

Editing system or skill prompts often silently drops MUST/NEVER safety directives, breaks {{variable}} placeholders, or inflates context tokens across edge-case fixtures without clear regression diffs before production rollout.

---

## ⚡ Architecture Flow

```mermaid
flowchart LR
    Old["Old Prompt Template"] --> Scan["Placeholder & Directive Scanner"]
    New["New Prompt Template"] --> Scan
    Fix["Variable Test Fixtures"] --> Rend["Template Fixture Renderer"]
    Scan --> Rend
    Scan --> Loss["Instruction-Loss & Strength Diff"]
    Rend --> Rep["PromptRegressionReport"]
    Loss --> Rep
```

---

## 📊 Performance Benchmarks

| Metric | Plain git diff | Manual Prompt Review | Prompt Regression Differ | Improvement |
|---|---|---|---|---|
| Imperative Clause Loss | Buried in line diffs | Easy to miss | Semantic MUST/NEVER/ALWAYS tracker | **Zero silent safety drops** |
| Placeholder Drift | Unchecked until runtime | Ad-hoc eyeball check | Pre-render fixture & orphan var check | **Catches missing vars pre-deploy** |
| Token Budget Impact | Raw byte count | Unmeasured | Per-fixture token delta & pct change | **Tracks prompt bloat** |

---

## 🛠️ Installation & Quickstart

```bash
pip install prompt_template_regression_differ
```

### Python API

```python
from prompt_template_regression_differ import diff_prompt_templates

old_t = "You are {{role}}. You MUST verify checksums. NEVER leak {{secret_key}}."
new_t = "You are {{role}}. You should check hashes for {{workspace}}."
fixtures = [{"fixture_id": "f1", "variables": {"role": "auditor", "secret_key": "sk-1", "workspace": "prod"}}]
report = diff_prompt_templates(old_t, new_t, fixtures)
print(report.has_regressions, report.dropped_instructions, report.added_placeholders)
```

### CLI Usage

```bash
prompt-template-regression-differ --help
```

---

## 📄 License

MIT License © 2026 Ejaj Mahmud
