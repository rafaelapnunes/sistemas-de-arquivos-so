"""Agrega as rodadas gravadas e gera as tabelas e os gráficos de cada bancada e cenário.

Exemplo::

    python analyze_results.py

Para cada bancada e cenário com rodadas em
``results/<bancada>/<cenário>/raw/<fs>/run-NNN.txt``, valida as rodadas contra o
plano do cenário naquela bancada e grava em ``results/<bancada>/<cenário>/``:
``summary.csv``, ``comparison.csv`` (ext4 dividido por FAT32, com intervalo de
confiança, quando os dois existem), ``figures/teste-<n>.png`` e
``figures/razao.png``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from iozone_bench.analysis import (
    compare,
    load_runs,
    summarize,
    write_comparison_csv,
    write_summary_csv,
)
from iozone_bench.parser import InvalidOutputError
from iozone_bench.plan import FILESYSTEMS, SCENARIOS, TESTBEDS, Scenario
from iozone_bench.plots import plot_ratio, plot_test

RESULTS_DIR = Path(__file__).parent / "results"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Lê os argumentos da linha de comando.

    Args:
        argv: Argumentos (sem o nome do programa); ``None`` usa ``sys.argv``.

    Returns:
        Os argumentos interpretados.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=RESULTS_DIR,
        help="pasta com uma subpasta por bancada (padrão: results)",
    )
    return parser.parse_args(argv)


def analyze_scenario(scenario: Scenario, scenario_dir: Path, tag: str) -> bool:
    """Gera as tabelas e os gráficos de um cenário numa bancada.

    Args:
        scenario: Cenário analisado, com o plano da bancada.
        scenario_dir: Pasta do cenário, com ``raw/`` dentro.
        tag: Prefixo das mensagens (ex.: ``"pendrive/direct"``).

    Returns:
        ``True`` se havia rodadas para analisar, ``False`` se a pasta estava vazia.

    Raises:
        InvalidOutputError: Se alguma rodada gravada não for válida para o plano do cenário.
    """
    raw_dir = scenario_dir / "raw"
    runs = load_runs(raw_dir, scenario.plan) if raw_dir.is_dir() else {}
    if not runs:
        return False

    summaries = summarize(runs)
    write_summary_csv(summaries, scenario_dir / "summary.csv")
    counts = ", ".join(f"{fs}: {len(r)} rodadas" for fs, r in runs.items())
    print(f"[{tag}] resumo: {scenario_dir / 'summary.csv'} ({counts})")

    figures = scenario_dir / "figures"
    figures.mkdir(exist_ok=True)
    for test in scenario.plan.tests:
        plot_test(summaries, test, figures / f"teste-{test}.png", scenario.label)

    numerator, denominator = list(FILESYSTEMS)[:2]
    if numerator in runs and denominator in runs:
        comparisons = compare(summaries, numerator, denominator)
        write_comparison_csv(comparisons, scenario_dir / "comparison.csv")
        plot_ratio(
            comparisons,
            FILESYSTEMS[numerator].label,
            FILESYSTEMS[denominator].label,
            scenario.label,
            figures / "razao.png",
        )
        differs = sum(c.differs for c in comparisons)
        print(
            f"[{tag}] comparação: {scenario_dir / 'comparison.csv'} "
            f"({numerator} / {denominator}; {differs} de {len(comparisons)} com IC de 95% sem o 1)"
        )
    print(f"[{tag}] figuras: {figures}")
    return True


def main(argv: list[str] | None = None) -> int:
    """Analisa todos os pares (bancada, cenário) que têm rodadas gravadas.

    Args:
        argv: Argumentos da linha de comando; ``None`` usa ``sys.argv``.

    Returns:
        Código de saída: 0 em caso de sucesso, 1 se nenhum par tiver rodadas
        ou alguma rodada for inválida.
    """
    results_dir = parse_args(argv).results_dir
    analyzed = 0
    for testbed in TESTBEDS.values():
        for name in SCENARIOS:
            scenario = testbed.scenario(name)
            tag = f"{testbed.name}/{name}"
            try:
                analyzed += analyze_scenario(scenario, results_dir / testbed.name / name, tag)
            except InvalidOutputError as error:
                print(f"Erro em {tag}: {error}", file=sys.stderr)
                return 1
    if not analyzed:
        print(f"Erro: nenhuma rodada em {results_dir}/<bancada>/<cenário>/raw/.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
