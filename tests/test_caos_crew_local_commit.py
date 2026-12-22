"""Seam: `COMMIT: owner` in a local profile: the rendered prompts and `caos crew commit-step`; a gh call fails the test."""
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_crew_local_worker import Worker, REF  # noqa: E402

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "crew-local-golden")
ROLES = ("orchestrator", "worker", "unlocker", "operator")


class Prompts(Worker):
    def render(self, *lines):
        self.profile("app", *lines, repos="%s %s" % (self.demo, self.other))
        out = {r: self.ok("crew", "prompt", r, "app") for r in ROLES}
        out["wrangler"] = self.ok("crew", "prompt", "wrangler-app")
        return {k: v.replace(self.demo, "@DEMO@").replace(self.other, "@OTHER@") for k, v in out.items()}

    def test_without_the_key_the_prompts_are_unchanged(self):
        for variant, lines in (("plain", ()), ("pr", ("PR_COMMAND: post-pr --draft",))):
            for role, text in self.render(*lines).items():
                path = os.path.join(GOLDEN, "%s-%s.txt" % (variant, role))
                with open(path) as f:
                    self.assertEqual(text, f.read(), path)

    def test_the_owner_commits(self):
        out = self.render("COMMIT: owner", "PR_COMMAND: post-pr --draft")
        w, o = out["worker"], out["orchestrator"]
        self.assertNotIn("Commit each verified unit", w)
        self.assertIn("Never run `git commit`", w)
        self.assertIn("git add", w)
        self.assertIn("staged, not committed", w)
        self.assertIn("proposed commit message", w)
        self.assertNotIn("commit sha", w)
        self.assertIn("Never run `git commit`", o)
        self.assertIn("git diff --cached", o)
        self.assertIn("stage them", o)
        self.assertIn("caos crew commit-step app <ref>", o)
        self.assertLess(o.index("commit-step"), o.index("`post-pr --draft`"))
        self.assertIn("OWNER <ref>", o)
        for r in ("worker", "orchestrator", "unlocker", "operator"):
            self.assertNotIn("commits on ticket branches", out[r], r)
            self.assertIn("no agent runs `git commit`", out[r], r)
        self.assertIn("commit step", out["wrangler"])
        self.assertIn("git -C", out["wrangler"])
        self.assertIn("git status --short", out["wrangler"])
        self.assertLess(out["wrangler"].index("git status --short"), out["wrangler"].index("ready-for-agent", out["wrangler"].index("git status --short")))

    def test_the_wrangler_of_other_projects_is_not_told_about_commit_steps(self):
        self.profile("app")
        self.assertNotIn("commit step", self.ok("crew", "prompt", "wrangler-app"))

    def test_the_orchestrator_without_a_pr_command_still_stops_at_the_step(self):
        o = self.render("COMMIT: owner")["orchestrator"]
        self.assertIn("commit-step", o)
        self.assertIn("branch stays local", o)


class Invalid(Worker):
    def test_a_bad_value_names_the_key(self):
        for v in ("agent", "Owner", ""):
            self.profile("app", "COMMIT: " + v)
            for a in (("prompt", "worker", "app"), ("state", "app")):
                err = self.refused("crew", *a)
                self.assertIn("COMMIT", err)
                self.assertIn("app: ", err)

    def test_owner_is_accepted(self):
        self.profile("app", "COMMIT: owner")
        self.ok("crew", "state", "app")


class Step(Worker):
    def setUp(self):
        super().setUp()
        self.profile("app", "COMMIT: owner")
        self.worker()
        (self.wt,) = self.worktrees()
        self.mark = os.path.join(self.wt, "f.txt")
        self.fixture_path = self.path()
        self.logfile = os.path.join(os.path.dirname(self.fixture_path), "log", os.path.basename(self.fixture_path))

    def stage(self):
        with open(self.mark, "w") as f:
            f.write("x\n")
        self.git(self.wt, "add", "f.txt")

    def log_text(self):
        if not os.path.exists(self.logfile):
            return ""
        with open(self.logfile) as f:
            return f.read()

    def msgfile(self):
        return os.path.join(self.git(self.wt, "rev-parse", "--absolute-git-dir").strip(), "CAOS_COMMIT_MSG")

    def test_staged_change_makes_message_entry_and_ready_for_human(self):
        self.stage()
        self.ok("crew", "commit-step", "app", REF, stdin="[FEAT] Alpha\n- Does alpha.\n")
        with open(self.msgfile()) as f:
            self.assertEqual(f.read(), "[FEAT] Alpha\n- Does alpha.\n")
        cmd = "git -C %s commit -F %s" % (self.wt, self.msgfile())
        log = self.log_text()
        self.assertRegex(log, r"## \S+ owner-step \S+\n")
        self.assertIn(cmd, log)
        self.assertIn("committed", log)
        self.assertIn("[FEAT] Alpha", log)
        self.assertEqual(self.status(), "ready-for-human")
        self.assertEqual(self.git(self.wt, "log", "--format=%s", "-1").strip(), "seed")
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True, env=dict(os.environ, **self.env))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.git(self.wt, "log", "--format=%B", "-1").strip(), "[FEAT] Alpha\n- Does alpha.")
        self.assertEqual(self.git(self.wt, "diff", "--cached", "--name-only"), "")

    def test_nothing_staged_writes_nothing(self):
        before = (self.log_text(), self.status(), self.git(self.trackers, "log", "--format=%H"))
        with open(self.mark, "w") as f:
            f.write("unstaged\n")
        err = self.refused("crew", "commit-step", "app", REF, stdin="[FEAT] A\n")
        self.assertIn("nothing staged", err)
        self.assertFalse(os.path.exists(self.msgfile()))
        self.assertEqual((self.log_text(), self.status(), self.git(self.trackers, "log", "--format=%H")), before)

    def test_empty_message_is_refused(self):
        self.stage()
        self.refused("crew", "commit-step", "app", REF, stdin="  \n")
        self.assertFalse(os.path.exists(self.msgfile()))
        self.assertEqual(self.status(), "in-progress")

    def test_a_profile_without_the_key_refuses(self):
        self.stage()
        self.profile("app")
        self.assertIn("COMMIT", self.refused("crew", "commit-step", "app", REF, stdin="[FEAT] A\n"))
        self.assertEqual(self.status(), "in-progress")

    def test_no_worktree_is_refused(self):
        self.stage()
        self.assertIn("no worktree", self.refused("crew", "commit-step", "app", "demo-app/002", stdin="[FEAT] A\n"))


if __name__ == "__main__":
    unittest.main()
