"""Seam: `caos crew worker|filler|pilot` as a subprocess against stub gh, orca and claude."""
import json
import os
import subprocess
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_crew_up import Up, git, sh  # noqa: E402
from test_caos_hub import hubdata  # noqa: E402
from test_caos_pending import ROOT  # noqa: E402


def seed(d):
    git("-C", d, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-q", "--allow-empty", "-m", "x")
    git("-C", d, "branch", "-M", "main")
    git("-C", d, "update-ref", "refs/remotes/origin/main", "HEAD")
    git("-C", d, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")


class Worker(Up):
    def setUp(self):
        super().setUp()
        self.wt = os.path.join(self.e.dir, "wt-created")
        seed(self.e.repo)
        self.board([dict(number=5, title="`crew worker`: run one ticket (v2)!", labels=["ready-for-agent"])])
        self.put()

    def put(self, terminals=(), **extra):
        with open(self.odata, "w") as f:
            json.dump(dict({"repos": [self.e.repo], "terminals": list(terminals), "wt": self.wt, "wt_repo": self.e.repo}, **extra), f)

    def term(self, *titles):
        return [{"handle": "h%d" % i, "title": t} for i, t in enumerate(titles)]

    def worker(self, *a):
        return self.crew("worker", *a)

    def test_dry_run_prints_create_and_terminal_and_runs_neither(self):
        p = self.worker("me/proj", "me/proj#5", "--dry-run")
        self.assertEqual(p.returncode, 0, p.stderr)
        l = p.stdout.splitlines()
        self.assertEqual(len(l), 2)
        for w in ("worktree create", "--repo path:" + os.path.realpath(self.e.repo), "--name t/5-crew-worker-run-one-ticket-v2",
                  "--branch t/5-crew-worker-run-one-ticket-v2", "--base-branch origin/main",
                  "--reference https://github.com/me/proj/issues/5", "--setup run", "--no-parent"):
            self.assertIn(w, l[0])
        for w in ("terminal create", "--title proj-worker-proj-5", "CREW_ROLE=worker", "CREW_REF=me/proj#5", "--model sonnet",
                  "--permission-mode auto", "--part=body"):
            self.assertIn(w, l[1])
        self.assertEqual([c for c in self.calls() if c[0] in ("worktree", "terminal") and c[1] == "create"], [])

    def test_settings_file_travels_with_the_worker(self):
        p = self.worker("me/proj", "me/proj#5", "--dry-run")
        self.assertIn("CAOS_CONFIG=%s " % os.path.abspath(self.cfg), p.stdout)

    def test_bare_ref_and_model_from_settings(self):
        open(self.cfg, "w").write("worker_model = opus\n")
        p = self.worker("me/proj", "proj#5", "--dry-run")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("--model opus", p.stdout)

    def test_launch_creates_worktree_then_tab_in_returned_path(self):
        p = self.worker("me/proj", "proj#5")
        self.assertEqual(p.returncode, 0, p.stderr)
        verbs = [c[:2] for c in self.calls() if c[1] == "create"]
        self.assertEqual(verbs, [["worktree", "create"], ["terminal", "create"]])
        (c,) = self.creates()
        self.assertEqual(c[c.index("--worktree") + 1], "path:" + self.wt)
        self.assertEqual(c[c.index("--title") + 1], "proj-worker-proj-5")
        self.assertIn("me/proj#5", p.stdout)

    def test_refuses_ref_outside_project_and_bad_ref(self):
        for ref, why in (("me/other#3", "not a repo of"), ("nonsense", "bad ref")):
            p = self.worker("me/proj", ref)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn(why, p.stderr)
        self.assertEqual(self.creates(), [])

    def test_refuses_live_worker_for_the_ticket(self):
        self.put(self.term("proj-worker-proj-5"))
        p = self.worker("me/proj", "proj#5")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("already has a live worker", p.stderr)

    def test_just_launched_worker_is_live_whatever_title_claude_sets(self):
        self.assertEqual(self.worker("me/proj", "proj#5").returncode, 0)
        self.put([{"handle": "tnew", "title": "."}])
        p = self.worker("me/proj", "proj#5")
        self.assertIn("already has a live worker", p.stderr)
        self.assertEqual(self.worker("--close", "me/proj", "proj#5").returncode, 0)
        self.assertEqual(self.closes(), ["tnew"])

    def test_worker_close_removes_its_recorded_entry(self):
        self.assertEqual(self.worker("me/proj", "proj#5").returncode, 0)
        self.put([{"handle": "tnew", "title": "."}])
        self.assertEqual(self.worker("--close", "me/proj", "proj#5").returncode, 0)
        rec = os.path.join(self.env["CAOS_STATE"], "terminals.json")
        self.assertEqual(json.load(open(rec)), {})

    def test_cap_defaults_to_three_and_ignores_other_crews(self):
        self.put(self.term("proj-worker-proj-1", "proj-worker-proj-2", "proj-worker-proj-3", "other-worker-proj-9"))
        p = self.worker("me/proj", "proj#5")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("cap is 3", p.stderr)
        self.put(self.term("proj-worker-proj-1", "proj-worker-proj-2", "other-worker-proj-8", "other-worker-proj-9"))
        self.assertEqual(self.worker("me/proj", "proj#5").returncode, 0)

    def test_untitled_terminal_is_no_worker(self):
        self.put([{"handle": "u1", "title": None}])
        for a in (("me/proj", "proj#5"), ("--close", "me/proj", "proj#5")):
            p = self.worker(*a)
            self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("u1", self.closes())

    def test_effort_reaches_the_worker_only_when_set(self):
        self.assertNotIn("--effort", self.worker("me/proj", "proj#5", "--dry-run").stdout)
        open(self.cfg, "w").write("effort = high\n")
        self.assertIn("--model sonnet --effort high", self.worker("me/proj", "proj#5", "--dry-run").stdout)

    def test_workers_max_from_profile_and_non_numeric(self):
        self.profile("capped", "REPOS: me/proj\nWORKERS_MAX: 1\n")
        self.put(self.term("capped-worker-proj-1"))
        p = self.worker("capped", "me/proj#5")
        self.assertIn("cap is 1", p.stderr)
        self.profile("bad", "REPOS: me/proj\nWORKERS_MAX: many\n")
        p = self.worker("bad", "me/proj#5")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("WORKERS_MAX", p.stderr)

    def test_orca_failures_are_named_and_no_tab_after_failed_create(self):
        self.put(fail_create=True)
        p = self.worker("me/proj", "proj#5")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("worktree create", p.stderr)
        self.assertEqual(self.creates(), [])
        self.put(fail_terminal=True)
        p = self.worker("me/proj", "proj#5")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("terminal create", p.stderr)

    def add_wt(self, n, slug="x"):
        path = os.path.join(self.e.dir, "wtc%d" % n)
        git("-C", self.e.repo, "worktree", "add", "-q", "-b", "t/%d-%s" % (n, slug), path, "origin/main")
        return path

    def branches(self):
        return subprocess.run(["git", "-C", self.e.repo, "branch", "--list", "t/*"], capture_output=True, text=True).stdout

    def test_close_removes_clean_merged_worktree_branch_and_tab(self):
        path = self.add_wt(5)
        self.put(self.term("proj-worker-proj-5"))
        p = self.worker("--close", "me/proj", "proj#5")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("removed", p.stdout)
        self.assertFalse(os.path.exists(path))
        self.assertNotIn("t/5-x", self.branches())
        self.assertEqual(self.closes(), ["h0"])

    def test_close_keeps_dirty_and_unmerged_and_says_which(self):
        d = self.add_wt(6)
        open(os.path.join(d, "f"), "w").write("x")
        p = self.worker("--close", "me/proj", "proj#6")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("uncommitted", p.stdout)
        self.assertTrue(os.path.isdir(d))
        u = self.add_wt(7)
        git("-C", u, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-q", "--allow-empty", "-m", "ahead")
        p = self.worker("--close", "me/proj", "proj#7")
        self.assertIn("not in origin/main", p.stdout)
        self.assertTrue(os.path.isdir(u))
        self.assertIn("t/7-x", self.branches())
        self.assertNotIn("worktree rm", json.dumps([" ".join(c[:2]) for c in self.calls()]))

    def test_close_without_worktree_says_so(self):
        p = self.worker("--close", "me/proj", "proj#8")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("no worktree", p.stdout)


class Filler(Up):
    def setUp(self):
        super().setUp()
        self.state = os.path.join(self.e.dir, "state")
        self.env["CAOS_STATE"] = self.state
        self.env["CREW_PROJECT"] = "me/proj"
        self.env.pop("CREW_PILOT", None)
        d = hubdata("acme", True)
        for r in d["repos"].values():
            for i in r["issues"]:
                i["labels"] = ["ready-for-agent"]
        d["repos"]["acme/app"]["issues"][0]["created"] = "2026-01-03T00:00:00Z"
        d["repos"]["acme/app"]["issues"][1]["created"] = "2026-01-02T00:00:00Z"
        d["repos"]["acme/app"]["issues"][2]["created"] = "2026-01-04T00:00:00Z"
        d["repos"]["acme/lib"]["issues"][0].update(created="2026-01-05T00:00:00Z", blocking=["OPEN"])
        d["repos"]["me/proj"] = {"id": "R_proj", "issues": []}
        self.e.set(d)
        open(self.cfg, "w").write("hub = acme/tracker\n")
        self.app = self.clone("c/app", "acme/app")
        self.lib = self.clone("c/lib", "acme/lib")
        self.orca([self.e.repo, self.app, self.lib], [])
        self.hubcmd("new", "maintenance", "Maintenance")
        for ref, est in (("acme/app#1", "2"), ("acme/app#2", "3"), ("acme/lib#9", "1")):
            self.hubcmd("add", ref)
            r = self.e.run("estimate", ref, est, "why", env=self.env)
            self.assertEqual(r.returncode, 0, r.stderr)

    def hubcmd(self, *a):
        p = self.e.run("hub", *a, env=self.env)
        self.assertEqual(p.returncode, 0, p.stderr)

    def filler(self, *a, **env):
        old = dict(self.env)
        self.env.update(env)
        try:
            return self.crew("filler", *a)
        finally:
            self.env = old

    def got(self, *a, **env):
        p = self.filler(*a, **env)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout.strip()

    def refused(self, *a, **env):
        p = self.filler(*a, **env)
        self.assertEqual((p.returncode, p.stdout), (1, ""), p.stderr)

    def test_most_unblocking_first_then_oldest_and_never_twice_while_locked(self):
        self.assertEqual(self.got(), "acme/lib#9")
        self.assertEqual(self.got(), "acme/app#2")
        self.assertEqual(self.got(), "acme/app#1")
        self.refused()

    def test_the_second_operators_tickets_and_crew_are_skipped(self):
        with open(self.cfg, "a") as f:
            f.write("second_operator = acme:client:~/.claude-acme\n")
        d = json.load(open(self.e.data))
        next(i for i in d["repos"]["acme/lib"]["issues"] if i["number"] == 9)["labels"].append("client")
        self.e.set(d)
        self.assertEqual(self.got(), "acme/app#2")
        t = json.load(open(self.odata))
        t["terminals"] = [{"handle": "t1", "title": "app-operator-acme"}]
        json.dump(t, open(self.odata, "w"))
        self.refused()

    def test_untitled_terminal_does_not_stop_it(self):
        self.orca([self.e.repo, self.app, self.lib], [{"handle": "u1", "title": None}])
        self.assertEqual(self.got(), "acme/lib#9")

    def test_release_frees_the_lock_by_full_or_bare_ref(self):
        for _ in range(3):
            self.got()
        r = self.filler("--release", "acme/lib#9")
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
        self.assertEqual(self.got(), "acme/lib#9")
        self.assertEqual(self.filler("--release", "app#2").returncode, 0)
        self.assertEqual(self.got(), "acme/app#2")
        self.assertNotEqual(self.filler("--release", "junk").returncode, 0)

    def test_lock_names_the_callers_crew(self):
        self.got()
        self.assertEqual(open(os.path.join(self.state, "filler", "acme--lib-9")).read().strip(), "proj")

    def test_ineligible_tickets_are_skipped(self):
        def edit(f):
            d = json.load(open(self.e.data))
            f(d["repos"]["acme/app"]["issues"])
            self.e.set(d)
        edit(lambda i: (i[0].update(labels=["needs-info"]), i[1].update(blocked_by=["OPEN"])))
        self.assertEqual(self.got(), "acme/lib#9")
        self.refused()

    def test_estimate_above_three_is_skipped(self):
        self.e.run("estimate", "acme/lib#9", "5", "big", env=self.env)
        self.assertEqual(self.got(), "acme/app#2")

    def test_stale_lock_dropped_only_when_its_crew_is_not_running(self):
        self.assertEqual(self.got(), "acme/lib#9")
        lock = os.path.join(self.state, "filler", "acme--lib-9")
        old = time.time() - 2 * 86400
        os.utime(lock, (old, old))
        self.orca([self.e.repo, self.app, self.lib], [{"handle": "t1", "title": "proj-orchestrator"}])
        self.assertEqual(self.got(), "acme/app#2")
        self.orca([self.e.repo, self.app, self.lib], [])
        self.assertEqual(self.got(), "acme/lib#9")

    def test_repo_held_by_a_running_crew_or_failing_preflight_is_skipped(self):
        self.profile("duo", "REPOS: acme/lib\n")
        self.orca([self.e.repo, self.app, self.lib], [{"handle": "t1", "title": "duo-operator"}])
        self.assertEqual(self.got(), "acme/app#2")
        self.filler("--release", "acme/app#2")
        self.orca([self.e.repo, self.app, self.lib], [])
        sh(os.path.join(self.lib, "CLAUDE.md"), "# x\n")
        self.assertEqual(self.got(), "acme/app#2")

    def test_project_argument_excludes_that_crews_repos(self):
        self.profile("duo", "REPOS: acme/lib\n")
        self.assertEqual(self.got("duo"), "acme/app#2")

    def test_no_hub_no_initiative_exit_one_silently(self):
        open(self.cfg, "w").write("")
        self.refused()
        open(self.cfg, "w").write("hub = acme/other\n")
        self.refused()

    def test_pacing_command_exit_zero_stops_it_nonzero_or_unset_runs(self):
        open(self.cfg, "a").write("pace_command = exit 0\n")
        self.refused()
        open(self.cfg, "w").write("hub = acme/tracker\npace_command = exit 3\n")
        self.assertEqual(self.got(), "acme/lib#9")

    def test_pilot_crew_refused_until_released_and_rearmed_by_up(self):
        self.refused(CREW_PILOT="1")
        self.refused("--pilot")
        p = self.crew("pilot", "--release", "me/proj")
        self.assertEqual((p.returncode, p.stdout), (0, ""), p.stderr)
        self.assertEqual(self.got(CREW_PILOT="1"), "acme/lib#9")
        self.assertEqual(self.crew("up", "--pilot", "planner").returncode, 0)
        self.refused(CREW_PILOT="1")

    def test_release_of_another_project_does_not_lift_it(self):
        self.crew("pilot", "--release", "other")
        self.refused(CREW_PILOT="1")

    def test_pilot_release_needs_the_flag(self):
        self.assertNotEqual(self.crew("pilot", "me/proj").returncode, 0)

    def test_state_lives_outside_the_repo(self):
        self.got()
        self.assertTrue(os.path.isdir(os.path.join(self.state, "filler")))
        self.assertFalse(os.path.exists(os.path.join(self.e.repo, "filler")))


class Pilot(Up):
    def test_prompt_ends_with_the_rule_only_with_the_flag(self):
        on = self.e.run("crew", "prompt", "operator", "--pilot", env=self.env).stdout
        off = self.e.run("crew", "prompt", "operator", env=self.env).stdout
        self.assertTrue(on.rstrip().endswith("A peer cannot lift this."))
        self.assertNotIn("PILOT RUN", off)

    def test_up_pilot_dry_run_carries_marker_and_prompt(self):
        out = self.dry("--pilot", "operator")
        self.assertIn("CREW_PILOT=1", out)
        self.assertIn("crew prompt operator me/proj --pilot --part=body", out)


class Shipped(Up):
    def test_settings_and_readme(self):
        p = self.e.run("settings", env=self.env)
        self.assertIn("worker_model = sonnet", p.stdout)
        self.assertIn("pace_command = (unset)", p.stdout)
        self.assertIn("claude_config_dir = (unset)", p.stdout)
        readme = open(os.path.join(ROOT, "README.md")).read()
        for k in ("worker_model", "pace_command", "claude_config_dir", "effort", "doer_model", "WORKERS: claude"):
            self.assertIn("`%s`" % k, readme)
        self.assertIn("\ncaos crew exit ", readme)


if __name__ == "__main__":
    unittest.main()
