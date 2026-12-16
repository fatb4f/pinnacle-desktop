#!/bin/sh
set -eu
cd "$(dirname "$0")"
python -m grpc_tools.protoc -Iproto --include_imports --descriptor_set_out=wire.pb --python_out=. --grpc_python_out=. proto/pinnacle/*/v1/*.proto
python descriptor.py >wire.json
cue vet -c . wire.json
cue export . wire.json -e plan >plan.json
cue exp writefs <plan.json
python verify.py
cargo test --manifest-path rust/Cargo.toml --locked
python check_desktop.py
python tests/check_contract.py
python -m unittest test_demo
luac -p generated/desktop.lua
lua tests/check_focus.lua
