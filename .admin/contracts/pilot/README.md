# Host pilot reconciliation · proposal 11

Offline qualification for the existing five-issue pilot. Keep the umbrella
outside the milestone. No new issues, conversation exports, production
enrollment, automatic promotion or live fault injection.

| Branch under fragment/pilot-reconciliation | Issue | Contract | Prerequisites |
| --- | --- | --- | --- |
| schema | 12 | modules/schema.cue | none |
| adapter | 13 | modules/adapter.cue | schema |
| verification | 14 | modules/verification.cue | schema, adapter |

The public entrypoint is main.cue. The function template places the
implementation files in modules/ under the same names as the planned paths.
The shared registry and forwarding entrypoint evolve in prerequisite order.
Each dependent head retains the prerequisite commits. Review the incremental
diff against the prerequisite head, land reviewed changes by merge commit
into integration/pilot-reconciliation in the order above, and requalify
after any prerequisite change. No fragment targets main.
