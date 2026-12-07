"""Leitura do ambiente em que uma rodada foi feita.

Os dados vêm das mesmas fontes que ``findmnt``, ``losetup`` e ``lsblk`` usam
(``/proc/mounts``, ``/sys/block/loopN/loop/dio`` e ``/sys/block/sdX/device``) e
vão para o arquivo ``run-NNN.meta.json`` gravado ao lado de cada saída bruta.
"""

from __future__ import annotations

import platform
import re
from dataclasses import asdict, dataclass
from pathlib import Path

PROC_MOUNTS = Path("/proc/mounts")
SYS_BLOCK = Path("/sys/block")
_LOOP_PREFIX = "/dev/loop"
_OCTAL_ESCAPE = re.compile(r"\\([0-7]{3})")


@dataclass(frozen=True)
class MountInfo:
    """Uma linha de ``/proc/mounts``.

    Attributes:
        source: Dispositivo montado (ex.: ``/dev/loop0``).
        fstype: Tipo do sistema de arquivos, como o kernel o chama (ex.: ``vfat``).
        options: Opções de montagem efetivas, separadas por vírgula.
    """

    source: str
    fstype: str
    options: str


def find_mount(mount_point: Path, mounts_file: Path = PROC_MOUNTS) -> MountInfo | None:
    """Procura a montagem ativa num ponto de montagem.

    Args:
        mount_point: Ponto de montagem procurado.
        mounts_file: Tabela de montagens no formato de ``/proc/mounts``.

    Returns:
        A última montagem no ponto (a que está por cima), ou ``None`` se não houver.
    """
    found = None
    for line in mounts_file.read_text(encoding="utf-8").splitlines():
        fields = line.split()
        if len(fields) >= 4 and _unescape(fields[1]) == str(mount_point):
            found = MountInfo(_unescape(fields[0]), fields[2], fields[3])
    return found


def loop_direct_io(device: str, sys_block: Path = SYS_BLOCK) -> bool | None:
    """Diz se um dispositivo loop faz E/S direta no arquivo de imagem.

    Args:
        device: Dispositivo (ex.: ``/dev/loop0``).
        sys_block: Raiz de ``/sys/block``.

    Returns:
        ``True`` ou ``False`` conforme ``/sys/block/loopN/loop/dio``, ou ``None``
        se o dispositivo não for um loop associado a um arquivo.
    """
    if not device.startswith(_LOOP_PREFIX):
        return None
    flag = sys_block / Path(device).name / "loop" / "dio"
    return flag.read_text(encoding="utf-8").strip() == "1" if flag.is_file() else None


def disk_info(device: str, sys_block: Path = SYS_BLOCK) -> dict | None:
    """Identifica o disco físico de um dispositivo de bloco ou de uma partição dele.

    Args:
        device: Dispositivo (ex.: ``/dev/sde1``).
        sys_block: Raiz de ``/sys/block``.

    Returns:
        Nome do disco, fabricante, modelo e velocidade do barramento USB em
        Mbit/s (``None`` se o disco não for USB), ou ``None`` se o dispositivo
        for um loop ou não estiver em ``/sys/block``.
    """
    name = Path(device).name
    if device.startswith(_LOOP_PREFIX) or not sys_block.is_dir():
        return None
    disk = next(
        (entry for entry in sys_block.iterdir() if entry.name == name or (entry / name).is_dir()),
        None,
    )
    if disk is None:
        return None
    hardware = disk / "device"
    return {
        "disk": disk.name,
        "vendor": _read(hardware / "vendor"),
        "model": _read(hardware / "model"),
        "usb_speed_mbps": _usb_speed(hardware),
    }


def describe(mount_point: Path, mounts_file: Path = PROC_MOUNTS, sys_block: Path = SYS_BLOCK) -> dict:
    """Reúne o ambiente de uma rodada num dicionário pronto para JSON.

    Args:
        mount_point: Ponto de montagem do sistema de arquivos avaliado.
        mounts_file: Tabela de montagens no formato de ``/proc/mounts``.
        sys_block: Raiz de ``/sys/block``.

    Returns:
        Versão do kernel, a montagem (ou ``None``), o modo DIO do loop (ou
        ``None``) e o disco físico (ou ``None``, num loop).
    """
    mount = find_mount(mount_point, mounts_file) if mounts_file.is_file() else None
    return {
        "kernel": platform.release(),
        "mount": asdict(mount) if mount else None,
        "loop_direct_io": loop_direct_io(mount.source, sys_block) if mount else None,
        "disk": disk_info(mount.source, sys_block) if mount else None,
    }


def _read(path: Path) -> str | None:
    """Conteúdo de um atributo do sysfs sem espaços nas pontas, ou ``None`` se não existir."""
    return path.read_text(encoding="utf-8").strip() if path.is_file() else None


def _usb_speed(hardware: Path) -> int | None:
    """Velocidade do primeiro dispositivo USB acima de ``hardware`` na árvore do sysfs.

    No sysfs, ``/sys/block/sdX/device`` aponta para o dispositivo SCSI, que fica
    dentro do dispositivo USB; só este tem o atributo ``speed`` (ex.: ``480``).
    """
    if not hardware.exists():
        return None
    for folder in (hardware.resolve(), *hardware.resolve().parents):
        speed = _read(folder / "speed")
        if speed is not None:
            return int(speed) if speed.isdigit() else None
    return None


def _unescape(field: str) -> str:
    """Desfaz o escape octal de ``/proc/mounts`` (ex.: ``\\040`` vira espaço)."""
    return _OCTAL_ESCAPE.sub(lambda match: chr(int(match[1], 8)), field)
