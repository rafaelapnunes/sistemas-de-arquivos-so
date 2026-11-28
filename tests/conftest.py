"""Dados compartilhados pelos testes.

As fixtures são saídas reais do IOzone 3.511 no ext4 do WSL:
``iozone_ext4_4m.txt`` gerada com ``iozone -i 0 -i 1 -i 2 -s 4096k -r 4k -r 64k
-r 1024k -I -R`` e ``iozone_ext4_4m_flush.txt`` com ``-e`` no lugar de ``-I``.
"""

from pathlib import Path

import pytest

from iozone_bench.plan import BenchmarkPlan

FIXTURE = Path(__file__).parent / "fixtures" / "iozone_ext4_4m.txt"
FLUSH_FIXTURE = Path(__file__).parent / "fixtures" / "iozone_ext4_4m_flush.txt"

#: Plano que corresponde à linha de comando de ``FIXTURE``.
SMALL_PLAN = BenchmarkPlan(file_size_kb=4096, record_sizes_kb=(4, 64, 1024), repetitions=1)
#: Plano que corresponde à linha de comando de ``FLUSH_FIXTURE``.
SMALL_FLUSH_PLAN = BenchmarkPlan(
    file_size_kb=4096, record_sizes_kb=(4, 64, 1024), direct_io=False, include_flush=True, repetitions=1
)


@pytest.fixture
def output() -> str:
    """Saída real do IOzone usada como menor caso conhecido."""
    return FIXTURE.read_text(encoding="utf-8")


@pytest.fixture
def flush_output() -> str:
    """Saída real do IOzone com cache e ``fsync`` no tempo de escrita."""
    return FLUSH_FIXTURE.read_text(encoding="utf-8")
