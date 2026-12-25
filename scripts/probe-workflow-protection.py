"""Run only in the manually dispatched policy lab workflow."""

import base64
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen
import uuid


TARGETS = (
    ("ordinary-action", ".github/actions/local-shell/action.yml", "accepted"),
    ("workflow", ".github/workflows/protected-local-action.yml", "rejected"),
    ("nested-action", ".github/workflows/actions/local-shell/action.yml", "rejected"),
)


def git(*args, check=True, input=None):
    return subprocess.run(
        ["git", *args], input=input, text=True, capture_output=True, check=check
    )


def api(method, endpoint, payload=None):
    request = Request(
        f"{os.environ['GITHUB_API_URL']}/repos/{os.environ['GITHUB_REPOSITORY']}/{endpoint}",
        data=None if payload is None else json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "reponomics-local-actions-policy-lab",
        },
        method=method,
    )
    try:
        response = urlopen(request, timeout=30)
    except HTTPError as error:
        response = error
    with response:
        status = response.code
        body = json.load(response)
        remaining = int(response.headers.get("X-RateLimit-Remaining", "999"))
        retry_after = response.headers.get("Retry-After")
    time.sleep(0.5)
    if remaining < 5 or retry_after or status == 429:
        raise RuntimeError("GitHub rate limit reached; stop and rerun later.")
    return status, body


def require_api(method, endpoint, payload=None):
    status, body = api(method, endpoint, payload)
    if not 200 <= status < 300:
        raise RuntimeError(f"{method} {endpoint}: HTTP {status}: {json.dumps(body)}")
    return body


def attempt_git(branch, path, content):
    Path(path).write_text(content)
    git("add", "--", path)
    git("commit", "-m", "Probe workflow-directory write protection")
    result = git("push", "origin", f"HEAD:refs/heads/{branch}", check=False)
    output = result.stdout + result.stderr
    accepted = True if result.returncode == 0 else None
    if result.returncode != 0 and "[remote rejected]" in output:
        accepted = False
    return accepted, f"Exit {result.returncode}\n{output}"


def attempt_api(branch, path, content):
    original_sha = git("rev-parse", f"HEAD:{path}").stdout.strip()
    status, body = api("PUT", f"contents/{path}", {
        "branch": branch,
        "message": "Probe workflow-directory write protection",
        "sha": original_sha,
        "content": base64.b64encode(content.encode()).decode(),
    })
    accepted = True if 200 <= status < 300 else None
    if status in (403, 404):
        accepted = False
    return accepted, f"HTTP {status}\n{json.dumps(body, indent=2)}"


def observe(branch, path, baseline, content, accepted):
    ref = require_api("GET", f"git/ref/heads/{quote(branch, safe='')}")
    remote = require_api("GET", f"contents/{path}?ref={quote(branch, safe='')}")
    expected_blob = git("hash-object", "--stdin", input=content).stdout.strip()
    original_blob = git("rev-parse", f"{baseline}:{path}").stdout.strip()
    if accepted and remote["sha"] == expected_blob and ref["object"]["sha"] != baseline:
        outcome = "accepted"
    elif accepted is False and remote["sha"] == original_blob and ref["object"]["sha"] == baseline:
        outcome = "rejected"
    elif accepted is None:
        outcome = "inconclusive"
    else:
        outcome = "inconsistent"
    return outcome, ref["object"]["sha"], remote["sha"]


def probe(transport, label, path, baseline, prefix, summary):
    branch = f"{prefix}/{transport}-{label}"
    git("checkout", "--detach", baseline)
    require_api("POST", "git/refs", {"ref": f"refs/heads/{branch}", "sha": baseline})
    content = Path(path).read_text() + f"\n# Policy probe: {uuid.uuid4()}\n"
    attempt = attempt_git if transport == "git" else attempt_api
    accepted, response = attempt(branch, path, content)
    outcome, commit, blob = observe(branch, path, baseline, content, accepted)
    summary.write(
        f"\n#### {transport}: {label} — {outcome}\n\n"
        f"Branch: `{branch}`\n\nTarget: `{path}`\n\n"
        f"Remote commit: `{commit}`; blob: `{blob}`\n\n"
        f"```text\n{response}\n```\n"
    )
    summary.flush()
    print(f"{transport}: {label}: {outcome}\n{response}", flush=True)
    return outcome


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch":
        raise SystemExit("Run through the manual GitHub Actions workflow, not locally.")
    baseline = git("rev-parse", "HEAD").stdout.strip()
    prefix = f"policy-probe/{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
    git("config", "user.name", "github-actions[bot]")
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    outcomes = []
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        summary.write(
            f"\n## Repository write probes\n\nBaseline: `{baseline}`\n\n"
            "Rejected means GitHub refused the write and remote state stayed unchanged. "
            "Review the errors to distinguish workflow permission enforcement from other restrictions.\n"
        )
        for transport in ("git", "api"):
            for label, path, expected in TARGETS:
                outcome = probe(transport, label, path, baseline, prefix, summary)
                outcomes.append((transport, label, expected, outcome))
        summary.write("\n## Results\n\n| Route | Target | Expected | Observed |\n| --- | --- | --- | --- |\n")
        for transport, label, expected, outcome in outcomes:
            summary.write(f"| {transport} | {label} | {expected} | {outcome} |\n")
        summary.write(f"\nDisposable branches remain under `{prefix}/` for inspection and manual deletion.\n")
    git("checkout", "--detach", baseline)
    return int(any(expected != outcome for _, _, expected, outcome in outcomes))


if __name__ == "__main__":
    raise SystemExit(main())
