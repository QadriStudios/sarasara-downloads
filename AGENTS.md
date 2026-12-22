# Agent instructions


## Agent delivery

1. Read the local project rules, [issue roadmap](docs/ISSUES.md), current issue and related PRs. Fetch main and isolate each task in a worktree. Agree on one owner for shared files. Avoid deployments, migrations, spending or external publication without owner approval.
2. Update the primary issue's outcome in docs/ISSUES.md. Keep other rows. Add regression tests and run applicable native checks. Keep secrets and private user data out of evidence.
3. Start the PR body with `Refs #123` for partial work or `Closes #123` for verified completion. Fill every template section. Use a checked acceptance item with evidence. List owner/device steps under Deferred checks or write None. Use Refs for human checks and the dashboard.
4. Run `python3 -m unittest discover -s .github/delivery` and `python3 .github/delivery/roadmap.py`. With an up-to-date branch, validate a saved PR body using `GH_TOKEN="$(gh auth token)" python3 .github/delivery/roadmap.py --base origin/main --body /tmp/pr.md`.
5. Open a draft. Run `python3 .github/delivery/ready.py 123 --promote` with its number to automate the handoff through GitHub CLI. Wait for merge-gate (documentation and roadmap) and every applicable project-specific check. Mark ready only on success. Wait again on the fresh run before reporting the tested SHA. Leave merging to the owner. Check the live main rules before relying on enforcement.
6. The Backlog workflow refreshes one GitHub Actions comment on #1 from main after issue and roadmap changes and daily. Add untracked issues to the register. Verify evidence in GitHub before closing issues.
7. This starter contains documentation only. Add project-specific build, lint and test jobs to merge-gate with the first application change.
