"""Dados compartilhados pelos testes.

A fixture ``iozone_ext4_4m.txt`` é uma saída real do IOzone 3.511 no ext4 do WSL,
gerada com ``iozone -i 0 -i 1 -i 2 -s 4096k -r 4k -r 64k -r 1024k -I -R``.
"""

from pathlib import Path

import pytest

from iozone_bench.plan import BenchmarkPlan

FIXTURE = Path(__file__).parent / "fixtures" / "iozone_ext4_4m.txt"

#: Plano que corresponde à linha de comando da fixture.
SMALL_PLAN = BenchmarkPlan(file_size_kb=4096, record_sizes_kb=(4, 64, 1024), repetitions=1)


@pytest.fixture
def output() -> str:
    """Saída real do IOzone usada como menor caso conhecido."""
    return FIXTURE.read_text(encoding="utf-8")
