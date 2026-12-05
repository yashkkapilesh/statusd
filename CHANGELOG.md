# Changelog

## Unreleased

- Improve report navigation, keyboard focus, mobile controls, and print behavior while retaining the tool-specific visual system.

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-05

### Added
- `statusd diff`, `demo`, `snapshot` and `sources` commands (Python 3.10+, standard library only).
- Source adapters detected from content: GitHub issues and pull requests (`gh --json` and REST shapes), Linear CSV, Jira CSV (repeated columns, Flagged field, epics), Slack export folders, and normalised statusd snapshots.
- Diff engine: shipped, started, newly blocked, unblocked, slipped (due date moved later), added, descoped, reopened and reprioritised items; overdue and stalled work; pull requests folded into the ticket they reference.
- Cross-tool checks: a ticket still open while its pull request merged, or done while its pull request is still open.
- Risk signals from Slack messages between the two snapshots (weighted lexicon with negations) and from newly added risk labels, mapped to workstreams by ticket key, channel or name.
- Red/amber/green per workstream from an 11-rule points rubric with a reason for every point, including a delivery forecast against target dates at this week's pace.
- One update in three registers from deterministic templates: exec (exactly three lines), engineering (per workstream) and sales/CS (customer-facing impact only).
- Outputs: terminal, Markdown, JSON, self-contained HTML report (strict CSP, no JavaScript, light and dark), 1200x630 SVG share card, shields.io badge and a Slack Block Kit payload.
- Optional Slack incoming-webhook posting (`--post-slack`), HTTPS only.
- Optional BYOK LLM polish (Anthropic, OpenAI-compatible, Ollama) that is discarded if it changes any number; `--llm-dry-run` shows the exact payload.
- Privacy: emails and phone numbers in Slack excerpts masked by default, `--redact` and `--redact-names`.
- CI gate `--fail-on red|amber`, `statusd.json` config, Agent Skill, Monday cron example workflow, bundled two-week example of a fictional company.

[Unreleased]: https://github.com/yashkkapilesh/statusd/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/yashkkapilesh/statusd/releases/tag/v0.1.0
