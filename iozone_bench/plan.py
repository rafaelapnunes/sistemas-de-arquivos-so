"""Plano de medição e perfis dos sistemas de arquivos avaliados.

Este módulo concentra todas as decisões que afetam os números: quais testes do
IOzone rodam, com que tamanho de arquivo e de registro, se o cache é ignorado e
quantas repetições são feitas. Os outros módulos só leem estas definições.
"""

from __future__ import annotations

from dataclasses import dataclass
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
        repetitions: Quantas rodadas fazer por sistema de arquivos.
    """

    tests: tuple[int, ...] = (0, 1, 2)
    file_size_kb: int = 256 * 1024
    record_sizes_kb: tuple[int, ...] = (4, 64, 1024)
    direct_io: bool = True
    repetitions: int = 3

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


#: Plano usado nas medições do trabalho (decidido na Etapa 2).
DEFAULT_PLAN = BenchmarkPlan()
