"""Bundle the pricing audit into a self-contained browser report."""

import json
from pathlib import Path


def render(lines):
    template = Path(__file__).with_name("dashboard_template.html").read_text(encoding="utf-8")
    payload = json.dumps(lines, separators=(",", ":")).replace("<", r"\u003c")
    return template.replace("__INVOICE_DATA__", payload)
