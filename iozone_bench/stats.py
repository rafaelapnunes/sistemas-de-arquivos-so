"""Intervalo de confiança para a razão entre as médias de dois sistemas de arquivos.

O intervalo é calculado sobre o logaritmo da razão, com a aproximação delta
(variância do log da média igual ao quadrado do coeficiente de variação dividido
por n) e os graus de liberdade de Welch-Satterthwaite. O quantil da distribuição
t vem da função beta incompleta regularizada, implementada aqui para não trazer
o SciPy só por causa dela.
"""

from __future__ import annotations

import math

_BETA_EPSILON = 1e-14
_BETA_MAX_ITERATIONS = 300


def t_quantile(probability: float, df: float) -> float:
    """Quantil da distribuição t de Student.

    Args:
        probability: Probabilidade acumulada, entre 0,5 e 1 (ex.: 0,975).
        df: Graus de liberdade, positivos e não necessariamente inteiros.

    Returns:
        O valor t tal que P(T <= t) = ``probability``.

    Raises:
        ValueError: Se a probabilidade ou os graus de liberdade estiverem fora do domínio.
    """
    if not 0.5 <= probability < 1 or df <= 0:
        raise ValueError("Use 0,5 <= probabilidade < 1 e graus de liberdade positivos.")
    low, high = 0.0, 1.0
    while _t_cdf(high, df) < probability:
        low, high = high, high * 2
    for _ in range(200):
        middle = (low + high) / 2
        if _t_cdf(middle, df) < probability:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def ratio_interval(
    mean_a: float,
    stdev_a: float,
    runs_a: int,
    mean_b: float,
    stdev_b: float,
    runs_b: int,
    confidence: float = 0.95,
) -> tuple[float, float] | None:
    """Intervalo de confiança aproximado para ``mean_a / mean_b``.

    Args:
        mean_a: Média do numerador.
        stdev_a: Desvio padrão amostral do numerador.
        runs_a: Número de rodadas do numerador.
        mean_b: Média do denominador.
        stdev_b: Desvio padrão amostral do denominador.
        runs_b: Número de rodadas do denominador.
        confidence: Nível de confiança (ex.: 0,95).

    Returns:
        Os limites inferior e superior da razão, ou ``None`` se algum lado tiver
        menos de duas rodadas (sem desvio padrão não há intervalo).
    """
    if runs_a < 2 or runs_b < 2:
        return None
    ratio = mean_a / mean_b
    var_a = (stdev_a / mean_a) ** 2 / runs_a
    var_b = (stdev_b / mean_b) ** 2 / runs_b
    variance = var_a + var_b
    if variance == 0:
        return (ratio, ratio)
    df = variance**2 / (var_a**2 / (runs_a - 1) + var_b**2 / (runs_b - 1))
    margin = t_quantile((1 + confidence) / 2, df) * math.sqrt(variance)
    return (ratio * math.exp(-margin), ratio * math.exp(margin))


def _t_cdf(t: float, df: float) -> float:
    """Distribuição acumulada da t de Student para ``t >= 0``."""
    return 1 - 0.5 * _regularized_beta(df / (df + t * t), df / 2, 0.5)


def _regularized_beta(x: float, a: float, b: float) -> float:
    """Função beta incompleta regularizada I_x(a, b), por fração contínua."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    log_beta = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
    log_front = a * math.log(x) + b * math.log1p(-x) - log_beta
    if x < (a + 1) / (a + b + 2):
        return math.exp(log_front) * _beta_fraction(x, a, b) / a
    return 1 - math.exp(log_front) * _beta_fraction(1 - x, b, a) / b


def _beta_fraction(x: float, a: float, b: float) -> float:
    """Fração contínua da beta incompleta (método de Lentz modificado)."""
    tiny = 1e-300
    c, d = 1.0, 1 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > tiny else tiny)
    result = d
    for m in range(1, _BETA_MAX_ITERATIONS + 1):
        for numerator in (
            m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
            -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1)),
        ):
            d = 1 + numerator * d
            d = 1 / (d if abs(d) > tiny else tiny)
            c = 1 + numerator / c
            c = c if abs(c) > tiny else tiny
            result *= d * c
        if abs(d * c - 1) < _BETA_EPSILON:
            break
    return result
