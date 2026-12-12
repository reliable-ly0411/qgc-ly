#!/usr/bin/env bash
# Build a release APK with the ABI-compatible Qt FolderListModel library
# produced by deploy/linux/qt6-folderlistmodel using the Qt Android kit.
# Run under the same build lock as the regular APK target. Keep the Android
# SDK, NDK, JDK and Gradle environment used for the original configuration.
set -euo pipefail

if [[ $# != 4 ]]; then
    printf 'Usage: %s BUILD_DIR ANDROIDDEPLOYQT PATCHED_LIBRARY SHA256\n' "$0" >&2
    exit 2
fi

build_dir="$(realpath -e -- "$1")"
androiddeployqt="$(realpath -e -- "$2")"
patched_library="$(realpath -e -- "$3")"
expected_sha256="$4"
settings="$build_dir/android-QGroundControl-deployment-settings.json"
stage="$build_dir/android-build"
module=libQt6LabsFolderListModel_arm64-v8a.so
plugin=libqml_Qt_labs_folderlistmodel_qmlfolderlistmodelplugin_arm64-v8a.so

printf '%s  %s\n' "$expected_sha256" "$patched_library" | sha256sum -c
deployment="$(python3 - "$settings" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as source:
    settings = json.load(source)
if set(settings["architectures"]) != {"arm64-v8a"}:
    raise SystemExit("The FolderListModel override requires a single ARM64 deployment.")
print(settings["qt"]["arm64-v8a"])
for name in ("ndk", "sdk", "android-package-source-directory",
             "sdkBuildToolsRevision", "android-min-sdk-version", "android-target-sdk-version"):
    print(settings[name])
PY
)"
mapfile -t paths <<< "$deployment"
qt_dir="${paths[0]}"
ndk_dir="${paths[1]}"
sdk_dir="${paths[2]}"
package_sources="${paths[3]}"
build_tools="${paths[4]}"
min_sdk="${paths[5]}"
target_sdk="${paths[6]}"
export ANDROID_HOME="$sdk_dir"
export ANDROID_SDK_ROOT="$sdk_dir"
strip="$ndk_dir/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-strip"
stock_plugin="$qt_dir/qml/Qt/labs/folderlistmodel/$plugin"
test -f "$stock_plugin"
test -x "$strip"

cmake --build "$build_dir" --config Release --target QGroundControl_prepare_apk_dir --parallel 2
# Qt 6.8.3 auxiliary mode copies Qt templates but skips the app's Android
# package sources. Overlay the app sources, then render their manifest with
# another auxiliary pass that keeps the existing templates.
(
    cd "$build_dir"
    "$androiddeployqt" --input "$settings" --output "$stage" --release --aux-mode
    # Only the first pass scans Qt dependencies. The --no-build pass
    # renders the app manifest but reduces qt_libs to the C++ runtime.
    deployed_libs=$(<"$stage/res/values/libs.xml")
    cp -R -- "$package_sources/." "$stage/"
    "$androiddeployqt" --input "$settings" --output "$stage" --release --no-build --aux-mode
    printf '%s\n' "$deployed_libs" > "$stage/res/values/libs.xml"
)

staged_libs="$stage/libs/arm64-v8a"
cmp -- "$stock_plugin" "$staged_libs/$plugin"
test -f "$staged_libs/$module"
work_dir="$(mktemp -d "$stage/.folderlistmodel.XXXXXX")"
trap 'rm -f -- "$work_dir/override.so" "$work_dir/stripped.so"; rmdir -- "$work_dir"' EXIT

# Replace the staging file atomically without writing through a link into Qt.
cp -- "$patched_library" "$work_dir/override.so"
mv -T -- "$work_dir/override.so" "$staged_libs/$module"
cmp -- "$patched_library" "$staged_libs/$module"

(
    cd "$stage"
    # The auxiliary pass does not synthesize Gradle project properties.
    ./gradlew --no-daemon --max-workers=2 \
        "-PqtAndroidDir=$qt_dir/src/android/java" \
        "-PandroidBuildToolsVersion=$build_tools" \
        "-PandroidCompileSdkVersion=android-$target_sdk" \
        "-PandroidNdkVersion=${ndk_dir##*/}" \
        "-PqtMinSdkVersion=$min_sdk" "-PqtTargetSdkVersion=$target_sdk" \
        -PqtTargetAbiList=arm64-v8a -PqtGradlePluginType=com.android.application \
        assembleRelease
)

apk="$stage/build/outputs/apk/release/android-build-release-unsigned.apk"
python3 - "$apk" "$patched_library" "$stock_plugin" "$strip" "$work_dir/stripped.so" <<'PY'
import hashlib
from pathlib import Path
import subprocess
import sys
import zipfile

apk, module, plugin, strip, stripped = sys.argv[1:]
module, plugin, stripped = map(Path, (module, plugin, stripped))
with zipfile.ZipFile(apk) as archive:
    native_path = "lib/arm64-v8a/"
    if archive.read(native_path + plugin.name) != plugin.read_bytes():
        raise SystemExit("The APK's FolderListModel QML plugin differs from the Qt SDK.")
    packaged = archive.read(native_path + module.name)
if packaged != module.read_bytes():
    subprocess.run([strip, "--strip-unneeded", "-o", stripped, module], check=True)
    if packaged != stripped.read_bytes():
        raise SystemExit("The APK's FolderListModel library differs from the supplied or stripped override.")
    print("APK FolderListModel equals the NDK --strip-unneeded output of the supplied library.")
else:
    print("APK FolderListModel matches the supplied library byte for byte.")
print("APK FolderListModel SHA-256", hashlib.sha256(packaged).hexdigest())
print("Stock FolderListModel QML plugin verified byte for byte.")
print("Unsigned APK", apk)
PY
