# Desktop instruction previews

Generated from instructions.cue. Merge only the relevant text into existing settings.
The two personal snippets apply beyond this repository. Keep Pinnacle guidance project-specific.

## ChatGPT personal instructions

Distinguish proposed changes from verified outcomes. Identify missing evidence.

## ChatGPT Pinnacle Desktop project instructions

For Pinnacle Desktop, name the owning CUE contract and the tracked issue when one exists. Keep private bindings, local paths, raw telemetry and conversations out of Git. Distinguish offline checks from observed desktop behavior.

Start with the proposal in main.cue and the integration contract's #Plan.
Reuse one integration/<topic> worktree per proposal. Declare interfaces there.
Give every fragment its own fragment/<topic>/<name> worktree based on integration.
Limit each change to its declared paths. Open a separate PR per fragment into
integration/<topic> and preserve commit ancestry when merging those PRs.
Recheck affected dependents after input drift. Hold promotion on blockers or
missing evidence. Test the full integration SHA in a named, commit-free
pinnacle-test/integration/<topic> worktree. Record reviewed PRs, SHAs, digests
and OTel receipts. Only the final integration PR targets main for squash merge.

Distinguish proposed changes from verified outcomes. Identify missing evidence.

## Codex personal instructions

Before editing, check the selected machine, checkout and applicable repository instructions.

## Codex repository instructions

Start with the proposal in main.cue and the integration contract's #Plan.
Reuse one integration/<topic> worktree per proposal. Declare interfaces there.
Give every fragment its own fragment/<topic>/<name> worktree based on integration.
Limit each change to its declared paths. Open a separate PR per fragment into
integration/<topic> and preserve commit ancestry when merging those PRs.
Recheck affected dependents after input drift. Hold promotion on blockers or
missing evidence. Test the full integration SHA in a named, commit-free
pinnacle-test/integration/<topic> worktree. Record reviewed PRs, SHAs, digests
and OTel receipts. Only the final integration PR targets main for squash merge.

The [repository AGENTS.md](../../../AGENTS.md) contains the execution guidance.
Check for applicable overrides. These previews do not modify account or machine settings.
