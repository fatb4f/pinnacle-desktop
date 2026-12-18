"""Run one native decoder pair and independently read an isolated OTLP sink."""

import argparse
import hashlib
import json
import os
import platform
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True)


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def file_digest(path):
    with Path(path).open("rb") as stream:
        return "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, value):
    with path.open("x") as stream:
        stream.write(encode(value) + "\n")


def command(*args, **kwargs):
    return subprocess.check_output(
        args, cwd=ROOT, text=True, timeout=60, **kwargs
    ).strip()


def capture(collector, binary, directory, payload, correlation):
    """One listener, file and process lifetime per case. Never use desktop OTLP."""
    directory.mkdir(mode=0o700)
    sink = directory / "otlp.jsonl"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    config = directory / "collector.json"
    save(
        config,
        {
            "receivers": {
                "otlp": {"protocols": {"grpc": {"endpoint": f"127.0.0.1:{port}"}}}
            },
            "exporters": {"file": {"path": str(sink)}},
            "service": {
                "telemetry": {"metrics": {"level": "none"}},
                "pipelines": {"logs": {"receivers": ["otlp"], "exporters": ["file"]}},
            },
        },
    )
    # Never inherit export destinations, proxy settings or OTEL_* overrides.
    with (
        (directory / "collector.log").open("xb") as log,
        subprocess.Popen(
            [collector, f"--config=file:{config}"],
            env={},
            cwd=directory,
            stdout=log,
            stderr=subprocess.STDOUT,
        ) as proc,
    ):
        try:
            deadline = time.monotonic() + 10
            while True:
                require(proc.poll() is None, "Collector exited before capture")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                        break
                except OSError:
                    require(time.monotonic() < deadline, "Collector startup timeout")
                    time.sleep(0.05)
            start = time.time_ns()
            stdout = subprocess.check_output(
                [binary, str(port), correlation],
                env={},
                cwd=directory,
                input=payload.encode(),
                timeout=15,
            )
            end = time.time_ns()
            require(proc.poll() is None, "Collector interrupted")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                raise
    require(proc.returncode == 0, "Collector did not drain cleanly")
    with (directory / "stdout.json").open("xb") as stream:
        stream.write(stdout)
    return start, end


def unique(items):
    result = dict(items)
    require(len(result) == len(items), "duplicate field in evidence")
    return result


def records(path):
    with path.open() as stream:
        for line in stream:
            batch = json.loads(line, object_pairs_hook=unique)
            for resource in batch["resourceLogs"]:
                for group in resource["scopeLogs"]:
                    for record in group["logRecords"]:
                        yield group["scope"]["name"], record


def attributes(record):
    require(not record.get("droppedAttributesCount"), "dropped OTLP attributes")
    pairs = []
    for item in record["attributes"]:
        value = item["value"]
        if set(value) == {"intValue"}:
            raw = value["intValue"]
            require(isinstance(raw, str) and raw.isdecimal(), "bad OTLP counter")
            result = int(raw)
        else:
            require(
                set(value) == {"stringValue"} and isinstance(value["stringValue"], str),
                "bad OTLP attribute",
            )
            result = value["stringValue"]
        pairs.append((item["key"], result))
    return unique(pairs)


def observe(spec, role, correlation, window, stdout, logs):
    """Compare direct decoder output to a separately acquired Collector file."""
    dispatch, observation = spec["dispatch"], spec["observation"]
    effects, samples = [], []
    for scope, record in logs:
        at = int(record["observedTimeUnixNano"])
        require(window[0] <= at <= window[1], "record outside case lifetime")
        attrs = attributes(record)
        if scope == dispatch["scope"]:
            require(
                record["eventName"] == dispatch["kind"] and set(attrs) == {"window.id"},
                "unexpected signal",
            )
            effects.append((at, attrs["window.id"]))
        else:
            require(
                scope == observation["scope"]
                and record["body"] == {"stringValue": observation["body"]},
                "unrecognized log",
            )
            samples.append((at, attrs))
    require(len(samples) == 1, "missing or duplicate decoder observation")
    at, sample = samples[0]
    require(
        set(sample) == set(observation["fields"]) and encode(sample) == encode(stdout),
        "OTLP and direct readback disagree",
    )
    require(
        sample["correlation"] == correlation
        and sample["input"] == spec["inputs"][role],
        "misbound observation",
    )
    require(
        len(effects) >= 2
        and [effects[0][1], effects[-1][1]] == dispatch["canaries"]
        and effects[0][0] < effects[-1][0] <= at,
        "missing or unordered calibration",
    )
    measured = len(effects) - 2
    require(
        sample["before"] == 1
        and sample["after"] == 1 + measured
        and sample["dispatches"] == measured,
        "unconfirmed dispatch count",
    )

    # A separate integer oracle checks the exact bytes, independent of Serde
    # and the CUE expectation. Preserve the observed result for #Evaluate.
    value = json.loads(sample["input"], object_pairs_hook=unique)
    number = value["window_id"]
    require(
        type(number) is int
        and value == {"kind": "window.focused", "window_id": number}
        and number == {"control": 2**32 - 1, "probe": 2**32}[role],
        "wrong boundary case",
    )
    expected = (
        ("accept", "none")
        if 0 <= number < 2**32
        else ("reject", "integer-out-of-range")
    )
    decoded = encode(value) if sample["decode"] == "accept" else "null"
    require(sample["decoded"] == decoded, "decoded event differs from input")
    # A correctly detected decoder fault is a behavioral failure. A detector
    # failure requires disagreement between the two independent oracles.
    proposed = spec["expected"][role]
    rule = proposed["meaning"]
    actual = (sample["decode"], sample["reason"], measured)
    alert = actual != (*expected, 0)
    cue_alert = actual != (rule["decode"], rule["reason"], proposed["dispatches"])
    return {
        "role": role,
        "input": sample["input"],
        "correlation": correlation,
        "at": at // 10**9,
        "decode": sample["decode"],
        "reason": sample["reason"],
        "dispatches": measured,
        "instrumentation": "pass",
        "transport": "pass",
        "detector": "pass" if alert == cue_alert else "fail",
    }


def evaluate(review):
    data = encode(review)
    command(
        "cue",
        "vet",
        "-c",
        "./.admin/contracts/conformance",
        "-d",
        "#Review",
        "json:",
        "-",
        input=data,
    )
    source = (
        """@experiment(functions)
package consumer
import cf "example.org/desktop/.admin/contracts/conformance"
verdict: cf.#Evaluate("""
        + data
        + ")\n"
    )
    return json.loads(command("cue", "export", "-", "-e", "verdict", input=source))


def verify_checkout(head, base):
    require(
        command("git", "rev-parse", "HEAD") == head
        and command("git", "merge-base", head, base) == base
        and head != base,
        "wrong candidate or integration base",
    )
    require(
        not command("git", "status", "--porcelain", "--ignored"), "unclean candidate"
    )


def toolchain(spec, collector):
    pins = spec["tools"]
    require(
        platform.python_implementation() == "CPython"
        and platform.python_version() == pins["python"],
        "wrong CPython version",
    )
    cue_version = command("cue", "version").splitlines()
    cue_digest = file_digest(shutil.which("cue"))
    require(
        cue_digest == pins["cue"]["binary"]
        and f"CUE language version {pins['cue']['language']}" in cue_version,
        "wrong CUE master build",
    )
    require(
        file_digest(collector) == pins["collector"]["binary"], "wrong Collector build"
    )
    return dict(
        pins,
        pythonBinary=file_digest(sys.executable),
        rustc=command("rustc", "-vV"),
        cargo=command("cargo", "--version"),
    )


def build(target):
    # PyO3 is a dependency of the containing package. This binary uses no
    # Python ABI. Keep its build isolated from installed desktop extensions.
    env = dict(
        os.environ,
        PYO3_PYTHON=sys.executable,
        PYO3_USE_ABI3_FORWARD_COMPATIBILITY="1",
        CARGO_PROFILE_DEV_DEBUG="0",
        CARGO_INCREMENTAL="0",
    )
    subprocess.run(
        [
            "cargo",
            "build",
            "--locked",
            "--offline",
            "--manifest-path",
            "crates/desktop-native/Cargo.toml",
            "--bin",
            "decoder_probe",
            "--target-dir",
            target,
        ],
        cwd=ROOT,
        env=env,
        check=True,
        timeout=600,
    )
    return target / "debug/decoder_probe"


def run(head, base, collector, out):
    require(not out.is_relative_to(ROOT), "store private evidence outside the checkout")
    verify_checkout(head, base)
    command("cue", "vet", "-c", "./.admin/contracts/conformance/...")
    spec = json.loads(
        command(
            "cue", "export", "./.admin/contracts/conformance/modules", "-e", "_native"
        )
    )
    tools = toolchain(spec, collector)
    out.mkdir(mode=0o700)
    save(out / "tools.json", tools)
    save(out / "spec.json", spec)
    with tempfile.TemporaryDirectory(prefix="decoder-build-") as target:
        binary = build(Path(target))
        verify_checkout(head, base)
        binding = {
            "head": head,
            "base": base,
            "tree": command("git", "rev-parse", "HEAD^{tree}"),
            "source": command(
                "git",
                "log",
                "-1",
                "--format=%H",
                "--",
                "crates/signal-contract/src",
                "generated/events.rs",
            ),
            "descriptor": file_digest(ROOT / "generated/wire.pb"),
            "contract": digest(
                command(
                    "git",
                    "ls-tree",
                    "-r",
                    head,
                    "--",
                    ".admin/contracts/conformance",
                    "src/cue",
                    "cue.mod",
                ).encode()
            ),
            "artifact": file_digest(binary),
            "toolchain": file_digest(out / "tools.json"),
            "codec": "serde-json",
            "run": secrets.token_hex(16),
            "attempt": 1,
        }
        binding["closure"] = digest(
            encode(
                [binding["tree"], binding["toolchain"], binding["artifact"], spec]
            ).encode()
        )
        correlations = {
            role: hashlib.sha256(
                encode([binding, role, spec["inputs"][role]]).encode()
            ).hexdigest()
            for role in ("control", "probe")
        }
        rows = []
        review = {
            "target": binding,
            "correlations": correlations,
            "start": int(time.time()),
            "observations": rows,
        }
        save(out / "plan.json", review)
        for role, correlation in correlations.items():
            directory = out / role
            window = capture(
                collector, binary, directory, spec["inputs"][role], correlation
            )
            save(directory / "window.json", window)
            stdout = json.loads(
                (directory / "stdout.json").read_bytes(), object_pairs_hook=unique
            )
            row = observe(
                spec,
                role,
                correlation,
                window,
                stdout,
                records(directory / "otlp.jsonl"),
            )
            rows.append(dict(row, binding=binding))
        require(
            file_digest(binary) == binding["artifact"]
            and toolchain(spec, collector) == tools,
            "execution inputs changed",
        )
    verify_checkout(head, base)
    review["now"] = int(time.time())
    save(out / "review.json", review)
    verdict = evaluate(review)
    save(out / "verdict.json", verdict)
    save(
        out / "digests.json",
        {
            str(p.relative_to(out)): file_digest(p)
            for p in sorted(out.rglob("*"))
            if p.is_file()
        },
    )
    for row in rows:
        print(
            row["role"], row["decode"], row["reason"], "dispatches", row["dispatches"]
        )
    print(encode(verdict))
    require(
        verdict["verdict"] == "pass"
        and verdict["promotion"] == "hold"
        and verdict["authorized"] is False,
        "decoder pair unqualified",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--head", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--collector", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    run(args.head, args.base, args.collector.resolve(strict=True), args.out.resolve())
