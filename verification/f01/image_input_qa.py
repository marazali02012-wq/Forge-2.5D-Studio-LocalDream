"""F01.01 image intake: real files through forge_image.py (validation + normalisation).

Every case is an actual encoded file (PNG/JPEG/WebP/GIF/APNG bytes written by
Pillow), checked for the decision and, when accepted, for the pixels the
engine will receive. Also runs the Kaggle-session CLI on a file.
Usage: python image_input_qa.py [-v] [--sheet OUT.jpg]
"""
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "studio/cloud-ai"))
import forge_image  # noqa: E402


def encode(image, fmt, **options):
    buffer = io.BytesIO()
    image.save(buffer, format=fmt, **options)
    return buffer.getvalue()


def scene(size=(256, 192)):
    """A small non-uniform picture: grey background, blue square, orange disc."""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w]
    rgb = np.full((h, w, 3), 200, np.uint8)
    rgb[h // 4: 3 * h // 4, w // 8: w // 2] = [30, 80, 200]
    rgb[(xx - 3 * w // 4) ** 2 + (yy - h // 2) ** 2 < (h // 5) ** 2] = [240, 140, 20]
    return Image.fromarray(rgb, "RGB")


def hidden_red_cutout():
    rgba = np.zeros((256, 256, 4), np.uint8)
    rgba[..., 0] = 255                                   # red hidden under alpha 0
    rgba[64:192, 64:192] = [40, 120, 200, 255]           # the visible object
    return Image.fromarray(rgba, "RGBA")


def exif_rotated_jpeg():
    image = scene((240, 120))
    exif = Image.Exif()
    exif[0x0112] = 6                                      # rotate 90 deg clockwise on display
    return encode(image, "JPEG", quality=95, exif=exif.tobytes())


def apng():
    frames = [scene(), scene().transpose(Image.Transpose.FLIP_LEFT_RIGHT)]
    return encode(frames[0], "PNG", save_all=True, append_images=frames[1:])


def animated_webp():
    frames = [scene(), scene().transpose(Image.Transpose.FLIP_LEFT_RIGHT)]
    return encode(frames[0], "WEBP", save_all=True, append_images=frames[1:], lossless=True)


class Accepted(unittest.TestCase):
    def accept(self, raw, media):
        rgb, summary = forge_image.inspect(raw, media)
        self.assertEqual(rgb.mode, "RGB")
        return np.asarray(rgb), summary

    def test_plain_formats(self):
        for fmt, media in (("PNG", "image/png"), ("JPEG", "image/jpeg"), ("WEBP", "image/webp")):
            with self.subTest(fmt):
                pixels, summary = self.accept(encode(scene(), fmt, quality=95) if fmt != "PNG" else encode(scene(), fmt), media)
                self.assertEqual(pixels.shape, (192, 256, 3))
                self.assertEqual(summary["format"], fmt)

    def test_transparent_cutout_is_composited_over_white(self):
        pixels, summary = self.accept(encode(hidden_red_cutout(), "PNG"), "image/png")
        self.assertTrue(summary["had_alpha"])
        self.assertEqual(tuple(pixels[0, 0]), (255, 255, 255))   # was (255, 0, 0) with convert("RGB")
        self.assertEqual(tuple(pixels[128, 128]), (40, 120, 200))

    def test_bright_cutout_keeps_its_silhouette(self):
        # A white object on transparency must not vanish into a white background.
        rgba = np.zeros((256, 256, 4), np.uint8)
        rgba[80:176, 80:176] = [250, 250, 250, 255]
        pixels, _ = self.accept(encode(Image.fromarray(rgba, "RGBA"), "PNG"), "image/png")
        self.assertEqual(tuple(pixels[128, 128]), (250, 250, 250))
        self.assertLessEqual(int(pixels[0, 0, 0]), 64)

    def test_exif_orientation_applied(self):
        pixels, summary = self.accept(exif_rotated_jpeg(), "image/jpeg")
        self.assertEqual(pixels.shape[:2], (240, 120))                # 240x120 stored, shown upright
        self.assertTrue(summary["exif_rotated"])

    def test_other_colour_modes(self):
        palette = scene().convert("P", palette=Image.Palette.ADAPTIVE, colors=8)
        palette.info["transparency"] = palette.getpixel((0, 0))        # background index transparent
        gray16 = Image.fromarray((np.linspace(0, 65535, 128 * 128).reshape(128, 128)).astype(np.uint16))
        cases = {
            "palette+transparency": (encode(palette, "PNG"), "image/png", lambda p: tuple(p[0, 0]) == (255, 255, 255)),
            "cmyk jpeg": (encode(scene().convert("CMYK"), "JPEG", quality=95), "image/jpeg",
                          lambda p: abs(int(p[96, 64, 2]) - 200) < 30 and p[96, 64, 2] > p[96, 64, 0]),
            "16-bit grey png": (encode(gray16, "PNG"), "image/png",
                                lambda p: p[0, 0, 0] == 0 and p[-1, -1, 0] == 255),
            "grey+alpha png": (encode(scene().convert("LA"), "PNG"), "image/png", lambda p: p.shape[2] == 3),
            "lossless webp rgba": (encode(hidden_red_cutout(), "WEBP", lossless=True), "image/webp",
                                   lambda p: tuple(p[0, 0]) == (255, 255, 255)),
            "grey jpeg": (encode(scene().convert("L"), "JPEG", quality=95), "image/jpeg", lambda p: p.shape[2] == 3),
        }
        for name, (raw, media, check) in cases.items():
            with self.subTest(name):
                pixels, _ = self.accept(raw, media)
                self.assertTrue(check(pixels), name)


class UserAlpha(unittest.TestCase):
    """F01.02 needs the uploader's alpha in the same orientation as the RGB the engine sees."""

    def test_load_rgba_returns_alpha_aligned_with_rgb(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "cut.png"
            rgba = np.zeros((120, 240, 4), np.uint8)
            rgba[10:50, 20:100] = [40, 120, 200, 255]          # object in the top-left of the stored file
            exif = Image.Exif()
            exif[0x0112] = 6                                    # shown rotated 90 deg clockwise
            Image.fromarray(rgba, "RGBA").save(path, exif=exif.tobytes())
            rgb, alpha = forge_image.load_rgba(path)
            self.assertEqual(alpha.shape, (rgb.height, rgb.width))
            self.assertEqual(alpha.shape, (240, 120))
            pixels = np.asarray(rgb)
            # wherever the user alpha is opaque the RGB is the object colour, and nowhere else
            self.assertTrue((pixels[alpha == 255] == [40, 120, 200]).all())
            self.assertFalse((pixels[alpha == 0] == [40, 120, 200]).all(axis=1).any())

    def test_load_rgba_without_alpha(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "photo.jpg"
            path.write_bytes(encode(scene(), "JPEG", quality=90))
            rgb, alpha = forge_image.load_rgba(path)
            self.assertIsNone(alpha)
            self.assertEqual(rgb.size, (256, 192))


class Rejected(unittest.TestCase):
    def test_reasons(self):
        big = Image.new("RGB", (4000, 3100))
        truncated = encode(Image.fromarray(np.random.default_rng(1).integers(0, 255, (512, 512, 3), np.uint8)),
                           "JPEG", quality=90)[:6000]
        cases = {
            "empty": (b"", "image/png", "size"),
            "over 5 MiB": (b"\x89PNG" + bytes(5 * 1024 * 1024), "image/png", "size"),
            "random bytes": (b"definitely not an image" * 10, "image/png", "format"),
            "gif": (encode(scene(), "GIF"), "image/png", "format"),
            "declared jpeg, really png": (encode(scene(), "PNG"), "image/jpeg", "type_mismatch"),
            "animated png": (apng(), "image/png", "animated"),
            "animated webp": (animated_webp(), "image/webp", "animated"),
            "12.4 megapixels": (encode(big, "PNG"), "image/png", "pixels"),
            "truncated jpeg": (truncated, "image/jpeg", "corrupt"),
            "40x300": (encode(scene((40, 300)), "PNG"), "image/png", "too_small"),
            "fully transparent": (encode(Image.new("RGBA", (256, 256), (255, 0, 0, 0)), "PNG"), "image/png", "transparent"),
            "single colour": (encode(Image.new("RGB", (256, 256), (128, 128, 128)), "PNG"), "image/png", "blank"),
        }
        for name, (raw, media, code) in cases.items():
            with self.subTest(name):
                with self.assertRaises(forge_image.ImageRejected) as caught:
                    forge_image.inspect(raw, media)
                self.assertEqual(caught.exception.code, code)
                self.assertTrue(caught.exception.message)            # Turkish text for the editor


class KaggleSessionCli(unittest.TestCase):
    def test_cli_normalises_and_rejects(self):
        with tempfile.TemporaryDirectory() as temp:
            source, target = Path(temp) / "in.png", Path(temp) / "source.png"
            source.write_bytes(encode(hidden_red_cutout(), "PNG"))
            run = subprocess.run([sys.executable, str(ROOT / "studio/cloud-ai/forge_image.py"), str(source), str(target)],
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertTrue(json.loads(run.stdout)["accepted"])
            self.assertEqual(Image.open(target).getpixel((0, 0)), (255, 255, 255))
            source.write_bytes(encode(Image.new("RGB", (20, 20), "red"), "PNG"))
            run = subprocess.run([sys.executable, str(ROOT / "studio/cloud-ai/forge_image.py"), str(source), str(target)],
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, 2)
            self.assertEqual(json.loads(run.stdout)["code"], "too_small")


class LegacyTripoSRApi(unittest.TestCase):
    """private_api.py (TripoSR) as a real process: same intake rules, Turkish reasons."""

    def test_real_server_rejects_with_reason_and_passes_valid_images_on(self):
        import os
        import secrets
        import socket
        import time
        import urllib.error
        import urllib.request

        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        token = secrets.token_hex(32)
        env = dict(os.environ, FORGE_API_TOKEN=token, PORT=str(port), FORGE_BIND="127.0.0.1", PYTHONPATH="")
        server = subprocess.Popen([sys.executable, str(ROOT / "studio/cloud-ai/private_api.py")], env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def post(body, media="image/png"):
            request = urllib.request.Request(f"http://127.0.0.1:{port}/v1/generate", data=body, headers={
                "Authorization": "Bearer " + token, "Content-Type": media})
            try:
                with urllib.request.urlopen(request, timeout=300) as response:
                    return response.status, response.read()
            except urllib.error.HTTPError as error:
                return error.code, error.read()

        try:
            for _ in range(100):
                try:
                    socket.create_connection(("127.0.0.1", port), timeout=1).close()
                    break
                except OSError:
                    time.sleep(.1)
            cases = {
                "too_small": encode(Image.new("RGB", (20, 20), "red"), "PNG"),
                "transparent": encode(Image.new("RGBA", (256, 256), (255, 0, 0, 0)), "PNG"),
                "blank": encode(Image.new("RGB", (256, 256), (128, 128, 128)), "PNG"),
                "animated": apng(),
                "type_mismatch": encode(scene(), "JPEG", quality=90),
            }
            for code, body in cases.items():
                with self.subTest(code):
                    status, data = post(body)
                    self.assertEqual(status, 400)
                    self.assertEqual(json.loads(data), {"code": code, "error": forge_image.MESSAGES[code]})
            # A valid picture passes intake and reaches TripoSR (absent here, so generation
            # fails with 500): the new rules do not block what TripoSR used to receive.
            status, data = post(encode(hidden_red_cutout(), "PNG"))
            self.assertEqual((status, json.loads(data)), (500, {"error": "generation failed"}))
        finally:
            server.kill()
            server.wait()

    def test_space_package_is_self_contained(self):
        import os
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run([sys.executable, str(ROOT / "studio/cloud-ai/prepare_space.py"), temp], check=True)
            self.assertTrue((Path(temp) / "forge_image.py").exists())
            run = subprocess.run([sys.executable, "-c", "import private_api"], cwd=temp, capture_output=True, text=True,
                                 env=dict(os.environ, FORGE_API_TOKEN="x" * 64, PYTHONPATH=""))
            self.assertEqual(run.returncode, 0, run.stderr)


def sheet(path):
    """Visual evidence: what the engine received before (convert RGB) and after (forge_image)."""
    from PIL import ImageDraw, ImageFont, ImageOps

    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    font = ImageFont.truetype(font_path, 14) if Path(font_path).exists() else ImageFont.load_default()
    rows = [("Saydam kesit (gizli kırmızı)", encode(hidden_red_cutout(), "PNG")),
            ("EXIF yönlü JPEG", exif_rotated_jpeg()),
            ("Paletli + saydam PNG", None),
            ("CMYK JPEG", encode(scene().convert("CMYK"), "JPEG", quality=95))]
    palette = scene().convert("P", palette=Image.Palette.ADAPTIVE, colors=8)
    palette.info["transparency"] = palette.getpixel((0, 0))
    rows[2] = (rows[2][0], encode(palette, "PNG"))
    tile = 200
    canvas = Image.new("RGB", (40 + 3 * (tile + 20), len(rows) * (tile + 40) + 30), "#1b2028")
    draw = ImageDraw.Draw(canvas)
    for col, title in enumerate(("Dosya (ham pikseller)", "Eski: convert('RGB')", "Yeni: forge_image")):
        draw.text((20 + col * (tile + 20), 8), title, fill="#e8edf3", font=font)
    for row, (label, raw) in enumerate(rows):
        y = 30 + row * (tile + 40)
        draw.text((20, y), label, fill="#a7ebd0", font=font)
        stored = Image.open(io.BytesIO(raw))
        old = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
        new, _ = forge_image.inspect(raw)
        for col, im in enumerate((stored.convert("RGBA"), old, new)):
            im = im.copy()
            im.thumbnail((tile, tile))
            checker = Image.new("RGB", im.size, "#556")
            checker.paste(im, (0, 0), im if im.mode == "RGBA" else None)
            canvas.paste(checker, (20 + col * (tile + 20), y + 20))
    canvas.save(path, quality=88)


if __name__ == "__main__":
    if "--sheet" in sys.argv:
        out = sys.argv[sys.argv.index("--sheet") + 1]
        sheet(out)
        print("wrote", out)
    else:
        unittest.main()
