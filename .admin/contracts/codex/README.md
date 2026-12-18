# Proposed Codex worker contract

[Worker proposal #58](https://github.com/fatb4f/pinnacle-desktop/issues/58) owns this
interface. See the [issue and path declarations](../implementation/codex/main.cue).
The adversarial playbook in #66 remains deferred.

Import `example.org/desktop/.admin/contracts/codex` with the CUE functions
experiment. This proposal describes an offline cycle. The Host plugin pilot
retains its own target and local claim journal. Its receipts cannot qualify
this package or demonstrate cross-client exclusion.

## Handoff

Choose a Desktop, cloud, CLI or SDK client separately from the five execution
domains in [domains.cue](modules/domains.cue). Android can control only
`remote-host` and `remote-cloud`. A label supplies no execution evidence.

The pilot accepts the `cycle` command from the reviewed Host plugin and the
two pinned worktree adapter digests. Pass the previous result digest on
recovery and bind it to the new target. Check it against the private journal.
Pin the digest of the approved profile and the digest of the ordered
prerequisite manifest. Independently measure the active worker and profile
at execution. A change to either input requires a new evidence target.

Before dispatch, an independent coordinator pins [the handoff](modules/handoff.cue),
preserves the exact head under a recovery ref and derives `#Target(plan)`.
It must atomically reserve the repository's logical run and attempt in one
durable store shared by every client. Client, worker and controller changes
alter the payload digest but cannot create a second reservation. Keep the
claim after interruption. If completion is uncertain, stop and reconcile the
journal, external effects and recovery ref before allocating another attempt.
Never repeat an effect on timeout.

## Offline review

Call `#Evaluate(cycle)` with the original plan, independent readback, claim,
plugin and SDK observations and normalized [template spans](../template/README.md).
The implementer supplies the candidate. The verifier independently checks it
and owns the plugin, subagent and SDK observations. Review follows all four
verification checks, then the integrator assesses the combined tree. Assign
four distinct actors. Keep raw identities and telemetry private.

The gate requires seven successful checks exactly once within 300 seconds.
Each role must finish strictly before the next role starts. Tied timestamps
across role boundaries cannot establish the required order.
Invalid input or evaluation failure means hold. Even complete offline coverage
leaves promotion on hold and grants no dispatch, merge, deployment or cleanup.
The coordinator must authenticate observations, check Git pins and isolation,
supply the clock and enforce claim uniqueness. CUE checks their reported values.

Run from this directory with CUE v0.18.0 and Python 3.12.

```sh
python3.12 -IB check.py
cue export . -e contract.exports
```

The check verifies the template projection, validates the package and exercises
synthetic cycles. It starts no workers and contacts no services.
