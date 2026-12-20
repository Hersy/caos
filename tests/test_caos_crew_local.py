"""Seam: `caos crew prompt|state|watch` for a profile whose REPOS are paths of clones, over the fixture tracker in a temporary git repo; a gh call fails the test."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_pending import CAOS, Env, data  # noqa: E402
from test_caos_pending_local import FIXTURE  # noqa: E402
from test_caos_ticket_set import WHO  # noqa: E402

ROLES = ("orchestrator", "worker", "unlocker", "operator")
TRACKER_DIR = '''#!/bin/sh
c=$(git -C "$1" rev-parse --path-format=absolute --git-common-dir) || exit 1
d="$TRACKERS/$(basename "$(dirname "$c")")"
[ -d "$d" ] && echo "$d"
'''


class Base(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.trackers = os.path.join(self.root, "trackers")
        shutil.copytree(FIXTURE, self.trackers)
        self.git(self.trackers, "init", "-q")
        self.git(self.trackers, "add", "-A")
        self.git(self.trackers, "commit", "-q", "-m", "seed")
        self.demo, self.other = self.clone("demo-app"), self.clone("other-app")
        self.e = Env(self, data())
        stub = os.path.join(self.e.bin, "tracker-dir")
        with open(stub, "w") as f:
            f.write(TRACKER_DIR)
        os.chmod(stub, 0o755)
        self.pdir = os.path.join(self.root, "projects")
        os.mkdir(self.pdir)
        self.cfg = os.path.join(self.root, "settings")
        self.settings("")
        self.env = dict(WHO, CAOS_CONFIG=self.cfg, CAOS_PROJECTS=self.pdir, CAOS_CREW_POLL="0.05", TRACKERS=self.trackers)

    def tearDown(self):
        self.assertEqual(self.e.calls(), [], "a local project called gh")

    def git(self, d, *a):
        return subprocess.run(["git", "-C", d, *a], check=True, capture_output=True, text=True, env=dict(os.environ, **WHO)).stdout

    def clone(self, name, remote="https://example.com/x/y.git"):
        d = os.path.join(self.root, "clones", name)
        os.makedirs(d)
        self.git(d, "init", "-q")
        self.git(d, "remote", "add", "origin", remote)
        self.git(d, "commit", "-q", "--allow-empty", "-m", "seed")
        return d

    def settings(self, text):
        with open(self.cfg, "w") as f:
            f.write("tracker_dir_command = tracker-dir\n" + text)

    def profile(self, name, *lines, repos=None):
        with open(os.path.join(self.pdir, name + ".md"), "w") as f:
            f.write("\n".join(("REPOS: " + (repos or self.demo),) + lines) + "\n")

    def caos(self, *a, cwd=None, stdin=""):
        return self.e.run(*a, env=self.env, cwd=cwd or self.demo, stdin=stdin)

    def ok(self, *a, **kw):
        p = self.caos(*a, **kw)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def refused(self, *a, **kw):
        p = self.caos(*a, **kw)
        self.assertNotEqual(p.returncode, 0, p.stdout)
        self.assertEqual(p.stdout, "")
        self.assertNotIn("Traceback", p.stderr)
        return p.stderr


class Profile(Base):
    def refusal(self, *lines, repos=None):
        self.profile("app", *lines, repos=repos)
        out = [self.refused("crew", *a) for a in (("prompt", "worker", "app"), ("state", "app"), ("watch", "app", "0" * 12))]
        self.assertEqual(len(set(out)), 1, out)
        self.assertIn("app: ", out[0])
        return out[0]

    def test_paths_mixed_with_github_repos(self):
        self.assertIn("mixes", self.refusal(repos=self.demo + " acme/alpha"))
        self.assertIn("mixes", self.refusal("SHARED: " + self.demo, repos="acme/alpha"))

    def test_shared_or_initiative_beside_paths(self):
        self.assertIn("SHARED", self.refusal("SHARED: acme/hub"))
        self.assertIn("INITIATIVE", self.refusal("INITIATIVE: acme/tracker#9"))

    def test_branch_without_number_or_key(self):
        self.assertIn("BRANCH", self.refusal("BRANCH: feature/{slug}"))
        for b in ("{num}", "{key}/{slug}"):
            self.profile("app", "BRANCH: " + b)
            self.ok("crew", "state", "app")

    def test_a_clone_with_no_tracker_folder(self):
        bare = self.clone("no-tracker")
        err = self.refusal(repos="%s %s" % (self.demo, bare))
        self.assertIn(bare, err)
        self.assertIn("tracker_dir_command", err)

    def test_a_clone_that_does_not_exist(self):
        self.assertIn("/no/such/clone", self.refusal(repos="/no/such/clone"))

    def test_one_wrangler_on_two_configuration_directories(self):
        self.profile("two", "WRANGLER: desk", "CONFIG_DIR: ~/.claude-b", repos=self.other)
        err = self.refusal("WRANGLER: desk", "CONFIG_DIR: ~/.claude-a")
        for w in ("two", "desk", "CONFIG_DIR"):
            self.assertIn(w, err)
        self.assertIn("CONFIG_DIR", self.refusal("WRANGLER: desk"))
        self.profile("two", "CONFIG_DIR: ~/.claude-b", repos=self.other)  # the project's name is the default WRANGLER
        self.assertIn("CONFIG_DIR", self.refusal("WRANGLER: two"))

    def test_one_wrangler_on_one_configuration_directory(self):
        self.profile("two", "WRANGLER: desk", "CONFIG_DIR: ~/.claude-a", repos=self.other)
        self.profile("app", "WRANGLER: desk", "CONFIG_DIR: %s/" % os.path.expanduser("~/.claude-a"))
        self.ok("crew", "state", "app")
        self.settings("claude_config_dir = ~/.claude-a\n")
        self.profile("app", "WRANGLER: desk")
        self.ok("crew", "state", "app")

    def test_a_bad_wrangler_name(self):
        self.assertIn("WRANGLER", self.refusal("WRANGLER: two words"))

    def test_a_home_relative_path(self):
        self.env["HOME"] = self.root
        self.profile("app", repos="~/clones/demo-app")
        self.assertEqual(self.ok("crew", "state", "app"), self.ok("crew", "state"))


class NoArgument(Base):
    def test_the_profile_that_lists_the_clone(self):
        self.profile("app")
        self.profile("another", repos=self.other)
        self.assertIn("app-orchestrator", self.ok("crew", "prompt", "worker"))
        self.assertIn("another-orchestrator", self.ok("crew", "prompt", "worker", cwd=self.other))
        s = self.ok("crew", "state").strip()
        self.assertEqual(s, self.ok("crew", "state", "app").strip())
        self.assertNotEqual(s, self.ok("crew", "state", cwd=self.other).strip())
        self.assertEqual(self.ok("crew", "watch", "0" * 12), "changed: %s\n" % s)

    def test_from_a_worktree_of_the_clone(self):
        self.profile("app")
        wt = os.path.join(self.root, "wt")
        self.git(self.demo, "worktree", "add", "-q", wt)
        self.assertEqual(self.ok("crew", "state", cwd=wt), self.ok("crew", "state", "app"))

    def test_a_listed_clone_with_a_github_remote(self):
        d = self.clone("gh-app", "https://github.com/me/gh-app.git")
        os.mkdir(os.path.join(self.trackers, "gh-app"))
        self.profile("app", repos=d)
        self.assertEqual(self.ok("crew", "state", cwd=d), self.ok("crew", "state", "app"))

    def test_no_profile_names_the_file_to_write(self):
        self.profile("another", repos=self.other)
        for a in (("prompt", "worker"), ("state",), ("watch", "0" * 12)):
            err = self.refused("crew", *a)
            self.assertIn(os.path.join(self.pdir, "demo-app.md"), err)
            self.assertIn("REPOS: " + self.demo, err)

    def test_two_profiles_listing_the_clone(self):
        self.profile("app")
        self.profile("copy")
        err = self.refused("crew", "state")
        self.assertIn("app, copy", err)


class Fingerprint(Base):
    def setUp(self):
        super().setUp()
        self.profile("app", repos="%s %s" % (self.demo, self.other))

    def state(self):
        s = self.ok("crew", "state", "app").strip()
        self.assertRegex(s, r"\A[0-9a-f]{12}\Z")
        return s

    def edit(self, name, old, new):
        path = os.path.join(self.trackers, name)
        with open(path) as f:
            text = f.read()
        self.assertIn(old, text)
        with open(path, "w") as f:
            f.write(text.replace(old, new, 1))

    def log(self, ref, kind, text="x"):
        self.ok("ticket", "log", ref, kind, stdin=text)

    def test_stable(self):
        self.assertEqual(self.state(), self.state())

    def test_changes_on_status_board_status_assignee_and_blocker(self):
        seen = [self.state()]
        for new in ("status: ready-for-human", "status: ready-for-human\njira_status: In QA",
                    "status: ready-for-human\njira_status: In QA\nassignee: ana"):
            old = "status: ready-for-agent" if len(seen) == 1 else "status: ready-for-human"
            self.edit("demo-app/001-alpha.md", old, new)
            seen.append(self.state())
        self.edit("demo-app/002-beta.md", "- 001", "- 001\n- 003")
        seen.append(self.state())
        self.edit("other-app/001-x.md", "status: ", "status: x")
        seen.append(self.state())
        self.assertEqual(len(set(seen)), len(seen), seen)

    def test_changes_when_a_ticket_opens_or_closes(self):
        base = self.state()
        self.edit("demo-app/003-done.md", "status: done", "status: needs-triage")
        self.assertNotEqual(self.state(), base)
        self.edit("demo-app/003-done.md", "status: needs-triage", "status: wontfix")
        self.assertEqual(self.state(), base)

    def test_body_edits_do_not_change_it(self):
        base = self.state()
        self.edit("demo-app/001-alpha.md", "# Alpha", "# Alpha\n\nMore text.")
        self.assertEqual(self.state(), base)

    def test_a_log_entry_changes_it_only_on_tickets_that_wait_on_the_owner(self):
        seen = [self.state()]
        for ref, kind in (("demo-app/010", "question"), ("demo-app/010", "reply"), ("demo-app/009", "owner-step")):
            self.log(ref, kind)
            seen.append(self.state())
        self.assertEqual(len(set(seen)), len(seen), seen)
        self.log("demo-app/008", "handoff")
        self.log("demo-app/001", "brief")
        self.assertEqual(self.state(), seen[-1])

    def test_watch_wakes_on_a_reply_and_not_on_a_handoff(self):
        s = self.state()
        w = subprocess.Popen([sys.executable, CAOS, "crew", "watch", "app", s], cwd=self.demo, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             env=dict(os.environ, PATH=self.e.bin + os.pathsep + os.environ["PATH"], GH_STUB_DATA=self.e.data, GH_STUB_LOG=self.e.log, **self.env))
        self.addCleanup(w.kill)
        self.log("demo-app/008", "handoff")
        os.rename(self.trackers, self.trackers + ".gone")  # a folder that is briefly away is not a change
        time.sleep(0.5)
        os.rename(self.trackers + ".gone", self.trackers)
        time.sleep(0.5)
        self.assertIsNone(w.poll())
        self.log("demo-app/010", "reply")
        out, err = w.communicate(timeout=10)
        self.assertEqual((w.returncode, out), (0, "changed: %s\n" % self.state()), err)


class Prompts(Base):
    def prompts(self, *lines, roles=ROLES):
        self.profile("app", *lines, repos="%s %s" % (self.demo, self.other))
        return {r: self.ok("crew", "prompt", r, "app") for r in roles}

    def test_true_for_a_local_tracker(self):
        for r, out in self.prompts("PR_COMMAND: post-pr --draft").items():
            for bad in (r"\bgh\b", r"GitHub only", r"(?i)planner|grill", r"@@|\{\{", r"<owner>/<repo>", r"(?i)\blabel", r"\n\n\n", r"#N\b|#n\b", r"caos hub|filler"):
                self.assertIsNone(re.search(bad, out), "%s: %s" % (r, bad))
            for good in ("<folder>/<number>", "demo-app/074", "caos ticket show <ref>", "caos ticket set <ref> <status>", "caos ticket log <ref> <kind>",
                         "caos estimate <ref>", "never by editing a file", "take the steps the tool names", "caos crew state app", "app-orchestrator", "wrangler-app",
                         "demo-app: " + self.demo, "other-app: " + self.other):
                self.assertIn(good, out, r)

    def test_limits_of_the_owners_approval(self):
        for r, out in self.prompts().items():
            line = next(l for l in out.splitlines() if l.startswith("LIMITS"))
            for w in ("worktrees", "commits", "status changes", "pull request", "any other system", "owner's yes", "merge", "build or ship", "reply to a person"):
                self.assertIn(w, line, r)

    def test_questions_for_the_owner_are_entries(self):
        for r, out in self.prompts().items():
            self.assertRegex(out, r"open design question, a split and a missing ticket are each a `question` entry", r)

    def test_orchestrator_delivers_with_pr_command(self):
        out = self.prompts("PR_COMMAND: post-pr --draft")["orchestrator"]
        self.assertIn("`post-pr --draft`", out)
        self.assertNotIn("branch stays local", out)
        self.assertLess(out.index("caos:code-review: Standards"), out.index("`post-pr --draft`"))
        self.assertLess(out.index("`post-pr --draft`"), out.index("`caos ticket set <ref> in-review`"))

    def test_orchestrator_leaves_the_branch_local_without_pr_command(self):
        out = self.prompts()["orchestrator"]
        self.assertIn("branch stays local", out)
        self.assertIn("name in an `evidence` entry", out)
        self.assertNotIn("PR_COMMAND", out)
        self.assertIn("`caos ticket set <ref> in-review`", out)

    def test_orchestrator_posts_once_and_retries_no_missing_decision(self):
        out = self.prompts("PR_COMMAND: post-pr")["orchestrator"]
        self.assertIn("the branch already has one, skip to c", out)
        self.assertIn("A missing decision is not a failure", out)

    def test_orchestrator_knows_what_drained_means(self):
        line = next(l for l in self.prompts()["orchestrator"].splitlines() if l.startswith("DRAINED"))
        for w in ("in review", "in QA", "waiting for release"):
            self.assertIn(w, line)

    def test_workers_claude_still_gets_orca_workers(self):
        want = self.prompts("WORKERS_MAX: 5")["orchestrator"]
        out = self.prompts("WORKERS_MAX: 5", "WORKERS: claude")["orchestrator"]
        self.assertEqual(out, want)
        self.assertIn("caos crew worker app <ref>", out)
        self.assertIn("caos crew worker --close app <ref>", out)
        self.assertIn("at most 5 running", out)
        self.assertIn("never a subagent for a ticket", out)
        self.assertNotIn("subagent_model", out)
        self.assertNotIn("one subagent each", out)

    def test_worker_commits_never_pushes_and_ends_with_a_handoff(self):
        out = self.prompts("BASE: develop", "BRANCH: feature/{key}-{slug}")["worker"]
        self.assertIn("Never push", out)
        self.assertIn("caos ticket log <ref> handoff", out)
        self.assertIn("feature/{key}-{slug}", out)
        self.assertIn("develop", out)
        self.assertIn("t/{num}-{slug}", self.prompts()["worker"])

    def test_unlocker_triages_statuses_into_briefs(self):
        out = self.prompts()["unlocker"]
        self.assertIn("caos ticket log <ref> brief", out)
        self.assertIn("no status", out)

    def test_operator_account_and_profile_rules(self):
        self.settings("browser_accounts = operator:me@example.com\n")
        out = self.prompts("", "## all", "ALL-RULE", "## operator", "OP-RULE")
        self.assertIn("me@example.com", out["operator"])
        self.assertIn("OP-RULE", out["operator"])
        self.assertNotIn("OP-RULE", out["worker"])
        self.assertIn("ALL-RULE", out["worker"])

    def test_wrangler_from_the_profile(self):
        for r, out in self.prompts("WRANGLER: desk").items():
            self.assertIn("wrangler-desk", out, r)
            self.assertNotIn("wrangler-app", out, r)

    def test_open_and_body_make_the_whole(self):
        for r, out in self.prompts().items():
            parts = [self.ok("crew", "prompt", r, "app", "--part=" + x) for x in ("open", "body")]
            self.assertEqual("".join(parts), out)
            self.assertEqual(parts[0].count("\n"), 1)

    def test_pilot_units_are_the_local_ones(self):
        self.profile("app")
        out = self.ok("crew", "prompt", "orchestrator", "app", "--pilot")
        self.assertIn("PILOT RUN", out)
        for rule in ("failed or refused dispatch", "nothing to do", "wins over DRAINED and WHEN DONE", "no `caos crew down`", "no `caos crew exit`",
                     "`caos crew pilot --release app`", "never without the owner's words"):
            self.assertIn(rule, out)
        self.assertNotIn("planner", out)

    def test_no_planner_and_no_second_operator(self):
        self.settings("second_operator = acme:client:~/.claude-acme\n")
        self.profile("app")
        self.assertIn("planner", self.refused("crew", "prompt", "planner", "app"))
        self.assertIn("operator-acme", self.refused("crew", "prompt", "operator-acme", "app"))
        self.assertNotIn("acme", self.ok("crew", "prompt", "orchestrator", "app"))


class OtherCommands(Base):
    """A local profile does not disturb the GitHub side."""

    def test_the_first_wrangler_skips_local_profiles(self):
        self.profile("app")
        self.profile("web", repos="acme/web")
        out = self.ok("crew", "prompt", "wrangler")
        self.assertIn("acme/web", out)
        self.assertNotIn(self.demo, out)


if __name__ == "__main__":
    unittest.main()
