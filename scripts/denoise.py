"""Apply Intel Open Image Denoise to transparent stills, retaining their alpha."""

import argparse
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def clean(src, out, exe):
    a = np.array(Image.open(src).convert("RGBA"))
    h, w, _ = a.shape
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "color.pfm"
        with file.open("wb") as fd:
            fd.write(f"PF\n{w} {h}\n-1.0\n".encode())
            x = a[:, :, :3].astype("<f4") / 255
            x[a[:, :, 3] == 0] = 0.62
            x.tofile(fd)
        subprocess.run(
            [
                exe,
                "--device",
                "cpu",
                "--ldr",
                str(file),
                "--srgb",
                "-o",
                str(file),
                "--threads",
                "3",
                "--quality",
                "balanced",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        with file.open("rb") as fd:
            for _ in range(3):
                fd.readline()
            b = np.fromfile(fd, dtype="<f4").reshape(h, w, 3)
    a[:, :, :3] = np.clip((b * 0.97 + x * 0.03) * 255, 0, 255).astype("uint8")
    rgb = Image.fromarray(a[:, :, :3]).filter(ImageFilter.UnsharpMask(1.7, 66, 2))
    rgb.putalpha(Image.fromarray(a[:, :, 3]))
    rgb.save(out / src.name, compress_level=2)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--exe", default="oidnDenoise")
    a = p.parse_args()
    if a.input.resolve() == a.output.resolve():
        p.error("Keep originals separate.")
    files = sorted(a.input.glob("*.png"))
    if not files:
        p.error("No PNGs found.")
    a.output.mkdir(parents=True, exist_ok=True)
    for f in files:
        clean(f, a.output, a.exe)
