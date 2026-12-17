"""Capture R v1.37.16's wording for the seven verbatim sign-picker keys (#41).

Run from the SESPy repo root, with a clone of the R app that has the tag:

    micromamba run -n sespy python scripts/capture_r_polarity_strings.py \
        C:/Users/rasin/AppData/Local/sestool-v1.37.16/MarineSABRES_SES_Shiny

It reads R's `translations/common/*.json` at the tag with `git show` (the
working tree is never read, so the clone's checkout does not matter) and writes
`tests/fixtures/r_v1_37_16_polarity_strings.json`. Nothing is typed by hand:
`tests/test_translations_polarity.py` checks `sespy/translations/core.json`
against this file.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT = REPO_ROOT / "tests" / "fixtures" / "r_v1_37_16_polarity_strings.json"
TAG = "v1.37.16"
LANGS = ["en", "es", "fr", "de", "lt", "pt", "it", "no", "el"]

# SESPy key -> (R file under the app dir, R key); spec "Translations".
KEYS = {
    "polarity.reinforcing": ("translations/common/choices.json", "common.choices.polarity_reinforcing"),
    "polarity.opposing": ("translations/common/choices.json", "common.choices.polarity_opposing"),
    "polarity.choose_sign": ("translations/common/labels.json", "common.polarity.choose_sign"),
    "polarity.from_source": ("translations/common/labels.json", "common.polarity.from_source"),
    "polarity.affects": ("translations/common/labels.json", "common.polarity.affects"),
    "polarity.remove_link": ("translations/common/labels.json", "common.polarity.remove_link"),
    "polarity.sign_dialog_title": ("translations/common/labels.json", "common.polarity.sign_dialog_title"),
}


def _show(r_app: str, path: str) -> dict:
    # Bytes, decoded as UTF-8 here: text=True would use the Windows code page.
    raw = subprocess.run(
        ["git", "-C", r_app, "show", f"{TAG}:./{path}"],
        check=True, capture_output=True,
    ).stdout
    return json.loads(raw.decode("utf-8"))["translation"]


def main(r_app: str) -> None:
    files = {f: _show(r_app, f) for f, _ in KEYS.values()}
    keys = {}
    for sespy_key, (f, r_key) in KEYS.items():
        entry = files[f][r_key]
        keys[sespy_key] = {
            "r_file": f,
            "r_key": r_key,
            "text": {lang: entry[lang] for lang in LANGS},
        }
    payload = {"r_tag": TAG, "keys": keys}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(REPO_ROOT)} ({len(keys)} keys)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
