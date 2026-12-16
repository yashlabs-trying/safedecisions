"""Build the optional, local C++17 register fitter. No compiler runs at import."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIBRARY = ROOT / ("_counter.dylib" if sys.platform == "darwin" else "_counter.so")


def build():
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        target = Path(folder) / LIBRARY.name
        kind = "-dynamiclib" if sys.platform == "darwin" else "-shared"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-O3",
                        "-Wall", "-Wextra", "-fPIC", kind,
                        str(ROOT / "counter.cpp"), "-o", str(target)], check=True)
        os.replace(target, LIBRARY)


if __name__ == "__main__":
    build()
