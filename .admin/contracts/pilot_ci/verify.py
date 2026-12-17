"""Independent evidence checks for proposal 11; the CLI never supplies trust.

Only a separately reviewed observer may call ``verify_otlp`` with authenticated
external context. Neither OTLP attributes nor a saved review can establish that
context. The default and command-line paths preserve HOLD. Even an independently
eligible hosted result leaves the pilot decision at HOLD.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import time
from typing import Any


HERE = Path(__file__).resolve().parent
MAX_BYTES = 4 * 1024 * 1024
MAX_SPANS = 128
MAX_AGE_NS = 3600 * 1_000_000_000
UINT64 = 2**64 - 1
REQUEST_FIELDS = {
    "repository", "pr", "baseRef", "base", "headRef", "head", "tree",
    "workflowRevision", "runId", "attempt", "mode",
}
DIGEST_FIELDS = {
    "contractDigest", "artifactDigest", "toolchainDigest", "harnessDigest",
}
BINDING_FIELDS = REQUEST_FIELDS | DIGEST_FIELDS | {"profile"}
TRUST_FIELDS = {
    "discoveryComplete", "approval", "harnessApproved", "observerAuthenticated",
    "replayFree", "identityCurrent", "workflowVerified", "isolated",
    "cancelled", "observerFailed",
}
OBSERVATION_FIELDS = {
    "binding", "check", "traceId", "spanId", "startNs", "endNs", "status", "passed",
}
DEFAULT_TRUST = {name: False for name in TRUST_FIELDS}


class EvidenceError(ValueError):
    """Malformed or unauthenticated evidence must hold, never pass by omission."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise EvidenceError(message)


def record(value: Any, fields: set[str], name: str) -> dict:
    require(type(value) is dict and set(value) == fields, f"{name}:field-set")
    return value


def integer(value: Any, name: str, *, minimum: int = 1, maximum: int = UINT64) -> int:
    require(type(value) is int and minimum <= value <= maximum, f"{name}:integer")
    return value


def matching(value: Any, expression: str, name: str) -> str:
    require(type(value) is str and re.fullmatch(expression, value) is not None,
            f"{name}:format")
    return value


def oid(value: Any, name: str) -> str:
    matching(value, r"[0-9a-f]{40}", name)
    require(set(value) != {"0"}, f"{name}:zero")
    return value


def digest(value: Any, name: str) -> str:
    matching(value, r"sha256:[0-9a-f]{64}", name)
    require(set(value[7:]) != {"0"}, f"{name}:zero")
    return value


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate-json-key:{key}")
        result[key] = value
    return result


def strict_json(raw: bytes | str) -> Any:
    """Do not accept already decoded candidate JSON: duplicate keys are evidence."""
    require(type(raw) in (bytes, str), "json:raw-bytes-required")
    require(len(raw) <= MAX_BYTES, "json:oversized")
    try:
        return json.loads(raw, object_pairs_hook=_unique_object,
                          parse_constant=lambda _: (_ for _ in ()).throw(
                              EvidenceError("json:nonfinite")))
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise EvidenceError("json:malformed") from exc


def load_profiles() -> dict:
    # This is the reviewed harness projection, never a candidate-provided path.
    result = strict_json((HERE / "profiles.json").read_bytes())
    require(type(result) is dict and set(result) == {"15", "16", "17"},
            "profiles:inventory")
    return result


def validate_binding(binding: Any) -> dict:
    record(binding, BINDING_FIELDS, "binding")
    for name in ("base", "head", "tree", "workflowRevision"):
        oid(binding[name], name)
    for name in DIGEST_FIELDS:
        digest(binding[name], name)
    for name in ("repository", "baseRef", "headRef", "profile"):
        require(type(binding[name]) is str and 0 < len(binding[name]) < 256,
                f"{name}:string")
    integer(binding["pr"], "pr")
    integer(binding["attempt"], "attempt")
    matching(binding["runId"], r"[A-Za-z0-9_-]{1,96}", "runId")
    require(binding["mode"] in ("local", "hosted", "synthetic"), "mode:enum")
    require(binding["profile"] in ("schema", "adapter", "verification"),
            "profile:enum")
    return binding


def select_profile(binding: dict) -> dict:
    validate_binding(binding)
    profiles = load_profiles()
    require(str(binding["pr"]) in profiles, "profile:unknown-pr")
    profile = profiles[str(binding["pr"])]
    for field, expected in (("repository", profile["repository"]),
                            ("baseRef", profile["baseRef"]),
                            ("base", profile["approvedBase"]),
                            ("headRef", profile["headRef"])):
        require(binding[field] == expected, f"identity:{field}")
    return profile


def validate_observation(observation: Any) -> dict:
    record(observation, OBSERVATION_FIELDS, "observation")
    validate_binding(observation["binding"])
    matching(observation["check"], r"[a-z][a-z0-9_.-]{0,63}", "check")
    for name, length in (("traceId", 32), ("spanId", 16)):
        value = matching(observation[name], rf"[0-9a-f]{{{length}}}", name)
        require(set(value) != {"0"}, f"{name}:zero")
    integer(observation["startNs"], "startNs")
    integer(observation["endNs"], "endNs")
    integer(observation["status"], "status", minimum=0, maximum=2)
    require(type(observation["passed"]) is bool, "passed:boolean")
    return observation


def validate_review(review: Any) -> dict:
    record(review, {"target", "observations", "nowNs", "trust", "measured"}, "review")
    validate_binding(review["target"])
    record(review["measured"], DIGEST_FIELDS, "measured")
    for name in DIGEST_FIELDS:
        digest(review["measured"][name], name)
    integer(review["nowNs"], "nowNs")
    record(review["trust"], TRUST_FIELDS, "trust")
    require(all(type(value) is bool for value in review["trust"].values()),
            "trust:boolean")
    observations = review["observations"]
    require(type(observations) is list and len(observations) <= MAX_SPANS,
            "observations:bounded-list")
    for observation in observations:
        validate_observation(observation)
    return select_profile(review["target"])


def evidence_check(review: dict) -> dict:
    """Independent consistency implementation; it cannot establish provenance."""
    try:
        profile = validate_review(review)
    except (EvidenceError, OSError) as exc:
        return {"consistent": False, "reasons": [f"invalid-review:{exc}"], "required": []}
    target, observations = review["target"], review["observations"]
    required = [item["name"] for item in profile["checks"]]
    counts = Counter(item["check"] for item in observations)
    identifiers = [(item["traceId"], item["spanId"]) for item in observations]
    reasons = []
    if target["profile"] != profile["name"]:
        reasons.append("profile-mismatch")
    for field in sorted(DIGEST_FIELDS):
        if target[field] != review["measured"][field]:
            reasons.append(f"measured-mismatch:{field}")
    reasons.extend(f"missing:{check}" for check in required if not counts[check])
    if any(count > 1 for count in counts.values()):
        reasons.append("duplicate-check")
    if len(identifiers) != len(set(identifiers)):
        reasons.append("duplicate-span")
    for observation in observations:
        check = observation["check"]
        if check not in required:
            reasons.append(f"unexpected:{check}")
        if observation["binding"] != target:
            reasons.append(f"wrong-binding:{check}")
        if observation["endNs"] < observation["startNs"] or observation["endNs"] > review["nowNs"]:
            reasons.append(f"invalid-time:{check}")
        if review["nowNs"] - observation["startNs"] > MAX_AGE_NS:
            reasons.append(f"stale:{check}")
        if observation["status"] != 1 or not observation["passed"]:
            reasons.append(f"failed:{check}")
    return {"consistent": not reasons, "reasons": reasons, "required": required}


def evaluate(review: dict, *, authenticated_external: bool = False) -> dict:
    """Compare independent facts; a JSON trust assertion cannot authenticate itself.

    ``authenticated_external`` is an adapter boundary for an independently
    commissioned observer. It is deliberately absent from the CLI and OTLP schema.
    Synthetic tests exercise this boundary, not a real observer enrollment.
    """
    evidence = evidence_check(review)
    reasons = list(evidence["reasons"])
    if reasons and reasons[0].startswith("invalid-review:"):
        return {"decision": "hold", "pilotDecision": "hold", "reasons": reasons,
                "required": evidence["required"]}
    profile = select_profile(review["target"])
    trust = review["trust"].copy()
    trust["observerAuthenticated"] &= authenticated_external is True
    if not profile["enabled"]:
        reasons.append("profile-pending")
    if review["target"]["mode"] != "hosted":
        reasons.append("hosted-execution-unverified")
    for field, reason in (
        ("discoveryComplete", "discovery-incomplete"),
        ("approval", "independent-approval-missing"),
        ("harnessApproved", "harness-approval-missing"),
        ("observerAuthenticated", "observer-trust-anchor-missing"),
        ("replayFree", "replay-not-excluded"),
        ("identityCurrent", "candidate-identity-unconfirmed"),
        ("workflowVerified", "workflow-provenance-unverified"),
        ("isolated", "candidate-isolation-unverified"),
    ):
        if not trust[field]:
            reasons.append(reason)
    if trust["cancelled"]:
        reasons.append("run-cancelled")
    if trust["observerFailed"]:
        reasons.append("observer-failed")
    return {"decision": "hold" if reasons else "eligible", "pilotDecision": "hold",
            "reasons": reasons, "required": evidence["required"]}


def _otlp_value(value: Any, kind: str) -> Any:
    record(value, {kind}, "attribute-value")
    item = value[kind]
    if kind == "intValue":
        matching(item, r"[1-9][0-9]{0,19}", "attribute-integer")
        return integer(int(item), "attribute-integer")
    if kind == "boolValue":
        require(type(item) is bool, "attribute:boolean")
    else:
        require(type(item) is str, "attribute:string")
    return item


def normalize_otlp(raw: bytes | str) -> list[dict]:
    """Parse the deliberately small OTLP profile without importing candidate code."""
    document = strict_json(raw)
    record(document, {"resourceSpans"}, "otlp")
    resources = document["resourceSpans"]
    require(type(resources) is list and len(resources) <= MAX_SPANS, "otlp:resources")
    observations = []
    for resource in resources:
        require(type(resource) is dict and set(resource) <= {"resource", "scopeSpans", "schemaUrl"}
                and "scopeSpans" in resource, "otlp:resource-fields")
        if "resource" in resource:
            require(resource["resource"] in ({}, {"attributes": []}), "otlp:resource-attributes")
        if "schemaUrl" in resource:
            require(resource["schemaUrl"] == "", "otlp:schema-url")
        scopes = resource["scopeSpans"]
        require(type(scopes) is list and len(scopes) <= MAX_SPANS, "otlp:scopes")
        for scope in scopes:
            require(type(scope) is dict and set(scope) <= {"scope", "spans", "schemaUrl"}
                    and "spans" in scope, "otlp:scope-fields")
            if "scope" in scope:
                require(scope["scope"] in ({}, {"name": "host.pilot_ci", "version": "1"}),
                        "otlp:scope-identity")
            if "schemaUrl" in scope:
                require(scope["schemaUrl"] == "", "otlp:schema-url")
            spans = scope["spans"]
            require(type(spans) is list and len(spans) + len(observations) <= MAX_SPANS,
                    "otlp:spans")
            for span in spans:
                record(span, {"name", "traceId", "spanId", "startTimeUnixNano", "endTimeUnixNano",
                              "status", "attributes"}, "otlp:span")
                require(span["name"] == "host.pilot_ci.check", "otlp:span-name")
                record(span["status"], {"code"}, "otlp:status")
                attrs = span["attributes"]
                require(type(attrs) is list and len(attrs) == len(BINDING_FIELDS) + 2,
                        "otlp:attribute-count")
                values = {}
                for attr in attrs:
                    record(attr, {"key", "value"}, "otlp:attribute")
                    key = attr["key"]
                    require(type(key) is str and key.startswith("host."), "otlp:attribute-key")
                    name = key.removeprefix("host.")
                    require(name not in values, f"otlp:duplicate-attribute:{name}")
                    require(name in BINDING_FIELDS | {"check", "passed"}, "otlp:unknown-attribute")
                    kind = "intValue" if name in ("pr", "attempt") else (
                        "boolValue" if name == "passed" else "stringValue")
                    values[name] = _otlp_value(attr["value"], kind)
                require(set(values) == BINDING_FIELDS | {"check", "passed"}, "otlp:attribute-set")
                times = {}
                for source, destination in (("startTimeUnixNano", "startNs"), ("endTimeUnixNano", "endNs")):
                    value = matching(span[source], r"[1-9][0-9]{0,19}", source)
                    times[destination] = integer(int(value), destination)
                observation = {"binding": {name: values[name] for name in BINDING_FIELDS},
                               "check": values["check"], "passed": values["passed"],
                               "traceId": span["traceId"], "spanId": span["spanId"],
                               "status": span["status"]["code"], **times}
                observations.append(validate_observation(observation))
    return observations


class ReplayLedger:
    """Caller-owned, atomic run/span consumption. Store outside every checkout.

    An externally authenticated observer must own this private directory. Merely
    creating a ledger does not authenticate an observer or confer approval.
    """

    def __init__(self, path: Path):
        path = Path(path).absolute()
        require(not path.is_symlink(), "ledger:symlink")
        require(path.parent.is_dir(), "ledger:parent-missing")
        for parent in [path.parent, *path.parent.parents]:
            require(not parent.is_symlink(), "ledger:parent-symlink")
            require(not (parent / ".git").exists(), "ledger:inside-checkout")
        info = path.parent.stat()
        require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) & 0o077 == 0,
                "ledger:private-owner-required")
        descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            info = os.fstat(descriptor)
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                    and stat.S_IMODE(info.st_mode) & 0o077 == 0, "ledger:unsafe-file")
        finally:
            os.close(descriptor)
        self.path = path
        with sqlite3.connect(self.path, timeout=10) as db:
            db.execute("CREATE TABLE IF NOT EXISTS consumed (identity TEXT PRIMARY KEY, time_ns TEXT NOT NULL)")

    @staticmethod
    def keys(binding: dict, observations: list[dict]) -> list[str]:
        run = {name: binding[name] for name in ("repository", "workflowRevision", "runId", "attempt")}
        run_key = "run:" + hashlib.sha256(json.dumps(run, sort_keys=True).encode()).hexdigest()
        spans = ["span:" + hashlib.sha256(
            f"{binding['repository']}:{item['traceId']}:{item['spanId']}".encode()).hexdigest()
            for item in observations]
        return [run_key, *spans]

    def available(self, binding: dict, observations: list[dict]) -> bool:
        keys = self.keys(binding, observations)
        with sqlite3.connect(self.path, timeout=10) as db:
            return all(db.execute("SELECT 1 FROM consumed WHERE identity = ?", (key,)).fetchone() is None
                       for key in keys)

    def consume(self, binding: dict, observations: list[dict], now_ns: int) -> bool:
        """Return false if another observer already claimed any part of this run."""
        with sqlite3.connect(self.path, timeout=10) as db:
            try:
                db.execute("BEGIN IMMEDIATE")
                db.executemany("INSERT INTO consumed VALUES (?, ?)",
                               [(key, str(now_ns)) for key in self.keys(binding, observations)])
                db.commit()
                return True
            except sqlite3.IntegrityError:
                db.rollback()
                return False


def verify_otlp(target: dict, raw: bytes | str, measured: dict, now_ns: int | None = None,
                trust: dict | None = None, *, authenticated_external: bool = False,
                ledger: ReplayLedger | None = None) -> dict:
    """Default HOLD; trusted callers supply a current clock and independent facts."""
    clock = time.time_ns() if now_ns is None else now_ns
    try:
        observations = normalize_otlp(raw)
    except (EvidenceError, OSError) as exc:
        return {"decision": "hold", "pilotDecision": "hold", "required": [],
                "reasons": [f"invalid-otlp:{exc}"]}
    context = DEFAULT_TRUST.copy() if trust is None else trust.copy()
    review = {"target": target, "observations": observations, "measured": measured,
              "nowNs": clock, "trust": context}
    try:
        validate_review(review)
        if authenticated_external and ledger is not None:
            context["replayFree"] &= ledger.available(target, observations)
        elif authenticated_external:
            context["replayFree"] = False
        result = evaluate(review, authenticated_external=authenticated_external)
        if authenticated_external and ledger is None:
            result["reasons"].append("replay-ledger-missing")
        if result["decision"] == "eligible" and not ledger.consume(target, observations, clock):
            context["replayFree"] = False
            result = evaluate(review, authenticated_external=authenticated_external)
        return result
    except (EvidenceError, OSError, sqlite3.Error) as exc:
        return {"decision": "hold", "pilotDecision": "hold", "required": [],
                "reasons": [f"observer-failed:{exc}"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="Independently prepared target binding")
    parser.add_argument("otlp", type=Path, help="Untrusted OTLP export")
    parser.add_argument("measured", type=Path, help="Independent current digest measurements")
    args = parser.parse_args()
    try:
        result = verify_otlp(strict_json(args.target.read_bytes()), args.otlp.read_bytes(),
                             strict_json(args.measured.read_bytes()))
    except (EvidenceError, OSError) as exc:
        result = {"decision": "hold", "pilotDecision": "hold", "required": [],
                  "reasons": [f"observer-failed:{exc}"]}
    print(json.dumps(result, sort_keys=True))
    return 0 if result["decision"] == "eligible" else 1


if __name__ == "__main__":
    raise SystemExit(main())
