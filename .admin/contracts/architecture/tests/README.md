# Controller conformance for [issue #2](https://github.com/fatb4f/pinnacle-desktop/issues/2)

Run these checks from `.admin/contracts/architecture`. Use CUE v0.18.0 with
the functions experiment and Python 3.12. The first command needs only CUE
and the Python standard library. The adapter checks also use uv and Cargo.

```sh
python3.12 -B verify.py
python3.12 -B verify.py --adapters
```

If dependencies are missing, add `--fetch` to the second command to allow
uv and Cargo to populate their caches before testing. The runner uses the
repository's frozen uv environment in a temporary directory. It pins the
three direct Rust test dependencies, prints the temporary Cargo.lock digest
and runs Cargo tests offline with that lock. Transitive resolution can vary
between environments. This test crate is independent of the desktop build.

## Inspect the projections

```sh
cue vet -c .
cue export . -e evaluation
cue export . -e artifacts
cue export . -e 'artifacts["org.host.Desktop.xml"]' --out text
```

[The architecture package](../main.cue) owns the proposal. The public
`architecture` JSON can reproduce the six files without access to the
original CUE functions. The verifier reconstructs them from key-sorted
JSON, compares source and XML bytes, and checks JSON contents. Generated
test files stay in memory or in the temporary test directory.

| Projection | Check |
| --- | --- |
| [domain.rs](../rust.cue) | Serde and zvariant types, exhaustive focus mapping, synthetic admission and at most one attempt per accepted request |
| [desktop.py](../python.cue) | Strict Pydantic models, typed async requests, owner and ticket correlation, rejection of duplicate completions and ticket reuse |
| [org.host.Desktop.xml](../artifacts.cue) | Three methods and one completion signal parsed with dbus-fast |
| [reference.json](../verification.cue) | Independent expected mappings, admission and execution vectors, policy checks and live denial |
| [bindings.json](../artifacts.cue) | Ordered rows from all 29 inactive bindings. Only four focus IDs can pass synthetic admission. |
| [service-inputs.json](../artifacts.cue) | Inactive launch placeholder, user service ownership and bounded telemetry settings |

[Python](client.py) exercises in-memory calls, replies and signals with the
pinned dbus-fast codec. [Rust](controller.rs) compares the five nonempty
little-endian D-Bus bodies byte for byte and decodes them using generated
types. The client expects an authenticated unique owner and delivery of
completion signals after the receipt. It remembers used tickets for its
lifetime because the signal carries no epoch. Owner changes require a new
client. The harness never connects to a bus or attempts a focus change.

## Compare upstream descriptors

Supply unpacked source trees for the [0.2.4 release](https://github.com/pinnacle-comp/pinnacle/tree/c41cae17df9f2d7acb3f51d6309952ad45687cd1)
and the [audited main revision](https://github.com/pinnacle-comp/pinnacle/tree/12d0241ea6ef612d7e31596e4b2efb4c38565e83)
in that order.

```sh
python3.12 -B verify.py --adapters --sources "$RELEASE" "$AUDIT"
```

[The comparison](pins.py) checks workspace and Rust API versions, the
three vendored proto files, the 43 selected RPCs and the two distinct
descriptor digests in [pinnacle.cue](../pinnacle.cue). It checks the supplied
contents without authenticating Git history. Both expose pinnacle-api 0.2.0.
The audit includes an extra TagService.MoveToOutput RPC outside the selection.
The release descriptor remains authoritative for the existing profile.

These tests exercise the proposal offline. Live dispatch stays disabled.
Nested compositor recovery, verified lock observation, actual focus readback,
telemetry delivery and rollback remain open. The policy checks compare
synthetic candidates with the reference and current eligibility. Steel
execution limits, value conversion and reload rollback require a separate
qualification if a VM is selected.
