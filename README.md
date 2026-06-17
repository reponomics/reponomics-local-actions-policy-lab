# reponomics-local-actions-policy-lab

This repository is an isolated GitHub Actions policy lab for testing active enforcement of full-SHA action pinning when workflows call local composite actions.

The test cases are intentionally small and dispatch-only. Run each workflow manually from the same branch after the target Actions policy is enabled, then record whether GitHub permits the workflow to run and where any enforcement error is reported.

## External action references

The pinned controls use these latest release tag targets, resolved when the test cases were created:

- `actions/checkout@v6.0.3`:
  `df4cb1c069e1874edd31b4311f1884172cec0e10`
- `actions/github-script@v9.0.0`:
  `3a2844b7e9c422d3c10d287c895573f7108da1b3`

The unpinned controls deliberately use `actions/github-script@v9.0.0` by tag.

## Test cases

### 01 test - Direct local action only

Workflow: `.github/workflows/direct-local-only.yml`

The workflow checks out the repository with a pinned `actions/checkout` ref and then calls a local composite action at `./.github/actions/local-shell`. The local action only runs a shell command and does not call any remote action.

This probes whether an active full-SHA policy restricts a direct local action reference where the `uses:` path starts with `./`.

### 02 control - Direct remote action by tag

Workflow: `.github/workflows/direct-remote-unpinned-control.yml`

The workflow checks out the repository with a pinned `actions/checkout` ref and then calls `actions/github-script@v9.0.0` directly by tag.

This probes active enforcement for a direct remote action reference that is not pinned to a full commit SHA.

### 03 control - Direct remote action by SHA

Workflow: `.github/workflows/direct-remote-sha-control.yml`

The workflow checks out the repository with a pinned `actions/checkout` ref and then calls `actions/github-script` directly by full commit SHA.

This probes the baseline behavior for a direct remote action reference that is pinned to a full commit SHA.

### 04 test - Local wrapper with remote action by tag

Workflow: `.github/workflows/local-wrapper-remote-unpinned.yml`

The workflow checks out the repository with a pinned `actions/checkout` ref and then calls a local composite action at `./.github/actions/wrapper-remote-unpinned`. The local composite action calls `actions/github-script@v9.0.0` by tag.

This probes whether active full-SHA policy enforcement applies to a remote action reference nested inside a local composite action.

### 05 control - Local wrapper with remote action by SHA

Workflow: `.github/workflows/local-wrapper-remote-sha.yml`

The workflow checks out the repository with a pinned `actions/checkout` ref and then calls a local composite action at `./.github/actions/wrapper-remote-sha`. The local composite action calls `actions/github-script` by full commit SHA.

This probes the baseline behavior for the proposed generated-template wrapper shape when the wrapper's nested remote action reference is pinned to a full commit SHA.
