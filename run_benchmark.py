"""Roda o IOzone num sistema de arquivos e grava as saídas brutas.

Exemplo (dentro do WSL, com as imagens montadas por ``scripts/filesystems.sh up``)::

    python run_benchmark.py ext4
    python run_benchmark.py fat32 --repetitions 1

Cada rodada válida vira ``results/raw/<fs>/run-NNN.txt``; nada é sobrescrito.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from iozone_bench.parser import InvalidOutputError
from iozone_bench.plan import DEFAULT_PLAN, FILESYSTEMS
from iozone_bench.runner import resolve_iozone, run_once

RAW_DIR = Path(__file__).parent / "results" / "raw"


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
        "--repetitions",
        type=int,
        default=DEFAULT_PLAN.repetitions,
        help=f"número de rodadas (padrão: {DEFAULT_PLAN.repetitions})",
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
    iozone = resolve_iozone(args.iozone)
    for repetition in range(1, args.repetitions + 1):
        print(f"[{filesystem.label}] rodada {repetition}/{args.repetitions}...", flush=True)
        try:
            result = run_once(iozone, DEFAULT_PLAN, filesystem, RAW_DIR)
        except (InvalidOutputError, RuntimeError) as error:
            print(f"Erro: {error}", file=sys.stderr)
            return 1
        print(f"  gravada em {result.output_path} ({result.elapsed_s:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
