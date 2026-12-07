"""Desenha o gráfico de desempenho do GFS usado no texto e nos slides da Parte 1.

Os números são os dos micro-benchmarks da seção 6.1 do artigo (Ghemawat,
Gobioff e Leung, SOSP 2003): vazão agregada com 1 e com 16 clientes e o limite
teórico imposto pela rede. Uso: ``python scripts/gfs_figures.py``.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUTPUT = Path(__file__).resolve().parent.parent / "docs" / "figuras" / "gfs-desempenho.png"

OPERATIONS = ("Leitura", "Escrita", "Record append")
#: Vazão agregada medida (MB/s) com 1 e com 16 clientes.
MEASURED = {"1 cliente": (10.0, 6.3, 6.0), "16 clientes": (94.0, 35.0, 4.8)}
#: Limite teórico (MB/s) com 1 e com 16 clientes; o artigo não dá um número
#: para o record append, limitado pela rede dos chunkservers do último chunk.
LIMITS = {"1 cliente": (12.5, 12.5, None), "16 clientes": (125.0, 67.0, None)}

COLORS = ("#257de0", "#f47230")
HATCHES = ("", "//")
TEXT, MUTED, GRID = "#191919", "#666666", "#e5e5e5"


def main() -> None:
    """Gera ``docs/figuras/gfs-desempenho.png``."""
    figure, axis = plt.subplots(figsize=(7.2, 3.6), dpi=200)
    width = 0.36
    for index, (series, values) in enumerate(MEASURED.items()):
        offset = (index - 0.5) * (width + 0.03)
        xs = [x + offset for x in range(len(OPERATIONS))]
        axis.bar(
            xs, values, width, label=series, color=COLORS[index], hatch=HATCHES[index],
            edgecolor="white", linewidth=0.8, zorder=2,
        )
        for x, value, limit in zip(xs, values, LIMITS[series]):
            text = (f"{value:.1f}" if value < 10 else f"{value:g}").replace(".", ",")
            axis.annotate(
                text, (x, limit if limit is not None and 0 <= limit - value < 5 else value), xytext=(0, 3),
                textcoords="offset points", ha="center", fontsize=8, color=TEXT,
            )
            if limit is not None:
                axis.hlines(limit, x - width / 2, x + width / 2, colors=TEXT, linestyles=(0, (3, 2)),
                            linewidth=1.1, zorder=3)
    axis.plot([], [], color=TEXT, linestyle=(0, (3, 2)), linewidth=1.1, label="limite teórico da rede")
    axis.set_xticks(range(len(OPERATIONS)), OPERATIONS, color=TEXT)
    axis.set_ylabel("Vazão agregada (MB/s)", color=MUTED)
    axis.set_ylim(0, 135)
    axis.grid(axis="y", color=GRID, zorder=0)
    axis.tick_params(colors=MUTED, length=0)
    for side in ("top", "right", "left"):
        axis.spines[side].set_visible(False)
    axis.spines["bottom"].set_color(GRID)
    axis.legend(frameon=False, fontsize=8.5, loc="upper right")
    figure.tight_layout()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(OUTPUT)
    print(f"{OUTPUT} gerado")


if __name__ == "__main__":
    main()
