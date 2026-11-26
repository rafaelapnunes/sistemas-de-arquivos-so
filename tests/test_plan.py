"""Testes do plano de medição."""

from pathlib import Path

import pytest

from iozone_bench.plan import DEFAULT_PLAN, BenchmarkPlan, FileSystemProfile


def test_default_plan_reports_follow_iozone_column_order():
    assert DEFAULT_PLAN.reports == (
        "Writer report",
        "Re-writer report",
        "Reader report",
        "Re-Reader report",
        "Random read report",
        "Random write report",
    )


def test_plan_rejects_tests_that_do_not_start_at_zero():
    with pytest.raises(ValueError):
        BenchmarkPlan(tests=(1, 2))


def test_plan_rejects_record_larger_than_file():
    with pytest.raises(ValueError):
        BenchmarkPlan(file_size_kb=4, record_sizes_kb=(8,))


def test_test_file_is_inside_mount_point():
    profile = FileSystemProfile("ext4", "ext4", Path("/mnt/iozone/ext4"))
    assert profile.test_file == Path("/mnt/iozone/ext4/iozone.tmp")
