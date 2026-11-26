"""Agrega as rodadas gravadas e gera as tabelas e os gráficos.

Exemplo::

    python analyze_results.py

Lê ``results/raw/<fs>/run-NNN.txt``, valida cada rodada contra o plano e grava
``results/summary.csv``, ``results/comparison.csv`` (ext4 dividido por FAT32,
quando os dois existem) e ``results/figures/teste-<n>.png``.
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
from iozone_bench.plan import DEFAULT_PLAN, FILESYSTEMS
from iozone_bench.plots import plot_test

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
        help="pasta com raw/ e onde as tabelas e figuras são gravadas (padrão: results)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Gera as tabelas e os gráficos a partir das saídas brutas.

    Args:
        argv: Argumentos da linha de comando; ``None`` usa ``sys.argv``.

    Returns:
        Código de saída: 0 em caso de sucesso, 1 se faltar rodada ou alguma for inválida.
    """
    results_dir = parse_args(argv).results_dir
    try:
        runs = load_runs(results_dir / "raw", DEFAULT_PLAN)
    except InvalidOutputError as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 1
    if not runs:
        print(f"Erro: nenhuma rodada em {results_dir / 'raw'}.", file=sys.stderr)
        return 1

    summaries = summarize(runs)
    write_summary_csv(summaries, results_dir / "summary.csv")
    print(f"Resumo: {results_dir / 'summary.csv'} ({', '.join(f'{fs}: {len(r)} rodadas' for fs, r in runs.items())})")

    numerator, denominator = list(FILESYSTEMS)[:2]
    if numerator in runs and denominator in runs:
        write_comparison_csv(compare(summaries, numerator, denominator), results_dir / "comparison.csv")
        print(f"Comparação: {results_dir / 'comparison.csv'} ({numerator} / {denominator})")

    figures = results_dir / "figures"
    figures.mkdir(exist_ok=True)
    for test in DEFAULT_PLAN.tests:
        plot_test(summaries, test, figures / f"teste-{test}.png")
    print(f"Figuras: {figures}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
