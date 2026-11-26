"""Run browser ES modules in Node for tests of pure functions (Node is optional: tests skip without it)."""

from __future__ import annotations

import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "web" / "js"


def js_url(rel: str) -> str:
    """file:// URL of a module under web/js, for an import in run_node code."""
    return (JS / rel).as_uri()


def run_node(js: str, timeout: float = 60) -> str:
    r = subprocess.run(["node", "--input-type=module", "-e", js], cwd=JS, capture_output=True, text=True,
                       timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"node failed ({r.returncode}):\n{r.stderr[-3000:]}")
    return r.stdout
