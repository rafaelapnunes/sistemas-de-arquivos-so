"""Testes da execução do IOzone, com um executável falso que imprime a fixture."""

import json
import sys
from pathlib import Path

import pytest
from conftest import FIXTURE, SMALL_PLAN

from iozone_bench.parser import InvalidOutputError
from iozone_bench.plan import BenchmarkPlan, FileSystemProfile
from iozone_bench.runner import (
    build_command,
    check_device,
    interleave,
    meta_path,
    next_run_path,
    resolve_iozone,
    run_once,
)


def fake_iozone(folder: Path, text_source: Path) -> str:
    """Cria um executável que ignora os argumentos e imprime ``text_source``."""
    script = folder / "fake_iozone"
    script.write_text(
        f"#!{sys.executable}\nimport sys\nsys.stdout.write(open({str(text_source)!r}).read())\n"
    )
    script.chmod(0o755)
    return str(script)


@pytest.fixture
def filesystem(tmp_path) -> FileSystemProfile:
    """Sistema de arquivos falso numa pasta temporária (não é ponto de montagem)."""
    return FileSystemProfile("ext4", "ext4", tmp_path / "mnt")


def test_iozone_found_on_path_is_returned_by_name(tmp_path, monkeypatch):
    (tmp_path / "iozone").write_text("#!/bin/sh\n")
    (tmp_path / "iozone").chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.delenv("IOZONE", raising=False)
    assert resolve_iozone() == "iozone"


def test_command_has_tests_sizes_direct_io_and_report():
    assert build_command("iozone", SMALL_PLAN, Path("/mnt/x/iozone.tmp")) == [
        "iozone", "-i", "0", "-i", "1", "-i", "2", "-s", "4096k",
        "-r", "4k", "-r", "64k", "-r", "1024k", "-I", "-R", "-f", "/mnt/x/iozone.tmp",
    ]  # fmt: skip


def test_command_omits_direct_io_when_disabled():
    plan = BenchmarkPlan(direct_io=False)
    assert "-I" not in build_command("iozone", plan, Path("/x"))


def test_command_adds_flush_flag_when_plan_times_fsync():
    plan = BenchmarkPlan(direct_io=False, include_flush=True)
    command = build_command("iozone", plan, Path("/x"))
    assert ("-e" in command, "-I" in command) == (True, False)


def test_interleave_alternates_filesystems_each_repetition():
    assert interleave(["ext4", "fat32"], 2) == [(1, "ext4"), (1, "fat32"), (2, "ext4"), (2, "fat32")]


def test_meta_path_sits_next_to_output():
    assert meta_path(Path("raw/ext4/run-007.txt")) == Path("raw/ext4/run-007.meta.json")


def test_first_run_is_numbered_one(tmp_path):
    assert next_run_path(tmp_path, "ext4") == tmp_path / "ext4" / "run-001.txt"


def test_invalid_runs_also_consume_numbers(tmp_path):
    (tmp_path / "ext4").mkdir()
    (tmp_path / "ext4" / "run-001.invalid.txt").write_text("")
    assert next_run_path(tmp_path, "ext4").name == "run-002.txt"


def test_refuses_filesystem_that_is_not_mounted(tmp_path, filesystem):
    with pytest.raises(RuntimeError, match="montado"):
        run_once("iozone", SMALL_PLAN, filesystem, tmp_path / "raw")


def test_valid_run_is_saved_unchanged(tmp_path, filesystem):
    result = run_once(
        fake_iozone(tmp_path, FIXTURE), SMALL_PLAN, filesystem, tmp_path / "raw", require_mount=False
    )
    assert result.output_path.read_text(encoding="utf-8") == FIXTURE.read_text(encoding="utf-8")


def test_valid_run_writes_metadata_with_command_and_duration(tmp_path, filesystem):
    result = run_once(
        fake_iozone(tmp_path, FIXTURE), SMALL_PLAN, filesystem, tmp_path / "raw", require_mount=False
    )
    metadata = json.loads(meta_path(result.output_path).read_text(encoding="utf-8"))
    assert (metadata["filesystem"], metadata["command"][1:3], metadata["elapsed_s"] >= 0) == (
        "ext4", ["-i", "0"], True
    )


def test_second_run_does_not_overwrite_first(tmp_path, filesystem):
    iozone = fake_iozone(tmp_path, FIXTURE)
    run_once(iozone, SMALL_PLAN, filesystem, tmp_path / "raw", require_mount=False)
    second = run_once(iozone, SMALL_PLAN, filesystem, tmp_path / "raw", require_mount=False)
    assert second.output_path.name == "run-002.txt"


def test_invalid_run_is_kept_apart_and_raises(tmp_path, filesystem):
    broken = tmp_path / "broken.txt"
    broken.write_text("iozone test complete.\n")
    with pytest.raises(InvalidOutputError):
        run_once(
            fake_iozone(tmp_path, broken), SMALL_PLAN, filesystem, tmp_path / "raw", require_mount=False
        )
    assert sorted(p.name for p in (tmp_path / "raw" / "ext4").iterdir()) == [
        "run-001.invalid.meta.json",
        "run-001.invalid.txt",
    ]


@pytest.mark.parametrize(("source", "loop"), [("/dev/loop0", True), ("/dev/sde1", False)])
def test_device_matching_the_testbed_is_accepted(source, loop):
    check_device(source, loop)


@pytest.mark.parametrize(("source", "loop"), [("/dev/loop0", False), ("/dev/sde1", True)])
def test_device_from_another_testbed_is_refused(source, loop):
    with pytest.raises(RuntimeError):
        check_device(source, loop)
