"""Seam: the wrangler of local projects, `wrangler-<name>`, against stub orca; a gh call fails the test."""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_crew_local_up import Up  # noqa: E402


class Wrangler(Up):
    def setUp(self):
        super().setUp()
        self.base = os.path.join(self.root, "wr")
        self.env["CREW_WRANGLER_DIR"] = self.base
        os.mkdir(os.path.join(self.root, ".claude-d"))
        self.profile("app", "WRANGLER: desk", "CONFIG_DIR: ~/.claude-d")
        self.profile("two", "WRANGLER: desk", "CONFIG_DIR: ~/.claude-d", repos=self.other)

    def sets(self):
        with open(self.olog) as f:
            return [c for c in map(json.loads, f) if c[:2] == ["worktree", "set"]]

    def test_launch(self):
        self.assertIn("wrangler-desk launched", self.ok("crew", "up", "wrangler-desk", cwd=self.root))
        (c,) = self.calls("create")
        self.assertEqual(c[c.index("--title") + 1], "wrangler-desk")
        self.assertEqual(c[c.index("--worktree") + 1], "path:" + self.base + "-desk")
        cmd = c[c.index("--command") + 1]
        for w in ("CLAUDE_CONFIG_DIR=%s/.claude-d " % self.root, "CREW_WRANGLER=wrangler-desk", "crew prompt wrangler-desk", "claude -n wrangler-desk"):
            self.assertIn(w, cmd)
        (s,) = self.sets()
        self.assertEqual(s[s.index("--display-name") + 1], "WRANGLER-desk")

    def test_modes_and_models(self):
        self.settings("role_modes = wrangler:auto\nrole_models = wrangler:sonnet\n")
        out = self.ok("crew", "up", "wrangler-desk", "--dry-run")
        self.assertIn("--permission-mode auto", out)
        self.assertIn("--model sonnet", out)

    def test_running_down_status(self):
        self.orca("wrangler-desk", "wrangler", "app-operator")
        self.assertIn("already running (t0)", self.ok("crew", "up", "wrangler-desk"))
        self.assertEqual(self.started(), [])
        self.assertRegex(self.ok("crew", "status", "app"), r"(?m)^wrangler-desk +running \(t0\)$")
        self.assertRegex(self.ok("crew", "status", "wrangler-desk"), r"running \(t0\)")
        self.ok("crew", "down", "app")
        self.assertEqual([c[c.index("--terminal") + 1] for c in self.calls("close")], ["t2"])
        self.ok("crew", "down", "wrangler-desk")
        self.assertEqual([c[c.index("--terminal") + 1] for c in self.calls("close")], ["t2", "t0"])

    def test_status_outside_a_repo_lists_it(self):
        self.orca("wrangler-desk", "wrangler", "wrangler-nobody", "zsh")
        out = self.ok("crew", "status", cwd=self.root)
        self.assertEqual([l.split()[0] for l in out.splitlines()], ["wrangler-desk", "wrangler"])

    def test_bad_configuration_directory_starts_nothing(self):
        for value, why in (("~/.claude-none", ".claude-none is not a directory"), ("~", "both need the same CONFIG_DIR")):
            self.profile("app", "WRANGLER: desk", "CONFIG_DIR: " + value)
            if value != "~":
                self.profile("two", "WRANGLER: desk", "CONFIG_DIR: " + value, repos=self.other)
            self.assertIn(why, self.refused("crew", "up", "wrangler-desk"))
        self.assertEqual(self.started(), [])

    def test_state_covers_both_profiles(self):
        s = self.ok("crew", "state", "wrangler-desk")
        self.ok("ticket", "set", "other-app/001", "needs-triage", cwd=self.other)
        self.assertNotEqual(self.ok("crew", "state", "wrangler-desk"), s)
        self.assertEqual(self.ok("crew", "watch", "wrangler-desk", "0" * 12), "changed: " + self.ok("crew", "state", "wrangler-desk"))

    def test_up_project_starts_it_only_for_owner_items(self):
        for front, entries, want in (("status: needs-info", ("question",), ["wrangler-solo"]), ("status: ready-for-human", (), ["wrangler-solo"]),
                                     ("status: needs-info", ("question", "reply"), ["solo-unlocker"])):
            self.ticket(front, entries)
            if os.path.exists(self.olog):
                os.remove(self.olog)
            self.ok("crew", "up", "solo")
            self.assertEqual(self.started(), want)

    def test_sync_and_overdue_keep_to_their_own_list(self):
        item = {"step": "s", "how_long": "1 min", "reply": "ok"}
        lists = {"": "acme/alpha#1", "wrangler-desk": "demo-app/010"}
        for who, ref in lists.items():
            self.env["CREW_WRANGLER"] = who
            self.ok("crew", "wrangler-sync", stdin=json.dumps([dict(item, ref=ref)]))
            other = next(r for r in lists.values() if r != ref)
            self.refused("crew", "wrangler-sync", stdin=json.dumps([dict(item, ref=other)]))
        for who, ref in lists.items():
            path = os.path.join(self.base + who[len("wrangler"):], "waiting.json")
            with open(path) as f:
                (x,) = json.load(f)
            self.assertEqual(x["ref"], ref)
            with open(path, "w") as f:
                json.dump([dict(x, listed_at="2026-01-01T00:00:00Z")], f)
        for who, ref in lists.items():
            self.env["CREW_WRANGLER"] = who
            self.assertIn(ref, self.ok("crew", "wrangler-overdue", ref))
            self.assertEqual(self.caos("crew", "wrangler-overdue", next(r for r in lists.values() if r != ref)).returncode, 1)
        self.assertEqual([s[s.index("--display-name") + 1] for s in self.sets()], ["WRANGLER \u00b7 1 waiting", "WRANGLER-desk \u00b7 1 waiting"])

    def test_prompt(self):
        out = self.ok("crew", "prompt", "wrangler-desk")
        for w in ("caos ticket log <ref> reply", "<folder>/<number>", self.demo, self.other, "caos crew watch wrangler-desk <S>", "`question`", "`owner-step`"):
            self.assertIn(w, out)
        self.assertIn("a worker's branch the orchestrator has not reviewed: set ready-for-agent", out)
        for bad in (r"\bgh\b", r"GitHub", r"@@", r"owner/repo", r"(?i)\blabel|grill"):
            self.assertIsNone(re.search(bad, out), bad)
        for r in ("orchestrator", "worker"):
            self.assertIn("OWNER <ref> to wrangler-desk", self.ok("crew", "prompt", r, "app"))

    def test_first_wrangler_has_no_local_scope(self):
        self.assertIn("no project profile", self.refused("crew", "up", "wrangler"))
        self.profile("web", repos="acme/web")
        out = self.ok("crew", "prompt", "wrangler")
        self.assertIn("acme/web", out)
        self.assertNotIn(self.demo, out)


if __name__ == "__main__":
    unittest.main()
