#!/bin/sh
# Requires an unpacked Pinnacle release, cached Cargo dependencies, protoc and bubblewrap.
set -eu
[ "$#" -eq 1 ] || { echo "usage: $0 PINNACLE_SOURCE_DIR" >&2; exit 2; }
src=$(realpath -- "$1")
version=$(python3 - "$src" <<'PY'
import pathlib, sys, tomllib

root = pathlib.Path(sys.argv[1])
workspace = tomllib.loads((root / "Cargo.toml").read_text())["workspace"]["package"]
api = tomllib.loads((root / "api/rust/Cargo.toml").read_text())["package"]
version = workspace["version"]
if version not in ("0.2.0", "0.2.4") or api["name"] != "pinnacle-api":
    sys.exit(f"Unsupported Pinnacle release {version}")
api_version = version if api["version"] == {"workspace": True} else api["version"]
if api_version != "0.2.0":
    sys.exit(f"Unsupported pinnacle-api version {api_version}")
print(version)
PY
)

data=${XDG_DATA_HOME:-$HOME/.local/share}
cache=${CARGO_HOME:-$HOME/.cargo}
rustup=${RUSTUP_HOME:-$HOME/.rustup}
if [ -z "${CARGO_HOME:-}" ] && [ ! -d "$cache" ]; then cache="$data/cargo"; fi
if [ -z "${RUSTUP_HOME:-}" ] && [ ! -d "$rustup" ]; then rustup="$data/rustup"; fi

tmp=$(mktemp -d /tmp/pinnacle-api.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
root=$(realpath -- "$(dirname "$0")/..")
mkdir -p "$tmp/source" "$tmp/cargo/registry" "$tmp/cargo/git" \
    "$tmp/examples/pinnacle_api" "$tmp/examples/crates/signal-contract/src" "$tmp/examples/generated"
cp "$root/tests/pinnacle_api.rs" "$tmp/examples/pinnacle_api/main.rs"
cp "$root/crates/signal-contract/src/register.rs" "$tmp/examples/crates/signal-contract/src/"
cp "$root/generated/pinnacle.rs" "$tmp/examples/generated/"
# Re-extract crates and check out Git dependencies in scratch space.
cp -R "$cache/registry/index" "$cache/registry/cache" "$tmp/cargo/registry/"
cp -R "$cache/git/db" "$tmp/cargo/git/"

# Overlay only the example directory. The checkout and original caches stay read-only.
echo "Checking Pinnacle $version (locked, offline, no Snowcap)"
bwrap --unshare-net --ro-bind / / --dev /dev --proc /proc --tmpfs /run \
    --bind "$tmp" "$tmp" --ro-bind "$src" "$tmp/source" \
    --ro-bind "$tmp/examples" "$tmp/source/api/rust/examples" \
    --chdir "$tmp/source" --clearenv --setenv PATH "$PATH" \
    --setenv HOME "$tmp" --setenv TMPDIR "$tmp" --setenv RUSTUP_HOME "$rustup" \
    --setenv CARGO_HOME "$tmp/cargo" --setenv CARGO_TARGET_DIR "$tmp/target" \
    --setenv CARGO_PROFILE_DEV_DEBUG 0 \
    cargo check --quiet --offline --locked -j "${CARGO_BUILD_JOBS:-3}" \
    -p pinnacle-api --no-default-features --example pinnacle_api
