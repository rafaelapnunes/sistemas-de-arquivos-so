"""Execução do IOzone e gravação protegida das saídas brutas.

Cada rodada vira um arquivo novo em ``results/<bancada>/<cenário>/raw/<fs>/run-NNN.txt``.
Nenhum arquivo existente é sobrescrito, e uma saída só recebe esse nome depois
de passar por ``validate_output``; se falhar, é guardada como
``run-NNN.invalid.txt`` para diagnóstico e fica fora da análise. Ao lado de
cada saída fica um ``.meta.json`` com o horário, a duração, a linha de comando,
o kernel, a montagem e o disco.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from iozone_bench.environment import describe
from iozone_bench.parser import InvalidOutputError, validate_output
from iozone_bench.plan import BenchmarkPlan, FileSystemProfile

RUN_GLOB = "run-[0-9][0-9][0-9].txt"
META_SUFFIX = ".meta.json"


@dataclass(frozen=True)
class RunResult:
    """Resultado de uma rodada válida.

    Attributes:
        output_path: Arquivo onde a saída bruta foi gravada.
        elapsed_s: Duração da rodada em segundos (relógio de parede).
    """

    output_path: Path
    elapsed_s: float


def build_command(iozone: str, plan: BenchmarkPlan, test_file: Path) -> list[str]:
    """Monta a linha de comando do IOzone para um plano.

    Args:
        iozone: Executável do IOzone.
        plan: Plano da rodada.
        test_file: Arquivo temporário de teste, dentro do sistema de arquivos avaliado.

    Returns:
        A lista de argumentos para ``subprocess.run``.
    """
    command = [iozone]
    for test in plan.tests:
        command += ["-i", str(test)]
    command += ["-s", f"{plan.file_size_kb}k"]
    for record in plan.record_sizes_kb:
        command += ["-r", f"{record}k"]
    if plan.direct_io:
        command.append("-I")
    if plan.include_flush:
        command.append("-e")
    command += ["-R", "-f", str(test_file)]
    return command


def interleave(names: Sequence[str], repetitions: int) -> list[tuple[int, str]]:
    """Ordem das rodadas, alternando os sistemas de arquivos a cada repetição.

    Args:
        names: Sistemas de arquivos, na ordem em que cada repetição os percorre.
        repetitions: Quantas rodadas fazer em cada um.

    Returns:
        Pares (repetição, sistema), ex.: ``[(1, "ext4"), (1, "fat32"), (2, "ext4"), ...]``.
    """
    return [(repetition, name) for repetition in range(1, repetitions + 1) for name in names]


def next_run_path(raw_dir: Path, fs_name: str) -> Path:
    """Escolhe o próximo nome livre ``run-NNN.txt`` para um sistema de arquivos.

    Args:
        raw_dir: Pasta das saídas brutas (ex.: ``results/pendrive/direct/raw``).
        fs_name: Nome do sistema de arquivos (subpasta).

    Returns:
        O caminho do próximo arquivo, numerado depois do maior já usado,
        contando também as rodadas inválidas.
    """
    folder = raw_dir / fs_name
    used = [int(path.name[4:7]) for path in folder.glob("run-[0-9][0-9][0-9]*.txt")]
    return folder / f"run-{max(used, default=0) + 1:03d}.txt"


def resolve_iozone(executable: str | None = None) -> str:
    """Encontra o executável do IOzone.

    Args:
        executable: Caminho explícito; se ausente, usa a variável ``IOZONE`` ou o PATH.

    Returns:
        O executável como foi pedido: só o nome, quando vem do PATH, para que a
        linha de comando gravada na saída bruta não exponha a pasta do usuário;
        ou o caminho explícito, quando foi dado um.

    Raises:
        FileNotFoundError: Se o IOzone não for encontrado.
    """
    candidate = executable or os.environ.get("IOZONE") or "iozone"
    if shutil.which(candidate) is None:
        raise FileNotFoundError(
            f"IOzone não encontrado ({candidate}); rode scripts/install_iozone.sh."
        )
    return candidate


def check_device(source: str, loop: bool) -> None:
    """Confere se a montagem é da bancada pedida (imagem loop ou partição de disco).

    Args:
        source: Dispositivo montado (ex.: ``/dev/loop0`` ou ``/dev/sde1``).
        loop: Se a bancada usa dispositivos loop.

    Raises:
        RuntimeError: Se o dispositivo não for do tipo que a bancada usa; sem
            isto, uma rodada no disco errado entraria na pasta da bancada.
    """
    if source.startswith("/dev/loop") != loop:
        expected = "um dispositivo loop" if loop else "uma partição de disco, não um loop"
        raise RuntimeError(f"a montagem vem de {source}, mas a bancada usa {expected}.")


def run_once(
    iozone: str,
    plan: BenchmarkPlan,
    filesystem: FileSystemProfile,
    raw_dir: Path,
    require_mount: bool = True,
    loop: bool | None = None,
) -> RunResult:
    """Roda o IOzone uma vez e grava a saída se ela for válida.

    Args:
        iozone: Executável do IOzone (ver ``resolve_iozone``).
        plan: Plano da rodada.
        filesystem: Sistema de arquivos onde o arquivo de teste é criado.
        raw_dir: Pasta das saídas brutas.
        require_mount: Exige que ``filesystem.mount_point`` seja um ponto de
            montagem; só os testes desligam esta proteção.
        loop: Se dado, exige que a montagem venha (``True``) ou não (``False``)
            de um dispositivo loop; ver ``check_device``.

    Returns:
        O caminho da saída gravada e a duração da rodada.

    Raises:
        RuntimeError: Se o sistema de arquivos não estiver montado, vier do
            dispositivo errado para a bancada ou se o IOzone falhar.
        InvalidOutputError: Se a saída não passar na validação; ela é gravada
            como ``run-NNN.invalid.txt``.
    """
    if require_mount and not os.path.ismount(filesystem.mount_point):
        raise RuntimeError(
            f"{filesystem.mount_point} não está montado; rode 'sudo scripts/filesystems.sh "
            "up pendrive /dev/sdX' (ou 'mount pendrive /dev/sdX', ou 'up loop')."
        )
    environment = describe(filesystem.mount_point)
    if loop is not None and environment["mount"] is not None:
        check_device(environment["mount"]["source"], loop)
    output_path = next_run_path(raw_dir, filesystem.name)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    command = build_command(iozone, plan, filesystem.test_file)
    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    start = time.perf_counter()
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    elapsed = time.perf_counter() - start
    if completed.returncode != 0:
        raise RuntimeError(
            f"IOzone terminou com código {completed.returncode}: {completed.stderr.strip()}"
        )

    metadata = {
        "filesystem": filesystem.name,
        "started_at": started_at,
        "elapsed_s": round(elapsed, 1),
        "command": command,
        **environment,
    }
    try:
        validate_output(completed.stdout, plan)
    except InvalidOutputError:
        _save(output_path.with_suffix(".invalid.txt"), completed.stdout, metadata)
        raise
    _save(output_path, completed.stdout, metadata)
    return RunResult(output_path, elapsed)


def meta_path(output_path: Path) -> Path:
    """Caminho do ``.meta.json`` de uma saída (ex.: ``run-001.txt`` -> ``run-001.meta.json``).

    Args:
        output_path: Saída bruta, válida ou inválida.

    Returns:
        O arquivo de metadados ao lado da saída.
    """
    return output_path.with_suffix(META_SUFFIX)


def _save(output_path: Path, text: str, metadata: dict) -> None:
    """Grava a saída bruta e os metadados dela, sem sobrescrever nenhum dos dois."""
    _write_new(output_path, text)
    _write_new(meta_path(output_path), json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")


def _write_new(path: Path, text: str) -> None:
    """Grava um arquivo que ainda não existe (modo ``x``), sem nunca sobrescrever."""
    with path.open("x", encoding="utf-8", newline="\n") as file:
        file.write(text)
