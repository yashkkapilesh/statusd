# statusd

statusd compares this week's Linear, Jira, GitHub and Slack exports with last week's and writes
the status update for you: what shipped, started, got blocked or slipped, a red, amber or green
signal per workstream with a reason for every point, and the same update for three audiences.
It is for PMs and TPMs who spend Friday afternoon copying ticket states into three documents.

[![CI](https://github.com/yashkkapilesh/statusd/actions/workflows/ci.yml/badge.svg)](https://github.com/yashkkapilesh/statusd/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![status: red, 9 shipped](https://img.shields.io/badge/status-red%20%C2%B7%209%20shipped-red)](examples/output/update.md)

![Share card: Enterprise SSO is red, 9 items shipped this week, with a signal box panel of five workstreams](examples/output/card.svg)

![The HTML report: the finding, the key figures and one track per workstream with its signal lamp](docs/report.png)

## What's New

- **v0.1.0 (2026-12-05)**: first release. CLI, Agent Skill, GitHub, Linear, Jira and Slack
  export readers, cross-tool disagreement checks, red/amber/green rubric with forecasts,
  exec / engineering / sales-CS registers, HTML report, SVG share card, badge, Slack webhook,
  Monday cron workflow, optional BYOK LLM polish. See the [CHANGELOG](CHANGELOG.md).

## Why

Status lives in four tools that do not talk to each other. Engineering moves tickets in Linear
and Jira, merges pull requests in GitHub, and raises the real risks in Slack. Every week
someone reconciles all of it by hand, then rewrites it three times: three lines for leadership,
detail for the team, and "what can I tell the customer" for sales and CS.

statusd does the reconciling deterministically. Point it at two folders of exports and it
reports every change, folds pull requests into the ticket they implement, catches tickets whose
status contradicts their pull request, picks up risk language in Slack, forecasts each
workstream against its target date, and fills three templates from the same facts, so the
three updates can never disagree.

## Quickstart

```bash
pipx install statusd               # or: pip install statusd   (Python 3.10+, zero dependencies)
statusd demo                        # keyless demo on two bundled weeks of a fictional company
statusd diff snapshots/2026-11-23 snapshots/2026-11-30 --out-dir status-report
open status-report/report.html
```

From source:

```bash
git clone https://github.com/yashkkapilesh/statusd && cd statusd
pip install -e .
statusd diff examples/snapshots/2026-11-23 examples/snapshots/2026-11-30 -c examples/statusd.json
# or without installing:
PYTHONPATH=src python -m statusd demo
```

A snapshot is a folder of exports taken on the same weekday. Formats are detected from
content, not file names:

```bash
mkdir -p snapshots/$(date +%F) && cd snapshots/$(date +%F)
gh issue list --state all --limit 500 --json number,title,state,stateReason,labels,assignees,milestone,updatedAt,closedAt,url,body > github-issues.json
gh pr list --state all --limit 500 --json number,title,state,isDraft,mergedAt,labels,assignees,milestone,updatedAt,url,body,headRefName > github-prs.json
# plus a Linear CSV export, a Jira CSV export and/or a Slack export folder
```

## Sample output

Real output of `statusd demo` (excerpt; the full run is in
[examples/output/update.txt](examples/output/update.txt)):

```text
statusd  23 Nov to 30 Nov 2026  Linear, Jira, GitHub, Slack

Enterprise SSO is red; 9 items shipped this week
Across 5 workstreams in Linear, Jira, GitHub and Slack, 23 Nov to 30 Nov 2026: 9
items shipped, 5 started, 1 newly blocked, 2 slipped and 4 new risks. Overall
signal: red.

  Signal  Workstream                 Shipped Started Blocked Slipped  Points
  Red     Enterprise SSO                   1       1       1       1      10
  Amber   Mobile offline mode              2       0       0       0       4
  Amber   Usage-based billing              1       1       0       1       3
  Green   Bulk export                      4       1       0       0       0
  Green   Onboarding checklist             1       2       0       0       0

Exec  (3 lines)
  Red: 9 shipped, 5 started, 1 newly blocked and 2 slipped across 5 workstreams.
  Shipped: SCIM user provisioning (Enterprise SSO) and Scheduled CSV exports
  (Bulk export), plus 7 more.
  Risk: Enterprise SSO is red: PLAT-204 is newly blocked and the 15 Dec target
  is at risk (forecast 18 Jan). Ask: help unblock PLAT-204.

Engineering
  Enterprise SSO: red
    - Shipped: PLAT-201 SCIM user provisioning

  ...
```

The report puts the same update on three printed slips, side by side:

![Three slips: the exec lines, the engineering detail per workstream and the customer-facing impact](docs/slips.png)

Every run can also write the share card at the top of this page
([SVG](examples/output/card.svg), 1200x630, font embedded), Markdown for a doc or PR
([update.md](examples/output/update.md)), JSON ([diff.json](examples/output/diff.json)), a Slack
message ([slack.json](examples/output/slack.json)) and a badge:

```markdown
![status: red, 9 shipped](https://img.shields.io/badge/status-red%20%C2%B7%209%20shipped-red)
```

## How it works

1. **Read** both snapshots. GitHub issue and pull request JSON (`gh --json` or the REST API),
   Linear CSV, Jira CSV (repeated `Labels` columns, the `Flagged` field, epics), Slack export
   folders and statusd snapshot JSON. Each tool's statuses map to five states: to do, in
   progress, blocked, done, cancelled. A `blocked` label or Jira's Flagged field means blocked.
2. **Group** items into workstreams by Linear project, Jira epic or component, GitHub milestone
   or `area:` label, merged through the aliases in `statusd.json`. A pull request that names a
   ticket key (`ENG-142` in its title, body or branch) joins that ticket's workstream and is
   reported through it, so a merged PR and its Done ticket count once.
3. **Diff** item by item:

   | Change | When |
   |---|---|
   | Shipped | not done last week, done now (or new and already done) |
   | Started | to do last week, in progress now |
   | Newly blocked / unblocked | became blocked / was blocked and is moving again |
   | Slipped | the due date moved later (milestone due dates for GitHub) |
   | Added / descoped | new this week / cancelled or gone from the export while open |
   | Reopened / reprioritised | done and open again / priority changed |
   | Overdue / stalled | open past its due date / in progress with no update for 7+ days |
   | Tools disagree | ticket still open while its PR merged, or done while its PR is open |
   | Risk signal | a Slack message between the snapshots scoring 2+ on the risk lexicon ("at risk" 2, "won't make" 3, "outage" 3, "concern" 1 ...; negations such as "not blocked" cancel), or a risk label added to a ticket |

4. **Score** each workstream. Every point carries a reason you can check:

   | Rule | Points | Fires when |
   |---|--:|---|
   | `target-missed` | +4 | the target date has passed with items open |
   | `target-at-risk` | +3 | at this week's pace (items shipped per week) the open items finish after the target |
   | `newly-blocked` | +2 | an item became blocked (+1 more if high or urgent) |
   | `still-blocked` | +1 | blocked last week and still blocked |
   | `slipped` | +1 | per item whose due date moved later |
   | `overdue` | +1 | per open item past its due date |
   | `risk-signal` | +1 | per Slack risk or new risk label, at most +3 |
   | `stalled` | +1 | per stalled item, at most +2 |
   | `reopened` | +1 | shipped work reopened |
   | `scope-growth` | +1 | 2+ new items and more than 30% of last week's open items |
   | `no-progress` | +1 | items open but nothing shipped or started |

   Red at 5 points, amber at 2, green below. The overall signal is the worst workstream.
   Thresholds, targets and every word list live in `statusd.json`.
5. **Write** three registers from templates. **Exec**: exactly three lines (the counts with the
   signal; the top two shipped items; the worst workstream's top reasons and one ask, such as
   "decide whether to move the 15 Dec date or cut scope"). **Engineering**: every change per
   workstream with ticket keys, blockers, dates, disagreements, Slack excerpts and the forecast.
   **Sales and CS**: customer-facing work only (by label and issue type; `internal`,
   `tech-debt`, `infra` and similar are left out), in plain titles without ticket keys:
   "Now available", "Later than planned", "Being worked on".

Same exports in, same update out. No model is involved unless you ask for one.

## CLI

```text
statusd diff LAST THIS [-c statusd.json] [-f text|md|json|html|svg|badge|slack] [-o FILE]
                       [--out-dir DIR] [--register all|exec|eng|cs] [--last-as-of DATE]
                       [--this-as-of DATE] [--stale-days N] [--fail-on red|amber]
                       [--summary FILE] [--redact] [--redact-names LIST] [--no-redact]
                       [--llm] [--llm-dry-run] [--provider auto|anthropic|openai|ollama]
                       [--model NAME] [--post-slack] [--slack-webhook URL]
                       [--slack-register exec|eng|cs]
statusd demo     [same options]
statusd snapshot PATH... -o snapshot.json [--as-of DATE]   normalise exports into one file
statusd sources  PATH...                                   show what was detected
```

- `--out-dir` writes `report.html`, `update.md`, `update.txt`, `diff.json`, `card.svg`,
  `badge.md` and `slack.json`.
- `--register exec` prints just the three exec lines, ready to paste.
- Exit codes: `0` ok, `1` gate failed (`--fail-on`), `2` usage or input error.

## Monday cron and Slack

[examples/monday-status.yml](examples/monday-status.yml) is a scheduled GitHub Actions workflow:
every Monday it exports the repo's issues and pull requests into `snapshots/YYYY-MM-DD/`,
diffs against the previous snapshot, writes the update to the job summary, posts the exec lines
to Slack when the `STATUSD_SLACK_WEBHOOK` secret is set, and commits the snapshot for next week.
It needs only `GITHUB_TOKEN`. Preview the Slack message locally with `statusd diff LAST THIS -f slack`;
nothing is sent without `--post-slack`.

## Use it from your AI agent

The [Agent Skill](skill/statusd/SKILL.md) tells the agent to run the deterministic CLI, paste the
exec lines unchanged, and add commentary (the decision behind each red or amber, tool
disagreements to fix, Slack risks with no ticket).

| Harness | Install |
|---|---|
| Claude Code | `cp -r skill/statusd ~/.claude/skills/` |
| Codex CLI | reference `skill/statusd/SKILL.md` from your `AGENTS.md` |
| Cursor | add `skill/statusd/SKILL.md` as a project rule (`.cursor/rules/statusd.md`) |
| Gemini CLI | reference `skill/statusd/SKILL.md` from your `GEMINI.md` |

Then ask: *"Write this week's status update from snapshots/2026-11-23 and snapshots/2026-11-30."*

## Why not Jira dashboards, Linear project updates or a chatbot?

Jira dashboards and Linear's project updates describe one tool each; they do not know that the
Linear ticket is still "In Review" while its GitHub pull request merged two days ago, or that
the real risk was raised in a Slack channel. Status tools such as Range or Geekbot collect what
people type rather than what the tools say. A chatbot will write a fluent update, but a
different one every run, with numbers you have to check. statusd is free, local and
deterministic: every line comes from a diff you can trace to a ticket, every red has its points
listed, and it works alongside those tools by reading their exports.

## Privacy

- Runs entirely on your machine. No login, no telemetry, no network calls by default.
- The HTML report is self-contained, has no JavaScript and loads nothing remote.
- Emails and phone numbers in Slack excerpts are masked by default (`--no-redact` keeps them).
  `--redact` also drops assignees and Slack user names; `--redact-names "Acme,Priya"` masks
  those words everywhere.
- `--post-slack` is opt-in and sends only the rendered register shown by `-f slack`, over HTTPS.
  The webhook URL comes from `STATUSD_SLACK_WEBHOOK` (or `--slack-webhook`) and is never printed.
- `--llm` is opt-in. It sends **only** the generated update text (the three registers, after
  redaction) to polish the wording. Raw exports, ticket descriptions, file names and the signal
  are never sent; `--llm-dry-run` prints the exact payload. A reply that changes, adds or drops
  any number is discarded. Keys come from env vars and are never stored.

## Configuration

| Setting | How |
|---|---|
| Workstreams | `"workstreams": {"Enterprise SSO": ["sso", "saml", "identity"]}` maps project, epic, milestone, component or label values |
| Slack channels | `"channels": {"proj-sso": "Enterprise SSO"}` |
| Target dates | `"targets": {"Enterprise SSO": "2026-12-15"}` (GitHub milestone due dates are used when set) |
| Thresholds | `"red_at": 5`, `"amber_at": 2`, `"stale_days": 7`, `"scope_growth": 0.3` |
| Word lists | `status_words`, `risk_terms`, `negations`, `customer_labels`, `internal_labels`, `blocked_labels`, `risk_labels` (see [CONTRIBUTING](CONTRIBUTING.md#tune-rules-without-code)) |
| Snapshot dates | a folder named `YYYY-MM-DD`, or `--last-as-of` / `--this-as-of` |
| LLM provider | `ANTHROPIC_API_KEY` (built-in default model), or `OPENAI_API_KEY` + `OPENAI_BASE_URL` + `--model`, or `OLLAMA_HOST` + `--model`; override with `STATUSD_MODEL` |
| Slack | `STATUSD_SLACK_WEBHOOK` + `--post-slack`, `--slack-register exec\|eng\|cs` |

## Roadmap

- Optional live adapters for the Linear and Jira APIs (stdlib HTTPS, recorded-fixture tests)
- Story points and estimates as track widths and pace
- Multi-week trends: how long each workstream has been amber
- Asana and Shortcut CSV readers
- Per-audience delivery (exec to one channel, CS to another) in one run

## Contributing

New sources, status words and risk phrases are small, welcome PRs: most are data, not code.
See [CONTRIBUTING.md](CONTRIBUTING.md), the [Code of Conduct](CODE_OF_CONDUCT.md) and
[SECURITY.md](SECURITY.md). To record a terminal demo, run `vhs docs/demo.tape`
([vhs](https://github.com/charmbracelet/vhs)).

## Part of the PM tools family

Free, local-first, deterministic tools for product people:

- [momtest-lint](https://github.com/yashkkapilesh/momtest-lint): grades the interviewer, not the interview: a deterministic Interviewer Score for customer-interview transcripts
- [contradiction-miner](https://github.com/yashkkapilesh/contradiction-miner): research synthesis that surfaces disagreement instead of averaging it away
- [pulse](https://github.com/yashkkapilesh/pulse): what the internet said about your product in the last 30 days, as a weekly digest
- [churn-autopsy](https://github.com/yashkkapilesh/churn-autopsy): a cause-of-death certificate and coroner's report for every customer you lost
- [interview-copilot](https://github.com/yashkkapilesh/interview-copilot): a quiet Chrome side-panel co-pilot for live interviews, with a coverage heatmap
- [prdroast](https://github.com/yashkkapilesh/prdroast): roast my PRD: a deterministic 12-dimension critic with a shareable score card
- [reqlint](https://github.com/yashkkapilesh/reqlint): ESLint for requirements: 25 EARS/INCOSE rules, SARIF, GitHub Action and VS Code extension
- [spec-bridge](https://github.com/yashkkapilesh/spec-bridge): compiles a PRD into GitHub Spec Kit / OpenSpec specs with EARS criteria and a gap report
- [receipts](https://github.com/yashkkapilesh/receipts): an evidence-graded PRD: every claim tagged and linked to its source
- [edge-oracle](https://github.com/yashkkapilesh/edge-oracle): the unhappy-path generator: a ranked edge-case matrix and Gherkin from a user story
- [spec-drift](https://github.com/yashkkapilesh/spec-drift): did we build what we specified? spec fidelity for every pull request
- [trace-graph](https://github.com/yashkkapilesh/trace-graph): why does this feature exist? quote-to-release traceability over a local graph
- [rice-calibrate](https://github.com/yashkkapilesh/rice-calibrate): a forecasting score for PMs: how well your RICE estimates matched reality
- [hippo-detector](https://github.com/yashkkapilesh/hippo-detector): roadmap provenance: which items came from evidence and which from the loudest voice
- [premortem](https://github.com/yashkkapilesh/premortem): a red-team panel of five personas for every bet, with a kill memo
- [roadmap-timemachine](https://github.com/yashkkapilesh/roadmap-timemachine): churn analytics for roadmaps: slips, thrash and zombie items over time
- [statusd](https://github.com/yashkkapilesh/statusd): **this repo**
- [decision-ledger](https://github.com/yashkkapilesh/decision-ledger): product decision records detected from Slack and kept in a ledger
- [meeting-receipt](https://github.com/yashkkapilesh/meeting-receipt): the cost and outcome of every meeting, from your calendar
- [alignment-radar](https://github.com/yashkkapilesh/alignment-radar): a misalignment heatmap: do we actually agree on the strategy?
- [exec-lens](https://github.com/yashkkapilesh/exec-lens): any doc rewritten as an exec brief, a sales FAQ and a risk view
- [ab-sanity](https://github.com/yashkkapilesh/ab-sanity): would your A/B test survive a stats reviewer?
- [track-audit](https://github.com/yashkkapilesh/track-audit): tracking plan versus code: missing, unplanned and renamed events
- [metric-tree](https://github.com/yashkkapilesh/metric-tree): north-star decomposition with every leaf checked against real events
- [launch-gate](https://github.com/yashkkapilesh/launch-gate): launch readiness checks in CI, with a go/no-go board
- [post-launch-review](https://github.com/yashkkapilesh/post-launch-review): an open post-launch evaluation: targets hit or missed, keep, iterate or kill
- [screen2process](https://github.com/yashkkapilesh/screen2process): as-is processes and BPMN from screen recordings and click logs
- [uat-runner](https://github.com/yashkkapilesh/uat-runner): from acceptance criteria to a recorded UAT run and an evidence pack
- [rules-archaeologist](https://github.com/yashkkapilesh/rules-archaeologist): business rules dug out of legacy code, with file:line traceability
- [change-impact](https://github.com/yashkkapilesh/change-impact): BRD diff and blast radius across stories, tests and APIs
- [pm-wrapped](https://github.com/yashkkapilesh/pm-wrapped): your year in product, as a deck of story cards
- [pm-bench](https://github.com/yashkkapilesh/pm-bench): an open benchmark of LLMs on PM work
- [product-sense-daily](https://github.com/yashkkapilesh/product-sense-daily): a daily product-sense puzzle
- [pm-interview-gym](https://github.com/yashkkapilesh/pm-interview-gym): mock PM interviews with rubric scoring
- [product-md](https://github.com/yashkkapilesh/product-md): product.md and a Product Context MCP server: the anchor standard

If statusd gave you your Friday afternoon back, a star helps other PMs and TPMs find it.

## License

[MIT](LICENSE) © 2026 yashkkapilesh

The HTML report and share card embed two fonts under the SIL Open Font License 1.1:
Schibsted Grotesk and JetBrains Mono. Their licences ship next to the font files in
[src/statusd/assets/fonts/](src/statusd/assets/fonts/).
