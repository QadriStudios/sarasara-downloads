"""Run with gh authenticated. Check a PR, or pass --promote to mark a tested draft ready."""
import argparse
import json
import subprocess
import time

from roadmap import REPO


def get(path):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}"]))


def current(number):
    pr = get(f"pulls/{number}")
    if (pr["state"] != "open" or pr["base"]["ref"] != "main"
            or pr["head"]["repo"]["full_name"] != REPO or pr["mergeable"] is not True
            or pr["base"]["sha"] != get("branches/main")["commit"]["sha"]):
        raise SystemExit("Need an open, mergeable internal PR targeting current main.")
    return pr["head"]["sha"], pr["base"]["sha"], pr["body"], pr["draft"]


def wait(number, promote):
    state = current(number)
    head, base, body, draft = state
    if draft and not promote:
        raise SystemExit("Use --promote to request review after checks pass.")
    previous = set()
    for _ in range(180):
        runs = get(f"actions/runs?event=pull_request&head_sha={head}&per_page=100")
        latest = {}
        for run in runs["workflow_runs"]:
            if any(p["number"] == number and p["base"]["sha"] == base for p in run["pull_requests"]):
                latest.setdefault(run["path"], run)
        ci = latest.get(".github/workflows/ci.yml")
        if ci and ci["id"] not in previous and all(r["status"] == "completed" for r in latest.values()):
            failures = [r["html_url"] for r in latest.values() if r["conclusion"] != "success"]
            if failures:
                raise SystemExit(f"Review non-green workflows: {failures}")
            jobs = get(f"actions/runs/{ci['id']}/jobs")["jobs"]
            if not any(j["name"] == "merge-gate" and j["conclusion"] == "success" for j in jobs):
                raise SystemExit("Missing successful merge-gate")
            if current(number) != (head, base, body, draft):
                raise SystemExit("PR changed. Refresh and review the new state.")
            if not draft:
                print(f"Checked {head} against {base}. Review the evidence before merging.")
                return
            subprocess.run(["gh", "pr", "ready", str(number), "--repo", REPO], check=True)
            draft = False
            previous.add(ci["id"])
        time.sleep(20)
    raise SystemExit("No current verdict. Inspect Actions.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", type=int)
    parser.add_argument("--promote", action="store_true")
    args = parser.parse_args()
    wait(args.number, args.promote)
