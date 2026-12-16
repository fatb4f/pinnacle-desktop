#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 -I .admin/contracts/tree/check.py --cue "${CUE_STABLE:-cue}"
export VIRTUAL_ENV="$PWD/.venv"
export PATH="$VIRTUAL_ENV/bin:$PATH"
export PYO3_PYTHON="$VIRTUAL_ENV/bin/python"
maturin develop --manifest-path crates/desktop-native/Cargo.toml --locked
python tests/check_native.py
