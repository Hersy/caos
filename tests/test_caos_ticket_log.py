"""Seam: `caos ticket log`, `caos ticket show` and `caos estimate` on a local ref, over the fixture tracker in a temporary git repo."""
import json
import os
import re
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_pending import data, issue  # noqa: E402
from test_caos_pending_local import LOCAL  # noqa: E402
import test_caos_ticket_set  # noqa: E402

TICKET, LOG = "demo-app/004-gamma.md", "demo-app/log/004-gamma.md"
HEAD = r"## \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ "


class Base(test_caos_ticket_set.Base):
    def setUp(self):
        super().setUp()
        self.e.env["CREW_ROLE"] = ""

    def caos(self, *a, stdin=""):
        return self.e.run(*a, env=self.e.env, stdin=stdin)

    def log(self, ref, kind, text):
        p = self.caos("ticket", "log", ref, kind, stdin=text)
        self.assertEqual(p.returncode, 0, p.stderr)

    def files(self):
        return sorted(self.git("show", "--name-only", "--format=", "HEAD").split())

    def fail_commits(self):
        hook = self.path(".git/hooks/pre-commit")
        os.makedirs(os.path.dirname(hook), exist_ok=True)
        with open(hook, "w") as f:
            f.write("#!/bin/sh\necho hook says no >&2\nexit 1\n")
        os.chmod(hook, 0o755)


class Log(Base):
    def test_first_and_second_entry(self):
        self.log("demo-app/004", "question", "Which colour?\n\n- red\n")
        self.assertRegex(self.read(LOG), r"\A%squestion owner\n\nWhich colour\?\n\n- red\n\Z" % HEAD)
        first = self.read(LOG)
        self.e.env["CREW_ROLE"] = "wrangler"
        self.log("4", "reply", "Réd")
        self.assertTrue(self.read(LOG).startswith(first))
        self.assertRegex(self.read(LOG)[len(first):], r"\A\n%sreply wrangler\n\nRéd\n\Z" % HEAD)
        self.assertEqual(self.commits(), 3)

    def test_every_kind_is_accepted(self):
        kinds = ["brief", "handoff", "evidence", "question", "owner-step", "reply", "note"]
        for k in kinds:
            self.log("demo-app/004", k, "x")
        self.assertEqual(re.findall(r"^%s(\S+) owner$" % HEAD, self.read(LOG), re.M), kinds)

    def test_unknown_kind_and_empty_text_are_refused(self):
        p = self.caos("ticket", "log", "demo-app/004", "comment", stdin="x")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("owner-step", p.stderr)
        for text in ("", " \n\t\n"):
            p = self.caos("ticket", "log", "demo-app/004", "note", stdin=text)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("empty", p.stderr)
        self.assertFalse(os.path.exists(self.path(LOG)))
        self.assertEqual(self.commits(), 1)

    def test_shared_ticket_logs_beside_the_shared_file(self):
        self.log("_shared/900", "note", "x")
        self.assertEqual(self.files(), ["_shared/log/900-shared.md"])
        self.assertFalse(os.path.exists(self.path("demo-app/log")))

    def test_ticket_file_unchanged_and_commit_holds_only_the_log(self):
        self.write(TICKET, self.read(TICKET) + "dirty\r\n")
        self.write("demo-app/002-beta.md", self.read("demo-app/002-beta.md") + "staged\n")
        self.git("add", "demo-app/002-beta.md")
        with open(self.path(TICKET), "rb") as f:
            before = f.read()
        for text in ("one", "two"):
            self.log("demo-app/004", "evidence", text)
            self.assertEqual(self.files(), [LOG])
        with open(self.path(TICKET), "rb") as f:
            self.assertEqual(f.read(), before)
        self.assertEqual(self.git("status", "--porcelain"), "M  demo-app/002-beta.md\n M demo-app/004-gamma.md\n")

    def test_a_failed_commit_leaves_no_entry(self):
        self.fail_commits()
        p = self.caos("ticket", "log", "demo-app/004", "note", stdin="x")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("hook says no", p.stderr)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_several_at_once_all_land(self):
        with ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda n: self.log("demo-app/004", "note", "entry %d" % n), range(6)))
        self.assertEqual(sorted(re.findall(r"entry \d", self.read(LOG))), ["entry %d" % n for n in range(6)])
        self.assertEqual(self.commits(), 7)

    def test_pending_is_unchanged_by_logs(self):
        self.assertEqual(self.ok("pending"), LOCAL)
        dry = self.ok("crew", "up", "--dry-run")
        self.log("demo-app/004", "note", "---\nstatus: ready-for-agent\n---\n**Estimate:** 8")
        self.log("_shared/900", "question", "x")
        self.assertEqual(self.ok("pending"), LOCAL)
        self.assertEqual(self.ok("crew", "up", "--dry-run"), dry)


class Show(Base):
    def test_without_a_log_prints_the_ticket(self):
        self.assertEqual(self.ok("ticket", "show", "demo-app/004"), self.read(TICKET))

    def test_with_a_log_prints_the_ticket_then_the_log(self):
        self.log("demo-app/004", "brief", "Do it")
        self.assertEqual(self.ok("ticket", "show", "demo-app/004"), self.read(TICKET) + "\n" + self.read(LOG))

    def test_unknown_ticket_is_refused(self):
        self.assertIn("_shared/901", self.refused("ticket", "show", "_shared/901"))


class Estimate(Base):
    def body(self, name):
        return self.read(name).split("---\n", 2)[2]

    def test_set_then_replaced_with_the_body_unchanged(self):
        before = self.body(TICKET)
        self.assertIn("**Estimate:** 5", before)
        self.ok("estimate", "demo-app/004", "8", "blast radius 12")
        self.assertIn("\nestimate: 8\n", self.read(TICKET))
        self.assertEqual(self.files(), [TICKET, LOG])
        self.assertIn("  #004  Gamma  [8]", self.ok("pending"))
        self.ok("estimate", "4", "2", "smaller now")
        self.assertEqual(re.findall(r"^estimate:.*$", self.read(TICKET), re.M), ["estimate: 2"])
        self.assertIn("  #004  Gamma  [2]", self.ok("pending"))
        self.assertEqual(self.body(TICKET), before)
        self.assertRegex(self.read(LOG), r"\A%snote owner\n\nEstimate 8\. blast radius 12\n\n%snote owner\n\nEstimate 2\. smaller now\n\Z" % (HEAD, HEAD))
        self.assertEqual(self.commits(), 3)

    def test_by_key_and_without_an_estimate_in_the_body(self):
        self.ok("estimate", "DEMO-6", "1", "r")
        self.assertIn("Bloqueado resuelto  [1]", self.ok("pending"))

    def test_a_shared_ticket(self):
        self.ok("estimate", "_shared/900", "3", "r")
        self.assertEqual(self.files(), ["_shared/900-shared.md", "_shared/log/900-shared.md"])
        self.assertIn("Shared runnable  [3]", self.ok("pending"))

    def test_bad_value_and_empty_rationale_are_refused(self):
        self.assertIn("1, 2, 3, 5 or 8", self.refused("estimate", "demo-app/004", "4", "r"))
        self.assertIn("rationale", self.refused("estimate", "demo-app/004", "3", " "))
        self.assertEqual(self.commits(), 1)

    def test_a_failed_commit_leaves_both_files_as_they_were(self):
        self.fail_commits()
        self.assertIn("hook says no", self.refused("estimate", "demo-app/004", "3", "r"))
        self.assertEqual(self.git("status", "--porcelain"), "")


class EstimateBesideGitHub(unittest.TestCase):
    """A repo with a github.com remote and a tracker folder: a bare number is the GitHub issue, a folder ref the file."""

    def test_the_ref_picks_the_tracker(self):
        b = Base("setUp")
        b.setUp()
        self.addCleanup(b.doCleanups)
        e = b.e
        subprocess.run(["git", "-C", e.repo, "remote", "set-url", "origin", "https://github.com/me/proj.git"], check=True)
        with open(e.data, "w") as f:
            json.dump(data(issue(4, "t", body="")), f)
        b.ok("estimate", "demo-app/004", "8", "r")
        self.assertEqual(e.calls(), [])
        b.ok("estimate", "4", "3", "r")
        self.assertTrue([c for c in e.calls() if "PATCH" in c])
        self.assertIn("estimate: 8", b.read(TICKET))


if __name__ == "__main__":
    unittest.main()
