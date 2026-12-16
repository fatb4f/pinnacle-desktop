# GitHub Issues lifecycle

Run from this directory with CUE v0.18.0 and the repository's cue.mod.
The function experiment is enabled per file. No token or live repository is
needed for qualification.

```sh
cue vet -c=false .
python3 test_workflow.py
cue vet -c . -d '#Input' testdata/native.json &&
  cue export . testdata/native.json -e '#Lifecycle(request)'
cue export . -e '#Umbrella("otel-exposed", "p2")'
```

Both JSON files are synthetic. Their issue numbers, evidence and priorities
are examples. Never apply them to GitHub. No workflow is installed here.

## Choose scope first

| Route | Parent label | What belongs here |
| --- | --- | --- |
| otel-native | `umbrella:otel` | Instrumentation, signal coverage, Collector behavior, retention and export. Example with a missing terminal geometry event in [native.json](testdata/native.json). |
| otel-exposed | `umbrella:otel-exposed` | A problem in a monitored application or desktop component. Example with a reported WezTerm stall in [exposed.json](testdata/exposed.json). |

Both parents are durable engineering containers. Generate desired state with
`#Umbrella(route, priority)` and look up its exact key across all issue states.
Only children can resolve or be suppressed. An accidentally closed parent
projects to reopen. Add future scopes to the registry in routing.cue.

Choose origin independently. Engineering intent requires one bounded objective,
authority and acceptance. Evidence requires admitted runs, evidence references,
an admission decision and a resolution policy. A service error by itself proves
neither the failure mechanism nor that an incident qualifies for admission.
If a symptom prompts new instrumentation, create separate records. Supply a
dependency such as `consumes` only when the owner asserts it. Window activity
alone cannot establish a terminal stall.

## Adapter contract

1. A custom gh command or Action treats a trigger as an invalidation signal.
   Read trusted desired state and policy from a pinned revision. Keep event
   payloads, issue bodies and PR content as data. Verify authority for
   admission, satisfaction, waiver and resolution before constructing input.
   Use sanitized references only. Keep raw logs, terminal data, credentials
   and private workspace bindings outside issue bodies and CI output.
2. In the target repository, use `#Project(request.desired)` for the key,
   expected parent key and managed fields. Enumerate open and closed issues
   across pages, excluding PRs. Match exactly one complete five-line marker
   block per managed issue. Never infer keys from labels, numbers or titles.
   Populate matches and parents with every exact match. Resolve actual native
   parent links to keys. Only use null for a verified absence of a parent.
   Mark complete false for ambiguous markers, unknown links, stale or partial
   reads, or incomplete evidence history. An observed issue includes its
   managed body, labels, run and evidence IDs, title, number, key and UI state.
   Preserve prose outside the managed section. Use empty arrays for absent IDs.
3. Wrap the two records in `{"request":{"desired":…,"observed":…}}` as in
   the fixtures. Validate with the vet command above, then export the function
   result using the same immutable JSON. Stop on either error. Never evaluate
   event data as CUE source. A blocked plan has action `no-op`, nonempty
   blockers and no write. A clean no-op has no blockers.
4. Serialize by repository and stable key. Recheck identity, parent and
   revision before writing. Discard stale plans. Apply only the returned
   title, managed body, UI state and label deltas. Attach the returned parent
   through the native sub-issue relation when missing. Resolve GitHub's
   numeric issue ID from its number for this operation. A conflicting parent
   blocks the plan. Preserve unrelated labels, comments and body content.
   Re-read after partial writes and retries. A converged replay yields no-op.

The action names are Factory's seven operations. A state transition takes
precedence over appended evidence, followed by other drift. The write includes
all required changes in either case. Evidence and runs must be cumulative.
Done and suppressed both project to closed. Engineering closure needs every
criterion satisfied or waived with a reason. Evidence closure requires an
explicit decision and reference under the admitting authority. Missing new
observations never resolve an issue. The CUE check validates structure and
consistency. The adapter must verify external facts and permissions.

## Sources and changes

- [Factory tracker](https://github.com/fatb4f/factory/blob/785e839d15019b56ba85b391d756aa2a458b865d/contracts/state/tracker.cue)
  and [operating procedure](https://github.com/fatb4f/factory/blob/785e839d15019b56ba85b391d756aa2a458b865d/.github/ISSUES/AGENTS.md)
  supply tracker.cue, projection.cue and lifecycle.cue. The port inlines the
  repository path constraint, restricts projected text to nonblank single
  lines and reserves marker prefixes. Only the two registered parent labels
  extend the managed namespace. The higher-order selector accepts a namespace
  predicate or a closure over the other label set. Order has no effect.
- [Workspace tracking](https://github.com/fatb4f/factory/blob/785e839d15019b56ba85b391d756aa2a458b865d/contracts/state/workspace-tracking.cue)
  supplies the optional engineering branch and private binding schemas in
  workspace.cue. The target is fatb4f/pinnacle-desktop. No Factory instance or
  private binding is copied.
- [Factory governance proposal](https://github.com/fatb4f/factory/tree/9f9fe9591f47958c1b4c1443a38a358f928a3ac5/github-governance/src/factory_github_governance/contracts)
  is separate from the main tracker. handoff.cue ports its reporting surfaces,
  five checks, advisory Codex receipt and handoff. The Host status context is
  distinct. Use `#BindHandoff(h, child, parent)` to check observed identity and
  `#Rollup` for fail, unverified, pass precedence. Reporting cannot authorize
  a closure, merge or ruleset change. Recheck evidence even on the same head.
