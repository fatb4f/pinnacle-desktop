"""Build a disposable tool image from reviewed, verified inputs, never PR files."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request

HERE = Path(__file__).resolve().parent


def prepare(context):
    tools = json.loads((HERE / "tools.json").read_text())
    # Pin the official linux/amd64 manifest. The runtime image ID is measured too.
    image = tools["python"]["image"]
    if not image.startswith("python:") or "@sha256:" not in image:
        raise ValueError("reviewed Python image digest required")
    request = urllib.request.Request(tools["cue"]["url"], headers={"User-Agent": "host-pilot-ci"})
    with urllib.request.urlopen(request, timeout=60) as response:
        archive = response.read(32 * 1024 * 1024)
        if response.read(1):
            raise ValueError("CUE archive too large")
    if hashlib.sha256(archive).hexdigest() != tools["cue"]["archiveSha256"]:
        raise ValueError("CUE archive digest mismatch")
    source = context / "cue.tar.gz"
    source.write_bytes(archive)
    with tarfile.open(source) as tar:
        entry = tar.getmember("cue")
        if not entry.isfile():
            raise ValueError("CUE release entry is not a regular executable")
        binary = tar.extractfile(entry).read()
    if hashlib.sha256(binary).hexdigest() != tools["cue"]["binarySha256"]:
        raise ValueError("CUE binary digest mismatch")
    (context / "cue").write_bytes(binary)
    (context / "cue").chmod(0o755)
    for name in ("requirements-schema.txt", "probe_tools.py"):
        shutil.copyfile(HERE / name, context / name)
    dockerfile = f"""FROM {image}
# Debian signed repository metadata and package hashes authenticate Git inputs.
# Exact installed Git bytes/version and the built image ID enter toolchainDigest.
RUN apt-get -o Acquire::AllowInsecureRepositories=false update \\
 && apt-get install -y --no-install-recommends git ca-certificates \\
 && rm -rf /var/lib/apt/lists/*
COPY requirements-schema.txt /opt/pilot/requirements-schema.txt
RUN python3 -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r /opt/pilot/requirements-schema.txt
COPY cue /usr/local/bin/cue
COPY probe_tools.py /opt/pilot/probe_tools.py
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
USER 65534:65534
"""
    (context / "Dockerfile").write_text(dockerfile)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("image identity output already exists")
    with tempfile.TemporaryDirectory(prefix="pilot-tools-") as tmp:
        root = Path(tmp)
        prepare(root)
        subprocess.run(["docker", "build", "--platform=linux/amd64", "--pull", "--no-cache",
                        "--iidfile", str(args.output.resolve()), str(root)], check=True)
    print(json.dumps({"image": args.output.read_text().strip()}))


if __name__ == "__main__":
    main()
