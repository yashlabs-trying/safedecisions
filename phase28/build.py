"""Build both native fitters from the checkout, without installing packages."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from phase27.build import build as build_register

ROOT = Path(__file__).resolve().parent
LIBRARY = ROOT / ("_synth.dylib" if sys.platform == "darwin" else "_synth.so")


def build():
    build_register()
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        target = Path(folder) / LIBRARY.name
        kind = "-dynamiclib" if sys.platform == "darwin" else "-shared"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-O3",
                        "-Wall", "-Wextra", "-fPIC", kind,
                        str(ROOT / "synth.cpp"), "-o", str(target)], check=True)
        os.replace(target, LIBRARY)


if __name__ == "__main__":
    build()
