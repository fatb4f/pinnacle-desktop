# Repository tree

[main.cue](main.cue) owns the closed root. [layout.cue](layout.cue) defines
the contents of `src/`, `crates/` and `generated/`. Required fields use `!` so
that removing a manifest fails validation. The two Rust crates retain
independent lockfiles. Review a change to the schema before adding another
top-level entry, source family or crate. New files inside existing packages,
tests and docs can be added without changing the root.

## Check a change

Use Python 3.12 and CUE 0.18.0 from the project root. The regression suite
and staged check also require Git.

```sh
python3 -I .admin/contracts/tree/check.py
python3 -I .admin/contracts/tree/check.py --index
python3 -I .admin/contracts/tree/test_tree.py -v
```

The first command inspects the checkout, including hidden names, empty
directories and untracked files. It also works in an extracted source archive.
The second inspects Git's staged names and modes against the current CUE
contract. Stage related code and policy changes together. CI runs both
checks and the regression tests on pull requests and pushes to main.
The build checks the checkout before and after generation. A failure
returns a nonzero exit status and leaves the offending paths in place.

The adapter sends directory maps and file markers to `cue vet -c`. It does
not read application file contents or follow symbolic links. The worktree
skips Git metadata, the local virtual environment, Python caches and crate
build directories listed in `local`. The installed prefix may contain the
`bin/otelcol` symlink. Its target must be verified separately at installation.
The index rejects these local artifacts, symlinks, submodules and unmerged
entries. Layout checks do not verify file contents or authenticate a build.

## Refresh package checksums

From a reviewed, clean checkout after staging any new paths, regenerate the
desktop payload manifest if packaged files changed. The historical test log
under `docs/` records its original paths.

```sh
git ls-files -z -- README.md cue.mod pyproject.toml uv.lock crates docs generated scripts src tests \
  ':(exclude)docs/SHA256SUMS' | xargs -0 sha256sum > docs/SHA256SUMS
sha256sum -c docs/SHA256SUMS
```
