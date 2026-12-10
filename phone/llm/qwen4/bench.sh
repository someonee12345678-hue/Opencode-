#!/usr/bin/env bash
set -euo pipefail
case "${1:-all}" in
    cpu|gpu|npu|bigmoe|all) ;;
    *) echo 'Usage: bash bench.sh [cpu|gpu|npu|bigmoe|all]' >&2; exit 2 ;;
esac
(( $# <= 1 )) || exit 2
exec python3 "$(dirname "${BASH_SOURCE[0]}")/bench.py" "${1:-all}"
