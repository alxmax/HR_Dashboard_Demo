"""Inline the company simulator's WebAssembly into dashboard_demo.html.

    python scripts/embed_wasm.py           build simulator/ for wasm32, write the base64 into the page
    python scripts/embed_wasm.py --check   build, and exit 1 if the page holds anything else

The page instantiates the module from these bytes, so it still opens by
double-click: no fetch, no ES module. Cargo runs from simulator/, where
rust-toolchain.toml pins the compiler that makes the build reproducible.
"""
# implements: SIM-DASHBOARD-015
from __future__ import annotations

import base64
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CRATE = ROOT / "simulator"
WASM = CRATE / "target" / "wasm32-unknown-unknown" / "release" / "hr_sim.wasm"
HTML = ROOT / "dashboard_demo.html"
BLOB = re.compile(r'(function simWasmBase64\(\) \{ return ")([A-Za-z0-9+/=]*)("; \})')
MAX_HTML_BYTES = 700 * 1024


def build() -> str:
    subprocess.run(
        ["cargo", "build", "--release", "--lib", "--target", "wasm32-unknown-unknown", "--quiet"],
        cwd=CRATE, check=True,
    )
    return base64.b64encode(WASM.read_bytes()).decode("ascii")


def inlined(html: str) -> str:
    matches = BLOB.findall(html)
    if len(matches) != 1:
        sys.exit(f"{HTML.name}: expected one simWasmBase64() line, found {len(matches)}")
    return matches[0][1]


def main(check: bool) -> int:
    blob = build()
    # newline="" keeps the file's own line endings: only the one blob line changes
    with HTML.open(encoding="utf-8", newline="") as f:
        html = f.read()
    if check:
        if inlined(html) != blob:
            print(f"{HTML.name}: the inlined wasm differs from the build; run python scripts/embed_wasm.py")
            return 1
        print(f"{HTML.name}: inlined wasm matches the build ({len(blob)} base64 chars)")
        return 0
    inlined(html)
    html = BLOB.sub(lambda m: m[1] + blob + m[3], html)
    with HTML.open("w", encoding="utf-8", newline="") as f:
        f.write(html)
    size = len(html.encode("utf-8"))
    print(f"{HTML.name}: {size} bytes ({len(blob)} base64 chars of wasm)")
    return 0 if size <= MAX_HTML_BYTES else 1


if __name__ == "__main__":
    sys.exit(main("--check" in sys.argv[1:]))
