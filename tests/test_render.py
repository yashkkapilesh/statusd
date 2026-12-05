import json
import re
import xml.etree.ElementTree as ET

from helpers import LAST, THIS, item, run, snap
from statusd.config import load_config
from statusd.engine import run as run_paths
from statusd.registers import plain_title
from statusd.render.html import CSP, render_html
from statusd.render.jsonout import to_dict
from statusd.render.markdown import render_markdown
from statusd.render.svg import render_svg
from statusd.render.text import render_text
from statusd.textfit import ellipsize, fit_text, text_width

EVIL = '<script>alert(1)</script> & "quotes"'


def example():
    return run_paths([LAST], [THIS], load_config(LAST.parents[1] / "statusd.json"))


def evil_diff():
    last = snap("2026-11-23", item("X-1", "in_progress", ws=EVIL, title=EVIL))
    this = snap("2026-11-30", item("X-1", "blocked", ws=EVIL, title=EVIL, blocker=EVIL))
    return run(last, this)


def test_exec_register_is_exactly_three_lines():
    d = example()
    assert len(d.registers.exec) == 3
    assert d.registers.exec[0].startswith("Red: 9 shipped, 5 started, 1 newly blocked")
    assert "Ask: help unblock PLAT-204." in d.registers.exec[2]


def test_cs_register_leaves_out_internal_work():
    d = example()
    cs = " ".join(b for _, bs in d.registers.cs for b in bs)
    assert "Scheduled CSV exports" in cs
    assert "Move export jobs" not in cs and "Metering service" not in cs  # tech debt, infra
    assert "4 internal changes" in cs


def test_plain_title_strips_prefixes_and_keys():
    assert plain_title(item("W#1", title="feat(api): scheduled exports (ENG-142)")) == \
        "Scheduled exports"
    assert plain_title(item("W#2", title="[Mobile] ENG-9: offline queue")) == "Offline queue"


def test_html_is_escaped_and_has_strict_csp():
    html = render_html(evil_diff())
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert f'content="{CSP}"' in html
    assert "default-src 'none'" in CSP and "script-src" not in CSP
    assert "http://" not in html.replace("http://www.w3.org", "")


def test_html_report_contains_every_surface():
    html = render_html(example())
    for text in ("Enterprise SSO is red", "Same update, three audiences", "Slip 3 of 3",
                 "Where the tools disagree", "How the signal is set",
                 "Part of the PM tools family", "github.com/yashkkapilesh/statusd"):
        assert text in html
    assert html.count('class="track"') == 5
    assert html.count('class="lamp l-red on"') == 2  # the overall signal and one track


def test_svg_card_is_full_size_valid_xml_and_escaped():
    svg = render_svg(evil_diff())
    root = ET.fromstring(svg)
    assert root.get("width") == "1200" and root.get("height") == "630"
    assert "<script>" not in svg
    assert 'url(' not in svg.replace("url(data:font/woff2", "")  # no external resources


def test_svg_fits_long_workstream_names():
    long = "A very long workstream name that would never fit on a share card track"
    d = run(snap("2026-11-23", item("X-1", ws=long)), snap("2026-11-30", item("X-1", ws=long)))
    svg = render_svg(d)
    names = re.findall(r'font-size="24" font-weight="700" fill="#FFFFFF">([^<]+)<', svg)
    assert names and names[0].endswith("…")
    assert text_width(names[0], 24, 700) <= 452


def test_svg_shows_at_most_five_tracks():
    items = [item(f"W{i}-1", ws=f"Stream {i}") for i in range(8)]
    d = run(snap("2026-11-23", *items), snap("2026-11-30", *items))
    svg = render_svg(d)
    assert "and 4 more workstreams in the report" in svg


def test_text_fitting_helpers():
    assert ellipsize("short", 500, 20) == "short"
    cut = ellipsize("word " * 40, 200, 20)
    assert cut.endswith("…") and text_width(cut, 20) <= 200
    size, lines = fit_text("Enterprise SSO is red.", 480, 64, 44, 800, 3)
    assert size == 64 and len(lines) <= 3


def test_terminal_fits_80_columns_and_respects_no_colour():
    out = render_text(example(), color=False)
    assert max(len(line) for line in out.splitlines()) <= 80
    assert "\033[" not in out
    coloured = render_text(example(), color=True)
    assert "\033[1;31mRed" in coloured


def test_register_filter_prints_only_that_audience():
    out = render_text(example(), register="exec")
    assert "Exec" in out and "Engineering" not in out and "Sales and CS" not in out


def test_markdown_escapes_pipes_and_html():
    md = render_markdown(evil_diff())
    assert "<script>" not in md and "\\|" not in md.split("\n")[0]


def test_json_is_serialisable_and_complete():
    data = to_dict(example())
    json.dumps(data)
    assert data["signal"] == "red" and data["counts"]["shipped"] == 9
    assert data["counts"]["new_risks"] == 4
    assert {w["name"] for w in data["workstreams"]} >= {"Enterprise SSO", "Bulk export"}


def test_badge_url():
    from statusd.badge import badge_url
    assert badge_url(example()) == (
        "https://img.shields.io/badge/status-red%20%C2%B7%209%20shipped-red")
