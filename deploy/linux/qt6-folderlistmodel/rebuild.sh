#!/usr/bin/env bash
set -euo pipefail

if (( $# < 2 )); then
    printf 'Usage: %s <Qt 6.8.3 SDK> <work directory> [CMake options...]\n' "$0" >&2
    exit 2
fi

recipe=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
qt=$(realpath -- "$1")
work=$(realpath -m -- "$2")
shift 2
case "$work/" in
    "$qt/"*) printf 'Choose a work directory outside the Qt SDK.\n' >&2; exit 2 ;;
esac

revision=2ec235a2235a119887683e55787b93f99dc5f12f
module=src/labs/folderlistmodel
upstream="$work/upstream/$module"
patched="$work/source/$module"
mkdir -p "$upstream" "$patched"
while read -r _ name; do
    target="$upstream/$name"
    if [[ ! -f "$target" ]]; then
        curl --fail --silent --show-error --location --retry 2 \
            "https://raw.githubusercontent.com/qt/qtdeclarative/$revision/$module/$name" \
            --output "$target.download"
        mv -- "$target.download" "$target"
    fi
done < "$recipe/upstream.sha256"
(cd "$upstream" && sha256sum -c "$recipe/upstream.sha256")

while read -r _ name; do
    cp -- "$upstream/$name" "$patched/$name"
done < "$recipe/upstream.sha256"
patch --batch -d "$work/source" -p1 -i "$recipe/0001-folderlistmodel-preserve-local-file-path.patch"

cp -- "$recipe/CMakeLists.txt" "$work/source/CMakeLists.txt"
cp -- "$recipe/FolderListModel.cmake" "$patched/CMakeLists.txt"
"$qt/bin/qt-cmake" -S "$work/source" -B "$work/build" -G Ninja \
    -DCMAKE_INSTALL_PREFIX="$work/install" -DCMAKE_BUILD_TYPE=Release \
    -DQT_BUILD_TESTS=OFF -DQT_BUILD_EXAMPLES=OFF -DQT_BUILD_BENCHMARKS=OFF "$@"
cmake --build "$work/build" --target LabsFolderListModel --parallel 2
