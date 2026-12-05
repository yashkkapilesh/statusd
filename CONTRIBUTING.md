# Contributing to statusd

Thanks for helping. The most useful contributions are **new sources** (an export format your
team uses), **status words** a tool uses that statusd maps wrongly, and **risk phrases** your
team writes in Slack that the lexicon misses.

## Dev setup

```bash
git clone https://github.com/yashkkapilesh/statusd && cd statusd
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
statusd demo
```

Runtime code must stay **standard library only** (Python 3.10+). `pytest` and `ruff` are dev-only.

## Run the checks

```bash
ruff check .
python -m pytest -q
```

If your change affects output, regenerate the committed examples (CI fails if they drift):

```bash
cd examples
statusd diff snapshots/2026-11-23 snapshots/2026-11-30 -c statusd.json --out-dir output -q
statusd diff snapshots/2026-11-23 snapshots/2026-11-30 -c statusd.json --llm-dry-run > output/llm-dry-run.json
```

The bundled demo in `src/statusd/demo/` is a copy of `examples/snapshots/` and `examples/statusd.json`; keep them in sync.

Visual changes: colours, fonts and the lamp colours live in `src/statusd/theme.py`; the track model shared by the report and the card is `src/statusd/panel.py`; SVG text is measured by `src/statusd/textfit.py` so nothing overflows. Check the report at 400px, 720px and 1280px wide in light and dark mode, and the card at 1200x630 and 600px wide. Refresh `docs/report.png` and `docs/slips.png` (Playwright, device scale factor 2). To record a terminal demo: `vhs docs/demo.tape`.

## Tune rules without code

Every rule is data in `statusd.json` (see `src/statusd/config.py` for the defaults):

```json
{
  "workstreams": {"Enterprise SSO": ["sso", "saml", "identity"]},
  "channels": {"proj-sso": "Enterprise SSO"},
  "targets": {"Enterprise SSO": "2026-12-15"},
  "status_words": {"ready for release": "in_progress", "shipped to beta": "done"},
  "risk_terms": {"code red": 3, "fire drill": 2},
  "negations": ["false alarm"],
  "customer_labels": ["customer", "feature", "bug"],
  "internal_labels": ["chore", "tech-debt"],
  "red_at": 5, "amber_at": 2, "stale_days": 7, "scope_growth": 0.3
}
```

To change a default for everyone, edit the tables in `src/statusd/config.py` and add a test in
`tests/test_sources.py` or `tests/test_engine.py` with a realistic example.

## Add a source

1. Create `src/statusd/sources/<tool>.py` with `NAME`, `looks_like(...)` and `parse(...)`
   returning `statusd.models.Item` objects. Use the helpers in `sources/common.py`
   (`to_date`, `norm_state`, `norm_priority`, `find_refs`, `find_blocker`, `finish`).
2. Register it in `CSV_SOURCES` or `JSON_SOURCES` in `src/statusd/sources/__init__.py`.
   `looks_like` must be strict enough not to claim another tool's files.
3. Add a small, anonymised fixture to a test. Never real network calls in tests: live API
   adapters must be optional, use stdlib HTTPS with timeouts and be tested with recorded JSON.

## Add a rubric rule

Rules are scored in `src/statusd/rag.py` and listed in its `RULES` table (which the report and
README show). A rule must add a `Reason` with a plain-language `text` and a short exec clause,
so every point stays explainable. Add a test in `tests/test_rag.py`.

## Ground rules

- Same exports in, same output out. No randomness, no wall-clock time (dates come from the snapshots).
- No real customer data in tests, examples or issues.
- Be kind; see the [Code of Conduct](CODE_OF_CONDUCT.md).
