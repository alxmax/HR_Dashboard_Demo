"""The company simulator inside dashboard_demo.html (SIM-DASHBOARD-015).

- the inlined WebAssembly is the build of simulator/ and carries the hashes of
  the model files in data/, and the page stays at or under 700 KB (AC-4);
- served over http with a simulated company shown, no /api/* request carries a
  simulated id and no POST is sent, whatever the visitor clicks (AC-1);
- without WebAssembly the page still renders every tab from disk (AC-2);
- each Overview KPI equals the value the pipeline's own code computes for the
  same generated company (AC-3).

The browser tests need Playwright and a Chromium; they skip without them.
"""
# tested-by: SIM-DASHBOARD-015
import base64
import functools
import hashlib
import http.server
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "dashboard_demo.html"
HTML = PAGE.read_text(encoding="utf-8")
BLOB = re.findall(r'function simWasmBase64\(\) \{ return "([A-Za-z0-9+/=]*)"; \}', HTML)
SIMULATED_ID = re.compile(r"\bS(T|P)?\d{2,4}\b")
sys.path.insert(0, str(ROOT / "scripts"))
import attrition_model  # noqa: E402
import check_compliance  # noqa: E402
import compute_team_metrics  # noqa: E402
import ingest_hr  # noqa: E402

needs_cargo = pytest.mark.skipif(shutil.which("cargo") is None, reason="Rust toolchain not installed")


# ── AC-4: the inlined module ──────────────────────────────────────────────

def test_page_inlines_one_wasm_module_and_stays_under_700_kb():
    assert PAGE.stat().st_size <= 700 * 1024 + HTML.count("\n")  # CRLF checkouts add a byte per line
    assert len(HTML.encode("utf-8")) <= 700 * 1024
    assert len(BLOB) == 1 and base64.b64decode(BLOB[0])[:4] == b"\0asm"
    assert 'type="module"' not in HTML and "import(" not in HTML


@pytest.mark.parametrize("model", ["attrition_model.json", "team_health_rules.json"])
def test_inlined_wasm_embeds_the_current_model_files(model):
    digest = hashlib.sha256((ROOT / "data" / model).read_bytes()).hexdigest()
    assert digest.encode("ascii") in base64.b64decode(BLOB[0]), (
        f"data/{model} changed since the wasm was built: run python scripts/embed_wasm.py")


@needs_cargo
def test_inlined_wasm_equals_the_build_of_simulator():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "embed_wasm.py"), "--check"],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr


# ── browser harness ───────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        for options in ({}, {"channel": "chrome"}, {"channel": "msedge"}):
            try:
                b = p.chromium.launch(**options)
                break
            except Exception:
                continue
        else:
            if os.environ.get("REQUIRE_BROWSER"):
                pytest.fail("REQUIRE_BROWSER is set but Playwright found no Chromium, Chrome or Edge")
            pytest.skip("no Chromium available to Playwright")
        yield b
        b.close()


@pytest.fixture(scope="module")
def server():
    handler = functools.partial(QuietHandler, directory=str(ROOT))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def open_page(browser, url, init_script=None):
    """A page whose outside requests (web fonts) are answered empty, with JS errors collected."""
    page = browser.new_page()
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route(re.compile(r"^https?://(?!127\.0\.0\.1)"), lambda route: route.fulfill(status=200, body=""))
    if init_script:
        page.add_init_script(init_script)
    page.goto(url)
    return page, errors


def generate(page, scenario, seed, headcount):
    page.click(".tab[data-tab=advanced]")  # the simulator lives in the Advanced tab
    page.wait_for_selector("#simGenerate:not([disabled])")
    page.select_option("#simScenario", str(["reference", "healthy", "burnout", "high_turnover"].index(scenario)))
    page.fill("#simSeed", str(seed))
    page.fill("#simHeadcount", str(headcount))
    page.click("#simGenerate")
    page.wait_for_function("document.body.classList.contains('simulated')")


# ── AC-1: the live API never sees a simulated company ─────────────────────

def test_simulated_company_never_reaches_the_api(browser, server):
    requests = []
    page = browser.new_page()
    page.route(re.compile(r"^https?://(?!127\.0\.0\.1)"), lambda route: route.fulfill(status=200, body=""))

    def fake_api(route):
        r = route.request
        requests.append((r.method, r.url, r.post_data or ""))
        path = r.url.split("/api/", 1)[1]
        body = ({"status": "ok"} if path == "health" else [] if path == "time-off"
                else {"emp_id": path.rsplit("/", 1)[-1], "tenure_years": 1.0, "comp_ratio": 1.0, "perf_score": 3.5,
                      "days_since_review": 90, "promotions_count": 0, "training_hours_ytd": 20})
        route.fulfill(status=200, content_type="application/json", body=json.dumps(body))

    page.route("**/api/**", fake_api)
    page.goto(f"{server}/dashboard_demo.html")
    page.wait_for_selector("#liveScore button[type=submit]:not([disabled])", state="attached")  # live in base mode
    base_calls = len(requests)

    generate(page, "burnout", 42, 133)
    assert page.is_disabled("#liveScore button[type=submit]")
    assert page.is_disabled("#liveLeave button[type=submit]")
    for tab in page.query_selector_all(".tab"):
        tab.click()
        for pill in page.query_selector_all(".filter-pill"):
            if pill.is_visible():  # the HR filters are hidden on Advanced and Legend
                pill.click()
    page.click(".tab[data-tab=employees]")
    page.click("#empTableFull tbody tr")
    page.evaluate("closeDrawer()")
    page.click(".tab[data-tab=teams]")
    page.click("#teamGrid [data-team]")
    page.evaluate("closeDrawer()")
    page.click("#langToggle")
    page.click("#langToggle")
    # A submit that reaches the handlers in simulated mode must stop there.
    page.evaluate("document.querySelectorAll('#liveLeave form, #liveScore form').forEach(f => f.requestSubmit())")
    generate(page, "high_turnover", 7, 500)
    page.wait_for_timeout(300)

    after = requests[base_calls:]
    assert [r for r in after if SIMULATED_ID.search(r[1] + r[2])] == []
    assert [r for r in requests if r[0] != "GET"] == []
    page.close()


# ── AC-2: no WebAssembly, the page still works from disk ──────────────────

def test_without_webassembly_every_tab_renders_and_generate_is_off(browser):
    page, errors = open_page(browser, PAGE.as_uri(), init_script="delete window.WebAssembly;")
    page.wait_for_function("document.querySelector('#simMsg').classList.contains('err')")
    assert page.is_disabled("#simGenerate")
    assert "WebAssembly" in page.inner_text("#simMsg")
    counts = page.evaluate("""() => ({
        kpis: document.querySelectorAll('#kpiRow .kpi').length,
        people: document.querySelectorAll('#empTableFull tbody tr').length,
        teams: document.querySelectorAll('#teamGrid [data-team]').length,
        missing: document.querySelectorAll('#missingTable tbody tr').length,
        legend: document.querySelector('#view-legend').innerText.length,
    })""")
    assert counts["kpis"] == 6 and counts["people"] == 50 and counts["teams"] == 8
    assert counts["missing"] > 0 and counts["legend"] > 200
    for tab in page.query_selector_all(".tab"):
        tab.click()
    assert errors == []
    page.close()


# ── AC-3: every Overview KPI, recomputed by the pipeline's own code ───────

def pipeline_view(company: dict, tmp_path: Path) -> dict:
    """What the Python pipeline computes for a generated company."""
    import csv
    for name in ("employees", "teams", "projects"):
        with open(ROOT / "sample_data" / f"{name}.csv", newline="", encoding="utf-8") as f:
            header = next(csv.reader(f))
        with open(tmp_path / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=header, extrasaction="ignore")
            w.writeheader()
            w.writerows({k: ("" if v is None else v) for k, v in r.items()} for r in company[name])
    emp = ingest_hr.load_employees(tmp_path / "employees.csv")
    proj = ingest_hr.load_projects(tmp_path / "projects.csv")
    tables = ingest_hr.HRTables(employees=emp, teams=ingest_hr.load_teams(tmp_path / "teams.csv"), projects=proj)
    org = compute_team_metrics.build_kpis(tables)

    x = np.column_stack([emp["tenure_years"], emp["comp_ratio"], emp["perf_score"], emp["days_since_review"],
                         emp["promotions_count"], emp["training_hours_ytd"]]).astype(float)
    z = attrition_model.standardize(ATTRITION, x)
    z = np.where(z * np.array([-1, -1, -1, 1, -1, -1]) > 0, z, 0.0)
    risk = attrition_model.normalize(ATTRITION, attrition_model.raw_scores(ATTRITION, z))
    worst = []
    for _, e in emp.iterrows():
        status = "valid"
        for col in check_compliance.CERT_COLS:
            s = check_compliance._cert_status(check_compliance._days_until(pd.to_datetime(e[col])))
            status = "expired" if s == "expired" else "expiring" if s == "expiring" and status != "expired" else status
        worst.append(status)
    labels = [attrition_model.label(r) for r in risk]
    return {
        "headcount": org["top_line"]["headcount_total"], "avg_perf": float(emp["perf_score"].mean()),
        "high": labels.count("high"), "medium": labels.count("medium"), "low": labels.count("low"),
        "clipped": int(((risk == 0) | (risk == 1)).sum()),
        "on_target": math.floor(float(proj["kpi_attainment"].mean()) * 100 + 0.5),
        "projects": org["top_line"]["projects_total"],
        "expired": worst.count("expired"), "expiring": worst.count("expiring"), "compliant": worst.count("valid"),
        "training": org["top_line"]["training_hours_ytd_total"],
    }


ATTRITION = json.loads((ROOT / "data" / "attrition_model.json").read_text(encoding="utf-8"))


@needs_cargo
def test_overview_kpis_equal_the_pipeline_on_the_simulated_rows(browser, tmp_path):
    from test_company_generator import native
    company = json.loads(native("burnout", 42, 133))
    want = pipeline_view(company, tmp_path)

    page, errors = open_page(browser, PAGE.as_uri())
    generate(page, "burnout", 42, 133)
    kpi = page.eval_on_selector_all("#kpiRow .kpi-value", "els => els.map(e => e.textContent.trim())")
    assert int(kpi[0]) == want["headcount"] == 133 == page.locator("#empTableFull tbody tr").count()
    assert abs(float(kpi[1]) - want["avg_perf"]) <= 0.005 + 1e-9
    assert int(kpi[2]) == want["high"]
    assert kpi[3] == f"{want['on_target']}%"
    assert int(kpi[4]) == want["expired"]
    assert int(kpi[5]) == want["training"]
    dist = page.eval_on_selector_all("#riskDist .val", "els => els.map(e => +e.textContent)")
    assert dist == [want["high"], want["medium"], want["low"]]
    sidebar = page.evaluate("['#sbHeadcount','#sbProjects','#sbExpired','#sbExpiring','#sbCompliant']"
                            ".map(s => +document.querySelector(s).textContent)")
    assert sidebar == [want["headcount"], want["projects"], want["expired"], want["expiring"], want["compliant"]]
    assert page.inner_text("#simBadge") == "Simulated (seed 42)"
    assert page.inner_text("#thRiskFull") == "Deviation vs. the reference company"
    assert f"on {want['clipped']} rows" in page.inner_text("#simMsg")

    page.click("#simBack")
    assert page.inner_text("#kpiRow .kpi-value") == "50"
    assert not page.is_visible("#simBadge")
    assert errors == []
    page.close()
