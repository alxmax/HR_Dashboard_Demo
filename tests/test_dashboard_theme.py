"""dashboard_demo.html has one light theme, and its colours are tokens.

- every colour on the page is a custom property of the :root block; markup, JS
  and the rest of the stylesheet only reference them;
- text colours meet WCAG AA (4.5:1) on every surface they sit on, form-control
  outlines meet 3:1;
- there is no second theme to drift: no data-theme, no theme toggle;
- in a browser the navigation is a left rail and body text is sans-serif;
- generation and IT tools sit in the Advanced tab, the HR tabs carry none.
"""
import re
from pathlib import Path

import pytest

from test_simulator_dashboard import browser  # noqa: F401  (shared Playwright fixture)

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "dashboard_demo.html"
HTML = PAGE.read_text(encoding="utf-8")
ROOT_BLOCK = re.search(r":root \{(.*?)\n\}", HTML, re.S)
TOKENS = dict(re.findall(r"(--[a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})\b", ROOT_BLOCK.group(1)))
COLOUR_LITERAL = re.compile(r"rgba?\(\s*\d|#[0-9A-Fa-f]{6}\b|#[0-9A-Fa-f]{3}\b(?![\w-])")


def rgb(hex_):
    return [int(hex_[i:i + 2], 16) for i in (1, 3, 5)]


def mix(a, b, pct_a):
    """color-mix(in srgb, a pct_a%, b)."""
    return "#" + "".join(f"{round(x * pct_a / 100 + y * (100 - pct_a) / 100):02x}" for x, y in zip(rgb(a), rgb(b)))


def contrast(a, b):
    def lum(hex_):
        c = [v / 255 for v in rgb(hex_)]
        c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_no_colour_literal_outside_the_token_block():
    outside = HTML[:ROOT_BLOCK.start()] + HTML[ROOT_BLOCK.end():]
    hits = sorted({m.group(0) for m in COLOUR_LITERAL.finditer(outside)})
    assert hits == [], f"colour literals outside :root, move them onto a token: {hits}"


def text_pairs():
    t = TOKENS
    surfaces = {name: t[name] for name in ("--bg-0", "--bg-1", "--bg-2")}
    for ink in ("--ink-1", "--ink-2", "--ink-3", "--ink-4", "--accent", "--green", "--orange", "--red"):
        for name, bg in surfaces.items():
            yield f"{ink} on {name}", t[ink], bg
    yield "--on-accent on --accent (active filter)", t["--on-accent"], t["--accent"]
    yield "--accent on its 8% tint (active nav, badges)", t["--accent"], mix(t["--accent"], t["--bg-1"], 8)
    for status in ("--red", "--orange", "--green", "--ink-2"):
        yield f"{status} on its 7% pill tint", t[status], mix(t[status], t["--bg-1"], 7)
    for hue, pct in (("--accent", 50), ("--ink-2", 45)):   # deepest calendar cell
        yield f"--ink-1 on calendar {hue} {pct}%", t["--ink-1"], mix(t[hue], t["--bg-1"], pct)


@pytest.mark.parametrize("label,fg,bg", list(text_pairs()), ids=lambda v: v if isinstance(v, str) and v.startswith("-") else "")
def test_text_meets_wcag_aa(label, fg, bg):
    assert contrast(fg, bg) >= 4.5, f"{label}: {contrast(fg, bg):.2f}:1"


def test_form_control_outline_meets_3_to_1():
    assert contrast(TOKENS["--line-3"], TOKENS["--bg-1"]) >= 3.0


def test_one_theme_only():
    for leftover in ("data-theme", "pa_theme", "themeToggle", "--gold", "--teal", "--ff-disp"):
        assert leftover not in HTML, leftover


def test_left_rail_and_sans_body(browser):  # noqa: F811
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route(re.compile(r"^https?://"), lambda route: route.fulfill(status=200, body=""))
    page.goto(PAGE.resolve().as_uri())
    rail = page.locator(".topbar").bounding_box()
    assert rail["x"] == 0 and rail["width"] < 300 and rail["height"] == 900
    assert page.locator(".main").bounding_box()["x"] >= rail["width"]
    assert "mono" not in page.evaluate("getComputedStyle(document.body).fontFamily").lower()
    assert "mono" in page.evaluate("getComputedStyle(document.querySelector('table.data td.num')).fontFamily").lower()
    assert errors == []
    page.close()


IT_TOOLS = ["#simGenerate", "#simScenario", "#liveScore", "#flowDiagram", "#archBody"]
HR_TABS = ["overview", "employees", "teams", "inbox", "legend"]


def test_it_tools_live_only_in_the_advanced_tab(browser):  # noqa: F811
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.route(re.compile(r"^https?://"), lambda route: route.fulfill(status=200, body=""))
    page.goto(PAGE.resolve().as_uri())
    tabs = page.eval_on_selector_all(".tab", "ts => ts.map(t => t.dataset.tab)")
    assert tabs == HR_TABS + ["advanced"]
    for sel in IT_TOOLS:
        assert page.eval_on_selector(sel, "el => !!el.closest('#view-advanced')"), sel
    for tab in HR_TABS:
        page.click(f".tab[data-tab={tab}]")
        assert all(not page.is_visible(sel) for sel in IT_TOOLS), tab
    page.click(".tab[data-tab=advanced]")
    assert page.is_visible("#simGenerate") and not page.is_visible(".filter-bar")
    page.close()
