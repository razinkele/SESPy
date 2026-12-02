"""Translation keys for the food-web feature."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import sespy

CORE = Path(sespy.__file__).parent / "translations" / "core.json"
LANGS = ["en", "es", "fr", "de", "lt", "pt", "it", "no", "el"]
EN = {
    "nav.food_web": "Food Web",
    "food_web.title": "Food web",
    "food_web.members": "Food-web members",
    "food_web.members_hint": "Tick the Marine Processes & Functioning elements that belong to the food web.",
    "food_web.select_all": "Select all MPF",
    "food_web.clear": "Clear",
    "food_web.no_mpf": "This model has no Marine Processes & Functioning elements.",
    "food_web.no_members": "Tick at least two members to build a food web.",
    "food_web.links": "Feeding links",
    "food_web.no_links": "Mark at least one feeding link.",
    "food_web.eats": "{predator} eats {prey}",
    "food_web.suggestions": "{n} likely feeding links found",
    "food_web.accept": "Accept",
    "food_web.accept_all": "Accept all",
    "food_web.accept_all_adds": "Accepting all also adds these members: {names}",
    "food_web.added_members": "Added as members: {names}",
    "food_web.results": "Results",
    "food_web.col_element": "Element",
    "food_web.col_level": "Trophic level",
    "food_web.col_role": "Role",
    "food_web.col_k": "Keystone index K",
    "food_web.col_k_bu": "K bottom-up",
    "food_web.col_k_td": "K top-down",
    "food_web.col_ti": "Topological importance (3 steps)",
    "food_web.col_impact": "Impact (members reached)",
    "food_web.col_negative": "Negative share",
    "food_web.role_basal": "Basal (no prey marked)",
    "food_web.role_consumer": "Consumer",
    "food_web.role_unplaced": "Not placed (no feeding links marked)",
    "food_web.csv": "Download CSV",
    "food_web.note_cycles": "The feeding links contain a loop; K was computed after removing {n} loop-closing link(s).",
    "food_web.note_unreached": "{n} member(s) have no feeding path down to a basal species, so they have no trophic level.",
}


@pytest.fixture(scope="module")
def tr():
    return json.loads(CORE.read_text(encoding="utf-8"))["translation"]


def test_food_web_keys_present_in_all_languages(tr):
    for key, en in EN.items():
        assert key in tr, key
        assert set(tr[key]) >= set(LANGS), key
        assert tr[key]["en"] == en, key
        holes = set(re.findall(r"\{(\w+)\}", en))
        for lang in LANGS:
            assert tr[key][lang], (key, lang)
            assert set(re.findall(r"\{(\w+)\}", tr[key][lang])) == holes, (key, lang)
