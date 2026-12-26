#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python -I .admin/contracts/tree/check.py
export PYTHONPATH="$PWD/src:$PWD/generated:$PWD"
python -m grpc_tools.protoc -Isrc/proto --include_imports --descriptor_set_out=generated/wire.pb \
    --python_out=generated --grpc_python_out=generated src/proto/pinnacle/*/v1/*.proto
python scripts/descriptor.py >generated/wire.json
cue vet -c ./src/cue generated/wire.json
cue export ./src/cue generated/wire.json -e plan >generated/plan.json
cue exp writefs <generated/plan.json
python tests/verify.py
cargo test --manifest-path crates/signal-contract/Cargo.toml --locked
python tests/check_desktop.py
python tests/check_contract.py
python -m unittest discover -s tests -p test_demo.py
cargo test --manifest-path crates/pinnacle-config/Cargo.toml --locked --offline
cargo build --release --manifest-path crates/pinnacle-config/Cargo.toml --locked --offline
python -I .admin/contracts/tree/check.py
