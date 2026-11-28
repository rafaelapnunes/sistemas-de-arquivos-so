"""Gráficos de barras agrupadas comparando os sistemas de arquivos.

Uma figura por teste do IOzone, com um painel por relatório (ex.: escrita e
reescrita). O eixo x tem os tamanhos de registro e cada sistema de arquivos é
uma barra com o desvio padrão das rodadas. O eixo y é logarítmico, porque a
vazão com registro de 4 KB fica uma ou duas ordens de grandeza abaixo da de 1 MB.
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (o backend precisa vir antes)

from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator  # noqa: E402

from iozone_bench.analysis import Summary  # noqa: E402
from iozone_bench.plan import (  # noqa: E402
    FILESYSTEMS,
    REPORT_LABELS,
    REPORTS_BY_TEST,
    TEST_LABELS,
)

#: Cores categóricas em ordem fixa (validadas para daltonismo), uma por
#: sistema de arquivos na ordem de ``FILESYSTEMS``.
SERIES_COLORS = ("#257de0", "#f47230")
#: Textura por série, para que a identidade não dependa só da cor.
SERIES_HATCHES = ("", "//")
TEXT_COLOR = "#191919"
MUTED_COLOR = "#666666"
GRID_COLOR = "#e5e5e5"
KB_PER_MIB = 1024


def plot_test(summaries: list[Summary], test: int, path: Path, scenario_label: str) -> None:
    """Desenha a figura de um teste do IOzone e grava em PNG.

    Args:
        summaries: Saída de ``analysis.summarize``.
        test: Número do teste (chave de ``REPORTS_BY_TEST``).
        path: Arquivo PNG de destino.
        scenario_label: Descrição do cenário, mostrada no título.
    """
    reports = REPORTS_BY_TEST[test]
    filesystems = [name for name in FILESYSTEMS if any(s.filesystem == name for s in summaries)]
    records = sorted({s.record_size_kb for s in summaries})
    by_key = {(s.filesystem, s.report, s.record_size_kb): s for s in summaries}

    figure, axes = plt.subplots(1, len(reports), figsize=(10, 4), sharey=True)
    width = 0.8 / max(len(filesystems), 1)
    for axis, report in zip(axes, reports):
        for slot, name in enumerate(filesystems):
            cells = [by_key.get((name, report, record)) for record in records]
            positions = [i + (slot - (len(filesystems) - 1) / 2) * width for i in range(len(records))]
            axis.bar(
                positions,
                [c.mean_kbps / KB_PER_MIB if c else 0 for c in cells],
                width=width - 0.04,
                yerr=[(c.stdev_kbps or 0) / KB_PER_MIB if c else 0 for c in cells],
                color=SERIES_COLORS[slot],
                hatch=SERIES_HATCHES[slot],
                edgecolor="white",
                linewidth=0,
                error_kw={"ecolor": MUTED_COLOR, "elinewidth": 1, "capsize": 3},
                label=FILESYSTEMS[name].label,
            )
        axis.set_title(REPORT_LABELS[report], color=TEXT_COLOR, fontsize=11)
        axis.set_xticks(range(len(records)), [_record_label(r) for r in records])
        axis.set_xlabel("Tamanho do registro", color=MUTED_COLOR)
        axis.set_yscale("log")
        axis.grid(axis="y", color=GRID_COLOR, linewidth=0.8)
        axis.set_axisbelow(True)
        axis.tick_params(colors=MUTED_COLOR)
        for side in ("top", "right"):
            axis.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            axis.spines[side].set_color(GRID_COLOR)
    low, high = axes[0].get_ylim()
    axes[0].yaxis.set_major_locator(FixedLocator(_log_ticks(low, high)))
    axes[0].yaxis.set_minor_locator(NullLocator())
    axes[0].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",")))
    axes[0].set_ylabel("Vazão (MiB/s, escala log)", color=MUTED_COLOR)
    axes[0].legend(frameon=False)
    figure.suptitle(f"{TEST_LABELS[test]} ({scenario_label})", color=TEXT_COLOR, fontsize=13)
    figure.tight_layout()
    figure.savefig(path, dpi=150, facecolor="white")
    plt.close(figure)


def _log_ticks(low: float, high: float) -> list[float]:
    """Marcas redondas entre ``low`` e ``high``, para eixos log.

    O matplotlib rotula as marcas secundárias (ex.: "6 × 10¹") quando o eixo cobre
    menos de uma década; marcas fixas mantêm o mesmo estilo em qualquer faixa.
    Usa 1, 2, 5, 10...; se isso der menos de três marcas, usa a série mais fina
    1, 1,5, 2, 3, 5, 7, 10...
    """
    decades = range(math.floor(math.log10(low)), math.ceil(math.log10(high)) + 1)
    for mantissas in ((1, 2, 5), (1, 1.5, 2, 3, 5, 7)):
        ticks = [m * 10**e for e in decades for m in mantissas if low <= m * 10**e <= high]
        if len(ticks) >= 3:
            break
    return ticks


def _record_label(record_kb: int) -> str:
    """Formata o tamanho do registro (ex.: 4 -> "4 KB", 1024 -> "1 MB")."""
    return f"{record_kb // 1024} MB" if record_kb % 1024 == 0 else f"{record_kb} KB"
