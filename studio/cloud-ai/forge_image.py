"""F01.01 image intake shared by every 3D path: validation and normalisation.

One rule set for the job API (private_api_kaggle.py), the mask step
(forge_mask.py), the server-CPU provider and the Kaggle CPU session
(triposg_kaggle_cpu_kernel.py), so an image accepted by the server is exactly the
image the engine sees. Pillow and NumPy only.

Measured problems this replaces (2026-11-28, real files):
- `convert("RGB")` on a cut-out PNG drops alpha and exposes whatever colour
  sits under transparent pixels (a red-under-transparent test came out with a
  red background); now transparency is composited over a neutral background
  that contrasts with the visible object (white, or dark grey for a bright
  object, so a white cup on transparency keeps its silhouette for the mask).
- `Image.verify()` accepted a truncated JPEG that failed on decode later;
  now the whole image is decoded before acceptance.
- 12x12 pixel, fully transparent and single-colour images were accepted.

CLI (used inside the Kaggle session): python forge_image.py INPUT OUT.png
validates INPUT, writes the normalised RGB PNG and prints a JSON summary.
"""
import io
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageOps

MEDIA = {"image/png": ("PNG", "png"), "image/jpeg": ("JPEG", "jpg"), "image/webp": ("WEBP", "webp")}
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 12_000_000
MIN_SIDE = 64          # below this there is no usable shape for a 1024 px engine input
Image.MAX_IMAGE_PIXELS = MAX_PIXELS

MESSAGES = {
    "size": "Görsel boş veya 5 MiB'tan büyük.",
    "format": "Yalnız PNG, JPEG veya WebP kabul ediliyor.",
    "type_mismatch": "Dosya türü bildirilen türle uyuşmuyor.",
    "animated": "Hareketli görsel kabul edilmiyor; tek kare yükleyin.",
    "pixels": "Görsel en fazla 12 megapiksel olabilir.",
    "corrupt": "Görsel dosyası bozuk veya eksik.",
    "too_small": f"Görselin kısa kenarı en az {MIN_SIDE} piksel olmalı.",
    "transparent": "Görsel tamamen saydam; görünür bir nesne yok.",
    "blank": "Görsel tek renk; üretilecek bir nesne görünmüyor.",
    "no_subject": "Nesne yerine kâğıdın veya çerçevenin tamamı seçildi; nesneyi kırpın ya da arka planı saydam PNG yükleyin.",
}


class ImageRejected(ValueError):
    def __init__(self, code):
        super().__init__(MESSAGES[code])
        self.code = code
        self.message = MESSAGES[code]


def _to_rgb(image):
    """EXIF orientation applied; any mode to 8-bit RGB, transparency over white."""
    image = ImageOps.exif_transpose(image)
    if image.mode in ("I;16", "I;16B", "I;16L", "I", "F"):
        array = np.asarray(image, dtype=np.float64)
        top = 65535.0 if image.mode.startswith("I;16") or array.max() > 255 else 255.0
        image = Image.fromarray(np.clip(np.rint(array * 255.0 / top), 0, 255).astype(np.uint8), "L")
    if image.mode == "P":
        image = image.convert("RGBA")           # keeps palette transparency
    if image.mode in ("LA", "PA", "RGBa", "La"):
        image = image.convert("RGBA")
    if image.mode == "RGBA":
        rgba = np.asarray(image, dtype=np.float32) / 255
        opaque = rgba[..., 3] > 0.5
        luminance = (rgba[..., :3] @ np.array([0.299, 0.587, 0.114], np.float32))[opaque]
        shade = 64 if luminance.size and float(luminance.mean()) > 0.6 else 255
        background = Image.new("RGBA", image.size, (shade, shade, shade, 255))
        return Image.alpha_composite(background, image).convert("RGB"), np.asarray(image.getchannel("A"))
    return image.convert("RGB"), None


def inspect(raw, media=None):
    """Validate raw upload bytes; return (normalised RGB image, summary). Raises ImageRejected."""
    rgb, _, summary = _inspect(raw, media)
    return rgb, summary


def _inspect(raw, media):
    if not 0 < len(raw) <= MAX_BYTES:
        raise ImageRejected("size")
    try:
        image = Image.open(io.BytesIO(bytes(raw)))
    except Image.DecompressionBombError:
        raise ImageRejected("pixels") from None
    except (OSError, ValueError):
        raise ImageRejected("format") from None
    formats = {fmt: suffix for fmt, suffix in MEDIA.values()}
    if image.format not in formats:
        raise ImageRejected("format")
    if media is not None and MEDIA.get(media, (None,))[0] != image.format:
        raise ImageRejected("type_mismatch")
    if getattr(image, "n_frames", 1) != 1 or getattr(image, "is_animated", False):
        raise ImageRejected("animated")
    if image.width * image.height > MAX_PIXELS:
        raise ImageRejected("pixels")
    try:
        image.load()                            # full decode: truncated files fail here
    except Image.DecompressionBombError:
        raise ImageRejected("pixels") from None
    except (OSError, ValueError, SyntaxError):
        raise ImageRejected("corrupt") from None
    rgb, alpha = _to_rgb(image)
    if min(rgb.size) < MIN_SIDE:
        raise ImageRejected("too_small")
    if alpha is not None and int(alpha.max()) == 0:
        raise ImageRejected("transparent")
    sample = np.asarray(rgb.resize((min(rgb.width, 256), min(rgb.height, 256))), dtype=np.int16)
    if int(sample.max() - sample.min()) <= 3:
        raise ImageRejected("blank")
    summary = {"format": image.format, "suffix": formats[image.format], "mode": image.mode,
               "width": rgb.width, "height": rgb.height, "had_alpha": alpha is not None,
               "exif_rotated": rgb.size != image.size}
    return rgb, alpha, summary


def load_rgb(path):
    """Normalised RGB for a file already accepted by the server (mask step, local provider)."""
    rgb, _ = inspect(Path(path).read_bytes())
    return rgb


def load_rgba(path):
    """(normalised RGB, the uploader's alpha as uint8 or None), both in display orientation (F01.02)."""
    rgb, alpha, _ = _inspect(Path(path).read_bytes(), None)
    return rgb, alpha


def main():
    source, target = sys.argv[1:3]
    try:
        rgb, summary = inspect(Path(source).read_bytes())
    except ImageRejected as error:
        print(json.dumps({"accepted": False, "code": error.code, "message": error.message}, ensure_ascii=False))
        raise SystemExit(2)
    rgb.save(target, format="PNG")
    print(json.dumps({"accepted": True, **summary}))


if __name__ == "__main__":
    main()
