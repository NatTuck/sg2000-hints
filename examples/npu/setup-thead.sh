#!/usr/bin/env bash
#
# Fetch the Xuantie/T-Head GCC into tools/ (gitignored).
#
# The C906 in the SG2000 implements RVV **0.7.1**, not RVV 1.0. Debian's
# gcc-14 accepts -march=rv64gcv and emits RVV 1.0 code, which the CPU rejects
# with SIGILL. So the vector baseline has to be built with the vendor
# toolchain, which targets rv64imafdcv0p7.
#
#   ./examples/npu/setup-thead.sh
#
set -euo pipefail
cd "$(dirname "$0")/../.."

VER=20241206-10.4.0
SET=riscv64-gcc-thead_${VER}-x86_64
TAR=riscv64-linux-gcc-thead_${VER}-x86_64.tar.gz
SHA=830cc325a0c62d74830d10f7e776bf8743c4cb532f592ff9964679279e2cabbf
URL=https://github.com/scpcom/riscv-gnu-toolchain/releases/download/${SET}/${TAR}

mkdir -p tools
cd tools

if [ -x thead/riscv64-linux-x86_64/bin/riscv64-unknown-linux-gnu-gcc ]; then
    echo "tools/thead already present"
    exit 0
fi

echo "== downloading ${TAR} (641 MB) =="
[ -f "$TAR" ] || curl -L --max-time 1800 -o "$TAR" "$URL"

echo "== verifying sha256 =="
echo "${SHA}  ${TAR}" | sha256sum -c -

echo "== extracting =="
mkdir -p thead
tar xzf "$TAR" -C thead

echo
echo "done. usage:"
echo "  export PATH=\$PWD/tools/thead/riscv64-linux-x86_64/bin:\$PATH"
echo "  riscv64-unknown-linux-gnu-gcc -march=rv64imafdcv0p7 -mabi=lp64d ..."
