"""Roda o IOzone num sistema de arquivos e grava as saídas brutas.

Exemplo (dentro do WSL, com as imagens montadas por ``scripts/filesystems.sh up``)::

    python run_benchmark.py ext4
    python run_benchmark.py fat32 --scenario cached --repetitions 1

Cada rodada válida vira ``results/<cenário>/raw/<fs>/run-NNN.txt``; nada é sobrescrito.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from iozone_bench.parser import InvalidOutputError
from iozone_bench.plan import FILESYSTEMS, SCENARIOS
from iozone_bench.runner import resolve_iozone, run_once

RESULTS_DIR = Path(__file__).parent / "results"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Lê os argumentos da linha de comando.

    Args:
        argv: Argumentos (sem o nome do programa); ``None`` usa ``sys.argv``.

    Returns:
        Os argumentos interpretados.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("filesystem", choices=FILESYSTEMS, help="sistema de arquivos avaliado")
    parser.add_argument(
        "--scenario",
        choices=SCENARIOS,
        default="direct",
        help="cenário de medição (padrão: direct)",
    )
    parser.add_argument(
        "--repetitions",
        type=int,
        help="número de rodadas (padrão: o do cenário)",
    )
    parser.add_argument("--iozone", help="executável do IOzone (padrão: $IOZONE ou o PATH)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Executa as rodadas pedidas e informa onde cada saída foi gravada.

    Args:
        argv: Argumentos da linha de comando; ``None`` usa ``sys.argv``.

    Returns:
        Código de saída: 0 se todas as rodadas forem válidas, 1 caso contrário.
    """
    args = parse_args(argv)
    filesystem = FILESYSTEMS[args.filesystem]
    scenario = SCENARIOS[args.scenario]
    repetitions = args.repetitions or scenario.plan.repetitions
    raw_dir = RESULTS_DIR / scenario.name / "raw"
    iozone = resolve_iozone(args.iozone)
    for repetition in range(1, repetitions + 1):
        print(f"[{scenario.name}] [{filesystem.label}] rodada {repetition}/{repetitions}...", flush=True)
        try:
            result = run_once(iozone, scenario.plan, filesystem, raw_dir)
        except (InvalidOutputError, RuntimeError) as error:
            print(f"Erro: {error}", file=sys.stderr)
            return 1
        print(f"  gravada em {result.output_path} ({result.elapsed_s:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
