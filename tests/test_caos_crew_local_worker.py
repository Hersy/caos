"""Seam: `caos crew worker` on a local tracker, against a stub orca that makes real git worktrees; a gh call fails the test."""
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_crew_local_up import Up  # noqa: E402
from test_caos_ticket_set import STATUS_STUB  # noqa: E402

REF = "demo-app/001"
TITLE = "app-worker-demo-app-001"


class Worker(Up):
    def setUp(self):
        super().setUp()
        self.wts = os.path.join(self.root, "wts")
        self.remote = os.path.join(self.root, "remote.git")
        subprocess.run(["git", "init", "-q", "--bare", self.remote], check=True)
        self.git(self.demo, "branch", "-M", "main")
        self.git(self.demo, "remote", "set-url", "origin", self.remote)
        self.git(self.demo, "push", "-q", "origin", "main", "main:develop")
        self.git(self.demo, "fetch", "-q")
        self.git(self.demo, "remote", "set-head", "origin", "main")
        self.before = self.state()

    def orca(self, *terminals, **extra):
        super().orca(*terminals)
        with open(self.odata) as f:
            d = json.load(f)
        with open(self.odata, "w") as f:
            json.dump(dict(d, wt_root=os.path.join(self.root, "wts"), **extra), f)

    def worker(self, *a, **kw):
        return self.ok("crew", "worker", *(a or ("app", REF)), **kw)

    def refuses(self, *a):
        return self.refused("crew", "worker", *(a or ("app", REF)))

    def log(self):
        if not os.path.exists(self.olog):
            return []
        with open(self.olog) as f:
            return [json.loads(line) for line in f]

    def made(self):
        return [c for c in self.log() if c[:2] == ["worktree", "create"]]

    def branches(self):
        return self.git(self.demo, "for-each-ref", "--format=%(refname:short)", "refs/heads").split()

    def recorded(self):
        p = subprocess.run(["git", "-C", self.demo, "config", "--get-regexp", r"^branch\..*\.workitem$"], capture_output=True, text=True)
        return p.stdout.splitlines()

    def worktrees(self):
        out = self.git(self.demo, "worktree", "list", "--porcelain")
        return [line[9:] for line in out.splitlines() if line.startswith("worktree ")][1:]

    def path(self, ref=REF):
        folder, num = ref.split("/")
        d = os.path.join(self.trackers, folder)
        return os.path.join(d, next(f for f in os.listdir(d) if f.startswith(num)))

    def status(self, ref=REF, to=None):
        with open(self.path(ref)) as f:
            text = f.read()
        now = text.split("status: ", 1)[1].split("\n", 1)[0]
        if to:
            with open(self.path(ref), "w") as f:
                f.write(text.replace("status: " + now, "status: " + to, 1))
            self.git(self.trackers, "commit", "-qam", "status")
        return now

    def state(self):
        """All that a launch may change: refs, worktrees, config, tracker commits and files."""
        with open(os.path.join(self.demo, ".git", "config")) as f:
            config = f.read()
        return (self.git(self.demo, "for-each-ref"), self.worktrees(), config,
                self.git(self.trackers, "log", "--format=%H"), self.git(self.trackers, "status", "--porcelain"))


class Launch(Worker):
    def test_worktree_recorded_ref_claim_and_tab(self):
        out = self.worker()
        (wt,) = self.worktrees()
        self.assertEqual(self.git(wt, "branch", "--show-current").strip(), "t/001-alpha")
        self.assertEqual(self.recorded(), ["branch.t/001-alpha.workitem demo-app/001"])
        self.assertEqual(self.status(), "in-progress")
        self.assertIn(wt, out)
        self.assertEqual([c[:2] for c in self.log() if c[1] in ("create", "rm")], [["worktree", "create"], ["terminal", "create"]])
        c = self.made()[0]
        self.assertEqual(c[c.index("--repo") + 1], "path:" + self.demo)
        self.assertIn("--no-parent", c)
        (tab,) = self.calls("create")
        self.assertEqual(tab[tab.index("--worktree") + 1], "path:" + wt)
        self.assertEqual(tab[tab.index("--title") + 1], TITLE)

    def test_launch_line(self):
        os.mkdir(os.path.join(self.root, ".claude-app"))
        self.profile("app", "CONFIG_DIR: ~/.claude-app")
        self.settings("worker_model = opus\n")
        self.worker()
        (tab,) = self.calls("create")
        line = tab[tab.index("--command") + 1]
        for w in ("CLAUDE_CONFIG_DIR=%s/.claude-app CREW_ROLE=worker CREW_PROJECT=app " % self.root, "CREW_REF=demo-app/001 ",
                  "claude -n %s " % TITLE, "--model opus ", "--permission-mode auto ", "crew prompt worker app --part=body"):
            self.assertIn(w, line)
        self.assertTrue(line.endswith('crew prompt worker app --part=open) demo-app/001"'), line)

    def test_base_is_the_remotes_branch_as_it_is_now(self):
        self.git(self.demo, "commit", "-q", "--allow-empty", "-m", "local only")
        for base in ("main", "develop"):
            c = self.git(self.remote, "commit-tree", "-m", "newer " + base, "-p", base, base + "^{tree}").strip()
            self.git(self.remote, "update-ref", "refs/heads/" + base, c)
        self.worker()
        self.profile("app", "BASE: develop")
        self.worker("app", "demo-app/004")
        heads = [self.git(self.wt(n), "log", "-1", "--format=%s").strip() for n in ("t/001-alpha", "t/004-gamma")]
        self.assertEqual(heads, ["newer main", "newer develop"])

    def test_default_base_follows_the_remotes_default_branch(self):
        c = self.git(self.remote, "commit-tree", "-m", "newer develop", "-p", "develop", "develop^{tree}").strip()
        self.git(self.remote, "update-ref", "refs/heads/develop", c)
        self.git(self.demo, "remote", "set-head", "origin", "develop")
        self.profile("app", "BRANCH: feature/{key}-{slug}")
        self.worker()
        self.assertEqual(self.git(self.wt("feature/DEMO-1-alpha"), "rev-parse", "HEAD").strip(), c)
        self.assertEqual(self.recorded(), ["branch.feature/DEMO-1-alpha.workitem demo-app/001"])

    def wt(self, branch):
        return next(w for w in self.worktrees() if self.git(w, "branch", "--show-current").strip() == branch)

    def test_unknown_base_and_failed_fetch_make_nothing(self):
        self.profile("app", "BASE: nope")
        self.assertIn("nope", self.refuses())
        self.profile("app")
        os.rename(self.remote, self.remote + ".off")
        self.assertIn("fetch", self.refuses())
        self.assertEqual((self.state(), self.made()), (self.before, []))

    def test_branch_templates_with_and_without_a_key(self):
        for template, keyed, bare in (("feature/{key}-{slug}", "feature/DEMO-1-alpha", "feature/gamma"),
                                      ("{key}/{num}", "DEMO-1/001", "004"),
                                      ("x-{num}-{key}", "x-001-DEMO-1", "x-004"),
                                      ("w/{num}_{key}_{slug}", "w/001_DEMO-1_alpha", "w/004_gamma"),
                                      ("{num}{key}--{slug}", "001DEMO-1--alpha", "004-gamma")):
            self.profile("app", "BRANCH: " + template)
            for ref, want in ((REF, keyed), ("demo-app/004", bare)):
                self.assertIn("--branch %s " % want, self.worker("app", ref, "--dry-run"), template)
        self.profile("app", "BRANCH: feature/{key}")
        self.assertIn("feature/{key}", self.refuses("app", "demo-app/004"))
        self.profile("app", "BRANCH: a..b/{num}")
        self.assertIn("a..b", self.refuses())

    def test_a_shared_ticket_and_a_short_number(self):
        self.worker("app", "_shared/900")
        self.assertIn("branch.t/900-shared-runnable.workitem _shared/900", self.recorded())
        self.assertIn("app-worker-_shared-900", self.started())
        self.worker("app", "demo-app/1")
        self.assertIn("branch.t/001-alpha.workitem demo-app/001", self.recorded())

    def test_the_clone_of_the_tickets_repo_is_found_from_anywhere(self):
        self.profile("app", repos="%s %s" % (self.other, self.demo))
        self.worker("app", REF, cwd=self.root)
        self.assertEqual(len(self.worktrees()), 1)

    def test_bad_and_foreign_refs(self):
        for ref, why in (("001", "bad ref"), ("acme/app#1", "bad ref"), ("demo-app/777", "no such ticket"),
                         ("other-app/001", "no such ticket"), ("_shared/901", "no such ticket")):
            self.assertIn(why, self.refuses("app", ref))
        self.assertEqual(self.made(), [])

    def test_a_branch_of_that_name_is_never_taken_over(self):
        self.git(self.demo, "branch", "t/001-alpha")
        self.assertIn("t/001-alpha already exists", self.refuses())
        self.assertEqual((self.made(), self.status()), ([], "ready-for-agent"))

    def test_the_branch_orca_made_is_the_one_recorded(self):
        self.orca(suffix="-2")
        self.worker()
        self.assertEqual(self.recorded(), ["branch.t/001-alpha-2.workitem demo-app/001"])

    def test_failed_tab_keeps_the_claimed_worktree_for_a_relaunch(self):
        self.orca(fail_terminal=True)
        self.assertIn("kept", self.refuses_after_claim())
        self.orca()
        self.worker()
        self.assertEqual((len(self.worktrees()), len(self.made())), (1, 1))

    def refuses_after_claim(self):
        p = self.caos("crew", "worker", "app", REF)
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(self.status(), "in-progress")
        return p.stderr


class RefusedClaim(Worker):
    def status_command(self, mode):
        cmd = os.path.join(self.e.bin, "set-status")
        with open(cmd, "w") as f:
            f.write(STATUS_STUB)
        os.chmod(cmd, 0o755)
        self.settings("tracker_status_command = set-status\n")
        self.env.update(STUB_MODE=mode, STUB_ARGS=os.path.join(self.root, "stub-args"))

    def test_leaves_no_worktree_branch_or_config_entry(self):
        self.orca(dirty=True)
        for n, (mode, why) in enumerate((("refuse", "go through in-review"), ("silent", "does not hold the status")), 1):
            self.status_command(mode)
            self.assertIn(why, self.refuses())
            self.assertEqual(len(self.made()), n)
            self.assertEqual(self.state(), self.before)
            self.assertEqual((os.listdir(self.wts), self.started()), ([], []))

    def test_not_claimable_is_refused_before_a_worktree_is_made(self):
        for ref, why in (("demo-app/002", "blocked"), ("demo-app/009", "ready-for-human"), ("demo-app/008", "in-progress")):
            self.assertIn(why, self.refuses("app", ref))
            self.assertIn(why, self.refuses("app", ref, "--dry-run"))
        self.assertEqual((self.state(), self.made()), (self.before, []))

    def test_a_worktree_from_before_outlives_a_refused_claim(self):
        self.worker()
        self.status(to="ready-for-agent")
        before = self.state()
        self.status_command("refuse")
        self.refuses()
        self.assertEqual(self.state(), before)


class Relaunch(Worker):
    def setUp(self):
        super().setUp()
        self.worker()
        os.remove(self.olog)

    def test_in_progress_gets_a_new_tab_and_no_second_claim(self):
        before = self.state()
        self.worker()
        (tab,) = self.calls("create")
        self.assertEqual(tab[tab.index("--worktree") + 1], "path:" + self.worktrees()[0])
        self.assertEqual(tab[tab.index("--title") + 1], TITLE)
        self.assertEqual((self.state(), self.made()), (before, []))

    def test_a_ticket_made_ready_again_is_claimed_in_its_worktree(self):
        self.status(to="ready-for-agent")
        self.worker()
        self.assertEqual((self.status(), self.made(), self.started()), ("in-progress", [], [TITLE]))

    def test_in_progress_with_no_worktree_is_refused(self):
        self.git(self.demo, "worktree", "remove", self.worktrees()[0])
        self.assertIn("no worktree", self.refuses())
        self.assertEqual(self.log_creates(), [])

    def test_live_worker_is_refused(self):
        self.orca(TITLE)
        self.assertIn("already has a live worker", self.refuses())
        self.assertEqual(self.log_creates(), [])

    def test_the_cap_holds_for_a_launch_and_a_relaunch(self):
        self.profile("app", "WORKERS_MAX: 2")
        self.orca("app-worker-demo-app-016", "app-worker-_shared-900", "else-worker-demo-app-001")
        for ref in (REF, "demo-app/004"):
            self.assertIn("the cap is 2", self.refuses("app", ref))
        self.assertEqual(self.log_creates(), [])
        self.orca("app-worker-demo-app-016", "else-worker-demo-app-001")
        self.worker()

    def log_creates(self):
        return [c for c in self.log() if c[1] == "create"]


class Close(Worker):
    def setUp(self):
        super().setUp()
        self.worker()
        (self.wt,) = self.worktrees()
        self.orca(TITLE, "app-orchestrator")

    def close(self):
        out = self.worker("--close", "app", REF)
        self.assertIn("t/001-alpha", self.branches())
        self.assertEqual(self.recorded(), ["branch.t/001-alpha.workitem demo-app/001"])
        self.assertIn("t/001-alpha", out)
        return out

    def test_dirty_worktree_is_kept(self):
        self.status(to="done")
        with open(os.path.join(self.wt, "f"), "w") as f:
            f.write("x")
        out = self.close()
        self.assertIn("uncommitted", out)
        self.assertNotIn("its status", out)
        self.assertIn("kept " + self.wt, out)
        self.status(to="in-review")
        out = self.close()
        self.assertIn("uncommitted", out)
        self.assertIn("its status is in-review", out)
        self.assertTrue(os.path.isfile(os.path.join(self.wt, "f")))

    def test_status_that_does_not_unblock_keeps_it(self):
        self.status(to="in-review")
        out = self.close()
        self.assertIn("in-review", out)
        self.assertIn("kept " + self.wt, out)
        self.assertEqual(self.worktrees(), [self.wt])
        self.assertEqual([c[c.index("--terminal") + 1] for c in self.calls("close")], ["t0"])

    def test_status_that_unblocks_removes_it_and_keeps_the_branch(self):
        self.git(self.wt, "commit", "-q", "--allow-empty", "-m", "unmerged")
        sha = self.git(self.wt, "rev-parse", "HEAD")
        self.settings("unblocking_statuses = in-qa, done\n")
        self.status(to="in-qa")
        out = self.close()
        self.assertIn("removed " + self.wt, out)
        self.assertEqual(self.worktrees(), [])
        self.assertEqual(self.git(self.demo, "rev-parse", "t/001-alpha"), sha)
        self.assertIn("no worktree", self.worker("--close", "app", REF))

    def test_done_and_wontfix_unblock_by_default(self):
        for s in ("done", "wontfix"):
            self.status(to=s)
            self.assertIn("removed " + self.wt, self.close())
            self.git(self.demo, "worktree", "add", "-q", self.wt, "t/001-alpha")

    def test_close_is_never_a_dry_run(self):
        self.status(to="done")
        self.assertIn("usage", self.refuses("--close", "--dry-run", "app", REF))
        self.assertEqual((self.worktrees(), self.calls("close")), ([self.wt], []))


class DryRun(Worker):
    def test_prints_the_orca_calls_and_changes_nothing(self):
        c = self.git(self.remote, "commit-tree", "-m", "newer", "-p", "main", "main^{tree}").strip()
        self.git(self.remote, "update-ref", "refs/heads/main", c)
        create, tab = self.worker("app", REF, "--dry-run").splitlines()
        for w in ("orca worktree create", "path:" + self.demo, "--branch t/001-alpha", "--base-branch origin/main"):
            self.assertIn(w, create)
        for w in ("orca terminal create", "--title " + TITLE, "CREW_REF=demo-app/001"):
            self.assertIn(w, tab)
        self.assertEqual((self.state(), self.status()), (self.before, "ready-for-agent"))
        self.assertEqual([c for c in self.log() if c[1] != "list"], [])
        self.assertFalse(os.path.exists(self.env["CAOS_STATE"]))

    def test_relaunch_prints_only_the_tab(self):
        self.worker()
        before, calls = self.state(), len(self.calls("create"))
        (tab,) = self.worker("app", REF, "--dry-run").splitlines()
        self.assertIn("path:" + self.worktrees()[0], tab)
        self.assertEqual((self.state(), len(self.calls("create"))), (before, calls))


if __name__ == "__main__":
    unittest.main()
