# CUE function module and promotion gate

One public package exposes function contracts, implementations and the evidence
needed to review a specific build. The template uses the repository's CUE
v0.18.0 module. It is independent of the installed desktop and its dispatch gate.

## Run from the repository root

```sh
cd .admin/contracts/template
cue vet -c ./...
cue export . -e contract.exports
cue export ./examples/consumer
python3 -B scripts/check.py
python3 -B scripts/promotion.py demo
```

The scripts use the Python standard library and the CUE CLI. The demo evaluates
the Python limiter against the CUE reference, records three local spans and
prints a receipt. No collector, network connection or desktop session is needed.

## Module conventions

| Python concept | CUE convention | Responsibility |
| --- | --- | --- |
| Package initializer | `main.cue` | Generated forwarding declarations |
| Module files | `modules/*.cue` | One implementation package with shared names and file-local imports |
| Public names and documentation | `modules/architecture.cue` | Record the owner, kind, signature and optional promotion policy |
| Callable type | `#StepFn` | Constrain admitted arguments and results |
| Private helper | `_step` | Package-hidden implementation |
| Public function | `#Step: #StepFn & _step` | Check the implementation against its signature |
| Introspection | `contract` | Data-only catalog with sorted exports and owner index |

The analogy applies to a package. CUE unifies declarations without execution
order. The filename `main.cue` is a project convention. Consumers import the
directory. The `modules` import path remains reachable. The catalog describes
functions and leaves their executable bodies in CUE.

```cue
@experiment(functions)

package consumer

import (
    model "example.org/desktop/.admin/contracts/template"
    "example.org/desktop/.admin/contracts/template/examples/limit"
)

let lookup = model.#Resolve(spec: limit.#Architecture, ...)
declaration: lookup(symbol: "#Step")
owner: limit.contract.owners["#Step"]
next: limit.#Step(level: 97, correction: 8)
```

The ellipsis leaves the symbol argument unbound. The example resolves the
function declaration, reports `step.cue` as owner and returns 100.

## Contract → implementation → OpenTelemetry evidence

1. **Declare.** `#Module` requires a registry, unique public names and a declared
   signature for each function. `#Build` derives the catalog. The owner of
   `#Step` specifies three checks and a 300-second window in
   [the limiter registry](examples/limit/modules/architecture.cue). These
   defaults apply only to this example. A function without a policy cannot
   qualify for promotion.
2. **Bind.** A trusted job pins a `#Binding` before collecting evidence. It
   identifies the package, function, contract digest, artifact digest and a
   fresh run ID. The example artifact is [step.py](examples/limit/step.py).
   The demo compares its output with the public CUE reference for nominal,
   lower saturation and upper saturation inputs.
3. **Observe.** Each comparison produces one OTLP JSON span. The adapter
   normalizes the batch to `#SpanEvidence`, recomputes both digests and supplies
   its own clock. No span can set the policy, clock or decision.
4. **Evaluate.** Call `model.#Gate(spec: limit.#Architecture, review: input)`
   with a `#Review`. The gate resolves the public signature and policy. It
   requires exactly one successful observation per check, matching bindings,
   unique trace/span pairs, ordered timestamps, and a start time within the
   window. The receipt retains the target, measured digests, normalized spans,
   evaluation time, raw batch digest, decision and reasons.

| Process exit | Meaning |
| --- | --- |
| 0 | `eligible` for this run and artifact |
| 1 | `hold` with reasons, including absent or stale observations |
| 2 | Invalid input or evaluation failure |

Only exit 0 permits the next review step. The evaluator performs no deployment,
dispatch, service activation or Git operation. Preserve the original target and
batch privately if a decision needs to be audited.

### Replay the example

```sh
work=$(mktemp -d)
python3 -B scripts/promotion.py demo --save "$work/run" > "$work/first.json"
python3 -B scripts/promotion.py verify "$work/run/target.json" "$work/run/otlp.json"
```

Verification uses the current time, so the same batch eventually expires.
Use `--package` for another trusted template package and `--artifact` for
the measured file. Verification reads the artifact as bytes. Only the demo
executes the bundled Python example.

### Evidence format and trust boundary

The adapter accepts a dedicated OTLP JSON trace export with
`resourceSpans[].scopeSpans[].spans[]`. Use the name `host.promotion.check`,
hexadecimal trace and span IDs, decimal string nanosecond timestamps, and
numeric status codes. This profile requires explicit OK (1) and a successful
comparison. An unset status cannot qualify. Supply these span attributes once.

| OTLP value | Attribute keys |
| --- | --- |
| stringValue | `host.packageName`, `host.symbol`, `host.contractDigest`, `host.artifactDigest`, `host.runId`, `host.check` |
| boolValue | `host.passed` |

The contract digest is SHA-256 over a compact, key-sorted JSON map of
repository-relative paths to `sha256:<lowercase hex>` byte digests. It includes
`cue.mod/module.cue` and all CUE files under the template. The artifact digest
covers one file. Package external dependencies into an immutable artifact and
extend the source manifest if adding imports outside this template.

The adapter checks consistency with trusted inputs. It cannot authenticate a
collector, prove that an observer ran the claimed code, or prevent reuse of an
entire trusted target during the freshness window. A release job must supply
its own pinned target and trusted observer, enforce run uniqueness and verify
the artifact immediately before use. For a production pipeline, authenticate
the evidence separately. The example exercises local OTLP JSON only.

## Extend and check

Use `examples/limit` as a starting package. Add a signature, a hidden body
and a public binding in a fragment. Register the symbols and policy in
`modules/architecture.cue`. Add the package directory to the target list in
`scripts/project.py` and the relevant checks to the observer.

```sh
cue fmt ./...
python3 -B scripts/project.py --write
python3 -B scripts/check.py
```

The generator emits the forwarding files and the root's Python `PublicName`
literal. Its source inventory check expects `cue fmt` layout, one top-level
field per declaration, one-line signatures and local hidden function literals.
It is a style check for trusted source. The suite includes catalog round trips,
42 limiter cases, malformed registries, drift mutations and promotion tests.

[Functions experiment](https://github.com/cue-lang/cue/releases/tag/v0.18.0)
· [OTLP](https://opentelemetry.io/docs/specs/otlp/)
· [Trace status](https://opentelemetry.io/docs/specs/otel/trace/api/#set-status)
