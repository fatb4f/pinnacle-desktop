# Proposal and fragment CI profiles

The initial CI policy is advisory for [#18](https://github.com/fatb4f/pinnacle-desktop/issues/18) under [issue 9](https://github.com/fatb4f/pinnacle-desktop/issues/9).
Use CUE v0.18.0 and the repository's pinned module. The template projector generates
`main.cue` from the registry in `modules/architecture.cue`. After changing the
registry or fragment declarations, run `python3 -IB check.py --write` from here.
Check without writing with `python3 -IB check.py`.

## Request a plan

```sh
cue export . -e '#CIProfile({topic:"architecture", unit:"main", profile:"offline", checks:["source-reconstruction"]})'
cue export . -e '#CIProfile({topic:"architecture", unit:"control", profile:"nested", checks:["target-readback"]})'
```

These are illustrative requests. Resolve actual check names from trusted, reviewed
contract declarations. Use the same API for a proposal's `main` and for each
fragment. Independent checks stay scoped to each fragment. For `main`, include the
aggregate checks that exercise the combined on-disk candidate. A pending plan has
no execution evidence. A missing check implementation must leave the unit on hold.

| Profile | Required observations in addition to owner checks |
| --- | --- |
| offline | Full package validation, projection consistency and exclusive ownership |
| compositor | All offline checks, measured executable integrity and matched normalized protobuf descriptors |
| nested | All compositor checks, Winit backend readback, controlled window lifecycle and confirmed Collector drain |

Every proposal also requires `fragment-inventory` and `combined-conformance`.
The former must reconcile the full expected fragment set, independent fragment
verdicts, integrated revisions and unresolved obligations. The latter must verify
the resulting tree as a unit. A compositor build cannot confirm nested window
behavior. A hosted nested run cannot establish native hardware behavior.

## Evidence boundary

1. Before execution, a trusted runner creates a private `#Invocation`. It supplies
   a policy-derived request, PR head, destination base, actual tested Git tree,
   the digests of the complete imported policy, artifact and toolchain manifests,
   and numerical run ID and attempt. Recheck these values against the current
   candidate at decision time. Scope runs to this repository and its authorized
   workflow. Recompute the policy manifest over all relevant inputs.
2. Evaluate `#Bind` once to derive the template binding. The run ID in that
   binding is a SHA-256 over the fixed-order JSON array specified in
   `modules/evidence.cue`. It includes the sorted checks and profile. It binds
   data to an invocation but does not authenticate the observer.
3. Have the independent observer supply exactly one normalized
   `host.promotion.check` span per check. Follow the [template OTLP format](../template/README.md).
   Keep build diagnostics and window logs outside this evidence batch.
   The existing template demo measures its own files. Supply fresh, independent
   measurements of the actual candidate here. Raw runtime logs, bindings and
   conversation excerpts stay outside Git.
4. Given a trusted current invocation, current clock in Unix nanoseconds and
   authenticated observation, evaluate the normalized data using this package.
   The following example expects a private object with fields `current`,
   `observation`, and `nowNs`. The runner owns the first and last fields.

```sh
cue export . -l '"job"' json: - -e '#Evaluate(job.current, job.observation, job.nowNs)' < "$PRIVATE_INPUT"
```

Check the exported `decision` explicitly. A successful export can contain a hold.
Treat malformed input or any evaluation error as a failed check. The template
rejects missing, extra, failed, duplicate, future, stale and incorrectly bound
spans. The current freshness window is one hour. The adapter must also reject
replayed invocations, unauthenticated inputs and unresolved policy changes.
Neither a successful plan nor a scoped eligible verdict performs a merge,
branch deletion, ticket closure or deployment.

## Runtime checks

For nested execution, assert `BACKEND_WINDOW`, explicitly pass the child
compositor socket to the client, and establish all three subscriptions with a
distinct warm-up window. Exercise a measured window, independently read back
focus, and observe create, focus and destroy records for the same ID. Avoid
assuming transport order across separate streams. Wait for destroy delivery
before stopping the adapter. Flush and stop producers, stop the compositor,
then drain the Collector under a deadline. A timeout or truncated batch holds
qualification. The offline tests simulate spans and never launch a session.
