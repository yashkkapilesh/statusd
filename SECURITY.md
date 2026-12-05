# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | Yes |
| < 0.1 | No |

## Reporting a vulnerability

Please report vulnerabilities privately via GitHub: **Security > Report a vulnerability** on this repository (private vulnerability reporting). Do not open a public issue.

You can expect an acknowledgement within 3 business days and a status update within 10 business days. Confirmed issues are fixed in a patch release and credited in the changelog unless you prefer otherwise.

## Scope

In scope: the `statusd` CLI and library, generated reports (HTML, SVG, Markdown, JSON, Slack payload), the Agent Skill and the example workflow.

Examples: script injection in generated HTML/SVG, Markdown or Slack mrkdwn injection, personal data leaking despite redaction, any network call without `--llm` or `--post-slack`, API keys or webhook URLs written to disk or logs, crashes or runaway resource use on crafted exports.

Out of scope: vulnerabilities in GitHub, Linear, Jira, Slack or LLM providers, and disagreements with the rubric (please open a normal issue).

## Threat model (local-first)

- Export files are treated as **untrusted**: 20 MiB per file, 2,000 files and 50,000 items per snapshot, 20,000 characters per cell; symlinks and hidden folders are skipped; no `eval`, `exec`, pickle, YAML or shell; risk terms and aliases are plain text, never user regex.
- All user-derived text is escaped in HTML, SVG, Markdown and Slack mrkdwn. The HTML report carries a strict Content-Security-Policy (`default-src 'none'`), contains no JavaScript and loads nothing remote; links are only rendered for `https://` URLs.
- No network access unless `--llm` or `--post-slack` is passed. Then: HTTPS only (plain HTTP only to a localhost Ollama), timeouts (60 s LLM, 20 s Slack), keys and the webhook URL only from flags or environment variables and never printed.
- The LLM only receives the generated update text, after redaction. Its reply is rejected unless every number is unchanged, and it never affects the signal.
- Redaction is heuristic. Review outputs before sharing them outside your company.
