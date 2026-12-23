"""Check repository PRs and reconcile open issues. Python 3.9+, standard library."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import Request, urlopen

REPO = "QadriStudios/sarasara-downloads"
ROADMAP = "docs/ISSUES.md"
URL = f"https://github.com/{REPO}"
ROW = re.compile(r"\| \[#([1-9]\d*)\]\(" + re.escape(URL) +
                 r"/issues/\1\) \| (P[012]) \| ([^|]+) \|")
HUMAN = {"est: human", "needs-device", "area: legal", "tracker"}
MARKER = "<!-- delivery-roadmap-v1 -->"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def words(value):
    return " ".join(re.findall(r"\w+", value.casefold()))


def meaningful(value):
    return len(words(value)) >= 12 and not re.match(
        r"^(todo|tbd|placeholder|fixme|lorem ipsum|fill in)\b", words(value))


def parse(text):
    rows = {}
    for idx, line in enumerate(text.splitlines(), 1):
        if not line.lstrip().startswith("|") or line in (
                "| Issue | Priority | Next action or verified result |", "| --- | --- | --- |"):
            continue
        match = ROW.fullmatch(line)
        require(match, f"{ROADMAP}:{idx} expected a linked issue, P0/P1/P2 and outcome")
        number, priority, action = match.groups()
        key = int(number)
        require(key not in rows, f"Duplicate row for #{key}")
        require(meaningful(action), f"Describe the outcome or next action for #{key}")
        rows[key] = (priority, action)
    require(1 in rows, "Keep the backlog tracker in the register")
    return rows


def fields(body):
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S).strip()
    lines = body.splitlines()
    link = re.fullmatch(r"(Refs|Closes) #([1-9]\d*)", lines[0] if lines else "")
    require(link, "First line must be Refs #123 or Closes #123")
    require(not re.search(r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?\s*"
                          r"(?:#|https?://|\S+/\S+#)", "\n".join(lines[1:])),
            "Only the first line may close an issue")
    sections = re.split(r"(?m)^## (.+?)\s*$", "\n".join(lines[1:]))
    names = sections[1::2]
    require(len(names) == len(set(names)), "Duplicate PR heading")
    values = dict(zip(names, (part.strip() for part in sections[2::2])))
    for name in ("Summary", "Evidence", "Acceptance criteria", "Deferred checks"):
        require(name in values, f"Missing ## {name}")
        if name != "Deferred checks":
            require(meaningful(values[name]), f"Provide concrete {name}")
    require(re.search(r"(?im)^- \[x\] \S.{8,}", values["Acceptance criteria"]),
            "Check at least one acceptance criterion with evidence")
    deferred = values["Deferred checks"]
    done = deferred.lower() in ("none", "none.")
    require(done or meaningful(deferred), "Describe the handoff, or write None")
    closing = link[1] == "Closes"
    if closing:
        require(done and not re.search(r"(?m)^\s*[-*] \[ \]", body),
                "Use Refs for incomplete work")
    return int(link[2]), closing, done


def check(rows, old, body, lookup):
    key, closing, done = fields(body)
    require(not old.keys() - rows.keys(), "Do not delete existing roadmap rows")
    require(key in rows, f"Add a roadmap row for #{key}")
    require(key not in old or words(old[key][1]) != words(rows[key][1]),
            f"Update the outcome for #{key} in {ROADMAP}")
    # Avoid a full repository scan for every PR. The scheduled audit covers the rest.
    for number in (rows.keys() - old.keys() if old else set()) | {key}:
        issue = lookup(number)
        require("pull_request" not in issue and issue["number"] == number,
                f"#{number} must be a GitHub issue, not a PR")
        if number == key:
            require(issue["state"] == "open", f"#{key} is closed")
            labels = {label["name"] for label in issue["labels"]}
            if labels & HUMAN or key == 1:
                require(not closing and not done,
                        "Use Refs and name the outstanding human check or tracker follow-up")
    print(f"Roadmap and PR evidence checked for #{key}")


def api(path, data=None, method=None):
    request = Request(f"https://api.github.com/repos/{REPO}/{path}",
                      data=json.dumps(data).encode() if data else None, method=method,
                      headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                               "Content-Type": "application/json"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def pages(path):
    for page in range(1, 101):
        batch = api(f"{path}?per_page=100&page={page}")
        yield from batch
        if len(batch) < 100:
            return
    raise ValueError("Pagination limit reached")


def dashboard(rows, issues):
    # Do not render untrusted issue titles, bodies or labels into a bot comment.
    groups = {name: [] for name in ("Missing roadmap row", "P0", "P1", "P2")}
    for issue in issues:
        if "pull_request" in issue or issue["state"] != "open":
            continue
        number = int(issue["number"])
        groups[rows[number][0] if number in rows else "Missing roadmap row"].append(number)
    lines = [MARKER, "### Open issues by roadmap priority",
             f"[Roadmap]({URL}/blob/main/{ROADMAP}) · Updated from main and open issues."]
    for name, numbers in groups.items():
        links = " ".join(f"[#{n}]({URL}/issues/{n})" for n in sorted(numbers))
        lines.append(f"**{name} ({len(numbers)})**  \n{links or 'None'}")
    return "\n\n".join(lines), groups["Missing roadmap row"]


def reconcile(rows):
    report, missing = dashboard(rows, pages("issues"))
    previous = next((c for c in pages("issues/1/comments")
                     if c["user"]["login"] == "github-actions[bot]"
                     and c["body"].startswith(MARKER)), None)
    if previous is None:
        api("issues/1/comments", {"body": report})
    elif previous["body"] != report:
        api(f"issues/comments/{int(previous['id'])}", {"body": report}, "PATCH")
    require(not missing, f"Open issues without priority rows: {sorted(missing)}")


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--base")
    args.add_argument("--body", type=Path)
    args.add_argument("--sync", action="store_true")
    opts = args.parse_args()
    rows = parse(Path(ROADMAP).read_text())
    if opts.sync:
        require(os.getenv("GITHUB_REF") == "refs/heads/main" and
                os.getenv("GITHUB_EVENT_NAME") in {"issues", "schedule", "push", "workflow_dispatch"},
                "Dashboard writes are limited to main")
        reconcile(rows)
    elif opts.base or opts.body:
        require(opts.base and opts.body, "Supply both --base and --body")
        base = subprocess.check_output(["git", "rev-parse", "--verify", "--end-of-options",
                                        opts.base + "^{commit}"], text=True).strip()
        old = {}
        if subprocess.check_output(["git", "ls-tree", base, "--", ROADMAP]):
            old = parse(subprocess.check_output(["git", "show", f"{base}:{ROADMAP}"], text=True))
        check(rows, old, opts.body.read_text(), lambda n: api(f"issues/{n}"))
    else:
        print(f"Validated {len(rows)} roadmap entries")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Roadmap check failed: {exc}")
