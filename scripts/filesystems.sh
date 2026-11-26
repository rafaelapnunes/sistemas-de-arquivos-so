#!/usr/bin/env bash
# Cria, formata e monta as imagens ext4 e FAT32 usadas no benchmark (up), ou as
# desmonta (down). As duas imagens têm o mesmo tamanho, ficam no mesmo disco e
# usam loop com O_DIRECT, para que só o sistema de arquivos mude entre elas.
# Uso (dentro do WSL): sudo scripts/filesystems.sh up|down
set -euo pipefail

SIZE="2G"
IMAGE_DIR="/var/lib/iozone-bench"
MOUNT_ROOT="/mnt/iozone"
FILESYSTEMS=(ext4 fat32)
OWNER="${SUDO_UID:-$(id -u)}"
GROUP="${SUDO_GID:-$(id -g)}"

fail() {
    echo "Erro: $*" >&2
    exit 1
}

up() {
    command -v mkfs.vfat > /dev/null || fail "mkfs.vfat ausente; rode 'sudo apt install dosfstools'."
    mkdir -p "${IMAGE_DIR}"
    for fs in "${FILESYSTEMS[@]}"; do
        local image="${IMAGE_DIR}/${fs}.img" target="${MOUNT_ROOT}/${fs}" loop
        mountpoint -q "${target}" 2> /dev/null && fail "${target} já está montado; rode 'down' antes."
        # Imagem nova e pré-alocada a cada 'up': mesmo ponto de partida para os dois.
        rm -f -- "${image}"
        fallocate -l "${SIZE}" "${image}"
        case "${fs}" in
            # Sem inicialização preguiçosa: senão o ext4 escreve em segundo plano durante a medição.
            ext4) mkfs.ext4 -F -q -E lazy_itable_init=0,lazy_journal_init=0 "${image}" ;;
            fat32) mkfs.vfat -F 32 "${image}" > /dev/null ;;
        esac
        loop="$(losetup --find --show --direct-io=on "${image}")"
        mkdir -p "${target}"
        case "${fs}" in
            ext4)
                mount "${loop}" "${target}"
                chown "${OWNER}:${GROUP}" "${target}"
                ;;
            fat32) mount -o "uid=${OWNER},gid=${GROUP}" "${loop}" "${target}" ;;
        esac
    done
    losetup --list --output NAME,BACK-FILE,DIO
    findmnt --output TARGET,SOURCE,FSTYPE,OPTIONS "${MOUNT_ROOT}/ext4"
    findmnt --noheadings --output TARGET,SOURCE,FSTYPE,OPTIONS "${MOUNT_ROOT}/fat32"
}

down() {
    for fs in "${FILESYSTEMS[@]}"; do
        local target="${MOUNT_ROOT}/${fs}" loop
        if mountpoint -q "${target}" 2> /dev/null; then
            loop="$(findmnt --noheadings --output SOURCE "${target}")"
            umount "${target}"
            losetup --detach "${loop}"
            echo "${target} desmontado."
        fi
    done
}

[ "$(id -u)" -eq 0 ] || fail "rode com sudo."
case "${1:-}" in
    up) up ;;
    down) down ;;
    *) fail "uso: sudo $0 up|down" ;;
esac
