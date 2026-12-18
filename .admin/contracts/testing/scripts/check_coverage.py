"""Exercise #Measure with synthetic batches through the public package."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def export(expression, error=None):
    result = subprocess.run(["cue", "export", ".", "-e", expression], cwd=ROOT,
                            text=True, capture_output=True)
    if error:
        if result.returncode != 1 or error not in result.stderr or "panic:" in result.stderr:
            raise ValueError(f"Expected validation failure at {error}: {result.stderr}")
        return
    result.check_returncode()
    return json.loads(result.stdout)


def check():
    spec = export("testing.coverage")
    edges, ids = spec["transitions"], spec["invariants"]
    if len(set(edges)) != 13 or not ids or len(set(ids)) != len(ids):
        raise ValueError("Review coverage domains against #2 and #6")
    baseline = dict(scope="offline", activated=20, detected=19, healthy=100,
                    falsePositives=1, unauthorizedMutations=0, disclosures=0,
                    duplicateCandidates=0, transitions=edges, invariants=ids,
                    unreachableStates=[])

    def measure(error=None, **changes):
        return export(f"#Measure({json.dumps(baseline | changes)})", error)

    # Equality at each boundary, misses by one, and absent denominators.
    for changes, expected in [
        ({}, (0.95, 0.01, True, True, True)),
        (dict(scope="integration", detected=18, falsePositives=2), (0.9, 0.02, False, False, True)),
        (dict(scope="nested-session", activated=0, detected=0, healthy=0,
              falsePositives=0, transitions=[], invariants=[], unreachableStates=["ready"]),
         (None, None, None, None, False)),
    ]:
        report = measure(**changes)
        actual = (report["detectionRate"], report["falsePositiveRate"],
                  report["detectionMet"], report["falsePositiveLimitMet"],
                  report["hardRequirementsMet"])
        if actual != expected or report["samples"] != baseline | changes:
            raise ValueError(f"Unexpected coverage result {report}")
    for field in ("unauthorizedMutations", "disclosures", "duplicateCandidates",
                  "transitions", "invariants"):
        value = baseline[field]
        reduced = value[1:] if isinstance(value, list) else 1
        if measure(**{field: reduced})["hardRequirementsMet"]:
            raise ValueError(f"Missing requirement for {field}")
    measure("detected", detected=21)
    measure("falsePositives", falsePositives=101)
    measure("scope", scope="mixed")
    measure("invariants", invariants=ids + ids)
    measure("transitions", transitions=["unknown"])
    measure("_conflicts", unreachableStates=["ready"])


if __name__ == "__main__":
    check()
    print("Coverage boundaries, missing evidence, hard requirements and invalid inputs passed.")
