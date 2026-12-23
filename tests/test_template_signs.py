"""#41 spec L7: template signs are evidence, so every shipped one is explicit."""
from __future__ import annotations

import json
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parents[1] / "sespy" / "templates"


def _shipped_templates() -> list[Path]:
    """The 11 shipped templates; the marinesabres catalogue is not one."""
    return sorted(TEMPLATES.glob("*.json")) + sorted(
        p for p in (TEMPLATES / "marinesabres").glob("*.json")
        if p.name != "catalogue.json")


def test_every_shipped_template_connection_is_signed():
    paths = _shipped_templates()
    assert len(paths) == 11
    unsigned = []
    total = 0
    for p in paths:
        raw = json.loads(p.read_text(encoding="utf-8-sig"))
        for i, c in enumerate(raw["isa_data"]["connections"]):
            total += 1
            if c.get("polarity") not in ("+", "-"):
                unsigned.append(f"{p.name}: connections[{i}] "
                                f"{c.get('source')}->{c.get('target')} "
                                f"{c.get('polarity')!r}")
    assert unsigned == []
    assert total == 389          # at #41; update when a template's links change
