"""Testes da leitura do ambiente, com cópias falsas de /proc/mounts e /sys/block."""

from pathlib import Path

import pytest

from iozone_bench.environment import MountInfo, describe, disk_info, find_mount, loop_direct_io

MOUNTS = (
    "/dev/sdc / ext4 rw,relatime 0 0\n"
    "/dev/loop0 /mnt/iozone/ext4 ext4 rw,relatime 0 0\n"
    "/dev/loop1 /mnt/iozone/fat32 vfat rw,relatime,uid=1000,gid=1000,fmask=0022 0 0\n"
    "/dev/loop2 /mnt/com\\040espaço ext4 rw 0 0\n"
    "/dev/sde2 /mnt/pendrive/fat32 vfat rw,relatime 0 0\n"
)


@pytest.fixture
def mounts_file(tmp_path) -> Path:
    """Tabela de montagens falsa no formato de /proc/mounts."""
    path = tmp_path / "mounts"
    path.write_text(MOUNTS, encoding="utf-8")
    return path


@pytest.fixture
def sys_block(tmp_path) -> Path:
    """Raiz falsa de /sys/block com loop0 em DIO, loop1 sem e um pen drive USB sde.

    No sysfs real o ``speed`` fica no dispositivo USB, acima do dispositivo SCSI
    para onde ``sde/device`` aponta; aqui ele fica em ``sde``, acima de ``device``.
    """
    for name, flag in (("loop0", "1"), ("loop1", "0")):
        folder = tmp_path / "block" / name / "loop"
        folder.mkdir(parents=True)
        (folder / "dio").write_text(flag + "\n")
    disk = tmp_path / "block" / "sde"
    for partition in ("sde1", "sde2"):
        (disk / partition).mkdir(parents=True)
    (disk / "device").mkdir()
    (disk / "device" / "vendor").write_text("SanDisk \n")
    (disk / "device" / "model").write_text("Cruzer Blade    \n")
    (disk / "speed").write_text("480\n")
    return tmp_path / "block"


def test_finds_fat32_mount_with_kernel_name_and_options(mounts_file):
    assert find_mount(Path("/mnt/iozone/fat32"), mounts_file) == MountInfo(
        "/dev/loop1", "vfat", "rw,relatime,uid=1000,gid=1000,fmask=0022"
    )


def test_unmounted_point_has_no_mount(mounts_file):
    assert find_mount(Path("/mnt/iozone/xfs"), mounts_file) is None


def test_escaped_space_in_mount_point_is_decoded(mounts_file):
    assert find_mount(Path("/mnt/com espaço"), mounts_file).source == "/dev/loop2"


def test_loop_with_direct_io_on(sys_block):
    assert loop_direct_io("/dev/loop0", sys_block) is True


def test_loop_with_direct_io_off(sys_block):
    assert loop_direct_io("/dev/loop1", sys_block) is False


def test_non_loop_device_has_no_direct_io_flag(sys_block):
    assert loop_direct_io("/dev/sdc", sys_block) is None


def test_describe_combines_mount_and_loop_flag(mounts_file, sys_block):
    environment = describe(Path("/mnt/iozone/ext4"), mounts_file, sys_block)
    assert (environment["mount"]["fstype"], environment["loop_direct_io"]) == ("ext4", True)


def test_describe_without_mount_table_reports_nothing(tmp_path, sys_block):
    environment = describe(Path("/mnt/iozone/ext4"), tmp_path / "ausente", sys_block)
    assert (environment["mount"], environment["loop_direct_io"]) == (None, None)


def test_partition_is_traced_to_its_usb_disk(sys_block):
    assert disk_info("/dev/sde2", sys_block) == {
        "disk": "sde", "vendor": "SanDisk", "model": "Cruzer Blade", "usb_speed_mbps": 480,
    }  # fmt: skip


def test_whole_disk_is_recognized_too(sys_block):
    assert disk_info("/dev/sde", sys_block)["disk"] == "sde"


def test_loop_and_unknown_devices_have_no_disk(sys_block):
    assert (disk_info("/dev/loop0", sys_block), disk_info("/dev/sdz1", sys_block)) == (None, None)


def test_describe_reports_the_disk_of_a_partition_mount(mounts_file, sys_block):
    environment = describe(Path("/mnt/pendrive/fat32"), mounts_file, sys_block)
    assert (environment["loop_direct_io"], environment["disk"]["model"]) == (None, "Cruzer Blade")
