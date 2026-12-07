#!/usr/bin/env bash
# Cria, formata e monta os sistemas de arquivos ext4 e FAT32 usados no benchmark
# (up), ou os desmonta (down). Em cada bancada os dois têm o mesmo tamanho e
# ficam no mesmo disco, para que só o sistema de arquivos mude entre eles.
#
# Bancadas:
#   pendrive  duas partições de 2 GiB num pen drive USB passado ao WSL pelo
#             usbipd; APAGA o pen drive inteiro a cada 'up'. Por padrão o ext4
#             fica na partição 1 e o FAT32 na 2; '--fat32-primeiro' inverte a
#             ordem (bancada pendrive-invertido). 'mount' só remonta as partições
#             já formatadas (ex.: depois que o WSL desliga e o pen drive volta
#             ao Windows), sem apagar nada.
#   loop      duas imagens de 2 GiB no disco virtual do WSL, montadas como
#             dispositivos loop com O_DIRECT (bancada wsl-loop).
#
# Uso (dentro do WSL):
#   sudo scripts/filesystems.sh up pendrive /dev/sdX [--yes] [--fat32-primeiro]
#   sudo scripts/filesystems.sh mount pendrive /dev/sdX
#   sudo scripts/filesystems.sh up loop
#   sudo scripts/filesystems.sh down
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

# Formata um dispositivo (partição ou imagem) com o sistema pedido.
format() {
    local fs="$1" device="$2"
    command -v mkfs.vfat > /dev/null || fail "mkfs.vfat ausente; rode 'sudo apt install dosfstools'."
    case "${fs}" in
        # Sem inicialização preguiçosa: senão o ext4 escreve em segundo plano durante a medição.
        ext4) mkfs.ext4 -F -q -E lazy_itable_init=0,lazy_journal_init=0 "${device}" ;;
        fat32) mkfs.vfat -F 32 "${device}" > /dev/null ;;
    esac
}

# Monta um dispositivo em /mnt/iozone/<fs>, com o usuário que chamou o sudo como dono.
mount_fs() {
    local fs="$1" device="$2" target="${MOUNT_ROOT}/$1"
    mkdir -p "${target}"
    case "${fs}" in
        ext4)
            mount "${device}" "${target}"
            chown "${OWNER}:${GROUP}" "${target}"
            ;;
        fat32) mount -o "uid=${OWNER},gid=${GROUP}" "${device}" "${target}" ;;
    esac
}

check_unmounted() {
    for fs in "${FILESYSTEMS[@]}"; do
        mountpoint -q "${MOUNT_ROOT}/${fs}" 2> /dev/null && fail "${MOUNT_ROOT}/${fs} já está montado; rode 'down' antes."
    done
    return 0
}

show_mounts() {
    findmnt --output TARGET,SOURCE,FSTYPE,OPTIONS "${MOUNT_ROOT}/ext4"
    findmnt --noheadings --output TARGET,SOURCE,FSTYPE,OPTIONS "${MOUNT_ROOT}/fat32"
}

up_loop() {
    check_unmounted
    mkdir -p "${IMAGE_DIR}"
    for fs in "${FILESYSTEMS[@]}"; do
        local image="${IMAGE_DIR}/${fs}.img" loop
        # Imagem nova e pré-alocada a cada 'up': mesmo ponto de partida para os dois.
        rm -f -- "${image}"
        fallocate -l "${SIZE}" "${image}"
        format "${fs}" "${image}"
        loop="$(losetup --find --show --direct-io=on "${image}")"
        mount_fs "${fs}" "${loop}"
    done
    losetup --list --output NAME,BACK-FILE,DIO
    show_mounts
}

# Nome de uma partição do disco (sde -> sde1; nvme0n1 -> nvme0n1p1).
partition() {
    local disk="$1" number="$2"
    [[ "${disk}" =~ [0-9]$ ]] && echo "${disk}p${number}" || echo "${disk}${number}"
}

# Trava contra mexer no disco errado: só discos USB inteiros, com nada montado.
check_usb_disk() {
    local disk="$1"
    [ -n "${disk}" ] || fail "informe o disco do pen drive (ex.: /dev/sde); veja 'lsblk -o NAME,TRAN,SIZE,MODEL'."
    [ -b "${disk}" ] || fail "${disk} não é um dispositivo de bloco."
    [ "$(lsblk --nodeps --noheadings --output TYPE "${disk}")" = "disk" ] || fail "${disk} não é um disco inteiro."
    [ "$(lsblk --nodeps --noheadings --output TRAN "${disk}" | tr -d ' ')" = "usb" ] \
        || fail "${disk} não é um disco USB; recuso usá-lo."
    [ -z "$(lsblk --noheadings --output MOUNTPOINTS "${disk}" | tr -d '[:space:]')" ] \
        || fail "${disk} tem partições montadas; desmonte antes."
    check_unmounted
}

# Remonta as partições já formatadas, sem apagar nada; cada uma vai para o ponto
# de montagem do sistema que ela contém, em qualquer ordem.
mount_pendrive() {
    local disk="${1:-}"
    check_usb_disk "${disk}"
    for number in 1 2; do
        local device fstype
        device="/dev/$(partition "$(basename "${disk}")" "${number}")"
        [ -b "${device}" ] || fail "${device} não existe; rode 'up pendrive' para criar as partições."
        fstype="$(lsblk --noheadings --output FSTYPE "${device}")"
        case "${fstype}" in
            ext4) mount_fs ext4 "${device}" ;;
            vfat) mount_fs fat32 "${device}" ;;
            *) fail "${device} não é ext4 nem FAT32; rode 'up pendrive' para recriar as partições." ;;
        esac
    done
    show_mounts
}

up_pendrive() {
    local disk="${1:-}" confirm="" order=("${FILESYSTEMS[@]}")
    shift || true
    for option in "$@"; do
        case "${option}" in
            --yes) confirm="--yes" ;;
            --fat32-primeiro) order=(fat32 ext4) ;;
            *) fail "opção desconhecida: ${option}" ;;
        esac
    done
    check_usb_disk "${disk}"

    lsblk --output NAME,TRAN,SIZE,MODEL,LABEL,FSTYPE "${disk}"
    if [ "${confirm}" != "--yes" ]; then
        read -r -p "Tudo em ${disk} será apagado. Digite o nome do disco para confirmar: " answer
        [ "${answer}" = "${disk}" ] || fail "confirmação não confere; nada foi feito."
    fi

    # Duas partições de 2 GiB alinhadas a 4 MiB (blocos de apagamento da flash):
    # a 1 em 4 MiB e a 2 logo depois, também múltipla de 4 MiB. Tipo 83 (Linux)
    # para o ext4 e c (FAT32 LBA) para o FAT32.
    local types=()
    for fs in "${order[@]}"; do
        if [ "${fs}" = ext4 ]; then types+=(83); else types+=(c); fi
    done
    wipefs --all --quiet "${disk}"
    sfdisk --quiet --wipe always --wipe-partitions always "${disk}" << EOF
label: dos
start=4MiB, size=${SIZE}iB, type=${types[0]}
size=${SIZE}iB, type=${types[1]}
EOF
    partprobe "${disk}" 2> /dev/null || blockdev --rereadpt "${disk}"
    udevadm settle 2> /dev/null || true
    local number=1
    for fs in "${order[@]}"; do
        local device="/dev/$(partition "$(basename "${disk}")" "${number}")"
        for _ in $(seq 50); do [ -b "${device}" ] && break; sleep 0.2; done
        [ -b "${device}" ] || fail "${device} não apareceu depois do particionamento."
        format "${fs}" "${device}"
        mount_fs "${fs}" "${device}"
        number=$((number + 1))
    done
    lsblk --output NAME,SIZE,START,FSTYPE,MOUNTPOINTS "${disk}"
    show_mounts
}

down() {
    for fs in "${FILESYSTEMS[@]}"; do
        local target="${MOUNT_ROOT}/${fs}" source
        if mountpoint -q "${target}" 2> /dev/null; then
            source="$(findmnt --noheadings --output SOURCE "${target}")"
            umount "${target}"
            [[ "${source}" == /dev/loop* ]] && losetup --detach "${source}"
            echo "${target} desmontado."
        fi
    done
}

[ "$(id -u)" -eq 0 ] || fail "rode com sudo."
case "${1:-} ${2:-}" in
    "up pendrive") shift 2; up_pendrive "$@" ;;
    "mount pendrive") mount_pendrive "${3:-}" ;;
    "up loop") up_loop ;;
    "down "*) down ;;
    *) fail "uso: sudo $0 up pendrive /dev/sdX [--yes] [--fat32-primeiro] | mount pendrive /dev/sdX | up loop | down" ;;
esac
