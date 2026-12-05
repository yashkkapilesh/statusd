"""Command-line interface: ``statusd diff LAST THIS``."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from statusd import __version__
from statusd.badge import badge_markdown
from statusd.config import Config, ConfigError, apply_config, load_config
from statusd.engine import analyze
from statusd.models import AMBER, RAG_ORDER, RED, Diff
from statusd.redact import Redactor
from statusd.sources import SourceError, load_snapshot, snapshot_to_dict

DEMO_DIR = Path(__file__).parent / "demo"
FORMATS = ("text", "md", "json", "html", "svg", "badge", "slack")
REGISTERS = ("all", "exec", "eng", "cs")

EPILOG = """examples:
  statusd demo                                   keyless demo on the bundled example weeks
  statusd diff snapshots/2026-11-23 snapshots/2026-11-30
  statusd diff last/ this/ --config statusd.json --out-dir status-report
  statusd diff last/ this/ --register exec       just the three exec lines
  statusd diff last/ this/ -f slack              preview the Slack message (sends nothing)
  statusd diff last/ this/ --post-slack          post it (needs STATUSD_SLACK_WEBHOOK)
  statusd snapshot exports/ -o snapshots/2026-11-30.json
  statusd diff last/ this/ --fail-on red         CI gate: exit 1 when the signal is red

inputs (detected from content): GitHub issue/PR JSON (gh --json or REST), Linear CSV,
Jira CSV, Slack export folder, statusd snapshot JSON. A folder named YYYY-MM-DD sets the
snapshot date; otherwise use --last-as-of / --this-as-of.

exit codes: 0 ok, 1 gate failed (--fail-on), 2 usage or input error
"""


def _common(p: argparse.ArgumentParser) -> None:
    p.add_argument("-c", "--config", metavar="FILE",
                   help="statusd.json: workstream aliases, Slack channels, targets, thresholds")
    p.add_argument("-f", "--format", choices=FORMATS, default="text", help="stdout format")
    p.add_argument("-o", "--output", metavar="FILE", help="write the --format output to FILE")
    p.add_argument("--out-dir", metavar="DIR",
                   help="write report.html, update.md, diff.json, card.svg, badge.md, slack.json")
    p.add_argument("--register", choices=REGISTERS, default="all",
                   help="which audience to print for text/md (default: all)")
    p.add_argument("--last-as-of", metavar="DATE", default="", help="date of the last snapshot")
    p.add_argument("--this-as-of", metavar="DATE", default="", help="date of this snapshot")
    p.add_argument("--stale-days", type=int, metavar="N",
                   help="in-progress items untouched for more than N days are stalled (default 7)")
    p.add_argument("--fail-on", choices=(RED, AMBER),
                   help="exit 1 if the overall signal is this colour or worse")
    p.add_argument("--summary", metavar="FILE",
                   help="append the Markdown update to FILE (e.g. $GITHUB_STEP_SUMMARY)")
    p.add_argument("--redact", action="store_true",
                   help="also drop assignees and Slack user names from every output")
    p.add_argument("--redact-names", metavar="LIST", default="",
                   help="comma-separated names to mask everywhere, e.g. 'Acme,Priya'")
    p.add_argument("--no-redact", action="store_true",
                   help="keep emails and phone numbers in Slack excerpts (masked by default)")
    p.add_argument("--llm", action="store_true",
                   help="optional BYOK polish of the wording (sends the generated update only)")
    p.add_argument("--llm-dry-run", action="store_true",
                   help="print exactly what --llm would send, and send nothing")
    p.add_argument("--provider", choices=("auto", "anthropic", "openai", "ollama"),
                   default="auto", help="LLM provider (default: from env vars)")
    p.add_argument("--model", help="LLM model name (or env STATUSD_MODEL)")
    p.add_argument("--post-slack", action="store_true",
                   help="post the update to a Slack incoming webhook (opt-in)")
    p.add_argument("--slack-webhook", metavar="URL",
                   help="webhook URL (prefer the STATUSD_SLACK_WEBHOOK env var)")
    p.add_argument("--slack-register", choices=("exec", "eng", "cs"), default="exec",
                   help="which register to post or preview with -f slack (default: exec)")
    p.add_argument("--no-color", action="store_true", help="disable ANSI colours")
    p.add_argument("-q", "--quiet", action="store_true", help="only print errors and gate result")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="statusd",
        description="Cross-tool status diffs: compare this week's Linear, Jira, GitHub and "
                    "Slack exports with last week's, and write one update in three registers "
                    "(exec, engineering, sales/CS) with a red/amber/green signal and a reason "
                    "for every point. Deterministic, local, stdlib-only.",
        epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"statusd {__version__}")
    sub = p.add_subparsers(dest="command", metavar="command")
    d = sub.add_parser("diff", help="compare two snapshots", epilog=EPILOG,
                       formatter_class=argparse.RawDescriptionHelpFormatter)
    d.add_argument("last", help="last week's exports (folder or file)")
    d.add_argument("this", help="this week's exports (folder or file)")
    _common(d)
    demo = sub.add_parser("demo", help="run on the bundled example weeks (no key needed)")
    _common(demo)
    s = sub.add_parser("snapshot", help="normalise exports into one snapshot JSON")
    s.add_argument("paths", nargs="+", help="export files or folders")
    s.add_argument("-o", "--output", metavar="FILE", required=True, help="snapshot JSON to write")
    s.add_argument("-c", "--config", metavar="FILE")
    s.add_argument("--as-of", default="", metavar="DATE", help="snapshot date (YYYY-MM-DD)")
    src = sub.add_parser("sources", help="show which exports are detected in a folder")
    src.add_argument("paths", nargs="+")
    src.add_argument("-c", "--config", metavar="FILE")
    return p


def _write(path: str | Path, text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def render(diff: Diff, fmt: str, cfg: Config, register: str = "all", color: bool = False,
           slack_register: str = "exec") -> str:
    if fmt == "text":
        from statusd.render.text import render_text
        return render_text(diff, color=color, register=register)
    if fmt == "md":
        from statusd.render.markdown import render_markdown
        return render_markdown(diff, register=register)
    if fmt == "json":
        from statusd.render.jsonout import render_json
        return render_json(diff)
    if fmt == "html":
        from statusd.render.html import render_html
        return render_html(diff, cfg.red_at, cfg.amber_at)
    if fmt == "svg":
        from statusd.render.svg import render_svg
        return render_svg(diff)
    if fmt == "badge":
        return badge_markdown(diff) + "\n"
    from statusd.slack import payload
    return json.dumps(payload(diff, slack_register), indent=2, ensure_ascii=False) + "\n"


def write_out_dir(diff: Diff, out_dir: str, cfg: Config, slack_register: str = "exec") -> list[str]:
    root = Path(out_dir)
    files = {"report.html": "html", "update.md": "md", "diff.json": "json", "card.svg": "svg",
             "badge.md": "badge", "slack.json": "slack", "update.txt": "text"}
    for name, fmt in files.items():
        _write(root / name, render(diff, fmt, cfg, slack_register=slack_register))
    return [str(root / n) for n in files]


def _load_cfg(args: argparse.Namespace) -> Config:
    if args.command == "demo" and not args.config:
        cfg = load_config(DEMO_DIR / "statusd.json")
    else:
        cfg = load_config(args.config)
    if getattr(args, "stale_days", None):
        apply_config(cfg, {"stale_days": args.stale_days}, "--stale-days")
    return cfg


def _err(msg: str) -> int:
    print(f"statusd: error: {msg}", file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 2
    try:
        if args.command in ("snapshot", "sources"):
            cfg = load_config(args.config)
            snap = load_snapshot(args.paths, cfg, getattr(args, "as_of", ""))
            if args.command == "sources":
                print(f"as of {snap.as_of or 'unknown'}")
                for line in snap.sources + [f"warning: {w}" for w in snap.warnings]:
                    print("  " + line)
                return 0
            _write(args.output, json.dumps(snapshot_to_dict(snap), indent=2,
                                           ensure_ascii=False) + "\n")
            print(f"statusd: wrote {args.output} ({len(snap.items)} items, as of {snap.as_of})",
                  file=sys.stderr)
            return 0
        cfg = _load_cfg(args)
        if args.command == "demo":
            snaps = DEMO_DIR / "snapshots"
            last_p, this_p = snaps / "2026-11-23", snaps / "2026-11-30"
        else:
            last_p, this_p = Path(args.last), Path(args.this)
        last = load_snapshot([last_p], cfg, args.last_as_of)
        this = load_snapshot([this_p], cfg, args.this_as_of)
    except (ConfigError, SourceError, OSError) as exc:
        return _err(str(exc))

    names = [n for n in args.redact_names.split(",") if n.strip()]
    red = Redactor(contact=not args.no_redact, people=args.redact, names=names)
    red.snapshot(last)
    red.snapshot(this)
    diff = analyze(last, this, cfg)

    if args.llm_dry_run:
        from statusd.llm import SYSTEM, build_prompt
        print(json.dumps({"system": SYSTEM, "user": build_prompt(diff)}, indent=2,
                         ensure_ascii=False))
        return 0
    if args.llm:
        from statusd.llm import LLMError, polish
        try:
            note = polish(diff, args.provider, args.model)
        except LLMError as exc:
            return _err(str(exc))
        print(f"statusd: {note}", file=sys.stderr)

    tty = sys.stdout.isatty() or bool(os.environ.get("FORCE_COLOR"))
    color = (not args.no_color and not os.environ.get("NO_COLOR") and tty
             and args.format == "text" and not args.output)
    out = render(diff, args.format, cfg, args.register, color, args.slack_register)
    if args.output:
        _write(args.output, out)
    elif not args.quiet:
        sys.stdout.write(out)
    if args.out_dir:
        written = write_out_dir(diff, args.out_dir, cfg, args.slack_register)
        if not args.quiet:
            print(f"statusd: wrote {len(written)} files to {args.out_dir}/", file=sys.stderr)
    if args.summary:
        from statusd.render.markdown import render_markdown
        with open(args.summary, "a", encoding="utf-8") as f:
            f.write(render_markdown(diff) + "\n")
    if args.post_slack:
        from statusd.slack import SlackError, payload, post
        url = args.slack_webhook or os.environ.get("STATUSD_SLACK_WEBHOOK", "")
        if not url:
            return _err("--post-slack needs --slack-webhook or STATUSD_SLACK_WEBHOOK")
        try:
            post(url, payload(diff, args.slack_register))
        except SlackError as exc:
            return _err(str(exc))
        print(f"statusd: posted the {args.slack_register} update to Slack", file=sys.stderr)
    if args.fail_on and RAG_ORDER[diff.rag] <= RAG_ORDER[args.fail_on]:
        print(f"statusd: gate failed: overall signal is {diff.rag} (--fail-on {args.fail_on})",
              file=sys.stderr)
        return 1
    return 0
