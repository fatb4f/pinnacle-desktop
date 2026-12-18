"""Offline contract, independent fixtures and public projection checks."""

import argparse
import contextlib
import io
import json
import runpy
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEADER = """@experiment(functions)
package consumer
import cf "example.org/desktop/.admin/contracts/conformance"
"""
LIMIT = 4294967295


def require(ok, message):
    if not ok:
        raise ValueError(message)


def cue(*args, source=None, reject=False):
    proc = subprocess.run(
        ["cue", *args],
        check=False,
        text=True,
        input=source,
        capture_output=True,
        cwd=HERE,
    )
    if reject:
        require(
            proc.returncode == 1
            and any(
                s in proc.stderr
                for s in (
                    "conflicting values",
                    "out of bound",
                    "required field missing",
                    "field is required but not present",
                    "kind: incomplete value",
                    "window_id: incomplete value",
                    "field not allowed",
                )
            ),
            f"expected a constraint violation: {source} {proc.stderr}",
        )
        return
    require(proc.returncode == 0, proc.stderr)
    return proc.stdout


def event(value):
    return {"kind": "window.focused", "window_id": value}


def fixture():
    binding = {
        "head": "a" * 40,
        "base": "b" * 40,
        "tree": "c" * 40,
        "source": "d" * 40,
        "run": "test",
        "attempt": 1,
        "codec": "serde-json",
        **{
            key: "sha256:" + str(i) * 64
            for i, key in enumerate(
                ("descriptor", "artifact", "contract", "toolchain", "closure"), start=1
            )
        },
    }
    rows = []
    for role, value, decode, reason in [
        ("control", LIMIT, "accept", "none"),
        ("probe", LIMIT + 1, "reject", "integer-out-of-range"),
    ]:
        rows.append(
            {
                "binding": binding.copy(),
                "role": role,
                "at": 101,
                "input": json.dumps(event(value), separators=(",", ":")),
                "correlation": "read-" + role,
                "decode": decode,
                "reason": reason,
                "dispatches": 0,
                "instrumentation": "pass",
                "transport": "pass",
                "detector": "pass",
            }
        )
    return {
        "target": binding,
        "correlations": {"control": "read-control", "probe": "read-probe"},
        "start": 100,
        "now": 102,
        "observations": rows,
    }


def scenarios():
    # Expected results are handwritten independently of the CUE functions.
    cases = {}

    def add(name, behavior, overall=None):
        item = fixture()
        cases[name] = (item, behavior, overall or behavior)
        return item["observations"]

    add("matched", "pass")
    add("wrong_reason", "fail")[1]["reason"] = "other"
    add("reject_all", "fail")[0].update(decode="reject", reason="other")
    add("overflow_accepted", "fail")[1].update(decode="accept", reason="none")
    add("dispatch", "fail")[1]["dispatches"] = 1
    del add("missing_counter", "inconclusive")[1]["dispatches"]
    add("mixed_run", "inconclusive")[1]["binding"]["run"] = "elsewhere"
    a, b = add("swapped", "inconclusive")
    a["input"], b["input"] = b["input"], a["input"]
    p = add("effect_without_decode", "fail")[1]
    p["dispatches"] = 1
    for field in ("decode", "reason", "detector"):
        del p[field]

    add("reordered", "pass").reverse()
    del add("generic_error", "inconclusive")[1]["reason"]
    add("interrupted", "inconclusive").pop()
    isolated = add("interrupted_after_dispatch", "fail")
    isolated.pop()
    isolated[0]["dispatches"] = 1
    add("empty", "inconclusive").clear()
    add("foreign_id", "inconclusive")[0]["correlation"] = "read-another"
    add("ambiguous_id", "inconclusive")[1]["correlation"] = "read-control"
    cases["ambiguous_id"][0]["correlations"]["probe"] = "read-control"
    add("duplicate_role", "inconclusive")[1]["role"] = "control"
    add("duplicate_id", "inconclusive")[1]["correlation"] = "read-control"
    add("future", "inconclusive")[0]["at"] = 103
    add("before_start", "inconclusive")[1]["at"] = 99
    add("expired", "inconclusive")
    cases["expired"][0]["now"] = 402
    add("age_limit", "pass")
    cases["age_limit"][0]["now"] = 401
    add("wrong_field", "inconclusive")[1]["input"] = (
        '{"kind":"window.focused","windowId":4294967296}'
    )
    for key, value in fixture()["target"].items():
        if key == "run":
            continue
        row = add("different_" + key, "inconclusive")[1]
        row["dispatches"] = 1  # Misbound evidence cannot establish a fault.
        row["binding"][key] = {
            "attempt": 2,
            "codec": "protojson",
        }.get(key, "sha256:" + "e" * 64 if len(str(value)) > 40 else "e" * 40)
    for channel in ("instrumentation", "transport", "detector"):
        del add("missing_" + channel, "pass", "inconclusive")[1][channel]
        add("failed_" + channel, "pass", "fail")[1][channel] = "fail"
    return cases


def check_bindings(zeros):
    expected = {key: "0" * 40 for key in ("head", "base", "tree", "source")}
    for key in ("descriptor", "contract", "artifact", "toolchain", "closure"):
        expected[key] = "sha256:" + "0" * 64
    require(zeros == expected, "identity mutation inventory drift")
    changes = [zeros]
    for key, zero in zeros.items():
        changes.extend(({key: zero}, {key: None}, {key: "malformed"}))
    for change in changes:
        review = fixture()
        # Equality alone must never admit a shared placeholder.
        for binding in [
            review["target"],
            *(o["binding"] for o in review["observations"]),
        ]:
            for key, value in change.items():
                if value is None:
                    del binding[key]
                else:
                    binding[key] = value
        data = json.dumps(review)
        cue("vet", "-c", ".", "-d", "#Review", "json:", "-", source=data, reject=True)
        cue("export", "-", source=HEADER + f"v: cf.#Evaluate({data})", reject=True)
    return len(changes)


def check_events(events):
    require(
        set(events)
        == {"valid", "noKind", "noID", "badKind", "otherKind", "camelCase", "overflow"},
        "event inventory drift",
    )
    for name, payload in events.items():
        # The application also accepts window.created. This boundary is focus-only.
        for package, schema, accept in [
            ("../../../src/cue", "#Event", name in {"valid", "otherKind"}),
            (".", "#Event", name == "valid"),
            (".", "#AtLimit", name == "valid"),
        ]:
            cue(
                "vet",
                "-c",
                package,
                "-d",
                schema,
                "json:",
                "-",
                source=json.dumps(payload),
                reject=not accept,
            )


def issue_fixture(plan, verifier, revision):
    """Construct a complete graph locally without retaining provider payloads."""

    def connection(nodes):
        return {"nodes": nodes, "totalCount": len(nodes)}

    def ref(n):
        return {"number": n, "id": verifier["IDS"][n]}

    def labels(*names):
        return connection([{"name": name} for name in names])

    root, parent = plan["umbrella"], plan["main"]["issue"]
    units = {"main": plan["main"], **plan["fragments"]}
    deps = {
        v["issue"]: [units[k]["issue"] for k in v.get("needs", [])]
        for v in units.values()
    }
    rows = {}
    prefix = f"https://github.com/fatb4f/pinnacle-desktop/blob/{revision}/"
    for key, unit in units.items():
        n = unit["issue"]
        path = f"conformance/{key}.cue"
        kind = "proposal" if n == parent else "fragment"
        source = unit["source"]
        checks = "\n".join(
            f"- [ ] Verify `{name}` in the offline profile against the reviewed candidate."
            for name in unit["ci"]["checks"]
        )
        body = (
            f"<!-- pinnacle:contract:conformance:{key} -->\n"
            f"<!-- codex-thread-id-sha256: {'f' * 64} -->\n"
            f"{unit['obligation']}\n{source}\n"
            f"[Implementation declaration]({prefix}.admin/contracts/implementation/{path})\n"
            f"[`{source}`]({prefix}{source})\n"
            f"## Acceptance\n- [ ] {unit.get('reject', 'Review the proposal.')}\n{checks}"
        )
        rows[n] = dict(
            ref(n),
            title=f"{unit['title']} · {path}",
            body=body,
            labels=labels(
                "origin:conversation",
                "umbrella:architecture",
                f"kind:{kind}",
                "profile:offline",
            ),
            parent=ref(root if n == parent else parent),
            subIssues=connection(
                [ref(i) for i in deps if i != parent] if n == parent else []
            ),
            blockedBy=connection([ref(i) for i in deps[n]]),
            blocking=connection([ref(i) for i, needs in deps.items() if n in needs]),
        )
    return {
        "id": verifier["REPO"],
        "issue": dict(
            ref(root),
            milestone=None,
            subIssues=connection([ref(parent)]),
            labels=labels("kind:umbrella", "umbrella:architecture"),
        ),
        "milestone": dict(
            plan["milestone"],
            id=verifier["MILESTONES"]["conformance"],
            issues=connection(list(rows.values())),
        ),
    }, rows[72]


def check_issues(assignments, links):
    verifier = runpy.run_path(str(HERE.parent / "implementation/check_issues.py"))
    package = "../implementation/conformance"
    cue("vet", "-c", package)
    plan = json.loads(cue("export", package, "-e", "proposal"))
    revision = "a" * 40
    repo, issue = issue_fixture(plan, verifier, revision)
    original = issue["body"]
    labels = issue["labels"]

    def exercise(name, accept, errors):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                verifier["verify"](plan, repo, revision=revision)
        except ValueError as err:
            require(
                not accept and str(err) in {f"{e} drift #72" for e in errors},
                f"{name}: {err}",
            )
        else:
            require(accept, f"accepted {name}")

    require(
        set(assignments)
        == {
            "valid",
            "unrelated",
            "missing",
            "renamed",
            "additional",
            "spaced",
            "nested",
            "tabbed",
            "subheading",
            "duplicate",
            "wrongProfile",
            "noProfile",
            "missingLabel",
            "wrongLabel",
            "conflicting",
        },
        "assignment inventory drift",
    )
    for name, spec in assignments.items():
        nodes = [n for n in labels["nodes"] if not n["name"].startswith("profile:")]
        nodes.extend({"name": tag} for tag in spec["tags"])
        issue["labels"] = {"nodes": nodes, "totalCount": len(nodes)}
        issue["body"] = original.rsplit("\n", 1)[0] + "\n" + spec["body"]
        exercise(
            name, name in {"valid", "unrelated"}, ["assignment", "check", "profile"]
        )
    issue["labels"] = labels
    require(set(links) == {"source", "declaration"}, "destination inventory drift")
    for role, variants in links.items():
        require(
            set(variants)
            == {
                "exact",
                "suffix",
                "stale",
                "repository",
                "file",
                "query",
                "bare",
                "misleading",
                "duplicate",
                "conflict",
                "comment",
                "decoy",
                "fenced",
                "bullet",
                "nested",
                "tabbed",
                "interrupted",
            },
            f"{role} mutation inventory drift",
        )
        require(original.count(variants["exact"]) == 1, f"wrong control for {role}")
        for name, replacement in variants.items():
            issue["body"] = original.replace(variants["exact"], replacement)
            exercise(f"{role}/{name}", name == "exact", ["source link"])
    return len(assignments) + sum(map(len, links.values()))


def check(write, report):
    cue("vet", "-c", "./modules")
    project = runpy.run_path(str(HERE.parent / "template/scripts/project.py"))[
        "project"
    ]
    project(HERE, write=write)
    cue("vet", "-c", "./...")
    vectors = json.loads(cue("export", "./modules", "-e", "_counterexamples"))
    require(
        set(vectors) == {"zeros", "events", "assignments", "links"}, "unknown suite"
    )
    bindings = check_bindings(vectors["zeros"])
    check_events(vectors["events"])
    issues = check_issues(vectors["assignments"], vectors["links"])
    pair = json.loads(cue("export", ".", "-e", "pair"))
    for role, value in (("control", LIMIT), ("probe", LIMIT + 1)):
        require(pair[role] == event(value), role)
        require(json.loads(pair["inputs"][role]) == event(value), role)
    # Exercise the application's actual input contract independently.
    boundaries = [
        (-1, "reject"),
        (0, "accept"),
        (1, "accept"),
        (LIMIT - 1, "accept"),
        (LIMIT, "accept"),
        (LIMIT + 1, "reject"),
    ]
    for value, expected in boundaries:
        cue(
            "vet",
            "-c",
            "../../../src/cue",
            "-d",
            "#Event",
            "json:",
            "-",
            source=json.dumps(event(value)),
            reject=expected == "reject",
        )
        outcome = json.loads(
            cue("export", "-", source=HEADER + f"v: cf.#Expect({value})")
        )["v"]
        require(
            outcome["meaning"]["decode"] == expected and outcome["dispatches"] == 0,
            value,
        )
    cue(
        "vet",
        "-c",
        "../../../src/cue",
        "-d",
        "#Event",
        "json:",
        "-",
        source=json.dumps({"kind": "window.focused", "windowId": LIMIT}),
        reject=True,
    )
    invalid_controls = (
        event(0),
        event(1),
        event(LIMIT - 1),
        {"kind": "window.focused"},
        {},
    )
    for item in invalid_controls:
        cue(
            "export",
            "-",
            source=HEADER + f"v: cf.#OverflowOf({json.dumps(item)})",
            reject=True,
        )

    cases = scenarios()
    source = HEADER + "\n".join(
        f"{name}: cf.#Evaluate({json.dumps(review)})"
        for name, (review, _, _) in cases.items()
    )
    results = json.loads(cue("export", "-", source=source))
    require(results.keys() == cases.keys(), "incomplete results")
    for name, (_, behavior, overall) in cases.items():
        result = results[name]
        require(
            (result["behavior"], result["verdict"]) == (behavior, overall),
            (name, result),
        )
        require(result["promotion"] == "hold" and result["authorized"] is False, name)
        require(bool(result["violations"]) == (overall == "fail"), name)
        if overall == "inconclusive":
            require(result["gaps"], name)
        if name.startswith("failed_"):
            require(result[name.removeprefix("failed_")] == "fail", name)
    if report:
        print(json.dumps(results, sort_keys=True))
        return
    print(
        f"Verified {len(cases)} synthetic reviews, {len(boundaries) + 1} application boundaries and {len(invalid_controls)} rejected mutations."
    )
    print(
        f"Additional checks: {bindings} invalid bindings, {len(vectors['events'])} events across three schemas, {issues} offline issue cases."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate main.cue")
    parser.add_argument(
        "--report", action="store_true", help="print deterministic synthetic results"
    )
    args = parser.parse_args()
    check(args.write, args.report)
