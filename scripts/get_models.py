"""Install only the selected public inference weights into the specified cache."""

import argparse
import hashlib
import subprocess
import tarfile
import tempfile
from pathlib import Path
from shutil import move

KOKORO = "kokoro-multi-lang-v1_1"
PARA = "sherpa-onnx-paraformer-zh-small-2024-03-09"
FILES = {
    "voice": (
        KOKORO,
        "tts-models",
        "b78e1ac42b852e839cceaafbe88f66806bf5860992d1d7b9a3f2ad1198427aed",
    ),
    "asr": (PARA, "asr-models", "da92b3db5218c5be53aad53e57d1b6e63e7fc98a0e054fbdd6dbe18e9c6b1450"),
}


def install(root, key, archives=None):
    name, kind, digest = FILES[key]
    dest = root / name
    if dest.exists():
        print("Already present:", dest)
        return
    root.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=root) as work:
        folder = Path(work)
        if archives:
            archive = archives / (name + ".tar.bz2")
        else:
            archive = folder / "download.tar.bz2"
            url = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/{kind}/{name}.tar.bz2"
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--proto",
                    "=https",
                    "--proto-redir",
                    "=https",
                    "--max-time",
                    "420",
                    "--retry",
                    "2",
                    url,
                    "-o",
                    str(archive),
                ],
                check=True,
            )
        with archive.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError(f"Checksum failed for {name}. Get a verified release.")
        with tarfile.open(archive, mode="r|bz2") as tf:
            tf.extractall(folder, filter="data")
        move(folder / name, dest)
        print("Ready:", dest)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    p.add_argument("keys", nargs="+", choices=FILES)
    p.add_argument("--archives", type=Path)
    a = p.parse_args()
    for k in a.keys:
        install(a.cache, k, a.archives)
