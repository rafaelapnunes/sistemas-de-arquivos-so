#!/usr/bin/env bash
# Baixa o IOzone 3.511 do site oficial, confere o SHA-256 e compila numa pasta
# temporária fora do repositório. Instala o executável em ~/.local/bin/iozone,
# sem sudo. Uso (dentro do WSL): scripts/install_iozone.sh
set -euo pipefail

VERSION="3_511"
URL="https://www.iozone.org/src/current/iozone${VERSION}.tgz"
SHA256="1aa00bc3cd627ec46ca17aa78c8fabd143d32025155c741f49392b1bdd776298"
DEST="${HOME}/.local/bin"

if [ "$(uname -m)" != "x86_64" ]; then
    echo "Este script compila o alvo linux-AMD64; a máquina é $(uname -m)." >&2
    exit 1
fi

work="$(mktemp -d)"
trap 'rm -rf -- "${work:?}"' EXIT

curl -fsSL -o "${work}/iozone.tgz" "${URL}"
echo "${SHA256}  ${work}/iozone.tgz" | sha256sum --check --quiet
tar xzf "${work}/iozone.tgz" -C "${work}"
make -C "${work}/iozone${VERSION}/src/current" linux-AMD64 > "${work}/build.log" 2>&1 \
    || { tail -20 "${work}/build.log" >&2; exit 1; }
install -D -m 755 "${work}/iozone${VERSION}/src/current/iozone" "${DEST}/iozone"

"${DEST}/iozone" -v | grep Revision
echo "IOzone instalado em ${DEST}/iozone"
