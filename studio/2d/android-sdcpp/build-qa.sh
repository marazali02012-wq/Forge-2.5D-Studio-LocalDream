#!/usr/bin/env bash
# Local QA only; builds an isolated ARM64 debug APK, never uses production key.
set -euo pipefail
cd "$(dirname "$0")"
: "${ANDROID_SDK_ROOT:?Set Android SDK root (platforms/android-36 and build-tools/36.0.0).}"
: "${ANDROID_NDK_HOME:?Set Android NDK r28c root.}"
: "${JAVA_HOME:?Set JDK root.}"
: "${OUTPUT_DIR:?Set output directory for QA APK and build log.}"
: "${FORGE_NOTICES_DIR:?Set directory containing reviewed upstream and NDK notices.}"
: "${LOCAL_DEBUG_KEYSTORE:?Set path to a new throwaway QA keystore, never a production key.}"
export PATH="$JAVA_HOME/bin:$PATH"
A="$ANDROID_SDK_ROOT/build-tools/36.0.0"
JAR="$ANDROID_SDK_ROOT/platforms/android-36/android.jar"
CMAKE="${CMAKE:-cmake}"
NINJA="${NINJA:-ninja}"
OUT="$(mkdir -p "$OUTPUT_DIR" && cd "$OUTPUT_DIR" && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
if [[ -n "${FORGE_PREBUILT_JNI:-}" ]]; then
  L="$FORGE_PREBUILT_JNI"
else
ABS_NINJA="$(command -v "$NINJA")"
"$CMAKE" -S app/src/main/cpp -B "$TMP/native" -G Ninja \
  -DCMAKE_MAKE_PROGRAM="$ABS_NINJA" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$ANDROID_NDK_HOME/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-26 -DANDROID_STL=c++_shared \
  -DFORGE_ENGINE_ROOT="${FORGE_ENGINE_ROOT:-$PWD/vendor/stable-diffusion.cpp}" \
  -DFORGE_ARCHIVE_ENGINE_REV="${FORGE_ARCHIVE_ENGINE_REV:-}" \
  -DFORGE_ARCHIVE_GGML_REV="${FORGE_ARCHIVE_GGML_REV:-}"
"$CMAKE" --build "$TMP/native" --target forge_sdcpp --parallel "${NATIVE_JOBS:-2}"
L="$TMP/native/libforge_sdcpp.so"
fi
test -s "$L"
STL="$(find "$ANDROID_NDK_HOME/toolchains/llvm/prebuilt" -path '*/aarch64-linux-android/libc++_shared.so' -print -quit)"
test -s "$STL"
mkdir -p "$TMP/classes" "$TMP/dex" "$TMP/packed/lib/arm64-v8a" "$TMP/packed/assets/notices"
for entry in stable-diffusion.cpp-MIT.txt ggml-MIT.txt oniguruma-COPYING.txt utf8proc-LICENSE.txt utf8proc-README.txt android-ndk-NOTICE.txt vendor-notices.txt; do
  test -s "$FORGE_NOTICES_DIR/$entry" || { echo "Review and provide required notice: $entry" >&2; exit 1; }
  cp "$FORGE_NOTICES_DIR/$entry" "$TMP/packed/assets/notices/"
done
javac --release 11 -cp "$JAR" -d "$TMP/classes" app/src/main/java/com/forgestudio/sdcpp/*.java
jar cf "$TMP/classes.jar" -C "$TMP/classes" .
"$A/d8" --lib "$JAR" --min-api 26 --output "$TMP/dex" "$TMP/classes.jar"
"$A/aapt2" link -I "$JAR" --manifest app/src/main/AndroidManifest.xml --rename-manifest-package com.forgestudio.sdcpp \
 --min-sdk-version 26 --target-sdk-version 35 --version-code 1 --version-name 0.1-cpu-test -o "$TMP/base.apk"
cp "$TMP/dex/classes.dex" "$TMP/packed/"
cp "$L" "$STL" "$TMP/packed/lib/arm64-v8a/"
BRIDGE="$TMP/packed/lib/arm64-v8a/libforge_sdcpp.so"
STRIP="$(find "$ANDROID_NDK_HOME/toolchains/llvm/prebuilt" -name llvm-strip -print -quit)"
test -x "$STRIP"
READELF="$(find "$ANDROID_NDK_HOME/toolchains/llvm/prebuilt" -name llvm-readelf -print -quit)"
test -x "$READELF"
"$READELF" -h "$BRIDGE" | grep 'AArch64'
"$READELF" -W --dyn-syms "$BRIDGE" | grep 'Java_com_forgestudio_sdcpp_MainActivity_generateRgb'
"$READELF" -W -d "$BRIDGE"
# ELF LOAD segment alignment and APK zip offset alignment are independent.
python3 - "$READELF" "$BRIDGE" "$STL" <<'PYELF'
from pathlib import Path
import subprocess,sys
for lib in sys.argv[2:]:
    lines=subprocess.check_output([sys.argv[1],'-W','-l',lib],text=True).splitlines()
    load=[int(line.split()[-1],16) for line in lines if line.split() and line.split()[0]=='LOAD']
    if not load or any(n<0x4000 for n in load):
        raise SystemExit(f'{Path(lib).name}: ELF LOAD alignment below 16 KiB: {load}')
    print(f'{Path(lib).name}: ELF LOAD alignments', *(hex(n) for n in load))
PYELF

"$STRIP" --strip-unneeded "$BRIDGE"
python3 - "$TMP/base.apk" "$TMP/packed" <<'PY'
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED, ZIP_DEFLATED
import sys
root=Path(sys.argv[2])
with ZipFile(sys.argv[1],'a') as apk:
 for f in sorted(root.rglob('*')):
  if f.is_file(): apk.write(f,str(f.relative_to(root)),compress_type=ZIP_STORED if f.suffix=='.so' else ZIP_DEFLATED)
PY
"$A/zipalign" -P 16 -f 4 "$TMP/base.apk" "$TMP/aligned.apk"
if [[ -e "$LOCAL_DEBUG_KEYSTORE" ]]; then echo "Choose a new disposable debug key path." >&2; exit 1; fi
keytool -genkeypair -keystore "$LOCAL_DEBUG_KEYSTORE" -storepass android -keypass android -keyalg RSA -keysize 2048 -validity 30 -alias forgeqa -dname 'CN=Forge CPU QA only'
"$A/apksigner" sign --ks "$LOCAL_DEBUG_KEYSTORE" --ks-pass pass:android --key-pass pass:android --ks-key-alias forgeqa --out "$TMP/signed.apk" "$TMP/aligned.apk"
"$A/apksigner" verify --verbose "$TMP/signed.apk"
"$A/zipalign" -c -P 16 4 "$TMP/signed.apk"
PERMS="$("$A/aapt2" dump permissions "$TMP/signed.apk")"
if printf '%s\n' "$PERMS" | grep -q 'uses-permission'; then
  echo 'Unexpected APK permission; refusing artifact.' >&2; exit 1
fi
python3 tests/check_apk.py "$TMP/signed.apk"
cp "$TMP/signed.apk" "$OUT/Forge2D-Android-arm64-CPU-QA.apk"
sha256sum "$OUT/Forge2D-Android-arm64-CPU-QA.apk"
