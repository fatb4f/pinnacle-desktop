# Pinnacle Desktop implementation index

This is the planning layer for [Host CI #18](https://github.com/fatb4f/pinnacle-desktop/issues/18). The [pinned main tree](https://github.com/fatb4f/pinnacle-desktop/tree/ccd29a23527e430a113458097d4b8ffff33e18b1/.admin/contracts) contains five contract packages. The CI authority is proposed separately. [The inventory](inventory.json) includes all 59 original files, including examples, tests, scripts and documentation.

| Authority | Pinned files | Umbrella | Proposal | Milestone | Fragment issues |
| --- | ---: | --- | --- | --- | --- |
| [architecture](architecture/main.cue) | 13 | [#1](https://github.com/fatb4f/pinnacle-desktop/issues/1) | [#2](https://github.com/fatb4f/pinnacle-desktop/issues/2) | [desktop-architecture](https://github.com/fatb4f/pinnacle-desktop/milestone/2) | [#24](https://github.com/fatb4f/pinnacle-desktop/issues/24), [#25](https://github.com/fatb4f/pinnacle-desktop/issues/25), [#26](https://github.com/fatb4f/pinnacle-desktop/issues/26), [#27](https://github.com/fatb4f/pinnacle-desktop/issues/27), [#28](https://github.com/fatb4f/pinnacle-desktop/issues/28), [#29](https://github.com/fatb4f/pinnacle-desktop/issues/29), [#30](https://github.com/fatb4f/pinnacle-desktop/issues/30), [#31](https://github.com/fatb4f/pinnacle-desktop/issues/31), [#32](https://github.com/fatb4f/pinnacle-desktop/issues/32), [#33](https://github.com/fatb4f/pinnacle-desktop/issues/33) |
| [template](template/main.cue) | 18 | [#1](https://github.com/fatb4f/pinnacle-desktop/issues/1) | [#19](https://github.com/fatb4f/pinnacle-desktop/issues/19) | [cue-template](https://github.com/fatb4f/pinnacle-desktop/milestone/3) | [#34](https://github.com/fatb4f/pinnacle-desktop/issues/34), [#35](https://github.com/fatb4f/pinnacle-desktop/issues/35), [#36](https://github.com/fatb4f/pinnacle-desktop/issues/36), [#37](https://github.com/fatb4f/pinnacle-desktop/issues/37), [#38](https://github.com/fatb4f/pinnacle-desktop/issues/38), [#39](https://github.com/fatb4f/pinnacle-desktop/issues/39) |
| [testing](testing/main.cue) | 17 | [#4](https://github.com/fatb4f/pinnacle-desktop/issues/4) | [#6](https://github.com/fatb4f/pinnacle-desktop/issues/6) | [otel-testing](https://github.com/fatb4f/pinnacle-desktop/milestone/4) | [#40](https://github.com/fatb4f/pinnacle-desktop/issues/40), [#41](https://github.com/fatb4f/pinnacle-desktop/issues/41), [#42](https://github.com/fatb4f/pinnacle-desktop/issues/42), [#43](https://github.com/fatb4f/pinnacle-desktop/issues/43), [#44](https://github.com/fatb4f/pinnacle-desktop/issues/44), [#45](https://github.com/fatb4f/pinnacle-desktop/issues/45), [#46](https://github.com/fatb4f/pinnacle-desktop/issues/46), [#47](https://github.com/fatb4f/pinnacle-desktop/issues/47), [#48](https://github.com/fatb4f/pinnacle-desktop/issues/48), [#49](https://github.com/fatb4f/pinnacle-desktop/issues/49), [#50](https://github.com/fatb4f/pinnacle-desktop/issues/50) |
| [tree](tree/main.cue) | 5 | [#1](https://github.com/fatb4f/pinnacle-desktop/issues/1) | [#20](https://github.com/fatb4f/pinnacle-desktop/issues/20) | [repository-tree](https://github.com/fatb4f/pinnacle-desktop/milestone/5) | [#51](https://github.com/fatb4f/pinnacle-desktop/issues/51) |
| [worktrees](worktrees/main.cue) | 6 | [#1](https://github.com/fatb4f/pinnacle-desktop/issues/1) | [#21](https://github.com/fatb4f/pinnacle-desktop/issues/21) | [worktree-lifecycle](https://github.com/fatb4f/pinnacle-desktop/milestone/6) | [#52](https://github.com/fatb4f/pinnacle-desktop/issues/52), [#53](https://github.com/fatb4f/pinnacle-desktop/issues/53) |
| [ci](ci/main.cue) | proposed | [#1](https://github.com/fatb4f/pinnacle-desktop/issues/1) | [#18](https://github.com/fatb4f/pinnacle-desktop/issues/18) | [desktop-ci](https://github.com/fatb4f/pinnacle-desktop/milestone/7) | [#22](https://github.com/fatb4f/pinnacle-desktop/issues/22), [#23](https://github.com/fatb4f/pinnacle-desktop/issues/23) |

## Reading a proposal

Each `main.cue` binds an umbrella, milestone, source pin, issue, combined checks and a valid implementation order. In the same directory, one CUE file per sub-issue supplies its own acceptance criteria, declared paths, prerequisites and CI checks. The order is a topological witness. Independent work can proceed in parallel once its own prerequisites are ready. Paths under `owns` identify source responsibilities for this proposal. The protocol shared by multiple adapters must be reviewed before their implementations.

Worktrees derives its lifecycle fragment from the existing package entry point and retains the separate instructions authority. Template examples remain fixtures. The proposals describe work and its verification obligations. The scope does not imply that outstanding changes have landed. In particular, [#7](https://github.com/fatb4f/pinnacle-desktop/pull/7), [#8](https://github.com/fatb4f/pinnacle-desktop/pull/8) and the [integration model](https://github.com/fatb4f/pinnacle-desktop/issues/9) remain separate. No issue creation is a review or a passing runtime observation.

The local #53 extension proposes ownership of the private plugin alongside the projected guidance. The pilot requires #52. Keep the draft #8 adapter on its own proposal and check both pinned interfaces. Validate all plugin paths and evidence before seeking approval. This declaration alone grants no new authority.

## Offline verification

From a checkout with the pinned commit available, use CUE v0.18.0 and Python 3.12 or newer.

```sh
python3 -IB .admin/contracts/implementation/verify.py
cue export ./.admin/contracts/implementation/architecture -e requests
```

The [schema](schema/main.cue) derives the request for each proposal and each fragment. The qualification fragment supplies the profile projection and gate. When it is present, run the additional checks.

```sh
python3 -IB .admin/contracts/implementation/verify.py --profiles
cue export ./.admin/contracts/ci/profiles -e profiles
```

One PR per active implementation fragment targets its integration branch. Keep the declaration stack intact on the planning branch and compose reviewed changes there. Hosted runtime verification, branch retirement and issue closure require independent evidence and authorization. Cached inputs cannot supply a qualification result.
