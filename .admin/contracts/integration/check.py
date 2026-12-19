"""Project the public API and exercise synthetic promotion decisions."""
import json
from copy import deepcopy
import subprocess
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "template/scripts"))
from project import project, cue, require

project(ROOT, write="--write" in sys.argv)
cue("vet", "-c", "./...", cwd=ROOT)


digest = "sha256:" + "a" * 64
other = "sha256:" + "b" * 64
pin = "1" * 40
binding = dict(packageName="integration", symbol="#Evaluate", contractDigest=digest,
               artifactDigest=other, runId="fixture")
spans = [dict(binding=binding, check=name, traceId="a"*32, spanId=f"{i:016x}",
              startNs=1, endNs=2, status=1, passed=True)
         for i, name in enumerate(["routing", "ownership", "dependencies", "conformance"], 1)]
evidence = dict(target=binding, measured=dict(contractDigest=digest, artifactDigest=other),
                nowNs=3, spans=spans)
p = dict(layout="flat", topic="demo", root="contracts/demo", target="offline", fragments=[])
common = dict(revision=pin, reviewed=pin, approved=True, blockers=0)
r = dict(final=dict(**common, number=10, head="integration/demo", base="main", merge="squash"),
         tested=pin, runtimeVerified=False, evidence=evidence, fragments=[])
for i, name in enumerate(["control", "rust", "client"]):
    needs = [f["name"] for f in p["fragments"]]
    p["fragments"].append(dict(name=name, owns=[name+".txt"], needs=needs))
    r["fragments"].append(dict(**common, number=i+1, name=name, head="fragment/demo/"+name,
                               base="integration/demo", integrated=True, changed=[name+".txt"],
                               current=digest, verified=digest, dependencies=dict.fromkeys(needs,digest),
                               checksPassed=True, receipt=other))


def evaluate(spec, review, invalid=None):
    source = """@experiment(functions)
package integration
result: #Evaluate(%s,%s)
""" % (json.dumps(spec), json.dumps(review))
    proc = subprocess.run(["cue", "export", "main.cue", "cue:", "-", "-e", "result"],
                          cwd=ROOT, input=source, capture_output=True, text=True)
    if invalid:
        require(proc.returncode == 1 and invalid in proc.stderr, invalid + proc.stderr)
        return
    require(proc.returncode == 0, proc.stderr)
    return json.loads(proc.stdout)


require(evaluate(p,r)["decision"] == "eligible", "valid offline proposal blocked")
cases = [
    ("final.merge", "merge", "final-route"),
    ("tested", "2"*40, "stale-test"),
    ("final.blockers", 1, "review:10"),
    ("fragments.0.base", "main", "route:control"),
    ("fragments.0.changed", ["rust.txt"], "ownership:control:rust.txt"),
    ("fragments.0.current", other, "stale:client:control"),
    ("fragments.1.dependencies", {}, "missing:rust:control"),
    ("fragments.1.reviewed", "2"*40, "review:2"),
    ("fragments.1.number", 1, "duplicate-pr"),
    ("fragments.1.integrated", False, "pending:rust"),
    ("fragments", [], "fragment-inventory"),
    ("evidence.spans", [], "otel"),
    ("evidence.nowNs", 4000000000000, "otel"),
]
for path, value, reason in cases:
    review = deepcopy(r)
    obj = review
    *keys, field = path.split(".")
    for key in keys:
        obj = obj[int(key) if key.isdigit() else key]
    obj[field] = value
    result = evaluate(p, review)
    require(result["decision"] == "hold" and reason in result["reasons"], path)

runtime = dict(p, target="runtime")
require(evaluate(runtime,r)["reasons"] == ["runtime-pending"], "runtime qualification")
require(evaluate(runtime,dict(r,runtimeVerified=True))["decision"] == "eligible", "runtime")
for index, key, value, marker in [(0,"needs",["rust"],"dependenciesValid"),
                                  (2,"needs",["rust"],"dependenciesValid"),
                                  (0,"owns",["rust.txt"],"exclusive")]:
    spec = deepcopy(p)
    spec["fragments"][index][key] = value
    evaluate(spec, r, marker)
print("2 eligible, 14 held, 3 invalid plans")
