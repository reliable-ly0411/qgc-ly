#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 3 ]]; then
    printf 'Usage: %s STAGING APPIMAGETOOL OUTPUT.AppImage\n' "$0" >&2
    exit 2
fi

staging=$(realpath -- "$1")
appimagetool=$(realpath -- "$2")
output=$(realpath -m -- "$3")
if [[ ! -x $staging/QGroundControl || ! -f $staging/qt.conf ||
      ! -f $staging/qgroundcontrol.png || ! -x $appimagetool ]]; then
    printf 'Expected a QGroundControl Linux staging tree and an executable appimagetool.\n' >&2
    exit 2
fi
if [[ $output != *.AppImage || -e $output ]]; then
    printf 'Choose a new output path ending in .AppImage.\n' >&2
    exit 2
fi

output_dir=$(dirname -- "$output")
mkdir -p -- "$output_dir"
temp=$(mktemp -d -- "$output_dir/.qgc-appimage.XXXXXX")
trap 'rm -rf -- "$temp"' EXIT
appdir=$temp/QGroundControl.AppDir
mkdir -- "$appdir"
cp -a -- "$staging/." "$appdir/"
cat > "$appdir/AppRun" <<'APP_RUN'
#!/bin/sh
set -eu
root=${APPDIR:-$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)}
export LD_LIBRARY_PATH="$root/Qt/libs${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$root/QGroundControl" "$@"
APP_RUN
chmod 755 "$appdir/AppRun"
cat > "$appdir/qgroundcontrol.desktop" <<'DESKTOP_ENTRY'
[Desktop Entry]
Type=Application
Name=QGroundControl LY 4.4.5 (Ubuntu)
Name[zh_CN]=QGroundControl LY 4.4.5（Ubuntu）
GenericName=Ground Control Station
Exec=QGroundControl
Icon=qgroundcontrol
Terminal=false
Categories=Utility;
DESKTOP_ENTRY

ARCH=x86_64 "$appimagetool" --no-appstream "$appdir" "$temp/QGroundControl.AppImage"
ln -- "$temp/QGroundControl.AppImage" "$output"
printf '%s\n' "$output"
