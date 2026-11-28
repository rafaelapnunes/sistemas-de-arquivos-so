"""Testes do quantil t e do intervalo de confiança da razão."""

import math

import pytest

from iozone_bench.stats import ratio_interval, t_quantile


@pytest.mark.parametrize(
    ("probability", "df", "expected"),
    [(0.975, 1, 12.7062), (0.975, 4, 2.7764), (0.975, 30, 2.0423), (0.95, 10, 1.8125)],
)
def test_t_quantile_matches_published_tables(probability, df, expected):
    assert t_quantile(probability, df) == pytest.approx(expected, abs=1e-4)


def test_t_quantile_of_median_is_zero():
    assert t_quantile(0.5, 3) == pytest.approx(0, abs=1e-9)


def test_t_quantile_rejects_probability_below_median():
    with pytest.raises(ValueError):
        t_quantile(0.4, 3)


def test_interval_with_equal_variances_uses_pooled_degrees_of_freedom():
    # Mesmo coeficiente de variação e n = 3 nos dois lados: Welch dá df = 2 (n - 1) = 4.
    _, high = ratio_interval(100, 10, 3, 100, 10, 3)
    assert high == pytest.approx(math.exp(2.776445 * math.sqrt(2 * 0.01 / 3)), rel=1e-5)


def test_interval_is_symmetric_around_ratio_in_log_scale():
    low, high = ratio_interval(300, 30, 5, 100, 5, 5)
    assert math.sqrt(low * high) == pytest.approx(3)


def test_interval_needs_two_runs_on_each_side():
    assert ratio_interval(300, 30, 1, 100, 5, 5) is None


def test_interval_collapses_without_variance():
    assert ratio_interval(300, 0, 3, 100, 0, 3) == (3, 3)
