# reponomics-local-actions-policy-lab

This repository is an isolated GitHub Actions policy lab for testing action pinning and write protection for local composite actions.

The test cases are intentionally small and dispatch-only. Run each workflow manually from the same branch after the target Actions policy is enabled, then record whether GitHub permits the workflow to run and where any enforcement error is reported.

## Context

GitHub's documentation [states](https://docs.github.com/en/enterprise-cloud@latest/admin/enforcing-policies/enforcing-policies-for-your-enterprise/enforcing-policies-for-github-actions-in-your-enterprise#allow-enterprise-and-select-non-enterprise-actions-and-reusable-workflows) that when it comes to Actions policies enforced by an enterprise (GHEC):

> Policies never restrict access to local actions on the runner filesystem (where the uses: path start with ./).

This leaves it slightly ambiguous to what extent Actions policies apply to local actions. (A similar statement regarding repositories under Free, Pro, or Team plans could not be found in the documentation.)

In particular:

**If repository settings require the use of full SHA-pinned actions, does this requirement cascade to local actions not defined in the workflow file itself?**

## External action references

The pinned controls use these latest release tag targets, resolved when the test cases were created:

- `actions/checkout@v6.0.3`:
  `df4cb1c069e1874edd31b4311f1884172cec0e10`
- `actions/github-script@v9.0.0`:
  `3a2844b7e9c422d3c10d287c895573f7108da1b3`

The unpinned controls deliberately use `actions/github-script@v9.0.0` by tag.

## Test cases

### 00-baseline: Direct local action only

Workflow: `.github/workflows/direct-local-only.yml`

The workflow checks out the repository with a pinned `actions/checkout` ref and then calls a local composite action at `./.github/actions/local-shell`. The local action only runs a shell command and does not call any remote action.

This probes whether an active full-SHA policy restricts a direct local action reference where the `uses:` path starts with `./`. Based on the documentation, we would not expect any restrictions on this case.

### 01-control: Direct remote action by tag

Workflow: `.github/workflows/direct-remote-unpinned-control.yml`

The workflow checks out the repository with a pinned `actions/checkout` ref and then calls `actions/github-script@v9.0.0` directly by tag.

This probes active enforcement for a direct remote action reference that is not pinned to a full commit SHA.

### 01-test: Local wrapper with remote action by tag

Workflow: `.github/workflows/local-wrapper-remote-unpinned.yml`

The workflow checks out the repository with a pinned `actions/checkout` ref and then calls a local composite action at `./.github/actions/wrapper-remote-unpinned`. The local composite action calls `actions/github-script@v9.0.0` by tag.

This probes whether active full-SHA policy enforcement applies to a remote action reference nested inside a local composite action.

### 02-control: Direct remote action by SHA

Workflow: `.github/workflows/direct-remote-sha-control.yml`

The workflow checks out the repository with a pinned `actions/checkout` ref and then calls `actions/github-script` directly by full commit SHA.

This probes the baseline behavior for a direct remote action reference that is pinned to a full commit SHA.

### 02-test: Local wrapper with remote action by SHA

Workflow: `.github/workflows/local-wrapper-remote-sha.yml`

The workflow checks out the repository with a pinned `actions/checkout` ref and then calls a local composite action at `./.github/actions/wrapper-remote-sha`. The local composite action calls `actions/github-script` by full commit SHA.

This probes the baseline behavior for the proposed generated-template wrapper shape when the wrapper's nested remote action reference is pinned to a full commit SHA.

## Results

The repository was tested with the following repository-level settings:

- Allow reponomics, and select non-reponomics, actions and reusable workflows
- Allow actions created by GitHub
- Require actions to be pinned to a full-length commit SHA

| case | outcome | status | interpretation |
| --- | --- | --- | --- |
| `00-baseline` | PASS | Success | The repository policy did not restrict the local action reference itself when the workflow used `uses: ./.github/actions/local-shell`. |
| `01-control` | FAIL | Startup failure | A direct remote action reference by tag was rejected before normal job execution, confirming active full-SHA enforcement for ordinary remote action references. |
| `01-test` | FAIL | Failure | The local composite action was allowed to run, but its nested remote action reference by tag was still subject to policy enforcement. |
| `02-control` | PASS | Success | A direct remote action reference pinned to a full commit SHA was accepted. |
| `02-test` | PASS | Success | A local composite wrapper that invokes a remote action pinned to a full commit SHA was accepted. |

Overall, the tested policy does not restrict access to local actions on the runner filesystem, but remote actions invoked from inside those local composite actions are still evaluated against the active GitHub Actions policy. In practical terms, `uses: ./...` is permitted as a local action reference, but any nested `steps[*].uses` entry that points at a remote action must independently satisfy the repository, organization, or enterprise policy. This is probably the expected outcome, given a natural reading of the documentation.

## Workflow-directory write protection

Workflow: [protected-local-action.yml](.github/workflows/protected-local-action.yml). **Status: Expected results [confirmed](https://github.com/reponomics/reponomics-local-actions-policy-lab/actions/runs/51744409796)**

This experiment asks whether moving a composite action beneath `.github/workflows/` makes it subject to GitHub's workflow-write restriction. It first executes `./.github/workflows/actions/local-shell`, then uses only `GITHUB_TOKEN`, with job-level `contents: write`, to attempt these changes through both Git push and the Contents API:

| Target | Expected result |
| --- | --- |
| `.github/actions/local-shell/action.yml` | Write succeeds: ordinary-write control |
| `.github/workflows/protected-local-action.yml` | Write rejected: workflow control |
| `.github/workflows/actions/local-shell/action.yml` | Write rejected: hypothesis under test |

Each attempt appends a unique comment on its own disposable branch, starting from the same checked-out commit. The runner checks the resulting remote commit and file blob, and records the response in the run summary. Writes never target `main`. The checkout step uses `actions/checkout@v7.0.1`, pinned to `3d3c42e5aac5ba805825da76410c181273ba90b1`.

Once the workflow is registered on the default branch, run **03-test: local action under workflow protection** manually, selecting the branch containing the fixtures. Check that the six `policy-probe/<run-id>-<attempt>/...` branches are not subject to branch or path rules that would confound the experiment. No additional secrets are needed.

A matching result requires successful nested execution, successful ordinary writes, and permission-related denials for both protected paths through both routes. A green run confirms the expected acceptance/rejection pattern; inspect the recorded errors before attributing rejection to workflow protection. Transport failures, server errors, and unexpected results fail the job. The disposable branches remain for inspection; delete them after recording the results.
