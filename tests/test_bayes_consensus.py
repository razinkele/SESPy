# tests/test_bayes_consensus.py
"""Option A: conjugate rater posteriors (spec 2026-09-08-sespy-bayesian-options)."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest
from scipy.stats import beta as _beta

from sespy import network
from sespy.data_structure import Connection, Rating


def _conn(*ratings):
    return Connection(source="A", target="B", polarity="+", strength="medium",
                      confidence=3, ratings=list(ratings))


def test_polarity_posterior_no_ratings_is_prior():
    p = network.polarity_posterior(_conn())
    assert p["alpha"] == 1.0 and p["beta"] == 1.0 and p["n"] == 0
    assert p["p_plus"] == 0.5
    assert math.isclose(p["ci_low"], 0.025) and math.isclose(p["ci_high"], 0.975)


def test_polarity_posterior_one_confident_plus():
    p = network.polarity_posterior(_conn(Rating("r1", polarity="+", confidence=5)))
    assert p["alpha"] == 2.0 and p["beta"] == 1.0
    assert math.isclose(p["p_plus"], 2 / 3)
    assert math.isclose(p["ci_low"], _beta.ppf(0.025, 2, 1))
    assert math.isclose(p["ci_high"], _beta.ppf(0.975, 2, 1))


def test_polarity_posterior_weights_by_confidence():
    p = network.polarity_posterior(_conn(
        Rating("r1", polarity="+", confidence=1),   # weight 0.2
        Rating("r2", polarity="-", confidence=3),   # weight 0.6
    ))
    assert math.isclose(p["alpha"], 1.2) and math.isclose(p["beta"], 1.6)
    assert math.isclose(p["p_plus"], 1.2 / 2.8)
    assert p["n"] == 2


def test_polarity_counts_matches_posterior_parameters():
    c = _conn(
        Rating("r1", polarity="+", confidence=1),   # weight 0.2
        Rating("r2", polarity="-", confidence=3),   # weight 0.6
    )
    p = network.polarity_posterior(c)
    assert network._polarity_counts(c) == (p["alpha"], p["beta"])


def test_rating_weight_clamps():
    assert network._rating_weight(Rating("r", confidence=9)) == 1.0
    assert network._rating_weight(Rating("r", confidence=0)) == 0.2


def test_null_rating_is_ignored():
    # A rating without a sign casts no vote, so the one '+' wins.
    c = network.recompute_consensus(replace(_conn(
        Rating("r1", polarity="+"), Rating("r2", polarity=None),
        Rating("r3", polarity=None)), polarity="-"))
    assert c.polarity == "+"


def test_no_valid_rating_keeps_sign():
    c = network.recompute_consensus(replace(_conn(
        Rating("r1", polarity=None, confidence=5),
        Rating("r2", polarity=None, confidence=1)), polarity="-"))
    assert c.polarity == "-"
    assert c.confidence == 3      # strength/confidence still use every rating
    c = network.recompute_consensus(_conn(Rating("r1", polarity=None)))
    assert c.polarity == "+"


def test_count_tie_broken_by_confidence():
    c = network.recompute_consensus(_conn(
        Rating("r1", polarity="+", confidence=1),
        Rating("r2", polarity="-", confidence=5)))
    assert c.polarity == "-"


def test_exact_double_tie_keeps_stored_sign():
    tied = (Rating("r1", polarity="+", confidence=3),
            Rating("r2", polarity="-", confidence=3))
    assert network.recompute_consensus(
        replace(_conn(*tied), polarity="-")).polarity == "-"
    assert network.recompute_consensus(_conn(*tied)).polarity == "+"
    # 0.6+0.4+0.2 != 0.4+0.4+0.4 in floats; still an exact tie in confidence.
    tied3 = (Rating("a", polarity="+", confidence=3),
             Rating("b", polarity="+", confidence=2),
             Rating("c", polarity="+", confidence=1),
             Rating("d", polarity="-", confidence=2),
             Rating("e", polarity="-", confidence=2),
             Rating("f", polarity="-", confidence=2))
    assert network.recompute_consensus(
        replace(_conn(*tied3), polarity="-")).polarity == "-"
    assert network.recompute_consensus(_conn(*tied3)).polarity == "+"


def test_strength_posterior_no_ratings_is_flat_prior():
    s = network.strength_posterior(_conn())
    assert s["alpha"] == (1.0, 1.0, 1.0)
    assert all(math.isclose(v, 1 / 3) for v in s["mean"].values())
    assert s["map"] == "weak"          # tie -> lowest rank, documented
    assert s["n"] == 0


def test_strength_posterior_map_and_mean():
    s = network.strength_posterior(_conn(
        Rating("r1", strength="strong", confidence=5),
        Rating("r2", strength="medium", confidence=1),
    ))
    assert s["alpha"] == (1.0, 1.2, 2.0)
    assert s["map"] == "strong"
    assert math.isclose(s["mean"]["strong"], 2.0 / 4.2)


def test_bayesian_consensus_no_ratings_is_equivalent_copy():
    c = _conn()
    out = network.bayesian_consensus(c)
    assert out == c and out is not c


def test_bayesian_consensus_sets_posterior_values_and_never_mutates():
    c = _conn(Rating("r1", polarity="-", strength="strong", confidence=5),
              Rating("r2", polarity="-", strength="strong", confidence=5))
    out = network.bayesian_consensus(c)
    assert out.polarity == "-" and out.strength == "strong"
    assert 1 <= out.confidence <= 5
    assert out.delay == c.delay
    assert c.polarity == "+" and c.strength == "medium"     # untouched


def test_bayesian_consensus_confidence_mapping_endpoints():
    # No ratings -> interval width 0.95 -> round(1 + 4*0.05) = 1 ... but no
    # ratings returns a copy, so probe via the helper on a rated edge instead:
    wide = network.bayesian_consensus(_conn(Rating("r1", polarity="+", confidence=1)))
    narrow = network.bayesian_consensus(_conn(*[
        Rating(f"r{i}", polarity="+", confidence=5) for i in range(40)]))
    assert wide.confidence <= 2
    assert narrow.confidence == 5


def test_bayesian_contested_requires_dissent_and_straddle():
    assert network.bayesian_contested(_conn()) is False
    assert network.bayesian_contested(_conn(Rating("r1", polarity="-"))) is False
    assert network.bayesian_contested(_conn(
        Rating("r1", polarity="+"), Rating("r2", polarity="-"))) is True
    assert network.bayesian_contested(_conn(*[
        Rating(f"r{i}", polarity="+", confidence=5) for i in range(10)])) is False
    # Unanimous but few: Beta(3,1) / Beta(5,1) still straddle 0.5 (ci_low 0.292,
    # 0.478), yet the raters AGREE -> never contested. Without the dissent
    # precondition every freshly agreed edge would carry a warning.
    for n in (2, 4):
        assert network.bayesian_contested(_conn(*[
            Rating(f"r{i}", polarity="+", confidence=5) for i in range(n)])) is False
    assert network.bayesian_contested(_conn(Rating("r1"), Rating("r2"), Rating("r3"))) is False
    # Dissent that the posterior CAN resolve (12 '+' vs 1 '-', ci_low 0.661) is not contested.
    assert network.bayesian_contested(_conn(
        *[Rating(f"r{i}", polarity="+", confidence=5) for i in range(12)],
        Rating("x", polarity="-", confidence=5))) is False


from sespy.data_structure import Element, IsaData


def _isa(conns):
    ids = sorted({c.source for c in conns} | {c.target for c in conns})
    return IsaData(elements=[Element(id=i, label=i, type="Pressures") for i in ids],
                   connections=conns)


def test_flip_prob_confidence_mode_matches_perturb_prob():
    c = Connection("A", "B", confidence=3)
    assert network._flip_prob(c, 0.5, "confidence") == network._perturb_prob(3, 0.5)


def test_flip_prob_posterior_mode_is_prob_stored_sign_wrong_and_falls_with_agreement():
    two = Connection("A", "B", ratings=[Rating("r1", polarity="+", confidence=5),
                                        Rating("r2", polarity="+", confidence=5)])
    five = Connection("A", "B", ratings=[Rating(f"r{i}", polarity="+", confidence=5)
                                         for i in range(5)])
    p2 = network._flip_prob(two, 0.5, "posterior")
    p5 = network._flip_prob(five, 0.5, "posterior")
    assert math.isclose(p2, 1 / 4)         # Beta(3,1): p_plus 0.75, stored '+'
    assert p5 < p2


def test_flip_prob_posterior_mode_uses_the_stored_sign_not_the_posterior_mode():
    # recompute_consensus is a majority by count (confidence only breaks a
    # tie); the posterior weights every vote by confidence. Two '+'(1) against
    # one '-'(5): the stored sign is '+' but the posterior says
    # p_plus = 1.4/3.4, so the stored sign is wrong with probability 2/3.4 —
    # NOT min(p, 1-p) = 1.4/3.4.
    c = network.recompute_consensus(Connection("A", "B", ratings=[
        Rating("r1", polarity="+", confidence=1), Rating("r2", polarity="+", confidence=1),
        Rating("r3", polarity="-", confidence=5)]))
    assert c.polarity == "+"
    assert math.isclose(network._flip_prob(c, 0.5, "posterior"), 2 / 3.4)


def test_flip_prob_posterior_mode_falls_back_when_unrated():
    c = Connection("A", "B", confidence=2)
    assert network._flip_prob(c, 0.5, "posterior") == network._perturb_prob(2, 0.5)


def test_uncertainty_scores_default_mode_unchanged_and_posterior_mode_runs():
    conns = [Connection("A", "B", confidence=3,
                        ratings=[Rating("r1", polarity="+"), Rating("r2", polarity="-")]),
             Connection("B", "A", confidence=5)]
    isa = _isa(conns)
    a = network.uncertainty_scores(isa, n_samples=50, seed=3)
    b = network.uncertainty_scores(isa, n_samples=50, seed=3, flip_mode="confidence")
    assert a == b
    c = network.uncertainty_scores(isa, n_samples=50, seed=3, flip_mode="posterior")
    assert set(c["leverage"]) == {"A", "B"} and c["n_samples"] == 50


def test_uncertainty_scores_rejects_unknown_flip_mode():
    with pytest.raises(ValueError):
        network.uncertainty_scores(_isa([Connection("A", "B")]), n_samples=5, flip_mode="x")


# Ratings without a sign in the posterior and the contested tests (#41).
def test_unsigned_rating_is_no_vote_in_posterior():
    one = _conn(Rating("r1", polarity="+", confidence=5))
    c = _conn(Rating("r1", polarity="+", confidence=5),
              Rating("r2", polarity=None, confidence=5),
              Rating("r3", polarity="?", confidence=5))
    assert network._polarity_counts(c) == (2.0, 1.0)
    assert network.polarity_posterior(c) == network.polarity_posterior(one)
    assert network.polarity_posterior(c)["n"] == 1            # signed ratings only
    assert network.strength_posterior(c)["n"] == 3            # strength: all of them


def test_unsigned_rating_does_not_contest_the_sign():
    c = _conn(Rating("r1", polarity="+", confidence=5, strength="weak"),
              Rating("r2", polarity=None, confidence=1, strength="strong"))
    assert network.connection_disagreement(c) == {
        "polarity_contested": False, "strength_spread": 2.0, "confidence_spread": 4.0}
    assert network.bayesian_contested(c) is False
    assert network.displayed_pairs([c], contested_only=True) == []
    # A real +/- split stays contested beside an unsigned rating.
    split = _conn(Rating("r1", polarity="+"), Rating("r2", polarity="-"),
                  Rating("r3", polarity=None))
    assert network.connection_disagreement(split)["polarity_contested"] is True
    assert network.bayesian_contested(split) is True


@pytest.mark.parametrize("stored", ["+", "-"])
def test_only_unsigned_ratings_keep_the_stored_sign(stored):
    """No signed rating is no evidence: the 50/50 prior must not become a
    '+', nor flip the edge half of the time. Strength is still rated."""
    c = replace(_conn(Rating("r1", polarity=None, confidence=5, strength="strong"),
                      Rating("r2", polarity=None, confidence=5, strength="strong")),
                polarity=stored)
    out = network.bayesian_consensus(c)
    assert (out.polarity, out.confidence, out.strength) == (stored, 3, "strong")
    assert network._flip_prob(c, 0.5, "posterior") == network._perturb_prob(3, 0.5)
