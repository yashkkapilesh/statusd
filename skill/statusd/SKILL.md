---
name: statusd
description: Writes the weekly status update from tool exports. Compares this week's and last week's Linear, Jira, GitHub and Slack exports, lists what shipped, started, got blocked or slipped, flags new risks and tool disagreements, sets a red/amber/green signal per workstream with reasons, and writes the same update for execs (3 lines), engineering and sales/CS. Use when asked to "write the status update", "what changed this week", "draft the weekly update", "RAG status", "TPM update", "status for leadership", or to diff two roadmap or ticket exports.
---

# statusd: one status update, three audiences

The facts and the signal come from a deterministic CLI. Do not count tickets or set red,
amber or green yourself: run the tool, then add judgment on top.

## 1. Get two snapshots

Each snapshot is a folder of exports from the same day of two consecutive weeks. A folder
named `YYYY-MM-DD` sets its date. Ask the user for them, or export:

```bash
mkdir -p snapshots/$(date +%F) && cd snapshots/$(date +%F)
gh issue list --state all --limit 500 --json number,title,state,stateReason,labels,assignees,milestone,updatedAt,closedAt,url,body > github-issues.json
gh pr list --state all --limit 500 --json number,title,state,isDraft,mergedAt,labels,assignees,milestone,updatedAt,url,body,headRefName > github-prs.json
# Linear: Export CSV from a view. Jira: Filters > Export > CSV. Slack: workspace export folder.
```

## 2. Run the CLI (local, no API key)

```bash
pip install statusd                  # or: pipx install statusd; from a clone: PYTHONPATH=src python -m statusd
statusd diff snapshots/LAST snapshots/THIS -c statusd.json -f json -o /tmp/status.json
statusd diff snapshots/LAST snapshots/THIS -c statusd.json --out-dir status-report   # HTML report, card, Markdown
statusd demo                          # see what the output looks like on the bundled example
```

- If workstreams look wrong, write a `statusd.json` mapping project/epic/milestone names and
  Slack channels to workstreams, plus target dates (`statusd sources DIR` shows what was detected).
- Keep the default redaction. Add `--redact` when the update leaves the team, and
  `--redact-names "Customer A,Person B"` for names that must not appear.
- Do not pass `--llm` or `--post-slack` unless the user asks. `-f slack` previews the Slack
  message without sending it.

## 3. Read the results

From `/tmp/status.json`: `signal`, `finding`, `counts`, `workstreams[].signal/points/reasons`,
`changes[]`, `disagreements[]`, `signals[]` (risks raised in Slack) and `registers`
(`exec`, `eng`, `cs`).

## 4. Write the commentary

Keep it clearly separate from the generated update and cite the CLI numbers exactly.

1. **Paste the exec register as is** (three lines). Do not change numbers or the signal.
2. **What the signal hides**: for each red or amber workstream, the one decision or unblock
   that would change it, and who usually owns it (role, not name).
3. **Tool disagreements**: tickets whose status contradicts their pull request. Suggest fixing
   the ticket before the update goes out.
4. **Risks raised in chat** that have no ticket yet: suggest creating one.
5. **For sales and CS**: anything in "Later than planned" a customer has been promised.

## 5. If the CLI cannot be installed

Do it by hand with the same rules so results stay comparable, and say it was done manually:
- Shipped = not done last week, done now. Started = to do, now in progress. Newly blocked =
  blocked now, not last week. Slipped = due date moved later. Pull requests that reference a
  ticket key count through that ticket.
- Points per workstream: target passed +4, forecast after target +3, newly blocked +2 (+1 if
  high priority), still blocked +1, each slip +1, each overdue item +1, each Slack risk +1
  (max 3), stalled 7+ days +1 (max 2), reopened +1, scope grew 30%+ +1, nothing moved +1.
  Red at 5, amber at 2. Overall = worst workstream.
- Exec = 3 lines: counts with the signal; top two shipped items; the worst workstream's top
  reasons and one ask.
