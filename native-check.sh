#!/bin/sh
set -eu
cd "$(dirname "$0")"
export VIRTUAL_ENV="$PWD/.venv"
export PATH="$VIRTUAL_ENV/bin:$PATH"
export PYO3_PYTHON="$VIRTUAL_ENV/bin/python"
maturin develop --manifest-path native/Cargo.toml --locked
python check_native.py
