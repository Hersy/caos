"""Seam: `caos crew` wrangler verbs as a subprocess against stub gh, orca and claude, and a fixture status database."""
import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_crew import data  # noqa: E402
from test_caos_crew_up import AI, Up  # noqa: E402
from test_caos_pending import CAOS, issue  # noqa: E402

RUNNING = {"handle": "w1", "title": "wrangler"}
ONE = {"ref": "acme/alpha#1", "step": "Paste the key", "how_long": "2 min", "reply": "done"}
TWO = {"ref": "acme/alpha#2", "step": "Tap OK", "how_long": "1 min", "reply": "ok"}


def stamp(ago):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - ago))


class Wrangler(Up):
    def setUp(self):
        super().setUp()
        self.wdir = os.path.join(os.path.realpath(self.e.dir), "wr")
        self.waiting = os.path.join(self.wdir, "waiting.json")
        self.env["CREW_WRANGLER_DIR"] = self.wdir
        self.env["CREW_ORCA_DB"] = os.path.join(self.e.dir, "none.db")
        self.profile("main", "REPOS: proj\nOWNER: me\n")

    def ok(self, *a, **k):
        p = self.crew(*a, **k)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def verbs(self, *verb):
        return [c for c in self.calls() if c[:2] == list(verb)]

    def clear(self):
        open(self.olog, "w").close()


class Launch(Wrangler):
    def test_creates_folder_workspace_and_one_terminal(self):
        self.assertIn("wrangler launched", self.ok("up", "wrangler", cwd=self.e.dir))
        self.assertTrue(os.path.isdir(self.wdir))
        self.assertEqual(self.verbs("repo", "add"), [["repo", "add", "--path", self.wdir, "--kind", "folder", "--json"]])
        (s,) = self.verbs("worktree", "set")
        self.assertEqual(s[s.index("--worktree") + 1], "path:" + self.wdir)
        self.assertEqual(s[s.index("--display-name") + 1], "WRANGLER")
        (c,) = self.creates()
        self.assertEqual(c[c.index("--worktree") + 1], "path:" + self.wdir)
        self.assertEqual(c[c.index("--title") + 1], "wrangler")

    def test_folder_orca_knows_is_not_added_again(self):
        self.orca([self.wdir], [])
        self.ok("up", "wrangler")
        self.assertEqual(self.verbs("repo", "add"), [])
        self.assertEqual(self.titles(), ["wrangler"])

    def test_default_folder(self):
        del self.env["CREW_WRANGLER_DIR"]
        self.env["HOME"] = self.e.dir
        self.ok("up", "wrangler")
        self.assertTrue(os.path.isdir(os.path.join(self.e.dir, ".caos", "wrangler")))

    def test_already_running_opens_nothing(self):
        self.orca([self.wdir], [RUNNING])
        self.assertIn("wrangler already running (w1)", self.ok("up", "wrangler"))
        self.assertEqual(self.creates() + self.verbs("worktree", "set"), [])

    def test_dry_run_prints_the_line_and_changes_nothing(self):
        out = self.ok("up", "wrangler", "--dry-run")
        self.assertIn("claude -n wrangler ", out)
        self.assertFalse(os.path.exists(self.wdir))
        self.assertEqual({tuple(c[:2]) for c in self.calls()} - {("repo", "list"), ("terminal", "list")}, set())

    def test_takes_no_project_role_or_pilot(self):
        for a in (("wrangler", "proj"), ("wrangler", "operator"), ("wrangler", "--pilot")):
            self.assertNotEqual(self.crew("up", *a).returncode, 0, a)
        self.assertEqual(self.creates(), [])

    def test_role_modes_and_models_accept_it(self):
        open(self.cfg, "w").write("role_modes = wrangler:auto\nrole_models = wrangler:sonnet\n")
        out = self.ok("up", "wrangler", "--dry-run")
        self.assertIn("--permission-mode auto", out)
        self.assertIn("--model sonnet", out)

    def test_session_gets_its_prompt_and_no_project(self):
        open(self.cfg, "w").write("wrangler_opening = /adhd:mode it's \"on\" and $HOME\n")
        self.ok("up", "wrangler")
        (c,) = self.creates()
        cmd = c[c.index("--command") + 1]
        self.assertNotIn("CREW_PROJECT", cmd)
        self.assertIn("CREW_WRANGLER_DIR=" + self.wdir, cmd)
        env = dict(os.environ, PATH=self.obin + os.pathsep + os.environ["PATH"], CAOS_PROJECTS="/nowhere", CLAUDE_STUB_LOG=self.clog)
        subprocess.run(["sh", "-c", cmd], env=env, cwd=self.e.dir, check=True)
        (argv,) = [json.loads(l) for l in open(self.clog)]
        self.assertEqual(argv[argv.index("-n") + 1], "wrangler")
        self.assertIn("me/proj", argv[argv.index("--append-system-prompt") + 1])
        self.assertTrue(argv[-1].startswith("/adhd:mode it's \"on\" and $HOME Bring every"), argv[-1])

    def test_no_profile_refuses_before_opening_a_session(self):
        os.remove(os.path.join(self.pdir, "main.md"))
        p = self.crew("up", "wrangler")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no project profile", p.stderr)
        self.assertEqual(self.creates(), [])


class Lifecycle(Wrangler):
    TERMS = [{"handle": "t1", "title": "proj-operator"}, {"handle": "t2", "title": "other-worker-alpha-7"},
             {"handle": "t3", "title": "zsh"}, RUNNING]

    def test_down_project_leaves_it_running(self):
        self.orca([self.e.repo], self.TERMS)
        self.ok("down", "me/proj")
        self.ok("down")
        self.assertEqual(set(self.closes()), {"t1"})

    def test_down_wrangler_closes_only_it(self):
        self.orca([self.e.repo], self.TERMS)
        self.assertIn("wrangler closed", self.ok("down", "wrangler", cwd=self.e.dir))
        self.assertEqual(self.closes(), ["w1"])

    def test_status_of_a_project_adds_a_line_when_it_runs(self):
        self.orca([self.e.repo], self.TERMS)
        self.assertRegex(self.ok("status", "me/proj"), r"(?m)^wrangler +running \(w1\)$")
        self.assertRegex(self.ok("status"), r"(?m)^operator +running \(t1\)$")
        self.orca([self.e.repo], self.TERMS[:1])
        self.assertNotIn("wrangler", self.ok("status", "me/proj"))

    def test_status_wrangler(self):
        self.orca([], [RUNNING])
        self.assertRegex(self.ok("status", "wrangler", cwd=self.e.dir), r"^wrangler +running \(w1\)\n$")
        self.orca([], [])
        self.assertRegex(self.ok("status", "wrangler", cwd=self.e.dir), r"^wrangler +down\n$")

    def test_status_outside_a_repo_lists_every_session(self):
        self.orca([], self.TERMS)
        out = self.ok("status", cwd=self.e.dir)
        self.assertEqual([l.split()[0] for l in out.splitlines()], ["proj-operator", "other-worker-alpha-7", "wrangler"])

    def test_status_outside_a_repo_with_nothing_running(self):
        self.orca([], [{"handle": "t3", "title": "zsh"}])
        self.assertEqual(self.ok("status", cwd=self.e.dir), "no crew running\n")


class Scope(Wrangler):
    def setUp(self):
        super().setUp()
        self.duo()
        self.profile("more", "REPOS: acme/alpha zed/solo\n")
        self.union = {"acme/alpha", "acme/bankish", "acme/hub", "zed/solo", "me/proj"}

    def scope(self):
        c = [c for c in self.e.calls() if c[:2] == ["search", "issues"]][-1]
        return [c[i + 1] for i, x in enumerate(c) if x == "--repo"]

    def test_prompt_names_the_union(self):
        out = self.ok("prompt", "wrangler", cwd=self.e.dir)
        (line,) = [l for l in out.splitlines() if l.startswith("SCOPE")]
        for r in self.union:
            self.assertEqual(line.count(r), 1, r)
        self.assertNotIn("@@", out)

    def test_state_and_watch_cover_the_union(self):
        s = self.ok("state", "wrangler", cwd=self.e.dir).strip()
        self.assertEqual(sorted(self.scope()), sorted(self.union))
        self.assertEqual(self.ok("watch", "wrangler", "000000000000", cwd=self.e.dir), "changed: %s\n" % s)
        self.assertEqual(sorted(self.scope()), sorted(self.union))

    def test_no_profile_says_so(self):
        for f in os.listdir(self.pdir):
            os.remove(os.path.join(self.pdir, f))
        for a in (("prompt", "wrangler"), ("state", "wrangler"), ("watch", "wrangler", "0")):
            p = self.crew(*a)
            self.assertNotEqual(p.returncode, 0, a)
            self.assertIn("no project profile", p.stderr, a)

    def test_bare_repo_without_owner_is_named_not_guessed_from_the_cwd(self):
        self.profile("bare", "REPOS: thing\n")
        p = self.crew("state", "wrangler")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("bare: set OWNER", p.stderr)


class Selection(Wrangler):
    def lines(self, *issues):
        self.board(list(issues))
        out = self.ok("up", "--dry-run")
        return sorted(set(re.findall(r"claude -n (\S+)", out)))

    def test_owner_items_start_the_wrangler_not_the_operator(self):
        self.assertEqual(self.lines(issue(1, "x", labels=["ready-for-human"])), ["wrangler"])
        self.assertEqual(self.lines(issue(1, "x", labels=["needs-info"], comments=["hi", AI])), ["wrangler"])
        self.assertEqual(self.lines(issue(1, "x"), issue(2, "y", labels=["ready-for-human"])), ["proj-orchestrator", "wrangler"])

    def test_what_is_not_an_owner_item(self):
        for i in (issue(1, "x"), issue(1, "x", labels=["needs-info"]),
                  issue(1, "x", labels=["needs-info"], comments=[AI, "the second one"]),
                  issue(1, "x", labels=["needs-info"], comments=[AI + " Moved to grilling: A or B?"])):
            self.assertNotIn("wrangler", self.lines(i))

    def test_launches_it_once(self):
        self.board([issue(1, "x", labels=["ready-for-human"])])
        self.assertIn("wrangler launched", self.ok("up"))
        self.assertEqual(self.titles(), ["wrangler"])
        self.clear()
        self.orca([self.e.repo], [RUNNING])
        self.assertIn("wrangler already running", self.ok("up"))
        self.assertEqual(self.creates(), [])

    def test_named_roles_do_not_start_it(self):
        self.board([issue(1, "x", labels=["ready-for-human"])])
        self.ok("up", "operator")
        self.assertEqual(self.titles(), ["proj-operator"])

    def test_project_no_profile_lists_is_named(self):
        self.profile("main", "REPOS: acme/alpha\n")
        self.board([issue(1, "x", labels=["ready-for-human"])])
        self.assertIn("no profile lists me/proj", self.ok("up"))
        self.assertEqual(self.titles(), ["wrangler"])

    def test_no_profile_at_all_starts_the_rest_and_says_why(self):
        os.remove(os.path.join(self.pdir, "main.md"))
        self.board([issue(1, "x"), issue(2, "y", labels=["ready-for-human"])])
        out = self.ok("up")
        self.assertIn("wrangler not started", out)
        self.assertIn("no project profile", out)
        self.assertEqual(self.titles(), ["proj-orchestrator"])


class Sync(Wrangler):
    def sync(self, items, ok=True):
        self.clear()
        env = dict(os.environ, PATH=self.obin + os.pathsep + os.environ["PATH"], **self.env)
        p = subprocess.run([sys.executable, CAOS, "crew", "wrangler-sync"], input=items if isinstance(items, str) else json.dumps(items),
                           env=env, capture_output=True, text=True, cwd=self.e.dir)
        if ok:
            self.assertEqual(p.returncode, 0, p.stderr)
            (c,) = self.verbs("worktree", "set")
            self.assertEqual(c[c.index("--worktree") + 1], "path:" + self.wdir)
            return c
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(self.calls(), [])
        return p.stderr

    def saved(self):
        with open(self.waiting) as f:
            return json.load(f)

    def seed(self, *items):
        os.makedirs(self.wdir, exist_ok=True)
        with open(self.waiting, "w") as f:
            json.dump(items, f)

    def name(self, c):
        return c[c.index("--display-name") + 1]

    def test_new_ref(self):
        before = stamp(0)
        c = self.sync([ONE])
        self.assertEqual(self.name(c), "WRANGLER \u00b7 1 waiting")
        self.assertIn("--unread", c)
        self.assertNotIn("--read", c)
        (i,) = self.saved()
        at = i.pop("listed_at")
        self.assertEqual(i, ONE)
        self.assertTrue(before <= at <= stamp(0), at)
        self.assertEqual(os.listdir(self.wdir), ["waiting.json"])

    def test_known_ref_keeps_listed_at_and_is_not_unread(self):
        self.seed(dict(ONE, listed_at="2026-01-01T00:00:00Z"))
        c = self.sync([dict(ONE, step="Paste it again")])
        self.assertNotIn("--unread", c)
        self.assertNotIn("--read", c)
        self.assertEqual(self.saved(), [dict(ONE, step="Paste it again", listed_at="2026-01-01T00:00:00Z")])
        c = self.sync([TWO, ONE])
        self.assertIn("--unread", c)
        self.assertEqual(self.name(c), "WRANGLER \u00b7 2 waiting")
        self.assertEqual([i["ref"] for i in self.saved()], [TWO["ref"], ONE["ref"]])
        self.assertEqual(self.saved()[1]["listed_at"], "2026-01-01T00:00:00Z")

    def test_empty_list(self):
        self.seed(dict(ONE, listed_at="2026-01-01T00:00:00Z"))
        c = self.sync([])
        self.assertEqual(self.name(c), "WRANGLER")
        self.assertIn("--read", c)
        self.assertNotIn("--unread", c)
        self.assertEqual(self.saved(), [])

    def test_invalid_input_leaves_the_file(self):
        self.seed(dict(ONE, listed_at="2026-01-01T00:00:00Z"))
        before = open(self.waiting).read()
        for bad in ("nope", "", "{}", "[1]", [dict(ONE, ref="alpha#1")], [{"ref": ONE["ref"]}], [dict(ONE, reply=3)], [ONE, ONE]):
            self.assertIn("wrangler-sync", self.sync(bad, ok=False))
            self.assertEqual(open(self.waiting).read(), before)

    def test_malformed_waiting_file_counts_as_empty(self):
        os.makedirs(self.wdir)
        for bad in ("{", "{}", "[1]", json.dumps([ONE]), json.dumps([dict(ONE, listed_at="soon")])):
            with open(self.waiting, "w") as f:
                f.write(bad)
            p = self.crew("wrangler-overdue", ONE["ref"])
            self.assertEqual((p.returncode, p.stdout, p.stderr), (1, "", ""), bad)
            self.assertIn("--unread", self.sync([ONE]))
            self.assertRegex(self.saved()[0]["listed_at"], r"^\d{4}-.*Z$")

    def test_status_unset_never_touches_the_column(self):
        self.assertNotIn("--workspace-status", self.sync([ONE]))
        self.assertNotIn("--workspace-status", self.sync([]))

    def status(self, label="Needs you"):
        open(self.cfg, "w").write("wrangler_status = %s\n" % label)

    def db(self, statuses):
        path = self.env["CREW_ORCA_DB"] = os.path.join(self.e.dir, "orca state.db")
        con = sqlite3.connect(path)
        with con:
            con.execute("create table profile_state_documents (domain text primary key, payload text not null)")
            con.executemany("insert into profile_state_documents values (?, ?)", [
                ("a", '{"x":1}'), ("b", 'not json "workspaceStatuses"'), ("settings", json.dumps({"workspaceStatuses": statuses}))])
        con.close()
        return path

    def column(self, c):
        return c[c.index("--workspace-status") + 1]

    STATUSES = [{"id": "todo", "label": "Todo"}, {"id": "status-5", "label": "Needs you"}]

    def test_status_resolved_to_its_id_and_back_to_todo(self):
        self.status()
        self.db(self.STATUSES)
        self.assertEqual(self.column(self.sync([ONE])), "status-5")
        self.assertEqual(self.column(self.sync([])), "todo")

    def test_status_not_found_passes_the_label(self):
        self.status()
        self.assertEqual(self.column(self.sync([ONE])), "Needs you")
        self.assertFalse(os.path.exists(self.env["CREW_ORCA_DB"]))
        self.db(self.STATUSES[:1])
        self.assertEqual(self.column(self.sync([ONE])), "Needs you")

    def test_waits_on_a_locked_store(self):
        self.status()
        con = sqlite3.connect(self.db(self.STATUSES), check_same_thread=False, isolation_level=None)
        con.execute("begin exclusive")
        t = threading.Timer(1, lambda: con.execute("rollback"))
        t.start()
        self.assertEqual(self.column(self.sync([ONE])), "status-5")
        t.join()
        con.close()


class Overdue(Wrangler):
    def test_over_under_and_unknown(self):
        self.assertEqual(self.crew("wrangler-overdue", ONE["ref"]).returncode, 1)
        os.makedirs(self.wdir)
        with open(self.waiting, "w") as f:
            json.dump([dict(ONE, listed_at=stamp(3660)), dict(TWO, listed_at=stamp(3000))], f)
        p = self.crew("wrangler-overdue", ONE["ref"], cwd=self.e.dir)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["step"], "Paste the key")
        for ref in (TWO["ref"], "acme/alpha#9"):
            p = self.crew("wrangler-overdue", ref)
            self.assertEqual((p.returncode, p.stdout), (1, ""), ref)


class Prompts(Wrangler):
    def p(self, role, *a):
        return self.ok("prompt", role, *a)

    def test_wrangler_holds_the_owners_list(self):
        out = self.p("wrangler")
        for w in ("THE OWNER'S LIST", "WAITING: <n>", "ready-for-human tickets", '"Owner step" comment', "Verify owner step",
                  "needs-info", "caos crew wrangler-sync", "sleep 3600 && caos crew wrangler-overdue <ref>", "run_in_background",
                  "caos crew state wrangler", "caos crew watch wrangler <S>"):
            self.assertIn(w, out)

    def test_operator_does_not(self):
        out = self.p("operator")
        for w in ("OWNER'S LIST", "owner's list", "WAITING", "ready-for-human tickets", "live step"):
            self.assertNotIn(w, out)
        self.assertIn('"Verify owner step" comment', out)

    def test_every_role_hands_owner_steps_over(self):
        for r in ("orchestrator", "operator", "unlocker", "planner", "worker"):
            out = self.p(r)
            self.assertIn("OWNER STEPS", out, r)
            self.assertIn("- OWNER <ref> to wrangler", out, r)
            self.assertIn("caos crew up wrangler", out, r)
        self.assertIn("start no role, except the wrangler", self.p("worker"))
        self.assertIn("The wrangler when a ready-for-human ticket is open", self.p("orchestrator"))

    def test_opening_setting(self):
        first = self.p("wrangler", "--part=open")
        self.assertEqual(first.count("\n"), 1)
        self.assertTrue(first.startswith("Bring every"))
        open(self.cfg, "w").write("wrangler_opening = /some:skill\n")
        self.assertEqual(self.p("wrangler", "--part=open"), "/some:skill " + first)
        self.assertEqual(self.p("wrangler"), "/some:skill " + first + self.p("wrangler", "--part=body"))
        self.assertNotIn("/some:skill", self.p("operator"))

    def test_takes_no_project(self):
        self.assertNotEqual(self.crew("prompt", "wrangler", "proj").returncode, 0)

    def test_settings_listed(self):
        out = self.e.run("settings", env=self.env).stdout
        self.assertIn("wrangler_status = (unset)", out)
        self.assertIn("wrangler_opening = (unset)", out)


if __name__ == "__main__":
    unittest.main()
