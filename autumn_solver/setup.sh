#!/usr/bin/env bash
# Builds the official interpreter and downloads the public 60 tasks next to this folder.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d Autumn.cpp ] || git clone https://github.com/BasisResearch/Autumn.cpp
[ -d MARAProtocol ] || git clone https://github.com/BasisResearch/MARAProtocol
python3 -m pip install pybind11 numpy numba pyyaml grpcio grpcio-tools protobuf matplotlib pandas hydra-core
(cd Autumn.cpp && cmake -B build -S . -DCMAKE_BUILD_TYPE=Release -Dpybind11_DIR="$(python3 -c 'import pybind11;print(pybind11.get_cmake_dir())')" && cmake --build build -j2)
cp Autumn.cpp/build/interpreter_module*.so MARAProtocol/python_examples/autumnbench/
(cd MARAProtocol && bash scripts/generate_python.sh && bash scripts/download_dataset.sh)
