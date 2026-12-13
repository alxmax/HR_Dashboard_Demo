"""Panels that show sample data say so, in both languages, and nothing claims a live integration.

The inbox intake, the missing-time-log table, the calendar and the bench panel are
inline sample data: no mailbox, timesheet system or calendar is connected, and the
pipeline does not compute bench status.
"""
import re
from pathlib import Path

from test_simulator_dashboard import browser  # noqa: F401  (shared Playwright fixture)

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "dashboard_demo.html"
HTML = PAGE.read_text(encoding="utf-8")
# label key -> (tab to open, block the label must sit in)
LABELS = {"sample.inbox": ("inbox", "#view-inbox"), "sample.calendar": ("overview", ".sb-section"),
          "sample.bench": ("overview", ".panel")}
CLAIMS = ["Synced via Microsoft Graph", "Sincronizat prin Microsoft Graph", "Cross-checked against project roster",
          "Verificat cu rosterul", "Outlook · calendar"]


def test_every_sample_label_has_english_and_romanian_text():
    for key in LABELS:
        assert len(re.findall(r'"' + re.escape(key) + r'":"[^"]+"', HTML)) == 2, key


def test_no_copy_claims_a_live_integration():
    assert [c for c in CLAIMS if c in HTML] == []


def test_sample_labels_are_visible_next_to_their_panels(browser):  # noqa: F811
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.route(re.compile(r"^https?://"), lambda route: route.fulfill(status=200, body=""))
    page.goto(PAGE.resolve().as_uri())
    for key, (tab, panel) in LABELS.items():
        page.click(f".tab[data-tab={tab}]")
        label = page.locator(f'[data-i18n="{key}"]')
        assert label.count() == 1 and label.is_visible(), key
        assert page.eval_on_selector(f'[data-i18n="{key}"]', f"el => !!el.closest('{panel}')"), key
    page.close()
