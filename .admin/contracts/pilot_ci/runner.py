"""Run a fixed reviewed profile against a different, exactly pinned checkout.

Local mode is a rehearsal with a clean environment, not a security sandbox.
Hosted mode requires a read-only, networkless Docker execution boundary.
Neither mode grants promotion authority. Candidate output is never printed.
"""

import argparse
import ast
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OID = re.compile(r"^[0-9a-f]{40}$")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
MAX_LOG = 8 * 1024 * 1024
BASELINE = ("cue.mod", ".admin/worktrees.py", ".admin/contracts/tree", ".admin/contracts/template", ".admin/contracts/worktrees", ".admin/contracts/testing")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def strict_json(data):
    def pairs(items):
        result = {}
        for k, v in items:
            require(k not in result, "duplicate JSON member")
            result[k] = v
        return result
    return json.loads(data, object_pairs_hook=pairs)


def digest_bytes(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def digest_json(value):
    return digest_bytes(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def private_write(path, value):
    # No overwrite: an interrupted or replayed run gets a new directory.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def clean_env(path, home):
    return {
        "PATH": path, "HOME": str(home), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_COUNT": "0", "GIT_TERMINAL_PROMPT": "0",
        "CUE_CACHE_DIR": str(home / "cue-cache"), "TMPDIR": str(home),
    }


def git(root, *args):
    env = clean_env("/usr/local/bin:/usr/bin:/bin", Path(tempfile.gettempdir()))
    return subprocess.check_output(["git", "-C", str(root), "-c", "safe.directory=" + str(root),
                                    "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", *args],
                                   env=env, stderr=subprocess.PIPE).decode().strip()


def safe_file(root, name):
    path = Path(name)
    require(not path.is_absolute() and name and all(p not in (".", "..") for p in path.parts), "unsafe source path")
    full = root / path
    for p in [full, *full.parents]:
        if p == root.parent:
            break
        require(not p.is_symlink(), "symlink in source: " + name)
    require(full.is_file(), "missing required file: " + name)
    return full


def measure_checkout(root, head, base=None, tree=None):
    root = Path(root).resolve()
    require(OID.fullmatch(head), "full candidate commit required")
    require(git(root, "rev-parse", "HEAD") == head, "candidate head changed")
    actual_tree = git(root, "rev-parse", "HEAD^{tree}")
    require(tree is None or actual_tree == tree, "tested tree mismatch")
    require(git(root, "symbolic-ref", "--quiet", "HEAD").startswith("refs/heads/"), "named checkout required")
    require(not git(root, "status", "--porcelain=v1", "--untracked-files=all", "--ignored"), "checkout is dirty, including ignored paths")
    if base:
        require(OID.fullmatch(base), "full base commit required")
        git(root, "merge-base", "--is-ancestor", base, head)
        require(not git(root, "diff", "--name-only", base, head, "--", *BASELINE), "baseline contract drift; review a new profile")
    indexed = {}
    for entry in git(root, "ls-files", "--stage", "-z").split("\0"):
        if not entry:
            continue
        meta, name = entry.split("\t", 1)
        mode, blob, stage = meta.split()
        require(stage == "0" and mode in ("100644", "100755"), "unsafe index mode or unresolved stage")
        require(name not in indexed, "duplicate index path")
        indexed[name] = (mode, blob)
    committed = {}
    for entry in git(root, "ls-tree", "-rz", head).split("\0"):
        if not entry:
            continue
        meta, name = entry.split("\t", 1)
        mode, kind, blob = meta.split()
        require(kind == "blob" and mode in ("100644", "100755"), "unsupported committed entry")
        committed[name] = (mode, blob)
    require(indexed == committed, "index does not match tested commit")
    files = {}
    for name, (mode, blob) in sorted(indexed.items()):
        path = safe_file(root, name)
        data = path.read_bytes()
        actual_blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        require(actual_blob == blob, "working bytes differ from committed blob: " + name)
        actual_mode = "100755" if path.stat().st_mode & 0o111 else "100644"
        require(actual_mode == mode, "working file mode differs from commit: " + name)
        files[name] = {"mode": mode, "digest": digest_bytes(data)}
    contracts = {name: value for name, value in files.items() if name.endswith(".cue")}
    require("cue.mod/module.cue" in contracts, "missing CUE module")
    return {"tree": actual_tree, "artifactDigest": digest_json(files), "contractDigest": digest_json(contracts)}


def select_profile(pr, repository, base, head_ref=None):
    profiles = strict_json((HERE / "profiles.json").read_text())
    require(type(pr) is int and str(pr) in profiles, "unknown PR identity")
    profile = profiles[str(pr)]
    require(repository == profile["repository"] and base == profile["approvedBase"], "profile identity or base mismatch")
    require(head_ref is None or head_ref == profile["headRef"], "head ref mismatch")
    require(profile["enabled"], "profile pending independent exercise")
    require(len({c["name"] for c in profile["checks"]}) == len(profile["checks"]), "duplicate profile checks")
    return profile


def suite_inventory(source, module):
    tree = ast.parse(source)
    return sorted(f"{module}.{node.name}.{method.name}"
                  for node in tree.body if isinstance(node, ast.ClassDef)
                  for method in node.body if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef))
                  and method.name.startswith("test_"))


def validate_files(candidate, profile):
    for check in profile["checks"]:
        for name in check["requiredFiles"]:
            safe_file(candidate, name)
        if check["tests"]:
            modules = {test.split(".", 1)[0] for test in check["tests"]}
            found = []
            for module in sorted(modules):
                source = safe_file(candidate, str(Path(check["cwd"]) / (module + ".py")))
                found.extend(suite_inventory(source.read_text(), module))
            require(sorted(found) == sorted(check["tests"]), "required suite inventory differs: " + check["name"])


def validate_result(check, returncode, output):
    if returncode != 0:
        return False, "command-failed", 0
    if not check["tests"]:
        return True, "completed", 0
    text = output.decode("utf-8", "replace")
    rows = re.findall(r"^test_\S+ \(([^)\n]+)\) \.\.\. (.+)$", text, re.MULTILINE)
    counts = re.findall(r"^Ran ([0-9]+) tests? in .+$", text, re.MULTILINE)
    row_ids = [name for name, outcome in rows if outcome == "ok"]
    forbidden = re.search(r"^(?:FAILED|ERROR:|FAIL:)|\.\.\. (?:skipped|FAIL|ERROR|expected failure|unexpected success)", text, re.MULTILINE)
    summaries = re.findall(r"^OK(?: .*)?$", text, re.MULTILINE)
    passed = (Counter(row_ids) == Counter(check["tests"]) and len(rows) == len(row_ids)
              and counts == [str(len(check["tests"]))] and summaries == ["OK"]
              and text.rstrip().endswith("\nOK") and not forbidden)
    return bool(passed), "completed" if passed else "missing-or-unsuccessful-test-result", len(row_ids)


def docker_command(image, candidate, common_git, cwd, argv, name, *, scratch_executable=False):
    require(DIGEST.fullmatch(image), "Docker image must be addressed by immutable image ID")
    require(type(scratch_executable) is bool, "reviewed scratch execution policy required")
    for path in (candidate, common_git):
        require("," not in str(path) and "\n" not in str(path), "unsupported bind path")
    command = ["docker", "run", "--rm", "--name", name, "--network=none", "--read-only",
               "--cap-drop=ALL", "--security-opt=no-new-privileges", "--pids-limit=256",
               "--memory=2g", "--cpus=2", "--user=65534:65534",
               "--tmpfs", "/tmp:rw," + ("exec" if scratch_executable else "noexec") + ",nosuid,nodev,size=256m,mode=1777",
               "--mount", f"type=bind,src={candidate},dst={candidate},readonly"]
    if not common_git.is_relative_to(candidate):
        command += ["--mount", f"type=bind,src={common_git},dst={common_git},readonly"]
    for key, value in clean_env("/usr/local/bin:/usr/bin:/bin", Path("/tmp")).items():
        command += ["--env", f"{key}={value}"]
    command += ["--env", "GIT_CONFIG_COUNT=1", "--env", "GIT_CONFIG_KEY_0=safe.directory",
                "--env", f"GIT_CONFIG_VALUE_0={candidate}", "--workdir", str(candidate / cwd), image, *argv]
    return command


def bounded_run(argv, cwd, env, log, timeout=600):
    def limits():
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_LOG, MAX_LOG))
    with open(log, "xb") as output:
        os.chmod(log, 0o600)
        process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=output, stderr=subprocess.STDOUT,
                                   start_new_session=True, preexec_fn=limits)
        try:
            returncode = process.wait(timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            returncode = 124
    data = Path(log).read_bytes()
    return returncode, data


def tool_measurement(python, cue, image=None):
    tools = strict_json((HERE / "tools.json").read_text())
    env = clean_env(str(Path(python).parent) + ":" + str(Path(cue).parent) + ":/usr/local/bin:/usr/bin:/bin", Path(tempfile.gettempdir()))
    if image:
        require(DIGEST.fullmatch(image), "immutable image ID required")
        argv = ["docker", "run", "--rm", "--network=none", "--read-only", "--cap-drop=ALL",
                "--security-opt=no-new-privileges", "--user=65534:65534", image,
                "python3", "-IB", "/opt/pilot/probe_tools.py"]
    else:
        argv = [str(python), "-IB", str(HERE / "probe_tools.py")]
    measured = strict_json(subprocess.check_output(argv, env=env, timeout=60))
    require(measured["python"]["version"] == tools["python"]["version"], "wrong Python version")
    require(measured["cue"]["version"] == "cue version v" + tools["cue"]["version"].removeprefix("v"), "wrong CUE version")
    require(measured["cue"]["sha256"] == tools["cue"]["binarySha256"], "unverified CUE executable")
    require(measured["packages"]["pydantic"]["version"] == tools["pydantic"]["version"], "wrong Pydantic version")
    return {"tools": measured, "image": image, "lockDigest": digest_bytes((HERE / "requirements-schema.txt").read_bytes()), "toolPolicyDigest": digest_json(tools)}


def otlp(binding, results):
    spans = []
    trace = secrets.token_hex(16)
    for result in results:
        attributes = [{"key": "host." + key, "value": {"intValue": str(value)} if type(value) is int else {"stringValue": value}}
                      for key, value in sorted(binding.items())]
        attributes += [{"key": "host.check", "value": {"stringValue": result["check"]}},
                       {"key": "host.passed", "value": {"boolValue": result["passed"]}}]
        spans.append({"name": "host.pilot_ci.check", "traceId": trace, "spanId": secrets.token_hex(8),
                      "startTimeUnixNano": str(result["startNs"]), "endTimeUnixNano": str(result["endNs"]),
                      "status": {"code": 1 if result["passed"] else 2}, "attributes": attributes})
    return {"resourceSpans": [{"scopeSpans": [{"spans": spans}]}]}


def run(args):
    candidate = args.candidate.resolve()
    require(candidate != REPO and not candidate.is_relative_to(REPO) and not REPO.is_relative_to(candidate), "harness and candidate must be separate checkouts")
    profile = select_profile(args.pr, args.repository, args.base)
    require(OID.fullmatch(args.head), "full PR head required")
    revision = git(REPO, "rev-parse", "HEAD")
    harness = measure_checkout(REPO, revision)
    before = measure_checkout(candidate, args.head, args.base)
    validate_files(candidate, profile)
    run_dir = args.run_dir.resolve()
    require(not run_dir.is_relative_to(REPO) and not run_dir.is_relative_to(candidate), "private run directory must be outside Git")
    require(not any((parent / ".git").exists() for parent in (run_dir, *run_dir.parents)), "private run directory has an enclosing Git checkout")
    run_dir.mkdir(mode=0o700, parents=False, exist_ok=False)
    mode = "hosted" if args.backend == "docker" else "local"
    if mode == "hosted":
        require(args.image and args.discovery, "hosted mode requires immutable image and fresh discovery")
        discovery = strict_json(args.discovery.read_text())
        require(discovery["complete"] and discovery["fixtureIntact"], "incomplete discovery")
        require(discovery["head"] == args.head and discovery["base"] == args.base and discovery["tree"] == before["tree"], "discovery identity mismatch")
        require(0 <= time.time_ns() - discovery["observedNs"] <= 600 * 10**9, "stale preflight discovery")
        require(os.environ.get("GITHUB_SHA") == revision and args.run_id == os.environ.get("GITHUB_RUN_ID") and args.attempt == int(os.environ.get("GITHUB_RUN_ATTEMPT", "0")), "workflow identity mismatch")
    toolchain = tool_measurement(args.python, args.cue, args.image if mode == "hosted" else None)
    binding = {"repository": args.repository, "pr": args.pr, "baseRef": profile["baseRef"],
               "base": args.base, "headRef": profile["headRef"], "head": args.head,
               "tree": before["tree"], "workflowRevision": revision, "runId": args.run_id,
               "attempt": args.attempt, "mode": mode, "profile": profile["name"],
               "contractDigest": before["contractDigest"], "artifactDigest": before["artifactDigest"],
               "toolchainDigest": digest_json(toolchain), "harnessDigest": harness["artifactDigest"]}
    # Typed projection comes from the trusted harness, never the evaluated tree.
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    from generated import Binding
    binding = Binding.model_validate(binding).model_dump()
    private_write(run_dir / "target.json", binding)
    private_write(run_dir / "toolchain.json", toolchain)
    private_write(run_dir / "measurements.json", {k: binding[k] for k in ("contractDigest", "artifactDigest", "toolchainDigest", "harnessDigest")})
    common_git = Path(git(candidate, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    results = []
    for check in profile["checks"]:
        start = time.time_ns()
        name = "pilot-" + secrets.token_hex(8)
        home = run_dir / (check["name"] + ".home")
        home.mkdir(mode=0o700)
        argv = [str(run_dir / "campaign") if arg == "{run_dir}" else arg for arg in check["argv"]]
        env = clean_env(str(args.python.parent) + ":" + str(args.cue.parent) + ":/usr/local/bin:/usr/bin:/bin", home)
        command = docker_command(args.image, candidate, common_git, Path(check["cwd"]), argv, name,
                                 scratch_executable=check["scratchExecutable"]) if mode == "hosted" else argv
        log = run_dir / (check["name"] + ".log")
        try:
            code, data = bounded_run(command, candidate / check["cwd"], env, log)
            passed, reason, tests = validate_result(check, code, data)
        except (OSError, ValueError) as exc:
            code, data, passed, reason, tests = 125, b"", False, type(exc).__name__, 0
        finally:
            if mode == "hosted":
                subprocess.run(["docker", "rm", "--force", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            require(measure_checkout(candidate, args.head, args.base) == before, "candidate changed during execution")
        except (OSError, ValueError, subprocess.CalledProcessError):
            passed, reason = False, "candidate-mutated"
        result = {"check": check["name"], "passed": passed, "reason": reason, "exitCode": code,
                  "tests": tests, "startNs": start, "endNs": time.time_ns(), "logDigest": digest_bytes(data)}
        results.append(result)
        # Only harness-defined, bounded labels and numeric summaries reach Actions logs.
        print(json.dumps({"check": check["name"], "passed": passed, "tests": tests}), flush=True)
        if reason == "candidate-mutated":
            break
    private_write(run_dir / "results.json", results)
    private_write(run_dir / "observations.otlp.json", otlp(binding, results))
    require(measure_checkout(REPO, revision) == harness, "harness changed during run")
    return 0 if len(results) == len(profile["checks"]) and all(r["passed"] for r in results) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--repository", default="fatb4f/pinnacle-desktop")
    parser.add_argument("--head", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--backend", choices=("local", "docker"), default="local")
    parser.add_argument("--image")
    parser.add_argument("--discovery", type=Path)
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--cue", type=Path, default=Path(shutil.which("cue") or "/missing-cue"))
    args = parser.parse_args()
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,96}", args.run_id) is not None and args.attempt > 0, "invalid run identity")
    try:
        return run(args)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(json.dumps({"decision": "hold", "reason": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
