#!/usr/bin/env bash
# Build CPack archives. DEB needs dpkg; RPM is included when rpmbuild exists.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"

bash "$HERE/build.sh"

generators="TGZ;DEB"
if command -v rpmbuild >/dev/null 2>&1; then
    generators="${generators};RPM"
fi

if grep -q "CMAKE_CONFIGURATION_TYPES:INTERNAL=" "$ROOT/build/CMakeCache.txt" \
    && ! grep -q "CMAKE_CONFIGURATION_TYPES:INTERNAL=$" "$ROOT/build/CMakeCache.txt"; then
    cpack --config "$ROOT/build/CPackConfig.cmake" -G "$generators" -C Release
else
    cpack --config "$ROOT/build/CPackConfig.cmake" -G "$generators"
fi
echo "packages: $ROOT/build"
