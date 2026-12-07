"""Agregação das rodadas e comparação entre os sistemas de arquivos.

Lê as saídas válidas em ``results/<bancada>/<cenário>/raw/<fs>/run-NNN.txt``,
calcula a média e o desvio padrão de cada combinação (sistema de arquivos,
relatório, registro) e a razão entre as médias de dois sistemas de arquivos,
com intervalo de confiança de 95%.
"""

from __future__ import annotations

import csv
import statistics
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from iozone_bench.parser import Measurement, validate_output
from iozone_bench.plan import REPORT_LABELS, BenchmarkPlan
from iozone_bench.runner import RUN_GLOB
from iozone_bench.stats import ratio_interval


@dataclass(frozen=True)
class Summary:
    """Estatísticas de uma combinação (sistema de arquivos, relatório, registro).

    Attributes:
        filesystem: Nome do sistema de arquivos.
        report: Relatório do IOzone (ex.: ``"Writer report"``).
        record_size_kb: Tamanho do registro em KB.
        runs: Número de rodadas agregadas.
        mean_kbps: Média da vazão em kB/s.
        stdev_kbps: Desvio padrão amostral em kB/s; ``None`` com uma rodada só.
    """

    filesystem: str
    report: str
    record_size_kb: int
    runs: int
    mean_kbps: float
    stdev_kbps: float | None


@dataclass(frozen=True)
class Comparison:
    """Razão entre as médias de dois sistemas de arquivos.

    Attributes:
        report: Relatório do IOzone.
        record_size_kb: Tamanho do registro em KB.
        ratio: Média do numerador dividida pela média do denominador.
        interval: Intervalo de confiança de 95% da razão; ``None`` se algum lado
            tiver uma rodada só.
    """

    report: str
    record_size_kb: int
    ratio: float
    interval: tuple[float, float] | None

    @property
    def differs(self) -> bool:
        """Se o intervalo de confiança exclui 1 (os dois diferem com 95% de confiança)."""
        return self.interval is not None and (self.interval[0] > 1 or self.interval[1] < 1)


def load_runs(raw_dir: Path, plan: BenchmarkPlan) -> dict[str, list[list[Measurement]]]:
    """Carrega e valida todas as rodadas gravadas.

    Args:
        raw_dir: Pasta das saídas brutas, com uma subpasta por sistema de arquivos.
        plan: Plano contra o qual cada rodada é validada.

    Returns:
        Para cada sistema de arquivos (em ordem alfabética), a lista de rodadas;
        cada rodada é a lista de medições de um arquivo ``run-NNN.txt``.

    Raises:
        InvalidOutputError: Se alguma rodada gravada não for válida para o plano.
    """
    runs: dict[str, list[list[Measurement]]] = {}
    for folder in sorted(path for path in raw_dir.iterdir() if path.is_dir()):
        files = sorted(folder.glob(RUN_GLOB))
        if files:
            runs[folder.name] = [
                validate_output(path.read_text(encoding="utf-8"), plan) for path in files
            ]
    return runs


def summarize(runs_by_fs: dict[str, list[list[Measurement]]]) -> list[Summary]:
    """Calcula média e desvio padrão de cada combinação medida.

    Args:
        runs_by_fs: Saída de ``load_runs``.

    Returns:
        Um resumo por (sistema de arquivos, relatório, registro), na ordem de entrada.
    """
    summaries: list[Summary] = []
    for filesystem, runs in runs_by_fs.items():
        values: dict[tuple[str, int], list[int]] = defaultdict(list)
        for run in runs:
            for measurement in run:
                values[(measurement.report, measurement.record_size_kb)].append(
                    measurement.throughput_kbps
                )
        for (report, record), samples in values.items():
            summaries.append(
                Summary(
                    filesystem,
                    report,
                    record,
                    len(samples),
                    statistics.fmean(samples),
                    statistics.stdev(samples) if len(samples) > 1 else None,
                )
            )
    return summaries


def compare(summaries: list[Summary], numerator: str, denominator: str) -> list[Comparison]:
    """Divide as médias de um sistema de arquivos pelas de outro.

    Args:
        summaries: Saída de ``summarize``.
        numerator: Sistema de arquivos no numerador (ex.: ``"ext4"``).
        denominator: Sistema de arquivos no denominador (ex.: ``"fat32"``).

    Returns:
        Uma razão para cada (relatório, registro) presente nos dois; razão maior
        que 1 indica que o numerador foi mais rápido.
    """
    by_key = {(s.filesystem, s.report, s.record_size_kb): s for s in summaries}
    comparisons = []
    for top in summaries:
        bottom = by_key.get((denominator, top.report, top.record_size_kb))
        if top.filesystem != numerator or bottom is None:
            continue
        interval = None
        if top.stdev_kbps is not None and bottom.stdev_kbps is not None:
            interval = ratio_interval(
                top.mean_kbps, top.stdev_kbps, top.runs, bottom.mean_kbps, bottom.stdev_kbps, bottom.runs
            )
        comparisons.append(
            Comparison(top.report, top.record_size_kb, top.mean_kbps / bottom.mean_kbps, interval)
        )
    return comparisons


def write_summary_csv(summaries: list[Summary], path: Path) -> None:
    """Grava os resumos em CSV, com vazões em kB/s arredondadas para inteiro.

    Args:
        summaries: Saída de ``summarize``.
        path: Arquivo CSV de destino (sobrescrito, pois é derivado das saídas brutas).
    """
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            ["sistema_de_arquivos", "operacao", "registro_kb", "rodadas", "media_kbps", "desvio_kbps"]
        )
        for s in summaries:
            writer.writerow(
                [
                    s.filesystem,
                    REPORT_LABELS[s.report],
                    s.record_size_kb,
                    s.runs,
                    round(s.mean_kbps),
                    "" if s.stdev_kbps is None else round(s.stdev_kbps),
                ]
            )


def write_comparison_csv(comparisons: list[Comparison], path: Path) -> None:
    """Grava as razões entre sistemas de arquivos em CSV, com duas casas decimais.

    Args:
        comparisons: Saída de ``compare``.
        path: Arquivo CSV de destino (sobrescrito, pois é derivado).
    """
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["operacao", "registro_kb", "razao", "ic95_inf", "ic95_sup", "difere"])
        for c in comparisons:
            low, high = (f"{v:.2f}" for v in c.interval) if c.interval else ("", "")
            writer.writerow(
                [
                    REPORT_LABELS[c.report],
                    c.record_size_kb,
                    f"{c.ratio:.2f}",
                    low,
                    high,
                    ("sim" if c.differs else "não") if c.interval else "",
                ]
            )
