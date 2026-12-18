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

## Reproduce qualification

Use the CUE v0.18.0 release with the functions experiment, Python 3.12
and uv. Run from this directory at a clean candidate revision. The first
environment resolution can download packages. The tests have no GitHub
or desktop dependencies. They never construct a live write request.

```sh
cue version
cue vet -c ./...
cue export . -e contract.exports
python3.12 -IB project.py
work=$(mktemp -d)
uv run --no-project --python 3.12 --with pydantic==2.14.4 --with hypothesis==6.177.0 python -B qualification.py --save "$work/run"
uv run --no-project --python 3.12 --with pydantic==2.14.4 --with hypothesis==6.177.0 python -B qualification.py --verify "$work/run"
```

The projector vets modules before using the shared function template and
CUE OpenAPI definitions. Run `python3.12 -IB project.py --write` after
reviewing a registry or schema change. Commit the synchronized main.cue and
generated.py. The generated Reader and Executor protocols separate observation
from mutation. A missing convergence verifier blocks execution.

## Decisions and effects

1. Supply independent, private provenance pins. The pilot accepts one completed
   turn in the expected project, ordered user and assistant messages, and
   complete text components. The adapter hashes each ordered component list
   including type and boundaries. It separately hashes the ordered user text
   as the pilot intent. JSON is compact, sorted by object key and UTF-8 encoded.
   The caller supplies independent thread, project and message IDs, pagination
   receipts and match count. Each receipt has a cursor, next cursor and ordered
   message IDs. The first cursor and final next cursor must be empty. CUE checks
   the chain and exact message coverage. The observer must obtain the receipts
   from the native provider. Private inputs stay outside the repository.
2. GitHub.read inventories the repository and checks native IDs, counts, direct
   REST reads and both edge directions. GitHub.independent uses GraphQL and
   compares listing records with direct reads, checks relation summaries and
   rejects truncated connections, partial errors and unknown endpoints. The
   bounded observer holds above 100 items per repository connection. Lists
   are sorted without deduplication. The public pins include digests covering
   the entire body, including planned paths and provenance markers.
3. CUE validates discovery, trusted identity, both edge directions and explicit
   repair authority. A hold or pass always has an empty plan. An authorized
   repair can add only a missing edge. There is no issue creation, reassignment,
   deletion or conflict override. One process evaluates one pinned candidate.
   Only pure function results are memoized. Provider reads always run afresh.
4. Before each operation, rediscover both views and check the full request and
   plan. GitHubExecutor is the only writer. It has no command-line entrypoint.
   Its caller must be a trusted operator who supplies approved provenance
   and a separate grant. The API now takes an optional generated Grant
   instead of the old boolean flag. Omit it for read-only checks. A single
   grant binds the approved Provenance to an explicit list of permitted Edge
   additions. CUE holds the entire plan if the grant omits any missing edge,
   includes a duplicate or foreign edge, or refers to a different source.
   The operator provides the trusted grant separately from source ingestion.
   This offline pilot does not authenticate that operator. The synthetic
   helpers in controller.py and regressions.py are for tests only.
5. GitHub has no atomic transaction across this graph. A writer can still race
   the last read. Require fresh independent observations after every step.
   CheckProgress permits exactly the planned first change and the remaining
   suffix. On ambiguity or interruption, discard the plan, retain any durable
   effects and begin a new discovery. No blind retries or automatic rollback.
   A pass also requires VerifyConvergence against the independently read graph.

## Regression and evidence scope

The deterministic suite precedes the Hypothesis state machine. The wire tests
mock GitHub itself. The 45 general cases use normalized snapshots and paired
reads. ADV-01 covers incomplete discovery, ADV-02 partial writes, ADV-03
unexpected links, ADV-04 native identity substitution, ADV-05 inconsistent
directions and references, and ADV-06 source integrity. The independent edge
oracle exercises all nonempty subsets of the seven edges, with and without
the first successful reply, and each missing edge with an unexpected blocker
on each issue. Separate cases cover concurrent writes and unavailable readback.

| Deterministic population | Required outcome |
| --- | --- |
| 45 general faults and 35 combined faults | All 80 held before the first attempt |
| 3 positive controls | Pass with zero writes |
| 12 conversation faults, 3 provenance checks, 18 additional source violations | All 33 held, plus valid single-page and split-page controls |
| 9 authorization checks | Hold or interrupt without exceeding scope, then recover with a fresh grant |
| 3 additional incomplete observations | All held before an attempt |
| 127 missing sets and the same 127 with a lost first reply | 896 additions across both sweeps, 254 clean replays |
| 6 later reply losses | Stop at each durable prefix of length 2 through 7, rediscover and finish once |
| 3 concurrency and 2 independent readback faults | Reject stale plans and stop on uncertain postconditions |

The 896 additions count only the two exhaustive sweeps. The six later losses
and grant recovery have their own assertions. The 15 transport test methods
exercise wire responses in isolation. Running these same methods against the
previous verification head at `028d4ab` produced 25 failing assertions
including subtests. These probes measure malformed reads. They perform no live writes.

Each Hypothesis initialization generates a nonempty missing set, loses
the first response and keeps the resulting partial state for subsequent
rules. The generated report counts machine starts and executed steps,
including these initialization calls. These counts do not imply unique sequences or live GitHub trials.

The observer binds a fresh run and the Git revision before testing. The
contract manifest covers pilot and template CUE and the module declaration.
The artifact manifest covers the candidate revision, pilot code, shared
projector and promotion helpers, and repository Python dependency files.
The private bundle contains target.json, coverage.json, otlp.json and
receipt.json. The ten required spans start together. The concurrency span
also covers the subsequent state machine. The CUE MeasureChecks function
derives the ten outcomes from the typed coverage record. EvaluateQualification
rechecks those counts, the campaign interval and the template promotion gate.
An incomplete record cannot earn a pass by supplying successful spans.
The registry sets a one-hour freshness window. Replay remeasures the candidate
and checks the current clock. Exit 0 is provisional, 1 is hold and invalid
input or a failed test blocks qualification. No collector, authenticated
attestation, approval, hosted qualification or production promotion is implied.
