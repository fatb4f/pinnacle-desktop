# Contract-driven integration

Import the generated main.cue package. Export proposal for the workflow,
contract for the registry, and #Plan for a concrete topic. The example
describes this package. It does not assert that GitHub PRs exist.

Run here with CUE v0.18.0 and Python 3.12.

```sh
python3 -IB check.py
cue export . -e proposal
cue export ./examples -e plan
```

After changing the public registry, run `python3 -IB check.py --write`.
The shared template projector owns main.cue. Regenerate it on integration
after interface changes and requalify affected fragments.

## Workflow

1. Declare the topic, target and interfaces on one named integration worktree.
   Keep it alive through final review. Use the repository worktree adapter
   for the integration and pinned test trees. Lock active trees before main updates.
2. Create one named worktree per fragment from the integration branch once
   prerequisites land. Each fragment PR targets integration. Paths are exact
   repository-relative names. Include both sides of renames. The fragment
   owns its CUE file automatically. List supporting files in owns.
3. Supply fragments in dependency order. Include the full prerequisite
   closure in needs. Record the verified input digest for every prerequisite.
   On drift, recheck each affected consumer. A failed check or review returns
   the fragment to implementation. Retain the PR and re-review the new head.
4. Test the full integration SHA in a separate named test worktree without
   committing there. Require a reviewed final PR and squash into main only
   after #Evaluate returns eligible. Keep the review inputs and decision
   with the final PR. Prune only clean, inactive trees under repository rules.

## Evidence boundary

A trusted adapter must read the Git diff, PR approvals, merged ancestry,
blockers, commit pins and runtime results. Supply these facts to #Review in
plan order. current and verified identify the current and tested fragment
inputs. receipt identifies its archived check results. checksPassed must
come from validating that receipt for the reviewed revision. Bind the final
template evidence to the proposal digest and integrated artifact digest.
The adapter supplies the trusted clock, run ID and independently measured
digests. The template checks routing, ownership, dependencies and conformance
spans within one hour. Runtime targets additionally require runtimeVerified.

Treat invalid or incomplete CUE evaluation as a blocked promotion. The
contract evaluates supplied facts offline. It does not authenticate GitHub,
collect telemetry, install hooks, change branch protection or execute merges.
