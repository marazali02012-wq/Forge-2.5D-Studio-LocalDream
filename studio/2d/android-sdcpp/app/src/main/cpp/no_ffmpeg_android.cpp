// Arena Kart still-images only. Never launch a subprocess from the Android engine.
#include "dgl/ops/ffmpeg_process.h"
namespace sd::dgl::ops {
bool ffmpeg_available(bool) { return false; }
FFmpegOutput run_ffmpeg(const std::vector<std::filesystem::path>&,
                        const std::vector<uint8_t>&, size_t) {
    return {};
}
}
