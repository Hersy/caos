"""Seam: `caos ticket set`, `caos claim` and `unblocking_statuses` over the fixture tracker in a temporary git repo; stub tracker_status_command."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_pending_local import FIXTURE, local_env  # noqa: E402

STATUS_STUB = '''#!/bin/sh
printf '%s\\n' "$@" >> "$STUB_ARGS"
case "$STUB_MODE" in
  refuse) echo "out: step not allowed"; echo "err: go through in-review" >&2; exit 3 ;;
  silent) echo "nothing to do"; exit 0 ;;
esac
for status; do file=$prev; prev=$status; done
sed "s/^status:.*/status: $status/" "$file" > "$file.tmp" && mv "$file.tmp" "$file"
'''
WHO = {"GIT_%s_%s" % (r, k): v for r in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "t"), ("EMAIL", "t@t"))}


class Base(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        shutil.copytree(FIXTURE, self.root, dirs_exist_ok=True)
        self.git("init", "-q")
        self.commit_all()
        self.e = local_env(self, tracker=os.path.join(self.root, "demo-app"))
        self.args = os.path.join(self.e.dir, "stub-args")
        self.e.env.update(WHO, STUB_ARGS=self.args)

    def tearDown(self):
        self.assertEqual(self.e.calls(), [], "a local command called gh")

    def git(self, *a):
        return subprocess.run(["git", "-C", self.root, *a], check=True, capture_output=True, text=True,
                              env=dict(os.environ, **WHO)).stdout

    def commit_all(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "seed")

    def commits(self):
        return int(self.git("rev-list", "--count", "HEAD"))

    def path(self, name):
        return os.path.join(self.root, name)

    def read(self, name):
        with open(self.path(name), newline="") as f:
            return f.read()

    def write(self, name, text):
        with open(self.path(name), "w", newline="") as f:
            f.write(text)

    def setting(self, line):
        with open(self.e.env["CAOS_CONFIG"], "a") as f:
            f.write(line + "\n")

    def stub(self, mode="ok"):
        cmd = os.path.join(self.e.bin, "set-status")
        with open(cmd, "w") as f:
            f.write(STATUS_STUB)
        os.chmod(cmd, 0o755)
        self.setting("tracker_status_command = %s --flag" % cmd)
        self.e.env["STUB_MODE"] = mode

    def stub_args(self):
        with open(self.args) as f:
            return f.read().splitlines()

    def caos(self, *a):
        return self.e.run(*a, env=self.e.env)

    def ok(self, *a):
        p = self.caos(*a)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def refused(self, *a):
        p = self.caos(*a)
        self.assertNotEqual(p.returncode, 0, p.stdout)
        return p.stderr


class TicketSet(Base):
    def test_sets_the_status_and_commits_only_that_file(self):
        self.write("demo-app/001-alpha.md", self.read("demo-app/001-alpha.md") + "dirty\n")
        self.write("demo-app/002-beta.md", self.read("demo-app/002-beta.md") + "staged\n")
        self.git("add", "demo-app/002-beta.md")
        before = self.read("demo-app/004-gamma.md")
        self.ok("ticket", "set", "demo-app/004", "in-review")
        self.assertEqual(self.read("demo-app/004-gamma.md"), before.replace("ready-for-agent", "in-review"))
        self.assertEqual(self.git("show", "--name-only", "--format=", "HEAD").split(), ["demo-app/004-gamma.md"])
        self.assertEqual(self.git("status", "--porcelain"), " M demo-app/001-alpha.md\nM  demo-app/002-beta.md\n")
        self.assertIn("#004", self.git("log", "-1", "--format=%s"))

    def test_leading_zeros_are_optional_and_shared_tickets_are_reachable(self):
        self.ok("ticket", "set", "demo-app/4", "in-review")
        self.ok("ticket", "set", "_shared/900", "in-review")
        self.assertIn("status: in-review", self.read("demo-app/004-gamma.md"))
        self.assertIn("status: in-review", self.read("_shared/900-shared.md"))

    def test_refuses_refs_outside_the_repos_tracker(self):
        for ref in ("_shared/901", "other-app/001", "demo-app/999", "demo-app/x"):
            self.assertIn(ref, self.refused("ticket", "set", ref, "done"))
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.commits(), 1)

    def test_refuses_a_status_that_is_not_one_word(self):
        for status in ("", "in review", "--force", "done\nkey: X"):
            self.refused("ticket", "set", "demo-app/004", status)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_status_already_set_makes_no_commit(self):
        self.ok("ticket", "set", "demo-app/004", "ready-for-agent")
        self.assertEqual(self.commits(), 1)

    def test_a_ticket_without_a_status_gets_one_in_its_frontmatter(self):
        self.write("demo-app/030-none.md", "---\ntitle: None\n---\nstatus: prose\n")
        self.write("demo-app/031-bare.md", "# Bare\n")
        self.commit_all()
        self.ok("ticket", "set", "demo-app/030", "needs-info")
        self.ok("ticket", "set", "demo-app/031", "needs-info")
        self.assertEqual(self.read("demo-app/030-none.md"), "---\ntitle: None\nstatus: needs-info\n---\nstatus: prose\n")
        self.assertEqual(self.read("demo-app/031-bare.md"), "---\nstatus: needs-info\n---\n# Bare\n")

    def test_keeps_line_endings(self):
        self.write("demo-app/030-crlf.md", "---\r\nstatus: needs-info\r\ntitle: x\r\n---\r\nbody\r\n")
        self.commit_all()
        self.ok("ticket", "set", "demo-app/030", "done")
        self.assertEqual(self.read("demo-app/030-crlf.md"), "---\r\nstatus: done\r\ntitle: x\r\n---\r\nbody\r\n")

    def test_a_failed_commit_leaves_the_file_as_it_was(self):
        hook = self.path(".git/hooks/pre-commit")
        os.makedirs(os.path.dirname(hook), exist_ok=True)
        with open(hook, "w") as f:
            f.write("#!/bin/sh\necho hook says no >&2\nexit 1\n")
        os.chmod(hook, 0o755)
        self.assertIn("hook says no", self.refused("ticket", "set", "demo-app/004", "done"))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_several_at_once_all_land(self):
        nums = ("001", "002", "004", "005", "006", "009", "010", "014")
        with ThreadPoolExecutor(len(nums)) as ex:
            ps = list(ex.map(lambda n: self.caos("ticket", "set", "demo-app/" + n, "in-review"), nums))
        self.assertEqual([p.returncode for p in ps], [0] * len(nums), [p.stderr for p in ps])
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.commits(), 1 + len(nums))
        subjects = self.git("log", "--format=%s")
        for n in nums:
            f = next(x for x in os.listdir(self.path("demo-app")) if x.startswith(n))
            self.assertIn("status: in-review", self.read("demo-app/" + f))
            self.assertIn("#" + n, subjects)


class StatusCommand(Base):
    def test_receives_file_and_status_last_and_owns_the_commit(self):
        self.stub()
        self.ok("ticket", "set", "demo-app/004", "in-review")
        self.assertEqual(self.stub_args(), ["--flag", self.path("demo-app/004-gamma.md"), "in-review"])
        self.assertEqual(self.commits(), 1)
        self.assertEqual(self.git("status", "--porcelain"), " M demo-app/004-gamma.md\n")

    def test_refusal_shows_its_output_and_writes_nothing(self):
        self.stub("refuse")
        for a in (("ticket", "set", "demo-app/004", "done"), ("claim", "demo-app/004")):
            err = self.refused(*a)
            self.assertIn("out: step not allowed", err)
            self.assertIn("err: go through in-review", err)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.commits(), 1)

    def test_zero_exit_that_wrote_nothing_fails(self):
        self.stub("silent")
        self.assertIn("nothing to do", self.refused("ticket", "set", "demo-app/004", "done"))
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.commits(), 1)

    def test_a_command_that_does_not_exist_fails(self):
        self.setting("tracker_status_command = /no/such/command")
        self.assertIn("/no/such/command", self.refused("ticket", "set", "demo-app/004", "done"))
        self.assertEqual(self.git("status", "--porcelain"), "")


class Claim(Base):
    REFS = (("demo-app/004", "demo-app/004-gamma.md"), ("_shared/900", "_shared/900-shared.md"),
            ("14", "demo-app/014-after-wontfix.md"), ("DEMO-1", "demo-app/001-alpha.md"))

    def test_by_ref_number_and_key_without_a_command(self):
        for n, (ref, f) in enumerate(self.REFS, 2):
            self.ok("claim", ref)
            self.assertIn("status: in-progress", self.read(f))
            self.assertEqual(self.commits(), n)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_by_ref_number_and_key_through_the_command(self):
        self.stub()
        for ref, f in self.REFS:
            self.ok("claim", ref)
            self.assertIn("status: in-progress", self.read(f))
            self.assertEqual(self.stub_args()[-2:], [self.path(f), "in-progress"])
        self.assertEqual(self.commits(), 1)

    def test_another_repos_shared_ref_is_refused(self):
        self.refused("claim", "_shared/901")
        self.stub()
        self.refused("claim", "_shared/901")
        self.assertFalse(os.path.exists(self.args))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_two_claims_at_once_give_the_ticket_to_one(self):
        with ThreadPoolExecutor(4) as ex:
            ps = list(ex.map(lambda _: self.caos("claim", "demo-app/004"), range(4)))
        self.assertEqual(sorted(p.returncode for p in ps), [0, 1, 1, 1])
        self.assertEqual(self.commits(), 2)


class Unblocking(Base):
    def setUp(self):
        super().setUp()
        self.write("demo-app/040-qa.md", "---\nstatus: in-qa\ntitle: Being tested\n---\n")
        self.write("demo-app/041-waits.md", "---\nstatus: ready-for-agent\ntitle: Waits on QA\n---\n\n## Blocked by\n\n- 040\n")
        self.commit_all()

    def test_in_qa_blocks_by_default(self):
        self.assertNotIn("#041", self.ok("pending"))
        self.assertIn("orchestrator: 6 tickets\n", self.ok("crew", "up", "--dry-run"))
        self.assertIn("blocked", self.refused("claim", "demo-app/041"))

    def test_in_qa_frees_when_the_setting_lists_it(self):
        self.setting("unblocking_statuses = done,wontfix,in-qa")
        self.assertIn("#041  Waits on QA", self.ok("pending"))
        self.assertIn("orchestrator: 7 tickets\n", self.ok("crew", "up", "--dry-run"))
        self.ok("claim", "demo-app/041")

    def test_the_setting_replaces_the_default(self):
        self.setting("unblocking_statuses = in-qa")
        out = self.ok("pending")
        self.assertIn("#041", out)
        self.assertNotIn("#004", out)


class NeverPushes(Base):
    def test_remote_refs_do_not_move(self):
        bare = os.path.join(self.e.dir, "remote.git")
        subprocess.run(["git", "init", "-q", "--bare", bare], check=True)
        self.git("remote", "add", "origin", bare)
        self.git("push", "-q", "-u", "origin", "HEAD")
        before = self.git("ls-remote", "origin")
        self.assertTrue(before)
        self.ok("ticket", "set", "demo-app/009", "needs-info")
        self.ok("claim", "demo-app/004")
        self.assertEqual(self.commits(), 3)
        self.stub()
        self.ok("ticket", "set", "demo-app/010", "needs-triage")
        self.ok("claim", "demo-app/001")
        self.assertEqual(self.git("ls-remote", "origin"), before)


if __name__ == "__main__":
    unittest.main()
