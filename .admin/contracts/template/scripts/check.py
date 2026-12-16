"""Offline integration checks. All source mutations run on disposable copies."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import get_args

from generated import PublicName
from project import ROOT, REPO, cue, project, require


def reject(args, diagnostic, *, data=None, cwd=ROOT):
    r = subprocess.run(args, cwd=cwd, text=True, capture_output=True,
                       input=json.dumps(data) if data is not None else None)
    require(r.returncode > 0 and diagnostic in r.stderr and "panic:" not in r.stderr,
            f"expected {diagnostic!r} from {args}, got {r.returncode}: {r.stderr}")


def export(package, expression):
    return json.loads(cue("export", package, "-e", expression))


def check():
    print(cue("version").splitlines()[0])
    cue("fmt", "--check", "--files", ".")
    cue("vet", "-c", "./...")
    for directory in (ROOT, ROOT / "examples/limit"):
        project(directory)
    catalog = export(".", "contract")
    require(tuple(catalog["exports"]) == get_args(PublicName), "Python projection drift")
    require(export(".", "#Build(#Architecture)") == catalog, "build mismatch")
    require(export(".", '#Resolve(#Architecture, "#Build")')["signature"] == "#BuildFn",
            "lookup mismatch")
    sample = export("./examples/consumer", "declaration")
    require(sample["signature"] == "#StepFn" and export("./examples/consumer", "next") == 100,
            "consumer mismatch")
    for pkg in (".", "./examples/limit"):
        cue("vet", "-c", ".", "-d", "#Contract", "json:", "-",
            source=json.dumps(export(pkg, "contract")))

    # One call to the CLI evaluates the direct product of two boundary grids.
    levels = [0, 1, 49, 50, 99, 100]
    corrections = [-101, -100, -1, 0, 1, 100, 101]
    grid = f"[for x in {levels} for d in {corrections} {{#Step(x,d)}}]"
    want = [min(100, max(0, x + d)) for x in levels for d in corrections]
    require(export("./examples/limit", grid) == want, "saturation mismatch")
    print(f"PASS  public API, generated projections, 2 round trips, {len(want)} control cases")

    bad = [
        ("duplicate", lambda m: m["model.cue"].append(m["build.cue"][0]), "UniqueItems"),
        ("wrong signature", lambda m: m["build.cue"][2].update(signature="#Contract"), "_functions"),
        ("missing signature", lambda m: m["build.cue"][2].pop("signature"), "signature"),
        ("traversal", lambda m: m.update({"../bad.cue": m.pop("model.cue")}), "field not allowed"),
        ("no registry", lambda m: m.pop("architecture.cue"), "architecture.cue"),
        ("missing root", lambda m: m["architecture.cue"].pop(), "_registry"),
        ("empty fragment", lambda m: m.update({"blank.cue": []}), "length"),
        ("private export", lambda m: m["model.cue"][0].update(name="_secret"), "name"),
        ("extra field", lambda m: m["model.cue"][0].update(unexpected=True), "field not allowed"),
        ("blank doc", lambda m: m["model.cue"][0].update(doc=" "), "doc"),
        ("no functions", lambda m: [m.pop(k) for k in list(m) if any(e["kind"] == "function" for e in m[k])], "MinItems"),
    ]
    for label, mutate, diagnostic in bad:
        spec = copy.deepcopy(catalog["module"])
        mutate(spec["modules"])
        reject(["cue", "vet", "-c", ".", "-d", "#Module", "json:", "-"],
               diagnostic, data=spec)

    for key, value in [("owners", {"#Build": "wrong.cue"}),
                       ("exports", list(reversed(catalog["exports"])))]:
        reject(["cue", "vet", "-c", ".", "-d", "#Contract", "json:", "-"],
               key, data={**catalog, key: value})

    calls = [
        (".", '#Resolve(#Architecture, "#Unknown")', "#Unknown"),
        ("./examples/limit", "#Step(-1, 0)", "out of bound"),
        ("./examples/limit", "#Step(101, 0)", "out of bound"),
        ("./examples/limit", "#Step(1, 0.5)", "int"),
    ]
    for package, expr, diagnostic in calls:
        reject(["cue", "export", package, "-e", expr], diagnostic)
    print(f"PASS  {len(bad)} invalid registries, 2 forged indexes, {len(calls)} invalid calls rejected")

    mutations = [
        ("modules/unknown.cue", "package modules\n", "fragment inventory differs"),
        ("modules/model.cue", "\n#Extra: int\n", "public names differ"),
        ("main.cue", "\n#Extra: int\n", "stale projection"),
        ("scripts/generated.py", "\n# stale\n", "stale projection"),
        ("examples/limit/modules/step.cue", None, "must bind its signature"),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        for i, (filename, extra, diagnostic) in enumerate(mutations):
            repo = Path(tmp) / str(i)
            dest = repo / ROOT.relative_to(REPO)
            shutil.copytree(REPO / "cue.mod", repo / "cue.mod")
            for folder in ("modules", "scripts", "examples"):
                shutil.copytree(ROOT / folder, dest / folder)
            shutil.copyfile(ROOT / "main.cue", dest / "main.cue")
            path = dest / filename
            if extra is None:
                path.write_text(path.read_text().replace("#StepFn & _step", "_step"))
            else:
                with path.open("a") as f:
                    f.write(extra)
            reject([sys.executable, "-B", "scripts/project.py"], diagnostic, cwd=dest)
        step = dest / "examples/limit/modules/step.cue"
        original = (ROOT / "examples/limit/modules/step.cue").read_text()
        # The call has a legal argument. Admission still rejects a narrower domain.
        step.write_text(original.replace("_step: func(level: #Level,", "_step: func(level: #Level & >0,"))
        reject(["cue", "export", "./examples/consumer"], "signature requires", cwd=dest)
        # A syntactically compatible body can still violate its result at call time.
        step.write_text(original.replace("list.Min([100,", "list.Min([200,"))
        reject(["cue", "export", "./examples/consumer"], "out of bound", cwd=dest)
    print(f"PASS  {len(mutations)} drift cases, narrower parameter and invalid result rejected")


if __name__ == "__main__":
    check()
    tests = subprocess.run([sys.executable, "-B", "scripts/test_promotion.py"],
                           cwd=ROOT, capture_output=True, text=True)
    require(tests.returncode == 0, tests.stderr)
    print("PASS  promotion suite including offline implementation checks and rejected evidence")
