#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
: "${CUE_STABLE:?absolute v0.18.0 cue path required}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for lane in stable edge; do
    binary="$CUE_STABLE"
    if [ "$lane" = edge ]; then
        if [ -z "${CUE_EDGE:-}" ]; then echo 'No edge compiler supplied. Only stable was run.'; break; fi
        binary=$CUE_EDGE
    fi
    mkdir "$tmp/$lane"
    ln -s "$binary" "$tmp/$lane/cue"
    (
        export PATH="$tmp/$lane:$PATH"
        cue version
        sha256sum "$binary"
        sh scripts/build.sh
        cue export ./src/cue generated/wire.json -e assessment > "$tmp/$lane.assessment"
        sha256sum generated/*.* > "$tmp/$lane.sha"
        cue export ./src/cue generated/wire.json -e plan > "$tmp/replay.json"
        cmp generated/plan.json "$tmp/replay.json"
        cue exp writefs < "$tmp/replay.json"
        sha256sum -c "$tmp/$lane.sha"
    )
    cmp "$tmp/stable.sha" "$tmp/$lane.sha"
    cmp "$tmp/stable.assessment" "$tmp/$lane.assessment"
done
