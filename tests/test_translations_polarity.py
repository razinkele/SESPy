"""Translation keys for the sign picker and unsigned connections (#41).

Seven keys carry R v1.37.16's wording in all nine languages; the fixture is
captured from R's files by `scripts/capture_r_polarity_strings.py`. The
SESPy-only keys carry the English in every language until translated.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import sespy

ROOT = Path(__file__).resolve().parents[1]
CORE = Path(sespy.__file__).parent / "translations" / "core.json"
R_FIXTURE = ROOT / "tests" / "fixtures" / "r_v1_37_16_polarity_strings.json"
LANGS = ["en", "es", "fr", "de", "lt", "pt", "it", "no", "el"]

# Spec "Translations": SESPy key -> (R key, English).
VERBATIM = {
    "polarity.reinforcing": ("common.choices.polarity_reinforcing", "Reinforcing (+)"),
    "polarity.opposing": ("common.choices.polarity_opposing", "Opposing (-)"),
    "polarity.choose_sign": ("common.polarity.choose_sign", "Choose a sign"),
    "polarity.from_source": ("common.polarity.from_source", "from:"),
    "polarity.affects": ("common.polarity.affects", "affects"),
    "polarity.remove_link": ("common.polarity.remove_link", "Remove this link"),
    "polarity.sign_dialog_title": ("common.polarity.sign_dialog_title", "Choose the sign for new connections"),
}

SESPY_ONLY = {
    "polarity.add_needs_sign": "Choose a sign for the connection before adding it.",
    "isa.connection_needs_ends": "Pick source and target elements.",
    "isa.connection_self_loop": "Source and target must differ.",
    "isa.connection_exists": "That connection already exists.",
    "polarity.rating_needs_sign": "Choose a sign before saving the rating.",
    "polarity.finish_needs_sign": "{n} connections need a sign before you can finish.",
    "import.commit_leave_out": "Import, leaving out {n} links without a sign",
    "import.commit_load": "Load into project",
    "import.none_signed": "No connection was signed, so only the elements were imported.",
    "import.no_file": "No file uploaded yet.",
    "import.preview": "Preview",
    "import.errors": "Errors",
    "import.warnings": "Warnings",
    "import.preview_workbook": "Workbook: {name}",
    "import.preview_elements": "Elements: {n}",
    "import.preview_connections": "Connections: {n}",
    "import.preview_types": "Element types: {types}",
    "import.signs_header": "Links without a sign",
    "import.signs_instruction": "Choose a sign for each link, or remove it. Links left unset are not imported.",
    "import.imported": "Imported {elements} elements and {connections} connections.",
    "import.left_out": "{n} links without a sign were left out.",
    "load.unsigned_left_out": "{n} connections without a sign were left out. They are gone once the project is saved.",
}


def _placeholders(text: str) -> set[str]:
    return set(re.findall(r"\{(\w+)\}", text))


@pytest.fixture(scope="module")
def tr():
    return json.loads(CORE.read_text(encoding="utf-8"))["translation"]


@pytest.fixture(scope="module")
def r_keys():
    data = json.loads(R_FIXTURE.read_text(encoding="utf-8"))
    assert data["r_tag"] == "v1.37.16"
    return data["keys"]


def test_r_fixture_matches_spec_table(r_keys):
    assert set(r_keys) == set(VERBATIM)
    for key, (r_key, en) in VERBATIM.items():
        assert r_keys[key]["r_key"] == r_key
        assert list(r_keys[key]["text"]) == LANGS
        assert r_keys[key]["text"]["en"] == en
        for lang in LANGS:
            assert r_keys[key]["text"][lang].strip(), (key, lang)


@pytest.mark.parametrize("key", sorted(VERBATIM))
def test_verbatim_keys_equal_r(tr, r_keys, key):
    assert key in tr, key
    for lang in LANGS:
        assert tr[key].get(lang) == r_keys[key]["text"][lang], (key, lang)


@pytest.mark.parametrize("key", sorted(SESPY_ONLY))
def test_sespy_only_keys_present_in_all_languages(tr, key):
    assert key in tr, key
    assert tr[key]["en"] == SESPY_ONLY[key]
    want = _placeholders(SESPY_ONLY[key])
    for lang in LANGS:
        text = tr[key].get(lang)
        assert isinstance(text, str) and text.strip(), (key, lang)
        assert _placeholders(text) == want, (key, lang)
