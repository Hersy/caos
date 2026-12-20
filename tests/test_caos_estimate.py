"""Seam: `caos estimate` as a subprocess against the stub gh (see test_caos_pending)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_pending import Env, data, issue  # noqa: E402

LINE = "<!-- estimate -->**Estimate:** %s. %s"


class Estimate(unittest.TestCase):
    def go(self, *args, issues=None, d=None, remote="https://github.com/me/proj.git"):
        e = Env(self, d or data(*(issues or [issue(1, "t", body="intro\n\ntail")])), remote)
        return e, e.run("estimate", *args)

    def body(self, e, repo="me/proj", n=1):
        import json
        return [i for i in json.load(open(e.data))["repos"][repo]["issues"] if i["number"] == n][0].get("body", "")

    def test_writes_line_rest_unchanged(self):
        e, p = self.go("1", "3", "because")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.body(e), "intro\n\ntail\n\n" + LINE % (3, "because"))

    def test_empty_body(self):
        e, p = self.go("1", "2", "r", issues=[issue(1, "t", body="")])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.body(e), LINE % (2, "r"))

    def test_replaces_existing_in_place(self):
        b = "top\n" + LINE % (8, "old") + "\nbottom"
        e, p = self.go("1", "5", "new", issues=[issue(1, "t", body=b)])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.body(e), "top\n" + LINE % (5, "new") + "\nbottom")

    def test_ref_forms(self):
        for ref in ("#1", "1"):
            e, p = self.go(ref, "1", "r")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn(LINE % (1, "r"), self.body(e))
        d = data(issue(1, "t", body=""), repo="me/other")
        e, p = self.go("other#1", "1", "r", d=d)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(LINE % (1, "r"), self.body(e, "me/other"))
        d = data(issue(1, "t", body=""), repo="acme/x")
        e, p = self.go("acme/x#1", "1", "r", d=d)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(LINE % (1, "r"), self.body(e, "acme/x"))

    def refuses(self, msg, *args, **kw):
        e, p = self.go(*args, **kw)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn(msg, p.stderr)
        self.assertFalse([c for c in e.calls() if "PATCH" in c])

    def test_refuses_bad_value(self):
        for v in ("4", "0", "13", "x"):
            self.refuses("1, 2, 3, 5 or 8", "1", v, "r")

    def test_refuses_empty_rationale(self):
        self.refuses("rationale", "1", "3", "  ")

    def test_refuses_sub_issues(self):
        self.refuses("sub-issues", "1", "3", "r", issues=[issue(1, "t", sub_issues=2)])

    def test_refuses_closed(self):
        self.refuses("closed", "1", "3", "r", issues=[issue(1, "t", state="CLOSED")])

    def test_refuses_missing_issue(self):
        self.refuses("issue", "9", "3", "r")

    def test_pending_shows_estimate(self):
        e, p = self.go("1", "5", "why")
        self.assertEqual(p.returncode, 0, p.stderr)
        q = e.run("pending")
        self.assertIn("#1  t  [5]", q.stdout)

    def test_usage(self):
        e, p = self.go("1", "3")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("usage", p.stderr)


if __name__ == "__main__":
    unittest.main()
