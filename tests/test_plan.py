"""Testes do plano de medição."""

from pathlib import Path

import pytest

from iozone_bench.plan import SCENARIOS, TESTBEDS, BenchmarkPlan, FileSystemProfile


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


def test_pendrive_is_the_default_testbed_with_64_mb_file():
    testbed = next(iter(TESTBEDS.values()))
    assert (testbed.name, testbed.file_size_kb, testbed.loop) == ("pendrive", 64 * 1024, False)


def test_wsl_loop_testbed_keeps_the_256_mb_file_of_its_runs():
    assert (TESTBEDS["wsl-loop"].file_size_kb, TESTBEDS["wsl-loop"].loop) == (256 * 1024, True)


@pytest.mark.parametrize("name", list(SCENARIOS))
def test_testbed_changes_only_the_file_size_of_a_scenario(name):
    base = SCENARIOS[name].plan
    plan = TESTBEDS["pendrive"].scenario(name).plan
    assert plan.file_size_kb == 64 * 1024
    assert (plan.tests, plan.record_sizes_kb, plan.direct_io, plan.include_flush, plan.repetitions) == (
        base.tests, base.record_sizes_kb, base.direct_io, base.include_flush, base.repetitions
    )


def test_testbed_scenario_label_names_the_testbed():
    scenario = TESTBEDS["pendrive"].scenario("direct")
    assert scenario.name == "direct" and scenario.label.endswith(", pen drive USB")


def test_inverted_testbed_only_runs_the_write_test_on_partitions():
    testbed = TESTBEDS["pendrive-invertido"]
    plan = testbed.scenario("cached").plan
    assert (plan.tests, plan.reports, plan.file_size_kb, testbed.loop) == (
        (0,), ("Writer report", "Re-writer report"), 64 * 1024, False
    )
