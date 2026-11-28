"""Testes da agregação, da comparação e dos gráficos."""

import shutil

from conftest import FIXTURE, SMALL_PLAN

from iozone_bench.analysis import compare, load_runs, summarize, write_summary_csv
from iozone_bench.parser import Measurement
from iozone_bench.plots import _log_ticks, plot_test


def run(value: int) -> list[Measurement]:
    """Uma rodada com uma única medição de escrita com registro de 4 KB."""
    return [Measurement("Writer report", 4096, 4, value)]


def test_mean_of_two_runs():
    (summary,) = summarize({"ext4": [run(100), run(300)]})
    assert summary.mean_kbps == 200


def test_sample_stdev_of_two_runs():
    (summary,) = summarize({"ext4": [run(100), run(300)]})
    assert round(summary.stdev_kbps, 3) == 141.421


def test_stdev_is_none_with_a_single_run():
    (summary,) = summarize({"ext4": [run(100)]})
    assert summary.stdev_kbps is None


def test_ratio_divides_numerator_mean_by_denominator_mean():
    summaries = summarize({"ext4": [run(300)], "fat32": [run(100)]})
    (comparison,) = compare(summaries, "ext4", "fat32")
    assert comparison.ratio == 3


def test_load_runs_ignores_invalid_runs(tmp_path):
    folder = tmp_path / "ext4"
    folder.mkdir()
    shutil.copy(FIXTURE, folder / "run-001.txt")
    (folder / "run-002.invalid.txt").write_text("lixo")
    assert len(load_runs(tmp_path, SMALL_PLAN)["ext4"]) == 1


def test_summary_csv_uses_portuguese_operation_names(tmp_path):
    path = tmp_path / "summary.csv"
    write_summary_csv(summarize({"ext4": [run(100)]}), path)
    assert path.read_text(encoding="utf-8").splitlines()[1] == "ext4,Escrita,4,1,100,"


def test_plot_writes_png(tmp_path):
    path = tmp_path / "teste-0.png"
    plot_test(summarize({"ext4": [run(100)], "fat32": [run(50)]}), 0, path, "cenário")
    assert path.read_bytes().startswith(b"\x89PNG")


def test_log_ticks_use_one_two_five_over_several_decades():
    assert _log_ticks(5, 700) == [5, 10, 20, 50, 100, 200, 500]


def test_log_ticks_get_finer_within_one_decade():
    assert _log_ticks(55, 175) == [70, 100, 150]
