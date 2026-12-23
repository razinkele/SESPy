"""Capture the 1.24.0 to_dict goldens for the evidenced-polarity regression (#41).

Run from the SESPy repo root (so `-m`/the script imports this checkout's sespy):

    micromamba run -n sespy python scripts/capture_polarity_goldens.py [--check]

For every input in the corpus it writes
`json.dumps(golden_dict(path), sort_keys=True)` to
`tests/fixtures/golden_1_24_0/<name>.json`. `--check` writes nothing and
exits 1 if any golden differs from what this checkout produces.

The corpus is the 11 shipped templates and `data/sample_ses.json`. The
templates are project files, read with `Project.from_dict`. The sample is an
R-style ISA export (`name`/`elements`/`connections`), read with
`load_sample`; only its `isa_data` block is kept, because a whole project
built from it stamps the current time in its metadata.

`tests/test_unsigned_persistence.py` imports `corpus()` and `golden_dict()`
from here, so the test reads each input exactly as the capture did.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_DIR = REPO_ROOT / "tests" / "fixtures" / "golden_1_24_0"
SAMPLE = REPO_ROOT / "data" / "sample_ses.json"

if str(REPO_ROOT) not in sys.path:        # run as a plain script from anywhere
    sys.path.insert(0, str(REPO_ROOT))

from sespy.data_structure import Project, load_sample  # noqa: E402


def corpus() -> list[Path]:
    """The 11 shipped templates (catalogue.json excluded) and the sample."""
    tpl = REPO_ROOT / "sespy" / "templates"
    paths = sorted(tpl.glob("*.json")) + sorted(
        p for p in (tpl / "marinesabres").glob("*.json") if p.name != "catalogue.json")
    return paths + [SAMPLE]


def golden_name(path: Path) -> str:
    """File name of the golden for `path`; marinesabres templates get a prefix."""
    prefix = "marinesabres__" if path.parent.name == "marinesabres" else ""
    return prefix + path.name


def golden_dict(path: Path) -> dict[str, Any]:
    """What this checkout saves for `path` (see the module docstring)."""
    if path == SAMPLE:
        return Project.from_isa(load_sample(path)).to_dict()["isa_data"]
    raw = json.loads(path.read_text(encoding="utf-8"))
    return Project.from_dict(raw).to_dict()


def golden_text(path: Path) -> str:
    return json.dumps(golden_dict(path), sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="compare with the stored goldens; write nothing")
    args = ap.parse_args(argv)
    paths = corpus()
    if len(paths) != 12:
        print(f"expected 11 templates + the sample, found {len(paths)} inputs", file=sys.stderr)
        return 2
    bad = []
    if not args.check:
        GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    for p in paths:
        out = GOLDEN_DIR / golden_name(p)
        text = golden_text(p)
        if args.check:
            if not out.is_file() or out.read_text(encoding="utf-8") != text:
                bad.append(out.name)
        else:
            out.write_text(text, encoding="utf-8", newline="")
            print(f"wrote {out.relative_to(REPO_ROOT).as_posix()}")
    if bad:
        print("goldens differ: " + ", ".join(bad), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
