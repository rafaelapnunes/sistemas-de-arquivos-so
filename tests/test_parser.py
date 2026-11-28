"""Testes da leitura e validação da saída do IOzone, sobre a fixture real."""

import pytest
from conftest import SMALL_FLUSH_PLAN, SMALL_PLAN

from iozone_bench.parser import (
    InvalidOutputError,
    Measurement,
    parse_excel_report,
    parse_result_table,
    validate_output,
)
from iozone_bench.plan import BenchmarkPlan


def test_excel_report_has_one_measurement_per_report_and_record(output):
    assert len(parse_excel_report(output)) == 6 * 3


def test_excel_report_reads_first_write_value(output):
    assert parse_excel_report(output)[0] == Measurement("Writer report", 4096, 4, 18302)


def test_excel_report_reads_last_random_write_value(output):
    assert parse_excel_report(output)[-1] == Measurement("Random write report", 4096, 1024, 260511)


def test_table_and_excel_report_agree(output):
    key = lambda m: (m.report, m.record_size_kb)  # noqa: E731
    assert sorted(parse_result_table(output, SMALL_PLAN), key=key) == sorted(
        parse_excel_report(output), key=key
    )


def test_valid_output_returns_excel_measurements(output):
    assert validate_output(output, SMALL_PLAN) == parse_excel_report(output)


def test_rejects_output_in_operations_per_second(output):
    with pytest.raises(InvalidOutputError, match="Unidade"):
        validate_output(output.replace("Output is in kBytes/sec", "Output is in ops/sec"), SMALL_PLAN)


def test_rejects_output_without_direct_io_when_plan_requires_it(output):
    with pytest.raises(InvalidOutputError, match="O_DIRECT"):
        validate_output(output.replace("O_DIRECT feature enabled", ""), SMALL_PLAN)


def test_rejects_direct_io_output_when_plan_uses_cache(output):
    plan = BenchmarkPlan(file_size_kb=4096, direct_io=False)
    with pytest.raises(InvalidOutputError, match="O_DIRECT"):
        validate_output(output, plan)


def test_accepts_real_output_with_flush_in_timing(flush_output):
    assert len(validate_output(flush_output, SMALL_FLUSH_PLAN)) == 6 * 3


def test_rejects_output_without_flush_when_plan_requires_it(output):
    plan = BenchmarkPlan(file_size_kb=4096, direct_io=True, include_flush=True)
    with pytest.raises(InvalidOutputError, match="fsync"):
        validate_output(output, plan)


def test_rejects_output_with_flush_when_plan_does_not_ask(flush_output):
    plan = BenchmarkPlan(file_size_kb=4096, direct_io=False)
    with pytest.raises(InvalidOutputError, match="fsync"):
        validate_output(flush_output, plan)


def test_rejects_output_missing_a_planned_record_size(output):
    plan = BenchmarkPlan(file_size_kb=4096, record_sizes_kb=(4, 8, 64, 1024))
    with pytest.raises(InvalidOutputError, match="faltando"):
        validate_output(output, plan)


def test_rejects_excel_block_that_disagrees_with_table(output):
    head, excel = output.split("Excel output is below:")
    tampered = head + "Excel output is below:" + excel.replace("18302", "18303", 1)
    with pytest.raises(InvalidOutputError, match="discordam"):
        validate_output(tampered, SMALL_PLAN)


def test_rejects_output_without_excel_block(output):
    with pytest.raises(InvalidOutputError, match="Excel"):
        validate_output(output.split("Excel output is below:")[0], SMALL_PLAN)
