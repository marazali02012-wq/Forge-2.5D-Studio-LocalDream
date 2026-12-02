"""Build the six public input images for the animated HTTP acceptance run."""
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

from hard10_cpu_qa import acquire, MAN

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "studio/cloud-ai"))
from character_inputs import draw


def prepare(dest):
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        original = Path(tmp)
        draw(original)
        for role in ("archer", "mage", "healer"):
            (dest / (role + ".png")).write_bytes((original / (role + ".png")).read_bytes())
        # Add a blade, guard and grip to the original 2D guard drawing.
        with Image.open(original / "guard.png") as soldier:
            pen = ImageDraw.Draw(soldier)
            pen.polygon([(265, 243), (279, 237), (312, 154), (312, 139), (301, 151)], fill="#aac2cf", outline="#465766")
            pen.line([(263, 249), (277, 218)], fill="#644236", width=5)
            pen.line([(262, 223), (283, 233)], fill="#b59a64", width=5)
            soldier.save(dest / "swordsman.png")
    subprocess.run([sys.executable, str(ROOT / "studio/cloud-ai/draw_knight.py"), str(dest / "armored.png")], check=True)
    dragon = next(case for case in MAN["public_cases"] if case["id"] == "04-dragon")
    source = dest / "sources/dragon"
    source.mkdir(parents=True, exist_ok=True)
    image = acquire(dragon, source)
    (dest / "monster.png").write_bytes(image.read_bytes())


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
