"""Roda o IOzone nos sistemas de arquivos pedidos e grava as saídas brutas.

Exemplo (dentro do WSL, com os sistemas montados por ``scripts/filesystems.sh up pendrive``)::

    python run_benchmark.py ext4 fat32
    python run_benchmark.py ext4 fat32 --scenario cached --repetitions 2
    python run_benchmark.py ext4 fat32 --testbed wsl-loop

Com mais de um sistema, as rodadas são intercaladas (ext4, FAT32, ext4, ...).
Cada rodada válida vira ``results/<bancada>/<cenário>/raw/<fs>/run-NNN.txt``,
com o ``run-NNN.meta.json`` ao lado; nada é sobrescrito.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from iozone_bench.parser import InvalidOutputError
from iozone_bench.plan import FILESYSTEMS, SCENARIOS, TESTBEDS
from iozone_bench.runner import interleave, resolve_iozone, run_once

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
        "filesystems",
        nargs="+",
        choices=FILESYSTEMS,
        help="sistemas de arquivos avaliados, na ordem em que cada repetição os percorre",
    )
    parser.add_argument(
        "--scenario",
        choices=SCENARIOS,
        default="direct",
        help="cenário de medição (padrão: direct)",
    )
    parser.add_argument(
        "--testbed",
        choices=TESTBEDS,
        default=next(iter(TESTBEDS)),
        help=f"bancada montada pelo filesystems.sh (padrão: {next(iter(TESTBEDS))})",
    )
    parser.add_argument(
        "--repetitions",
        type=int,
        help="rodadas por sistema de arquivos (padrão: o do cenário)",
    )
    parser.add_argument("--iozone", help="executável do IOzone (padrão: $IOZONE ou o PATH)")
    args = parser.parse_args(argv)
    if len(set(args.filesystems)) != len(args.filesystems):
        parser.error("cada sistema de arquivos só pode aparecer uma vez.")
    if args.repetitions is not None and args.repetitions <= 0:
        parser.error("--repetitions deve ser positivo.")
    return args


def main(argv: list[str] | None = None) -> int:
    """Executa as rodadas pedidas, intercaladas, e informa onde cada saída foi gravada.

    Args:
        argv: Argumentos da linha de comando; ``None`` usa ``sys.argv``.

    Returns:
        Código de saída: 0 se todas as rodadas forem válidas, 1 caso contrário.
    """
    args = parse_args(argv)
    testbed = TESTBEDS[args.testbed]
    scenario = testbed.scenario(args.scenario)
    repetitions = args.repetitions or scenario.plan.repetitions
    raw_dir = RESULTS_DIR / testbed.name / scenario.name / "raw"
    tag = f"{testbed.name}/{scenario.name}"
    iozone = resolve_iozone(args.iozone)
    for repetition, name in interleave(args.filesystems, repetitions):
        filesystem = FILESYSTEMS[name]
        print(f"[{tag}] [{filesystem.label}] rodada {repetition}/{repetitions}...", flush=True)
        try:
            result = run_once(iozone, scenario.plan, filesystem, raw_dir, loop=testbed.loop)
        except (InvalidOutputError, RuntimeError) as error:
            print(f"Erro: {error}", file=sys.stderr)
            return 1
        print(f"  gravada em {result.output_path} ({result.elapsed_s:.0f} s)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
