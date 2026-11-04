#!/usr/bin/env bash
#
# Copy the probes to the board and run them.
#
#   ./examples/npu/probe/run.sh [user@host]
#
# Both probes are read-only with respect to the system: they open the driver,
# ask for memory, and exit. Nothing is submitted to the TPU.
#
set -euo pipefail
cd "$(dirname "$0")"
TARGET=${1:-debian@duos-toad-9f7f}

echo "== copying to $TARGET =="
scp -o BatchMode=yes probe.py ion_probe.py "$TARGET:/home/debian/"

echo
echo "== ion heaps (kernel allocator, no vendor code) =="
ssh -o BatchMode=yes "$TARGET" 'cd /home/debian && sudo python3 -u ion_probe.py' || true

echo
echo "== CVI_RT allocation (vendor runtime) =="
echo "   note: this is expected to abort; the vendor library asserts instead"
echo "   of returning an error when the carveout cannot satisfy a request."
ssh -o BatchMode=yes "$TARGET" 'cd /home/debian && sudo python3 -u probe.py' || true
