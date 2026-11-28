"""Leitura e validação da saída de texto do IOzone gerada com a opção ``-R``.

A saída tem duas representações dos mesmos números: a tabela legível (linhas com
``kB reclen write rewrite ...``) e o bloco "Excel output", com um relatório por
operação. ``validate_output`` lê as duas e exige que concordem, o que serve de
conferência independente do parser.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from iozone_bench.plan import BenchmarkPlan

UNITS_LINE = "Output is in kBytes/sec"
DIRECT_IO_LINE = "O_DIRECT feature enabled"
FLUSH_LINE = "Include fsync in write timing"
EXCEL_MARKER = "Excel output is below:"
_REPORT_TITLE = re.compile(r'^"(?P<title>[^"]+ report)"$')
_QUOTED_INT = re.compile(r'"(\d+)"')


class InvalidOutputError(ValueError):
    """A saída do IOzone está incompleta, em outra unidade ou inconsistente."""


@dataclass(frozen=True)
class Measurement:
    """Uma vazão medida pelo IOzone.

    Attributes:
        report: Nome do relatório do IOzone (ex.: ``"Writer report"``).
        file_size_kb: Tamanho do arquivo de teste em KB.
        record_size_kb: Tamanho do registro em KB.
        throughput_kbps: Vazão em kB/s, como o IOzone imprime.
    """

    report: str
    file_size_kb: int
    record_size_kb: int
    throughput_kbps: int


def parse_excel_report(text: str) -> list[Measurement]:
    """Lê o bloco "Excel output" da saída do IOzone.

    Args:
        text: Saída completa do IOzone executado com ``-R``.

    Returns:
        As medições na ordem em que aparecem (relatório, tamanho, registro).

    Raises:
        InvalidOutputError: Se o bloco não existir ou tiver linhas malformadas.
    """
    if EXCEL_MARKER not in text:
        raise InvalidOutputError("Bloco 'Excel output' ausente; o IOzone rodou com -R?")
    lines = [line.strip() for line in text.split(EXCEL_MARKER, 1)[1].splitlines()]

    measurements: list[Measurement] = []
    index = 0
    while index < len(lines):
        title = _REPORT_TITLE.match(lines[index])
        if not title:
            index += 1
            continue
        if index + 1 >= len(lines):
            raise InvalidOutputError(f"Relatório sem cabeçalho: {title['title']}.")
        record_sizes = [int(size) for size in _QUOTED_INT.findall(lines[index + 1])]
        index += 2
        while index < len(lines) and lines[index].startswith('"'):
            file_size, *values = lines[index].split()
            if len(values) != len(record_sizes):
                raise InvalidOutputError(f"Linha incompleta em {title['title']}: {lines[index]!r}.")
            measurements.extend(
                Measurement(title["title"], int(file_size.strip('"')), record, int(value))
                for record, value in zip(record_sizes, values)
            )
            index += 1
    return measurements


def parse_result_table(text: str, plan: BenchmarkPlan) -> list[Measurement]:
    """Lê a tabela legível da saída do IOzone.

    As colunas de valores seguem a ordem de ``plan.reports``. Isso vale porque o
    plano só aceita testes contíguos a partir do 0, que ocupam as primeiras colunas.

    Args:
        text: Saída completa do IOzone.
        plan: Plano usado na rodada, que define quantas colunas esperar.

    Returns:
        As medições na ordem da tabela (tamanho, registro, relatório).

    Raises:
        InvalidOutputError: Se a tabela não existir ou tiver colunas faltando.
    """
    lines = text.splitlines()
    header = next((i for i, line in enumerate(lines) if "reclen" in line.split()), None)
    if header is None:
        raise InvalidOutputError("Tabela de resultados ausente.")

    measurements: list[Measurement] = []
    for line in lines[header + 1 :]:
        fields = line.split()
        if not fields or not all(field.isdigit() for field in fields):
            break
        file_size, record_size, *values = (int(field) for field in fields)
        if len(values) != len(plan.reports):
            raise InvalidOutputError(f"Esperadas {len(plan.reports)} colunas: {line.strip()!r}.")
        measurements.extend(
            Measurement(report, file_size, record_size, value)
            for report, value in zip(plan.reports, values)
        )
    return measurements


def validate_output(text: str, plan: BenchmarkPlan) -> list[Measurement]:
    """Confere a saída de uma rodada contra o plano e devolve as medições.

    A saída é válida quando está em kB/s, usou O_DIRECT e incluiu o ``fsync`` no
    tempo exatamente quando o plano pede, tem exatamente uma medição positiva
    para cada combinação (relatório, registro) do plano com o tamanho de arquivo
    do plano, e a tabela legível concorda com o bloco "Excel output".

    Args:
        text: Saída completa do IOzone.
        plan: Plano usado na rodada.

    Returns:
        As medições do bloco "Excel output".

    Raises:
        InvalidOutputError: Com a lista de problemas encontrados.
    """
    if UNITS_LINE not in text:
        raise InvalidOutputError(f"Unidade inesperada: a linha '{UNITS_LINE}' não aparece.")
    _check_option(text, DIRECT_IO_LINE, plan.direct_io, "O_DIRECT")
    _check_option(text, FLUSH_LINE, plan.include_flush, "fsync no tempo")
    excel = parse_excel_report(text)
    table = parse_result_table(text, plan)

    expected = {
        (report, plan.file_size_kb, record)
        for report in plan.reports
        for record in plan.record_sizes_kb
    }
    found = [(m.report, m.file_size_kb, m.record_size_kb) for m in excel]
    problems: list[str] = []
    if missing := expected - set(found):
        problems.append(f"faltando: {sorted(missing)}")
    if extra := set(found) - expected:
        problems.append(f"não previstas no plano: {sorted(extra)}")
    if len(found) != len(set(found)):
        problems.append("medições repetidas")
    if non_positive := [m for m in excel if m.throughput_kbps <= 0]:
        problems.append(f"vazões não positivas: {non_positive}")
    if sorted(excel, key=_key) != sorted(table, key=_key):
        problems.append("a tabela legível e o bloco 'Excel output' discordam")
    if problems:
        raise InvalidOutputError("Saída inválida: " + "; ".join(problems) + ".")
    return excel


def _check_option(text: str, line: str, expected: bool, name: str) -> None:
    """Confere se a linha que o IOzone imprime para uma opção bate com o plano.

    Args:
        text: Saída completa do IOzone.
        line: Linha que o IOzone imprime quando a opção está ligada.
        expected: Se o plano liga a opção.
        name: Nome da opção para a mensagem de erro.

    Raises:
        InvalidOutputError: Se a opção estiver ligada sem o plano pedir, ou o contrário.
    """
    if (line in text) != expected:
        wanted = "pede" if expected else "não pede"
        found = "não aparece" if expected else "aparece"
        raise InvalidOutputError(f"O plano {wanted} {name}, mas a linha '{line}' {found}.")


def _key(measurement: Measurement) -> tuple[str, int, int]:
    """Chave de ordenação usada para comparar as duas representações."""
    return (measurement.report, measurement.file_size_kb, measurement.record_size_kb)
