import unittest
from unittest.mock import patch

import roadmap as gate


BODY = """Closes #231

## Summary
Trace each change to its own issue.
## Evidence
python3 -m unittest discover -s scripts passed
## Acceptance criteria
- [x] Missing updates fail the PR check
## Deferred checks
None
"""


def issue(n):
    return {"number": n, "state": "open", "labels": []}


class TrackingTests(unittest.TestCase):
    def setUp(self):
        self.old = {231: ("P1", "Old issue action")}
        self.rows = {231: ("P1", "Validated the guard with regression tests")}

    def check(self, body=BODY, **details):
        gate.check(self.rows, self.old, body, lambda n: {**issue(n), **details})

    def test_valid_close(self):
        self.check()

    def test_missing_wrong_or_cosmetic_update(self):
        for rows in ({}, self.old, {231: ("P0", "OLD issue action!"), 7: ("P1", "New")},
                     {7: ("P1", "Only the unrelated issue changed")}):
            self.rows = rows
            with self.assertRaises(ValueError):
                self.check()

    def test_link_and_sections(self):
        for change in (BODY.replace("#231", "#"), BODY.replace("## Summary", "## Evidence"),
                       BODY.replace("Trace each change to its own issue.", "<!-- write here -->"),
                       BODY.replace("[x]", "[ ]"), BODY.replace("None", "TBD"),
                       BODY + "\nFixes #12", BODY.replace("None", "Try this on a phone")):
            with self.assertRaises(ValueError):
                self.check(change)

    def test_invalid_issue(self):
        for override in ({"state": "closed"}, {"pull_request": {}}, {"number": 7}):
            with self.assertRaises(ValueError):
                self.check(**override)

    def test_human_handoff(self):
        for label in gate.HUMAN:
            labels = [{"name": label}]
            with self.assertRaises(ValueError):
                self.check(labels=labels)
            refs = BODY.replace("Closes", "Refs")
            with self.assertRaises(ValueError):
                self.check(refs, labels=labels)
            self.check(refs.replace("None", "Owner verifies on a physical Duo"), labels=labels)

    def test_parse(self):
        table = "\n".join(f"| [#{n}]({gate.URL}/issues/{n}) | P1 | Run device testing |"
                          for n in [1, 152])
        self.assertEqual(set(gate.parse(table)), {1, 152})
        for invalid in (table.replace("P1", "P7"), table + "\n" + table,
                        table.replace("issues/1", "issues/99999"), table.replace("Run device testing", "TODO")):
            with self.assertRaises(ValueError):
                gate.parse(invalid)

    def test_dashboard(self):
        inputs = [issue(231), {**issue(9), "state": "closed"},
                  {**issue(10), "pull_request": {}}, {**issue(1), "title": "@everyone"}]
        report, missing = gate.dashboard(self.rows, inputs)
        self.assertEqual(missing, [1])
        self.assertIn("#231", report)
        self.assertNotIn("@everyone", report)

    @patch("roadmap.api")
    def test_only_update_bot_comment_on_change(self, api):
        bot = {"login": "github-actions[bot]"}
        fake = {"id": 1, "body": gate.MARKER, "user": {"login": "other"}}
        previous = {"id": 2, "body": gate.MARKER, "user": bot}
        with patch("roadmap.pages", side_effect=[[issue(231)], [fake, previous]]):
            gate.reconcile(self.rows)
        self.assertEqual(api.call_args.args[0], "issues/comments/2")
        previous["body"] = api.call_args.args[1]["body"]
        api.reset_mock()
        with patch("roadmap.pages", side_effect=[[issue(231)], [previous]]):
            gate.reconcile(self.rows)
        api.assert_not_called()

    @patch("roadmap.api")
    def test_missing_issue_reported_before_failure(self, api):
        with patch("roadmap.pages", side_effect=[[issue(1)], []]), self.assertRaises(ValueError):
            gate.reconcile(self.rows)
        self.assertEqual(api.call_args.args[0], "issues/1/comments")
