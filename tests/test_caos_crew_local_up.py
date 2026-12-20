"""Seam: `caos crew up|down|status` on a local tracker, against stub orca; a gh call fails the test."""
import json
import os
import re
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_crew_local import Base  # noqa: E402
from test_caos_crew_up import ORCA  # noqa: E402


class Up(Base):
    def setUp(self):
        super().setUp()
        self.orca_path = os.path.join(self.e.bin, "orca")
        with open(self.orca_path, "w") as f:
            f.write(ORCA)
        os.chmod(self.orca_path, 0o755)
        self.odata, self.olog = os.path.join(self.root, "orca.json"), os.path.join(self.root, "orca.log")
        self.env.update(ORCA_STUB_DATA=self.odata, ORCA_STUB_LOG=self.olog, CAOS_STATE=os.path.join(self.root, "state"), HOME=self.root)
        self.orca()
        self.profile("app")

    def orca(self, *terminals, repos=None):
        terms = [{"handle": "t%d" % i, "title": t} for i, t in enumerate(terminals)]
        with open(self.odata, "w") as f:
            json.dump({"repos": [self.demo, self.other] if repos is None else repos, "terminals": terms}, f)

    def calls(self, verb):
        if not os.path.exists(self.olog):
            return []
        with open(self.olog) as f:
            return [c for c in map(json.loads, f) if c[:2] == ["terminal", verb]]

    def started(self):
        return [c[c.index("--title") + 1] for c in self.calls("create")]

    def ticket(self, front="", entries=(), body=""):
        """The project `solo`: one clone whose tracker holds this ticket alone."""
        d = os.path.join(self.trackers, "solo")
        if not os.path.isdir(d):
            os.makedirs(os.path.join(d, "log"))
            self.solo = self.clone("solo")
            self.profile("solo", repos=self.solo)
            self.orca(repos=[self.solo])
        with open(os.path.join(d, "001-t.md"), "w") as f:
            f.write("---\ntitle: T\n%s\n---\n%s" % (front, body))
        with open(os.path.join(d, "log", "001-t.md"), "w") as f:
            f.write("\n\n".join("## 2026-01-0%dT00:00:00Z %s owner\n\nx" % (i + 1, k) for i, k in enumerate(entries)))


class RoleSelection(Up):
    def selected(self, *a, **kw):
        """The role that the ticket starts, the same from a real start, a dry run and a dry run with no profile."""
        self.ticket(*a, **kw)
        profile = os.path.join(self.pdir, "solo.md")
        dry = self.ok("crew", "up", "solo", "--dry-run")
        os.rename(profile, profile + ".off")
        bare = self.ok("crew", "up", "--dry-run", cwd=self.solo)
        os.rename(profile + ".off", profile)
        counted = [re.findall(r"^(\w+): 1 ticket$", out, re.M) for out in (dry, bare)]
        self.assertEqual(counted[0], counted[1])
        if os.path.exists(self.olog):
            os.remove(self.olog)
        out = self.ok("crew", "up", "solo")
        real = ["wrangler" if t == "wrangler-solo" else t[len("solo-"):] for t in self.started()]
        self.assertEqual(real, counted[0])
        if not real:
            self.assertIn("nothing for a crew to start", out)
        return real

    def test_orchestrator_for_a_runnable_ticket(self):
        self.assertEqual(self.selected("status: ready-for-agent"), ["orchestrator"])
        self.assertEqual(self.selected("status: ready-for-agent\njira_status: To Do"), ["orchestrator"])
        self.assertEqual(self.selected("status: ready-for-agent\nassignee: ana"), [])
        self.assertEqual(self.selected("status: ready-for-agent", body="\n## Blocked by\n\n- 099\n"), [])

    def test_unlocker_for_triage_and_no_status(self):
        for f in ("status: needs-triage", "status:", "", "status: needs-triage\nassignee: ana"):
            self.assertEqual(self.selected(f), ["unlocker"], f)

    def test_needs_info_by_its_last_entry(self):
        for entries, want in (((), ["unlocker"]), (("question",), ["wrangler"]), (("question", "reply"), ["unlocker"]),
                              (("question", "reply", "question"), ["wrangler"]), (("question", "note"), []), (("brief",), [])):
            self.assertEqual(self.selected("status: needs-info", entries), want, entries)

    def test_wrangler_for_ready_for_human_whatever_its_log(self):
        for entries in ((), ("owner-step",), ("reply",)):
            self.assertEqual(self.selected("status: ready-for-human", entries), ["wrangler"], entries)

    def test_every_other_status_starts_nothing(self):
        for s in ("in-progress", "in-review", "in-qa", "pending-release", "done", "wontfix", "whatever"):
            self.assertEqual(self.selected("status: " + s), [], s)

    def test_an_unknown_board_status_starts_nothing(self):
        for s in ("ready-for-agent", "needs-triage", "needs-info", "ready-for-human", ""):
            self.assertEqual(self.selected("status: %s\njira_status: Blocked externally" % s), [], s)


class Start(Up):
    def test_starts_the_roles_with_work_and_names_the_wrangler(self):
        out = self.ok("crew", "up")
        self.assertEqual(self.started(), ["app-orchestrator", "app-unlocker", "wrangler-app"])
        self.assertIn("orchestrator launched", out)
        self.assertIn("wrangler-app", out)
        c = self.calls("create")[0]
        self.assertEqual(c[c.index("--worktree") + 1], "path:" + self.demo)

    def test_a_running_role_is_skipped(self):
        self.orca("app-orchestrator")
        self.assertIn("orchestrator already running (t0)", self.ok("crew", "up", "app"))
        self.assertEqual(self.started(), ["app-unlocker", "wrangler-app"])

    def test_tickets_of_every_clone_count(self):
        self.profile("app", repos="%s %s" % (self.demo, self.other))
        out = self.ok("crew", "up", "app", "--dry-run", cwd=self.root)
        self.assertIn("orchestrator: 8 tickets", out)
        self.assertIn("claude -n app-orchestrator", out)
        self.assertEqual(self.started(), [])

    def test_planner_refused_by_name(self):
        for a in (("app", "planner"), ("app", "operator", "planner"), ("app", "--dry-run", "planner")):
            self.assertIn("no planner", self.refused("crew", "up", *a))
        os.remove(os.path.join(self.pdir, "app.md"))
        self.assertIn("no planner", self.refused("crew", "up", "--dry-run", "planner"))
        self.assertEqual(self.started(), [])

    def test_second_operator_refused_by_name(self):
        self.settings("second_operator = acme:client:~/.claude-acme\n")
        self.assertIn("operator-acme", self.refused("crew", "up", "app", "operator-acme"))

    def test_operator_starts_by_name_with_or_without_work(self):
        self.ticket("status: in-review")
        self.ok("crew", "up", "solo", "operator")
        self.assertEqual(self.started(), ["solo-operator"])
        self.assertIn("claude -n solo-operator", self.ok("crew", "up", "solo", "operator", "--dry-run"))


class NoProfile(Up):
    def setUp(self):
        super().setUp()
        os.remove(os.path.join(self.pdir, "app.md"))

    def test_a_real_start_names_the_file_to_write(self):
        for a in (("up",), ("up", "demo-app"), ("up", "operator"), ("down",), ("status",)):
            err = self.refused("crew", *a)
            self.assertIn(os.path.join(self.pdir, "demo-app.md"), err, a)
            self.assertIn("REPOS: " + self.demo, err, a)
        self.assertEqual(self.started(), [])

    def test_the_clones_name_finds_the_profile_that_lists_it(self):
        self.profile("app")
        self.ok("crew", "up", "demo-app", "operator")
        self.assertEqual(self.started(), ["app-operator"])

    def test_another_name_is_not_the_clones_project(self):
        self.profile("app")
        for flags in ((), ("--dry-run",)):
            self.assertIn("typo", self.refused("crew", "up", "typo", *flags))


class Checks(Up):
    def fails(self, *why):
        err = self.refused("crew", "up", "app", "operator")
        for w in why:
            self.assertIn(w, err)
        self.assertEqual(self.started(), [])
        return err

    def test_a_clone_with_no_github_remote_and_no_agent_docs_passes(self):
        self.ok("crew", "up", "app", "operator")
        self.assertEqual(self.started(), ["app-operator"])

    def test_clone_does_not_exist(self):
        self.profile("app", repos="/no/such/clone")
        self.fails("/no/such/clone does not exist")

    def test_orca_does_not_know_the_clone(self):
        self.orca(repos=[self.other])
        self.fails("orca repo add --path " + self.demo)

    def test_no_tracker_folder(self):
        self.profile("app", repos=self.clone("no-tracker"))
        self.fails("no tracker folder")

    def test_tracker_folder_outside_a_git_repo(self):
        os.rename(os.path.join(self.trackers, ".git"), os.path.join(self.root, "gone"))
        self.fails(os.path.join(self.trackers, "demo-app"), "not inside a git repo")

    def test_config_dir_does_not_exist(self):
        self.profile("app", "CONFIG_DIR: ~/.claude-none")
        self.fails("CONFIG_DIR", os.path.join(self.root, ".claude-none"))

    def test_never_here_by_path_and_by_the_owner_of_a_github_remote(self):
        self.settings("never_here = %s\n" % os.path.join(self.root, "clones"))
        self.fails("never-here")
        self.settings("never_here = acme\n")
        self.ok("crew", "up", "app", "--dry-run")
        self.git(self.demo, "remote", "add", "gh", "https://github.com/Acme/demo-app.git")
        self.fails("never-here", "acme")

    def test_another_running_crew_on_the_same_clone(self):
        self.profile("rival", repos="%s %s/../demo-app" % (self.other, self.demo))
        self.orca("rival-unlocker")
        self.fails("crew rival is running", self.demo)

    def test_a_crew_on_another_clone_of_the_same_name_does_not_block(self):
        self.profile("rival", repos=self.clone("elsewhere/demo-app"))
        self.orca("rival-unlocker")
        self.ok("crew", "up", "app", "operator")

    def test_a_running_github_crew_on_the_clones_repo(self):
        self.git(self.demo, "remote", "add", "gh", "https://github.com/acme/demo-app.git")
        self.profile("web", repos="acme/demo-app")
        self.orca("web-operator")
        self.fails("crew web is running")

    def test_working_directory_orca_does_not_know(self):
        self.profile("app", "DIR: " + self.root)
        self.fails("orca repo add --path " + self.root)


class LaunchLine(Up):
    def prefix(self):
        out = self.ok("crew", "up", "app", "orchestrator", "unlocker", "operator", "--dry-run")
        lines = [l for l in out.splitlines() if "claude -n" in l]
        self.assertEqual(len(lines), 3)
        found = {(re.findall(r"CLAUDE_CONFIG_DIR=(\S+) CREW_ROLE=", l) or [None])[0] for l in lines}
        self.assertEqual(len(found), 1, found)
        return found.pop()

    def test_config_dir_unset_set_and_over_the_setting(self):
        mine = os.path.join(self.root, ".claude-app")
        os.mkdir(mine)
        self.assertIsNone(self.prefix())
        self.settings("claude_config_dir = /x/stock\n")
        self.assertEqual(self.prefix(), "/x/stock")
        self.profile("app", "CONFIG_DIR: ~/.claude-app")
        self.assertEqual(self.prefix(), mine)
        self.settings("")
        self.assertEqual(self.prefix(), mine)

    def test_a_home_relative_setting_is_expanded(self):
        self.settings("claude_config_dir = ~/.claude-x\n")
        self.assertEqual(self.prefix(), os.path.join(self.root, ".claude-x"))


class DownStatus(Up):
    TERMS = ("app-orchestrator", "app-unlocker", "other-operator", "app-worker-demo-app-074", "wrangler")

    def test_status(self):
        self.orca(*self.TERMS)
        want = [["orchestrator", "running", "(t0)"], ["operator", "down"], ["unlocker", "running", "(t1)"],
                ["worker", "demo-app/074", "running", "(t3)"]]
        self.assertEqual([l.split() for l in self.ok("crew", "status", "app", cwd=self.root).splitlines()], want)
        self.assertEqual([l.split() for l in self.ok("crew", "status").splitlines()], want)

    def test_down_closes_this_crew_with_the_orchestrator_last(self):
        self.orca(*self.TERMS)
        self.assertIn("demo-app/074 worker closed", self.ok("crew", "down"))
        self.assertEqual([c[c.index("--terminal") + 1] for c in self.calls("close")], ["t3", "t1", "t0"])

    def test_down_one_role(self):
        self.orca(*self.TERMS)
        self.ok("crew", "down", "app", "unlocker", cwd=self.root)
        self.assertEqual([c[c.index("--terminal") + 1] for c in self.calls("close")], ["t1"])

    def test_a_pilot_session_closes_nothing_before_the_release(self):
        self.orca(*self.TERMS)
        self.env.update(ORCA_TERMINAL_HANDLE="t1", CREW_PILOT="1", CREW_PROJECT="app")
        for a in (("down",), ("down", "app", "unlocker"), ("exit",)):
            self.assertIn("caos crew pilot --release app", self.refused("crew", *a))
        self.assertEqual(self.calls("close"), [])
        self.ok("crew", "pilot", "--release", "app")
        self.ok("crew", "down", "app", "orchestrator")
        self.assertEqual([c[c.index("--terminal") + 1] for c in self.calls("close")], ["t0"])
        self.ok("crew", "exit")
        end = time.time() + 15
        while len(self.calls("close")) < 2 and time.time() < end:
            time.sleep(0.05)
        self.assertEqual([c[c.index("--terminal") + 1] for c in self.calls("close")], ["t0", "t1"])
        self.ok("crew", "up", "app", "--pilot", "operator")
        for a in (("down",), ("exit",)):
            self.assertIn("caos crew pilot --release app", self.refused("crew", *a))
        self.assertEqual(len(self.calls("close")), 2)


if __name__ == "__main__":
    unittest.main()
