"""Plano de medição, cenários, bancadas e perfis dos sistemas de arquivos avaliados.

Este módulo concentra todas as decisões que afetam os números: quais testes do
IOzone rodam, com que tamanho de arquivo e de registro, se o cache é ignorado,
se o ``fsync`` entra no tempo, quantas repetições são feitas e em que disco os
sistemas de arquivos ficam. Os outros módulos só leem estas definições.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

#: Relatórios que o IOzone gera para cada teste selecionado com ``-i``.
#: Os nomes são os do bloco "Excel output" produzido pela opção ``-R``.
REPORTS_BY_TEST: dict[int, tuple[str, ...]] = {
    0: ("Writer report", "Re-writer report"),
    1: ("Reader report", "Re-Reader report"),
    2: ("Random read report", "Random write report"),
}

#: Nome em português de cada teste, usado em tabelas e gráficos.
TEST_LABELS: dict[int, str] = {
    0: "Escrita sequencial",
    1: "Leitura sequencial",
    2: "Acesso aleatório",
}

#: Nome em português de cada relatório, usado em tabelas e gráficos.
REPORT_LABELS: dict[str, str] = {
    "Writer report": "Escrita",
    "Re-writer report": "Reescrita",
    "Reader report": "Leitura",
    "Re-Reader report": "Releitura",
    "Random read report": "Leitura aleatória",
    "Random write report": "Escrita aleatória",
}


@dataclass(frozen=True)
class FileSystemProfile:
    """Sistema de arquivos montado onde o IOzone grava o arquivo de teste.

    Attributes:
        name: Identificador curto, usado em nomes de pastas e na linha de comando.
        label: Nome para tabelas e gráficos.
        mount_point: Ponto de montagem criado por ``scripts/filesystems.sh``.
    """

    name: str
    label: str
    mount_point: Path

    @property
    def test_file(self) -> Path:
        """Caminho do arquivo temporário que o IOzone cria e apaga no fim."""
        return self.mount_point / "iozone.tmp"


#: Registro dos sistemas de arquivos disponíveis para ``run_benchmark.py``.
#: A ordem é a mesma das cores nos gráficos.
FILESYSTEMS: dict[str, FileSystemProfile] = {
    "ext4": FileSystemProfile("ext4", "ext4", Path("/mnt/iozone/ext4")),
    "fat32": FileSystemProfile("fat32", "FAT32", Path("/mnt/iozone/fat32")),
}


@dataclass(frozen=True)
class BenchmarkPlan:
    """Parâmetros de uma rodada do IOzone.

    Attributes:
        tests: Testes do IOzone (opção ``-i``); o teste 0 é obrigatório.
        file_size_kb: Tamanho do arquivo de teste em KB (opção ``-s``).
        record_sizes_kb: Tamanhos de registro em KB (uma opção ``-r`` para cada).
        direct_io: Se verdadeiro, usa O_DIRECT (opção ``-I``) para não medir o cache.
        include_flush: Se verdadeiro, inclui o ``fsync`` no tempo de escrita (opção ``-e``).
        repetitions: Quantas rodadas fazer por sistema de arquivos.
    """

    tests: tuple[int, ...] = (0, 1, 2)
    file_size_kb: int = 256 * 1024
    record_sizes_kb: tuple[int, ...] = (4, 64, 1024)
    direct_io: bool = True
    include_flush: bool = False
    repetitions: int = 5

    def __post_init__(self) -> None:
        """Rejeita planos que o IOzone não executa ou que o parser não entende.

        Raises:
            ValueError: Se algum parâmetro estiver fora do suportado.
        """
        if self.tests != tuple(range(len(self.tests))) or not self.tests:
            raise ValueError("Os testes devem ser 0, 1, 2... em ordem, começando pelo 0.")
        if any(test not in REPORTS_BY_TEST for test in self.tests):
            raise ValueError(f"Testes suportados: {sorted(REPORTS_BY_TEST)}.")
        if self.file_size_kb <= 0 or self.repetitions <= 0:
            raise ValueError("Tamanho do arquivo e repetições devem ser positivos.")
        if not self.record_sizes_kb or any(
            size <= 0 or size > self.file_size_kb for size in self.record_sizes_kb
        ):
            raise ValueError("Cada registro deve ser positivo e caber no arquivo.")

    @property
    def reports(self) -> tuple[str, ...]:
        """Relatórios esperados na saída, na ordem das colunas do IOzone."""
        return tuple(report for test in self.tests for report in REPORTS_BY_TEST[test])


@dataclass(frozen=True)
class Scenario:
    """Um plano de medição com nome, usado como pasta em ``results/``.

    Attributes:
        name: Identificador curto, usado na pasta ``results/<name>/`` e na linha de comando.
        label: Descrição para tabelas e gráficos.
        plan: Plano das rodadas deste cenário.
    """

    name: str
    label: str
    plan: BenchmarkPlan


#: Cenários medidos no trabalho. ``direct`` contorna o cache de páginas e mede o
#: caminho até o disco; ``cached`` usa o cache, como um programa comum, e conta o
#: ``fsync`` no tempo de escrita, onde journaling e alocação pesam.
SCENARIOS: dict[str, Scenario] = {
    "direct": Scenario("direct", "O_DIRECT, sem cache de páginas", BenchmarkPlan()),
    "cached": Scenario(
        "cached",
        "Com cache de páginas e fsync no tempo",
        BenchmarkPlan(direct_io=False, include_flush=True),
    ),
}


@dataclass(frozen=True)
class Testbed:
    """Bancada: o disco onde ficam os dois sistemas de arquivos, usado como pasta em ``results/``.

    Os cenários são os mesmos em todas as bancadas; só o tamanho do arquivo de
    teste muda, para caber no tempo que o disco leva, e uma bancada de controle
    pode rodar só parte dos testes.

    Attributes:
        name: Identificador curto, usado na pasta ``results/<name>/`` e na linha de comando.
        label: Descrição para tabelas e gráficos.
        file_size_kb: Tamanho do arquivo de teste nesta bancada, em KB.
        loop: Se os sistemas de arquivos ficam em dispositivos loop (imagens) e
            não direto nas partições de um disco; ``run_benchmark.py`` confere a
            montagem contra isto antes de cada rodada.
        tests: Se dado, substitui os testes do IOzone dos cenários (ex.: ``(0,)``
            para medir só escrita e reescrita).
    """

    name: str
    label: str
    file_size_kb: int
    loop: bool
    tests: tuple[int, ...] | None = None

    def scenario(self, name: str) -> Scenario:
        """Um cenário de ``SCENARIOS`` com o tamanho de arquivo desta bancada.

        Args:
            name: Nome do cenário (ex.: ``"direct"``).

        Returns:
            O cenário, com o plano ajustado e a bancada no rótulo.
        """
        base = SCENARIOS[name]
        plan = replace(base.plan, file_size_kb=self.file_size_kb)
        if self.tests is not None:
            plan = replace(plan, tests=self.tests)
        return Scenario(base.name, f"{base.label}, {self.label}", plan)


#: Bancadas medidas no trabalho; a primeira é a padrão de ``run_benchmark.py``.
#: ``pendrive`` usa duas partições do mesmo pen drive USB (passado ao WSL pelo
#: usbipd), com o ext4 na partição 1 e o FAT32 na 2; ``pendrive-invertido`` é o
#: controle da posição, com a ordem trocada e só o teste de escrita, onde as
#: diferenças apareceram; ``wsl-loop`` usou imagens loop no disco virtual do WSL,
#: num SSD NVMe.
#: No pen drive o arquivo é de 64 MB porque a escrita aleatória de 4 KB fica em
#: torno de 0,3 MB/s; o O_DIRECT dispensa um arquivo maior que a RAM, e no
#: cenário com cache os dois tamanhos cabem nela.
TESTBEDS: dict[str, Testbed] = {
    "pendrive": Testbed("pendrive", "pen drive USB", 64 * 1024, loop=False),
    "pendrive-invertido": Testbed(
        "pendrive-invertido", "pen drive USB, FAT32 na partição 1", 64 * 1024, loop=False, tests=(0,)
    ),
    "wsl-loop": Testbed("wsl-loop", "imagens loop no disco do WSL", 256 * 1024, loop=True),
}
