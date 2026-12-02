import pytest

from retrieval.stats import holm, paired_bootstrap_ci, randomization_test, win_loss_tie


def test_identical_configs_have_zero_difference_and_p_one():
    diff = [0.0] * 55
    assert paired_bootstrap_ci(diff) == (0.0, 0.0)
    assert randomization_test(diff) == 1.0
    assert win_loss_tie(diff) == (0, 0, 55)


def test_better_on_every_question_is_significant_and_interval_above_zero():
    diff = [0.1] * 30
    lo, hi = paired_bootstrap_ci(diff)
    assert lo == pytest.approx(0.1) and hi == pytest.approx(0.1)
    assert randomization_test(diff) < 0.001


def test_noisy_difference_around_zero_is_not_significant():
    diff = [0.5, -0.5] * 20 + [0.1]
    lo, hi = paired_bootstrap_ci(diff)
    assert lo < 0 < hi
    assert randomization_test(diff) > 0.5


def test_fixed_seed_is_reproducible():
    diff = [0.3, -0.1, 0.0, 0.5, 0.2, -0.2, 0.0, 0.1]
    assert paired_bootstrap_ci(diff) == paired_bootstrap_ci(diff)
    assert randomization_test(diff) == randomization_test(diff)


def test_win_loss_tie_counts():
    assert win_loss_tie([0.2, -0.1, 0.0, 0.0, 0.5]) == (2, 1, 2)


def test_holm_matches_hand_calculation_and_keeps_order():
    # sorted: 0.004 x3 = 0.012, 0.020 x2 = 0.040, 0.040 x1 = 0.040
    assert holm([0.040, 0.004, 0.020]) == pytest.approx([0.040, 0.012, 0.040])


def test_holm_is_monotone_and_capped_at_one():
    adj = holm([0.01, 0.02, 0.9, 0.8])
    assert adj == pytest.approx([0.04, 0.06, 1.0, 1.0])
