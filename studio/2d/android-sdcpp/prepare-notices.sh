#!/usr/bin/env bash
# Gather exact upstream files; manually review the NDK and vendor supplement first.
set -euo pipefail
: "${FORGE_ENGINE_ROOT:?Set verified upstream tree.}"
: "${FORGE_NOTICES_DIR:?Set isolated notice output directory.}"
: "${NDK_NOTICE_FILE:?Set reviewed NOTICE from the official NDK r28c archive.}"
: "${VENDOR_SUPPLEMENT:?Set reviewed vendor notice supplement (json, zip, stb, etc.).}"
mkdir -p "$FORGE_NOTICES_DIR"
cp "$FORGE_ENGINE_ROOT/LICENSE" "$FORGE_NOTICES_DIR/stable-diffusion.cpp-MIT.txt"
cp "$FORGE_ENGINE_ROOT/ggml/LICENSE" "$FORGE_NOTICES_DIR/ggml-MIT.txt"
cp "$FORGE_ENGINE_ROOT/thirdparty/oniguruma/COPYING" "$FORGE_NOTICES_DIR/oniguruma-COPYING.txt"
cp "$FORGE_ENGINE_ROOT/thirdparty/utf8proc/LICENSE.md" "$FORGE_NOTICES_DIR/utf8proc-LICENSE.txt"
cp "$FORGE_ENGINE_ROOT/thirdparty/utf8proc/README.md" "$FORGE_NOTICES_DIR/utf8proc-README.txt"
cp "$NDK_NOTICE_FILE" "$FORGE_NOTICES_DIR/android-ndk-NOTICE.txt"
{
  cat "$FORGE_ENGINE_ROOT/thirdparty/README.md" "$FORGE_ENGINE_ROOT/thirdparty/LICENSE.darts_clone.txt"
  cat "$VENDOR_SUPPLEMENT"
} > "$FORGE_NOTICES_DIR/vendor-notices.txt"
