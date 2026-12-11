#!/usr/bin/env bash
set -euo pipefail
case "${1:-all}" in
    owner)
        (( $# == 1 )) || exit 2
        exec python3 "$(dirname "${BASH_SOURCE[0]}")/owner_bench.py"
        ;;
    cpu|gpu|npu|bigmoe|all) ;;
    *) echo 'Usage: bash bench.sh [cpu|gpu|npu|bigmoe|all|owner]' >&2; exit 2 ;;
esac
(( $# <= 1 )) || exit 2
exec python3 "$(dirname "${BASH_SOURCE[0]}")/bench.py" "${1:-all}"
