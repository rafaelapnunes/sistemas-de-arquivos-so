"""Testes do plano de medição."""

from pathlib import Path

import pytest

from iozone_bench.plan import SCENARIOS, BenchmarkPlan, FileSystemProfile


def test_direct_plan_reports_follow_iozone_column_order():
    assert SCENARIOS["direct"].plan.reports == (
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


def test_direct_scenario_bypasses_cache_without_flush():
    plan = SCENARIOS["direct"].plan
    assert (plan.direct_io, plan.include_flush) == (True, False)


def test_cached_scenario_uses_cache_and_times_flush():
    plan = SCENARIOS["cached"].plan
    assert (plan.direct_io, plan.include_flush) == (False, True)


def test_scenarios_differ_only_in_cache_and_flush():
    direct, cached = SCENARIOS["direct"].plan, SCENARIOS["cached"].plan
    assert (direct.tests, direct.file_size_kb, direct.record_sizes_kb) == (
        cached.tests, cached.file_size_kb, cached.record_sizes_kb
    )


def test_test_file_is_inside_mount_point():
    profile = FileSystemProfile("ext4", "ext4", Path("/mnt/iozone/ext4"))
    assert profile.test_file == Path("/mnt/iozone/ext4/iozone.tmp")
