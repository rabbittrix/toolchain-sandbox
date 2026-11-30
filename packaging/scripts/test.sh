#!/usr/bin/env bash
# Build, run CTest, then the Python suite.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"

bash "$HERE/build.sh"

if grep -q "CMAKE_CONFIGURATION_TYPES:INTERNAL=" "$ROOT/build/CMakeCache.txt" \
    && ! grep -q "CMAKE_CONFIGURATION_TYPES:INTERNAL=$" "$ROOT/build/CMakeCache.txt"; then
    ctest --test-dir "$ROOT/build" -C Release --output-on-failure
else
    ctest --test-dir "$ROOT/build" --output-on-failure
fi

if [[ -f "$ROOT/.venv/bin/activate" ]]; then
    # shellcheck disable=SC1091
    source "$ROOT/.venv/bin/activate"
elif [[ -f "$ROOT/.venv/Scripts/activate" ]]; then
    # shellcheck disable=SC1091
    source "$ROOT/.venv/Scripts/activate"
fi

python -m pytest
