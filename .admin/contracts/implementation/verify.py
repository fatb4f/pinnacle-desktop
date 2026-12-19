"""Reconcile proposal declarations, their pinned Git tree and optional CI projections."""

import argparse
import copy
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROPOSED = {"ci", "codex", "conformance"}
TOPICS = {"architecture", "template", "testing", "tree", "worktrees"} | PROPOSED


def check(ok, message):
    if not ok:
        raise ValueError(message)


def run(*args, **kw):
    return subprocess.run(
        args, check=False, text=True, cwd=ROOT, capture_output=True, **kw
    )


def read(*args):
    result = run(*args)
    check(result.returncode == 0, result.stderr)
    return result.stdout


def inventory():
    index = json.loads((HERE / "inventory.json").read_text())
    pin = index["revision"]
    check(
        len(pin) == 40 and all(ch in "0123456789abcdef" for ch in pin), "invalid commit"
    )
    entries = read("git", "ls-tree", "-r", pin, "--", ".admin/contracts").splitlines()
    actual = {line.split("\t")[1]: line.split()[2] for line in entries}
    check(actual == index["blobs"], "source manifest differs from pinned Git tree")
    return pin, actual


def adversarial(proposal):
    def validate(item):
        return (
            run(
                "cue",
                "vet",
                "-c",
                "./.admin/contracts/implementation/schema",
                "-d",
                "#Proposal",
                "json:",
                "-",
                input=json.dumps(item),
            ).returncode
            == 0
        )

    check(validate(proposal), "independent schema control failed")
    first, second = proposal["order"][:2]
    for label, update in [
        ("self dependency", {"needs": [second]}),
        ("unknown prerequisite", {"needs": ["missing"]}),
        ("duplicate issue", {"issue": proposal["main"]["issue"]}),
        ("shared path", {"owns": proposal["fragments"][first]["owns"]}),
        ("absent checks", {"ci": {"profile": "offline", "checks": []}}),
        (
            "unrecognized profile",
            {"ci": {"profile": "production", "checks": ["hello"]}},
        ),
    ]:
        sample = copy.deepcopy(proposal)
        sample["fragments"][second].update(update)
        check(not validate(sample), f"accepted {label}")


def verify(profiles):
    pin, blobs = inventory()
    check(
        {p.parent.name for p in HERE.glob("*/main.cue")} == TOPICS | {"schema"},
        "unexpected proposal set",
    )
    read("cue", "fmt", "--check", "--files", ".admin/contracts/implementation")
    read("cue", "vet", "-c", "./.admin/contracts/implementation/...")
    issues = set()
    owned = set()
    milestones = set()
    plans = {}
    if profiles:
        plans = json.loads(
            read("cue", "export", "./.admin/contracts/ci/profiles", "-e", "profiles")
        )
        check(set(plans) == TOPICS, "incomplete profile projection")
    for topic in sorted(TOPICS):
        path = HERE / topic
        package = "./" + str(path.relative_to(ROOT))
        data = json.loads(read("cue", "export", package))
        proposal = data["proposal"]
        requests = data["requests"]
        fragments = proposal["fragments"]
        units = {"main": proposal["main"], **fragments}
        check(
            proposal["topic"] == topic and proposal["baseline"] == pin,
            f"wrong context for {topic}",
        )
        check(
            proposal["umbrella"] == (4 if topic == "testing" else 1),
            f"wrong umbrella for {topic}",
        )
        number = proposal["milestone"]["number"]
        check(number not in milestones, "duplicate milestone")
        milestones.add(number)
        check(
            set(units) == set(requests) == {p.stem for p in path.glob("*.cue")},
            f"unit drift for {topic}",
        )
        check(
            len(proposal["order"]) == len(fragments)
            and set(proposal["order"]) == set(fragments),
            f"incorrect order for {topic}",
        )
        check(
            proposal["status"]
            == ("proposed-source" if topic in PROPOSED else "merged-source"),
            "incorrect status",
        )
        if profiles:
            check(set(plans[topic]) == set(units), f"plan drift for {topic}")
        sources = set()
        for key, unit in units.items():
            ref = f"{topic}/{key}"
            check(
                unit["issue"] not in issues and unit["issue"] not in {1, 4, 5},
                f"duplicate issue for {ref}",
            )
            issues.add(unit["issue"])
            src = unit["source"]
            sources.add(src)
            if key != "main":
                check(src in unit["owns"], f"unowned source for {ref}")
                for item in unit["owns"]:
                    check(
                        not Path(item).is_absolute()
                        and ".." not in Path(item).parts
                        and item == str(Path(item)),
                        f"invalid path in {ref}",
                    )
                    check(item not in owned, f"shared file {item}")
                    owned.add(item)
            request = requests[key]
            check(
                request == dict(unit["ci"], unit=key, topic=topic),
                f"request drift for {ref}",
            )
            if profiles:
                plan = plans[topic][key]
                check(
                    all(plan[k] == request[k] for k in ("topic", "unit", "profile")),
                    f"wrong profile for {ref}",
                )
                check(
                    plan["scope"] == ("proposal" if key == "main" else "fragment"),
                    f"wrong scope for {ref}",
                )
                check(
                    plan["decision"] == "hold" and plan["evidence"] == "pending",
                    f"unexpected result for {ref}",
                )
                check(
                    set(request["checks"])
                    | {"cue-vet", "projection-consistency", "ownership"}
                    <= set(plan["checks"]),
                    f"missing checks for {ref}",
                )
        if topic == "conformance":
            folder = ROOT / ".admin/contracts/conformance"
            actual = {
                p.relative_to(ROOT).as_posix()
                for p in folder.rglob("*")
                if p.is_file() and "__pycache__" not in p.parts
            }
            declared = {proposal["main"]["source"]} | {
                name for fragment in fragments.values() for name in fragment["owns"]
            }
            # Only the shared decoder and existing Python adapter live in
            # the desktop payload. The independently locked probe stays here.
            native = {
                "crates/signal-contract/src/lib.rs",
                "crates/signal-contract/src/decoder.rs",
                "crates/desktop-native/src/lib.rs",
            }
            probe = {
                f".admin/contracts/conformance/probe/{name}"
                for name in ("Cargo.toml", "Cargo.lock", "src/main.rs")
            }
            check(
                native | probe <= set(fragments["operations"]["owns"]),
                "unowned decoder or probe",
            )
            check(
                not (ROOT / "crates/desktop-native/src/bin/decoder_probe.rs").exists(),
                "probe still in extension package",
            )
            check(
                all((ROOT / p).is_file() for p in native | probe),
                "missing decoder or probe source",
            )
            actual.update(native)
            check(actual == declared, f"conformance path drift: {actual ^ declared}")
            if profiles:
                # Exercise the offline contract in the existing #22 CI job.
                print(read(sys.executable, "-IB", str(folder / "check.py")).strip())
        if topic not in PROPOSED:
            expected = {
                p
                for p in blobs
                if p.startswith(f".admin/contracts/{topic}/")
                and p.endswith(".cue")
                and "/examples/" not in p
            }
            check(sources == expected, f"incomplete authority coverage for {topic}")
        if topic == "architecture":
            adversarial(proposal)
    print(
        f"Verified {len(blobs)} pinned files, {len(TOPICS)} proposals, {len(issues) - len(TOPICS)} fragments, 6 negative cases and {len(issues)} CI requests."
    )
    if profiles:
        print("All projected profiles match their owners and await evidence.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", action="store_true")
    verify(parser.parse_args().profiles)
