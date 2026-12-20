"""Seam: `caos pending` in a repo with no GitHub remote, reading a fixture tracker dir; stub tracker_dir_command."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_pending import Env, data, issue  # noqa: E402

FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "tracker")

REPO_CONTEXT = '''#!/bin/sh
case "$1" in
  --tracker) [ -n "$RC_TRACKER_DIR" ] && echo localdir || echo github ;;
  --tracker-dir) [ -n "$RC_TRACKER_DIR" ] && echo "$RC_TRACKER_DIR" || exit 1 ;;
esac
'''

LOCAL = """demo-app
runnable (6)
  #001  DEMO-1  Alpha  [3]
  #004  Gamma  [5]
  #006  DEMO-6  Bloqueado resuelto  [-]
  #014  After dropped  [-]
  #017  Prose number  [-]
  #900  Shared runnable  [-]
waiting on you (3)
  #009  Needs a human  (blocks 0)
  #010  DEMO-10  Needs info  (blocks 0)
  #012  DEMO-12  Odd board status  (jira: Blocked externally)
"""


def local_env(tc, tracker=os.path.join(FIXTURE, "demo-app"), remote="https://example.com/x/y.git"):
    e = Env(tc, data(), remote=remote)
    stub = os.path.join(e.bin, "repo-context")
    with open(stub, "w") as f:
        f.write(REPO_CONTEXT)
    os.chmod(stub, 0o755)
    cfg = os.path.join(e.dir, "settings")
    with open(cfg, "w") as f:
        f.write("tracker_dir_command = %s --tracker-dir\n" % stub)
    e.env = {"CAOS_CONFIG": cfg}
    if tracker:
        e.env["RC_TRACKER_DIR"] = tracker
    return e


class PendingLocal(unittest.TestCase):
    def run_pending(self, *args, **kw):
        e = local_env(self, **kw)
        return e, e.run("pending", *args, env=e.env)

    def test_lists_runnable_and_waiting(self):
        e, p = self.run_pending()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout, LOCAL)

    def test_never_calls_gh(self):
        e, p = self.run_pending()
        self.assertEqual(e.calls(), [])

    def test_triage_status_in_neither_list(self):
        self.assertNotIn("Untriaged", self.run_pending()[1].stdout)

    def test_open_number_blocker_blocks(self):
        self.assertNotIn("#002", self.run_pending()[1].stdout)

    def test_open_jira_key_blocker_blocks(self):
        self.assertNotIn("#005", self.run_pending()[1].stdout)

    def test_done_blocker_unblocks_by_number_and_key(self):
        out = self.run_pending()[1].stdout
        self.assertIn("#004", out)
        self.assertIn("#006", out)

    def test_wontfix_blocker_unblocks(self):
        self.assertIn("#014", self.run_pending()[1].stdout)

    def test_prose_number_in_blocker_section_does_not_block(self):
        self.assertIn("#017", self.run_pending()[1].stdout)

    def test_every_ref_on_a_list_item_counts(self):
        self.assertNotIn("#018", self.run_pending()[1].stdout)

    def test_refs_on_a_plain_line_count(self):
        self.assertNotIn("#019", self.run_pending()[1].stdout)

    def test_unknown_blocker_blocks(self):
        self.assertNotIn("#015", self.run_pending()[1].stdout)

    def test_assigned_and_in_progress_and_in_review_not_runnable(self):
        out = self.run_pending()[1].stdout
        for n in ("#007", "#008", "#016"):
            self.assertNotIn(n, out)

    def test_other_repo_shared_ticket_excluded(self):
        out = self.run_pending()[1].stdout
        self.assertIn("#900", out)
        self.assertNotIn("#901", out)

    def test_no_remote_no_tracker_names_both(self):
        e, p = self.run_pending(tracker="")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no GitHub remote", p.stderr)
        self.assertIn("tracker", p.stderr)

    def test_all_adds_local_repo_sections(self):
        e = local_env(self, remote=None)
        e.set(data(issue(1, "a"), repo="me/one"))
        p = e.run("pending", "--all", env=e.env)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("me/one", p.stdout)
        self.assertIn("demo-app\nrunnable (6)", p.stdout)
        self.assertIn("other-app\nrunnable (2)", p.stdout)
        self.assertIn("total: 9 runnable, 3 waiting on you, 3 repos", p.stdout)


class PendingAllTrackerRoot(unittest.TestCase):
    def run_all(self, root=None):
        e = local_env(self, tracker="", remote="https://github.com/me/one.git")
        e.set(data(issue(1, "a"), repo="me/one"))
        if root:
            with open(e.env["CAOS_CONFIG"], "a") as f:
                f.write("tracker_root = %s\n" % root)
        return e.run("pending", "--all", env=e.env)

    def test_tracker_root_adds_local_sections_from_a_github_repo(self):
        p = self.run_all(FIXTURE)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("demo-app\nrunnable (6)", p.stdout)
        self.assertIn("other-app\nrunnable (2)", p.stdout)
        self.assertIn("total: 9 runnable, 3 waiting on you, 3 repos", p.stdout)

    def test_unset_tracker_root_output_has_no_local_sections(self):
        p = self.run_all()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("demo-app", p.stdout)
        self.assertNotIn("other-app", p.stdout)
        self.assertTrue(p.stdout.endswith("repos\n") and "total: 1 runnable, 0 waiting on you, 1 repos" in p.stdout)


class CrewLocal(unittest.TestCase):
    def test_dry_run_counts_local_tickets_per_role(self):
        e = local_env(self)
        p = e.run("crew", "up", "--dry-run", env=e.env)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout, "orchestrator: 6 tickets\nunlocker: 2 tickets\nwrangler: 1 ticket\n")
        self.assertEqual(e.calls(), [])

    def test_dry_run_with_a_project_argument_reads_the_local_tracker(self):
        e = local_env(self)
        p = e.run("crew", "up", "demo-app", "--dry-run", env=e.env)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout, "orchestrator: 6 tickets\nunlocker: 2 tickets\nwrangler: 1 ticket\n")

    def test_dry_run_role_filter(self):
        e = local_env(self)
        p = e.run("crew", "up", "--dry-run", "unlocker", env=e.env)
        self.assertEqual(p.stdout, "unlocker: 2 tickets\n")

    def test_up_without_dry_run_names_the_profile_to_write(self):
        e = local_env(self)
        p = e.run("crew", "up", env=dict(e.env, CAOS_PROJECTS=os.path.join(e.dir, "projects")))
        self.assertNotEqual(p.returncode, 0)
        self.assertIn(os.path.join(e.dir, "projects", "repo.md"), p.stderr)


class Claim(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        shutil.copytree(FIXTURE, self.root, dirs_exist_ok=True)
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "seed")
        self.dir = os.path.join(self.root, "demo-app")

    def git(self, *a):
        return subprocess.run(["git", "-C", self.root, *a], check=True, capture_output=True, text=True).stdout

    def claim(self, ref):
        e = local_env(self, tracker=self.dir)
        e.env.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        return e.run("claim", ref, env=e.env)

    def test_claim_by_number_sets_status_and_commits_in_tracker_repo(self):
        p = self.claim("004")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("status: in-progress", open(os.path.join(self.dir, "004-gamma.md")).read())
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertIn("Claim #004", self.git("log", "-1", "--format=%s"))
        self.assertNotIn("#004", self.claim_pending())

    def claim_pending(self):
        e = local_env(self, tracker=self.dir)
        return e.run("pending", env=e.env).stdout

    def test_claim_by_jira_key(self):
        self.assertEqual(self.claim("DEMO-1").returncode, 0)
        self.assertIn("status: in-progress", open(os.path.join(self.dir, "001-alpha.md")).read())

    def test_claim_refuses_a_blocked_ticket(self):
        p = self.claim("002")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("blocked", p.stderr)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_claim_refuses_a_ticket_that_is_not_ready(self):
        p = self.claim("009")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("not ready-for-agent", p.stderr)
        self.assertEqual(self.git("status", "--porcelain"), "")


class PendingGithubUnchanged(unittest.TestCase):
    def test_github_remote_wins_over_a_tracker(self):
        e = local_env(self, remote="https://github.com/me/proj.git")
        e.set(data(issue(1, "gh one", body="<!-- estimate -->\n**Estimate:** 2")))
        p = e.run("pending", env=e.env)
        self.assertEqual(p.stdout, "me/proj\nrunnable (1)\n  #1  gh one  [2]\nwaiting on you (0)\n")


COLLIDE = os.path.join(FIXTURE, "..", "tracker-collide", "demo-app")


class BlockerNamespaces(unittest.TestCase):
    def out(self):
        e = local_env(self, tracker=COLLIDE)
        return e.run("pending", env=e.env).stdout

    def test_bare_number_resolves_in_own_folder_first(self):
        self.assertIn("#951", self.out())

    def test_shared_ticket_resolves_against_shared(self):
        self.assertNotIn("#952", self.out())

    def test_ambiguous_bare_number_counts_open(self):
        self.assertNotIn("#953", self.out())

    def test_blocks_count_follows_resolution(self):
        self.assertIn("#950  Shared open  (blocks 1)", self.out())


if __name__ == "__main__":
    unittest.main()
