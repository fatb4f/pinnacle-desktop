# Pinnacle Desktop implementation index

This is the planning layer for [Host CI #18](https://github.com/fatb4f/pinnacle-desktop/issues/18). The [pinned main tree](https://github.com/fatb4f/pinnacle-desktop/tree/ccd29a23527e430a113458097d4b8ffff33e18b1/.admin/contracts) contains five contract packages. CI, multi-client workers and conformance have separate proposed authorities. [The inventory](inventory.json) includes all 59 original files, including examples, tests, scripts and documentation.

| Authority | Pinned files | Umbrella | Proposal | Milestone | Fragment issues |
| --- | ---: | --- | --- | --- | --- |
| [architecture](architecture/main.cue) | 13 | [#1](https://github.com/fatb4f/pinnacle-desktop/issues/1) | [#2](https://github.com/fatb4f/pinnacle-desktop/issues/2) | [desktop-architecture](https://github.com/fatb4f/pinnacle-desktop/milestone/2) | [#24](https://github.com/fatb4f/pinnacle-desktop/issues/24), [#25](https://github.com/fatb4f/pinnacle-desktop/issues/25), [#26](https://github.com/fatb4f/pinnacle-desktop/issues/26), [#27](https://github.com/fatb4f/pinnacle-desktop/issues/27), [#28](https://github.com/fatb4f/pinnacle-desktop/issues/28), [#29](https://github.com/fatb4f/pinnacle-desktop/issues/29), [#30](https://github.com/fatb4f/pinnacle-desktop/issues/30), [#31](https://github.com/fatb4f/pinnacle-desktop/issues/31), [#32](https://github.com/fatb4f/pinnacle-desktop/issues/32), [#33](https://github.com/fatb4f/pinnacle-desktop/issues/33) |
| [template](template/main.cue) | 18 | [#1](https://github.com/fatb4f/pinnacle-desktop/issues/1) | [#19](https://github.com/fatb4f/pinnacle-desktop/issues/19) | [cue-template](https://github.com/fatb4f/pinnacle-desktop/milestone/3) | [#34](https://github.com/fatb4f/pinnacle-desktop/issues/34), [#35](https://github.com/fatb4f/pinnacle-desktop/issues/35), [#36](https://github.com/fatb4f/pinnacle-desktop/issues/36), [#37](https://github.com/fatb4f/pinnacle-desktop/issues/37), [#38](https://github.com/fatb4f/pinnacle-desktop/issues/38), [#39](https://github.com/fatb4f/pinnacle-desktop/issues/39) |
| [testing](testing/main.cue) | 17 | [#4](https://github.com/fatb4f/pinnacle-desktop/issues/4) | [#6](https://github.com/fatb4f/pinnacle-desktop/issues/6) | [otel-testing](https://github.com/fatb4f/pinnacle-desktop/milestone/4) | [#40](https://github.com/fatb4f/pinnacle-desktop/issues/40), [#41](https://github.com/fatb4f/pinnacle-desktop/issues/41), [#42](https://github.com/fatb4f/pinnacle-desktop/issues/42), [#43](https://github.com/fatb4f/pinnacle-desktop/issues/43), [#44](https://github.com/fatb4f/pinnacle-desktop/issues/44), [#45](https://github.com/fatb4f/pinnacle-desktop/issues/45), [#46](https://github.com/fatb4f/pinnacle-desktop/issues/46), [#47](https://github.com/fatb4f/pinnacle-desktop/issues/47), [#48](https://github.com/fatb4f/pinnacle-desktop/issues/48), [#49](https://github.com/fatb4f/pinnacle-desktop/issues/49), [#50](https://github.com/fatb4f/pinnacle-desktop/issues/50) |
| [tree](tree/main.cue) | 5 | [#1](https://github.com/fatb4f/pinnacle-desktop/issues/1) | [#20](https://github.com/fatb4f/pinnacle-desktop/issues/20) | [repository-tree](https://github.com/fatb4f/pinnacle-desktop/milestone/5) | [#51](https://github.com/fatb4f/pinnacle-desktop/issues/51) |
| [worktrees](worktrees/main.cue) | 6 | [#1](https://github.com/fatb4f/pinnacle-desktop/issues/1) | [#21](https://github.com/fatb4f/pinnacle-desktop/issues/21) | [worktree-lifecycle](https://github.com/fatb4f/pinnacle-desktop/milestone/6) | [#52](https://github.com/fatb4f/pinnacle-desktop/issues/52), [#53](https://github.com/fatb4f/pinnacle-desktop/issues/53) |
| [ci](ci/main.cue) | proposed | [#1](https://github.com/fatb4f/pinnacle-desktop/issues/1) | [#18](https://github.com/fatb4f/pinnacle-desktop/issues/18) | [desktop-ci](https://github.com/fatb4f/pinnacle-desktop/milestone/7) | [#22](https://github.com/fatb4f/pinnacle-desktop/issues/22), [#23](https://github.com/fatb4f/pinnacle-desktop/issues/23) |
| [codex](codex/main.cue) | proposed | [#1](https://github.com/fatb4f/pinnacle-desktop/issues/1) | [#58](https://github.com/fatb4f/pinnacle-desktop/issues/58) | [codex-workers](https://github.com/fatb4f/pinnacle-desktop/milestone/8) | [#59](https://github.com/fatb4f/pinnacle-desktop/issues/59), [#60](https://github.com/fatb4f/pinnacle-desktop/issues/60), [#61](https://github.com/fatb4f/pinnacle-desktop/issues/61), [#62](https://github.com/fatb4f/pinnacle-desktop/issues/62), [#63](https://github.com/fatb4f/pinnacle-desktop/issues/63), [#64](https://github.com/fatb4f/pinnacle-desktop/issues/64), [#65](https://github.com/fatb4f/pinnacle-desktop/issues/65), [#66](https://github.com/fatb4f/pinnacle-desktop/issues/66) |
| [conformance](conformance/main.cue) | proposed | [#1](https://github.com/fatb4f/pinnacle-desktop/issues/1) | [#67](https://github.com/fatb4f/pinnacle-desktop/issues/67) | [pinnacle-conformance](https://github.com/fatb4f/pinnacle-desktop/milestone/9) | [#68](https://github.com/fatb4f/pinnacle-desktop/issues/68), [#69](https://github.com/fatb4f/pinnacle-desktop/issues/69), [#70](https://github.com/fatb4f/pinnacle-desktop/issues/70), [#71](https://github.com/fatb4f/pinnacle-desktop/issues/71), [#72](https://github.com/fatb4f/pinnacle-desktop/issues/72) |

## Reading a proposal

Each `main.cue` binds an umbrella, milestone, source pin, issue, combined checks and a valid implementation order. In the same directory, one CUE file per sub-issue supplies its own acceptance criteria, declared paths, prerequisites and CI checks. The order is a topological witness. Independent work can proceed in parallel once its own prerequisites are ready. Paths under `owns` identify source responsibilities for this proposal. The protocol shared by multiple adapters must be reviewed before their implementations.

Worktrees derives its lifecycle fragment from the existing package entry point and retains the separate instructions authority. Template examples remain fixtures. The proposals describe work and its verification obligations. The scope does not imply that outstanding changes have landed. In particular, [#7](https://github.com/fatb4f/pinnacle-desktop/pull/7), [#8](https://github.com/fatb4f/pinnacle-desktop/pull/8) and the [integration model](https://github.com/fatb4f/pinnacle-desktop/issues/9) remain separate. No issue creation is a review or a passing runtime observation.

The local #53 extension proposes ownership of the private plugin alongside the projected guidance. The pilot requires #52. Keep the draft #8 adapter on its own proposal and check both pinned interfaces. Validate all plugin paths and evidence before seeking approval. This declaration alone grants no new authority.

## Multi-client workers

The [worker proposal](codex/main.cue) owns the cross-client contract. It consumes #23’s environments, #52’s worktree lifecycle and #53’s plugin. Those implementations keep their existing owners. The declarations under `implementation/codex` reserve the future path for #66. The playbook, harness and qualification remain deferred.

The conversation association is a SHA-256 marker on the nine issues. The digest only establishes which thread was referenced. Keep the private thread ID, content and raw observations outside Git. The architecture umbrella stays outside the milestone.

Run `python3 -IB .admin/contracts/implementation/check_workers.py` with read access to GitHub for an independent check of the native hierarchy and prerequisites. To compare the original thread as well, pass `--current-thread` in that Codex conversation. Both modes are read-only.

## Decoder conformance

The [diagram and coverage review](../conformance/README.md) trace the five
contracts in #67 to their owners. The proposal adds six offline requests.
The [CI extension](../ci/profiles/conformance.cue) combines with the
projection in #55. Run the [read-only issue check](check_issues.py) with
`--topic conformance` to compare membership, labels, dependencies, issue
scope and conversation markers. Under `## Acceptance`, include one task per
declared check, for example “Verify `bound-verdict` in the offline profile
against the reviewed candidate.” The check set and sole `profile:` label
must agree with the implementation declaration. Other labels are allowed.
Supply `--revision <full-commit>` to require the exact inline links labelled
“Implementation declaration” and the code-formatted source path. Keep each
link on its own line or separate links with ` · `. The conformance offline
suite exercises both destinations and the assignment checks before live readback.

## Review and landing order

Fetch the actual base and head before each review. Test a locked checkout at that head and the proposed combined tree. Recheck after every upstream change. Preserve fragment ancestry with merge commits. A final integration squash into main requires a separate approval and fresh trusted evidence.

| Base | Sequence | Prerequisite for the next step |
| --- | --- | --- |
| `integration/desktop-ci` | #55, then #56 after its #57 dependency | Confirm all eight proposals and 53 pending requests with #67 included, then independently verify the exact asset inputs and build. |
| `fragment/desktop-ci/asset-cache` | #57 before #56 | Review the incremental tools change and its publication behavior. Requalify the expanded #56. |
| `integration/pilot-reconciliation` | #15 → #16 → #17 | Review each incremental diff against its landed predecessor. Reconcile hosted pins, observation authority and the new test inventory. Keep the synthetic issues intact. |
| `integration/contract-model` | #8 | Resolve the temporary qualification authority and aggregate review surface in #9. Verify worktree ownership and evidence. |
| `main` | Review #7 independently, then reassess #54 after #55 and #56 | Preserve controller safety and verify early completion and bounded tickets in #7. Requalify #54 against the resulting current main. |

The three integration branches have separate ownership. Carry the reviewed main into each and propagate its own integration changes to its children. A clean Git merge or a green layout check alone does not satisfy these gates.

## Offline verification

From a checkout with the pinned commit available, use CUE v0.18.0 and Python 3.12 or newer.

```sh
python3 -IB .admin/contracts/implementation/verify.py
cue export ./.admin/contracts/implementation/architecture -e requests
```

The [schema](schema/main.cue) derives the request for each proposal and each fragment. The qualification fragment supplies the profile projection and gate. When its `ci/profiles/main.cue` is present, run the additional checks.

```sh
python3 -IB .admin/contracts/implementation/verify.py --profiles
cue export ./.admin/contracts/ci/profiles -e profiles
```

One PR per active implementation fragment targets its integration branch. Keep the declaration stack intact on the planning branch and compose reviewed changes there. Hosted runtime verification, branch retirement and issue closure require independent evidence and authorization. Cached inputs cannot supply a qualification result.
