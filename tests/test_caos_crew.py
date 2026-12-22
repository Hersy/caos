"""Seam: `caos crew prompt|state|watch` as a subprocess against the stub gh (see test_caos_pending)."""
import json
import os
import re
import subprocess
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_pending import CAOS, Env, ROOT, issue  # noqa: E402

ROLES = ("orchestrator", "operator", "unlocker", "planner", "worker")
OPENERS = {}


def data(**repos):
    return {"login": "me", "repos": {k: {"issues": v} for k, v in repos.items()}}


class Base(unittest.TestCase):
    def setUp(self):
        self.e = Env(self, data(**{"me/proj": []}))
        self.cfg = os.path.join(self.e.dir, "settings")
        self.pdir = os.path.join(self.e.dir, "projects")
        os.mkdir(self.pdir)
        self.env = {"CAOS_CONFIG": self.cfg, "CAOS_PROJECTS": self.pdir, "CAOS_CREW_POLL": "0.05"}

    def hub(self, on=True):
        open(self.cfg, "w").write("hub = acme/tracker\n" if on else "")

    def profile(self, name, text):
        open(os.path.join(self.pdir, name + ".md"), "w").write(text)

    def crew(self, *args):
        return self.e.run("crew", *args, env=self.env)

    def prompt(self, role, *args):
        p = self.crew("prompt", role, *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def duo(self):
        self.profile("duo", "REPOS: alpha bankish\nOWNER: acme\nSHARED: hub\nINITIATIVE: acme/tracker#9\n\n"
                     "## all\nDUO-ALL-RULE\n## operator\nDUO-OP-RULE\n")


class PromptCases(Base):
    def test_every_role_substituted_without_profile(self):
        for r in ROLES:
            out = self.prompt(r)
            self.assertNotIn("@@", out, r)
            self.assertNotIn("{{", out, r)
            self.assertIn("me/proj", out, r)
            self.assertIn("proj-orchestrator", out, r)
            self.assertIn("caos crew state me/proj", out, r)

    def test_every_role_substituted_with_profile(self):
        self.duo()
        for r in ROLES:
            out = self.prompt(r, "duo")
            self.assertNotIn("@@", out, r)
            self.assertIn("duo-orchestrator", out, r)
            self.assertIn("acme/alpha acme/bankish", out, r)

    def test_part_open_and_body(self):
        full = self.prompt("planner")
        first = self.prompt("planner", "--part=open")
        body = self.prompt("planner", "--part=body")
        self.assertTrue(first.startswith("/caos:grilling "))
        self.assertEqual(first.count("\n"), 1)
        self.assertEqual(first + body, full)
        self.assertNotIn(first.strip(), body)

    def test_unknown_role_and_part_fail(self):
        self.assertNotEqual(self.crew("prompt", "nosuch").returncode, 0)
        self.assertNotEqual(self.crew("prompt", "planner", "--part=x").returncode, 0)

    def test_profile_rules_override_heading(self):
        self.duo()
        op = self.prompt("operator", "duo")
        self.assertIn("PROJECT RULES (they override", op)
        self.assertIn("DUO-ALL-RULE", op)
        self.assertIn("DUO-OP-RULE", op)
        self.assertLess(op.index("PROJECT RULES"), op.index("DUO-ALL-RULE"))
        pl = self.prompt("planner", "duo")
        self.assertIn("DUO-ALL-RULE", pl)
        self.assertNotIn("DUO-OP-RULE", pl)

    def test_no_rules_no_heading(self):
        self.assertNotIn("PROJECT RULES", self.prompt("operator"))

    def test_other_crews_line(self):
        self.hub()
        self.duo()
        self.profile("other", "REPOS: zed\nOWNER: acme\nSHARED: alpha\nINITIATIVE: acme/tracker#12\n")
        self.profile("unrelated", "REPOS: qq\nOWNER: acme\nSHARED: nowhere\nINITIATIVE: acme/tracker#77\n")
        out = self.prompt("orchestrator", "duo")
        line = [l for l in out.splitlines() if l.startswith("OTHER CREWS' INITIATIVES:")][0]
        self.assertIn("acme/tracker#12 (crew other)", line)
        self.assertNotIn("#77", line)
        self.assertNotIn("#9", line)
        self.assertEqual(self.prompt("orchestrator", "other").count("acme/tracker#12 (crew"), 0)

    def test_no_hub_no_initiative_hub_or_filler(self):
        self.duo()
        for name in (None, "duo"):
            for r in ROLES:
                out = self.prompt(r, *([name] if name else [])).lower()
                for w in (r"initiative", r"\bhub\b", r"filler"):
                    self.assertIsNone(re.search(w, out), "%s %s %s" % (name, r, w))

    def test_hub_adds_filler_loop_to_orchestrator(self):
        self.hub()
        out = self.prompt("orchestrator")
        self.assertIn("caos crew filler", out)
        self.assertIn("caos crew filler --release", out)
        self.assertIn("acme/tracker", out)
        self.assertIn("maintenance", out)
        self.assertNotIn("@@", out)
        self.hub(False)
        self.assertNotIn("filler", self.prompt("orchestrator"))

    def test_hub_initiative_from_profile(self):
        self.hub()
        self.duo()
        out = self.prompt("planner", "duo")
        self.assertIn("INITIATIVE: acme/tracker#9", out)
        self.assertIn("SHARED_REPOS: acme/hub", out)

    def test_work_without_a_spec_falls_back_to_the_initiative(self):
        self.hub()
        self.duo()
        self.assertIn("Work with no spec: post that summary on INITIATIVE.", self.prompt("orchestrator", "duo"))
        self.assertIn("With no spec issue, the \"Handoff\" comment goes on INITIATIVE.", self.prompt("planner", "duo"))

    def test_orca_workers_orchestrator_only(self):
        self.profile("orcaish", "REPOS: a\nOWNER: acme\nWORKERS: orca\nWORKERS_MAX: 5\n")
        self.profile("plainish", "REPOS: a\nOWNER: acme\nWORKERS: claude\n")
        self.profile("silent", "REPOS: a\nOWNER: acme\n")
        po = self.prompt("orchestrator", "orcaish")
        self.assertIn("caos crew worker orcaish <ref>", po)
        self.assertIn("at most 5 running", po)
        self.assertIn("caos crew worker --close orcaish <ref>", po)
        self.assertNotIn("caos crew worker", self.prompt("orchestrator", "plainish"))
        self.assertIn("caos crew worker silent <ref>", self.prompt("orchestrator", "silent"))
        self.assertIn("caos crew worker me/proj <ref>", self.prompt("orchestrator"))
        self.assertNotIn("caos crew worker", self.prompt("operator", "orcaish"))
        self.assertNotIn("caos crew worker", self.prompt("worker", "orcaish"))

    def test_workers_claude_is_the_prompt_from_before_orca_workers_became_the_default(self):
        self.profile("golden", "REPOS: alpha bankish\nOWNER: acme\nWORKERS: claude\n")
        want = open(os.path.join(ROOT, "tests", "fixtures", "crew", "orchestrator-subagents.md")).read()
        for old, new in (("`caos crew down golden <your role>`", "`caos crew exit` (it closes only your own tab; never `down` yourself)"),
                         ("caos:to-tickets wrote it", "caos:to-tickets or caos:corrupt wrote it")):
            self.assertEqual(want.count(old), 1, old)
            want = want.replace(old, new)
        self.assertEqual(self.prompt("orchestrator", "golden"), want)

    def test_filler_tickets_stay_subagents_under_orca_workers(self):
        self.hub()
        self.assertIn("A filler ticket is outside this project", self.prompt("orchestrator"))

    def test_every_role_ends_itself_with_exit_and_corrupt_is_a_ticket_writer(self):
        for r in ROLES:
            self.assertIn("`caos crew exit`", self.prompt(r), r)
            self.assertNotIn("<your role>", self.prompt(r), r)
        for r in ("orchestrator", "unlocker"):
            self.assertRegex(self.prompt(r), r"written by caos:to-tickets or caos:corrupt|caos:to-tickets or caos:corrupt wrote")

    def test_orca_default_cap_three_and_bad_cap(self):
        self.profile("o", "REPOS: a\nOWNER: acme\nWORKERS: orca\n")
        self.assertIn("at most 3 running", self.prompt("orchestrator", "o"))
        self.profile("bad", "REPOS: a\nOWNER: acme\nWORKERS: orca\nWORKERS_MAX: many\n")
        self.assertNotEqual(self.crew("prompt", "orchestrator", "bad").returncode, 0)

    def test_pilot(self):
        self.assertNotIn("PILOT RUN", self.prompt("orchestrator"))
        out = self.prompt("orchestrator", "--pilot")
        self.assertIn("PILOT RUN", out)
        for rule in ("failed or refused dispatch", "nothing to do", "wins over DRAINED and WHEN DONE", "no `caos crew down`", "no `caos crew exit`",
                     "`caos crew pilot --release me/proj`", "never without the owner's words"):
            self.assertIn(rule, out)
        self.assertNotIn("PILOT RUN", self.prompt("orchestrator", "--pilot", "--part=open"))

    def test_bare_name_uses_owner_of_profile_or_repo(self):
        self.assertIn("me/solo", self.prompt("operator", "solo"))
        self.profile("pp", "REPOS: acme/x y\nOWNER: zed\n")
        self.assertIn("acme/x zed/y", self.prompt("operator", "pp"))

    def test_dotted_repo_name_session_prefix(self):
        self.assertIn("site-dev-operator", self.prompt("operator", "me/site.dev"))

    def test_bad_project_name(self):
        self.assertNotEqual(self.crew("prompt", "operator", "../x").returncode, 0)

    def test_no_project_outside_repo_fails(self):
        p = self.e.run("crew", "prompt", "operator", env=self.env, cwd=self.e.dir)
        self.assertNotEqual(p.returncode, 0)

    def test_usage_lists_crew(self):
        p = self.e.run("--help")
        self.assertIn("caos crew prompt", p.stderr)


class GoldenCases(Base):
    """Every GitHub prompt, byte for byte. A wanted change to a GitHub template: rerun with CAOS_WRITE_GOLDEN=1 and review the diff."""

    def check(self, name, roles):
        got = "".join("=== %s ===\n%s" % (r, self.prompt(r, "golden")) for r in roles)
        path = os.path.join(ROOT, "tests", "fixtures", "crew", name)
        if os.environ.get("CAOS_WRITE_GOLDEN"):
            open(path, "w").write(got)
        self.assertEqual(got, open(path).read())

    def test_without_a_hub(self):
        self.profile("golden", "REPOS: alpha bankish\nOWNER: acme\n")
        self.check("github-no-hub.md", ROLES)

    def test_an_initiative_without_a_hub_changes_nothing(self):
        self.profile("golden", "REPOS: alpha bankish\nOWNER: acme\nINITIATIVE: acme/tracker#9\n")
        self.check("github-no-hub.md", ROLES)

    def test_a_hub_without_an_initiative(self):
        self.hub()
        self.profile("golden", "REPOS: alpha bankish\nOWNER: acme\n")
        self.check("github-hub-no-initiative.md", ("orchestrator", "planner"))

    def test_with_a_hub_a_second_operator_and_an_account(self):
        self.profile("golden", "REPOS: alpha bankish\nOWNER: acme\nSHARED: hub\nINITIATIVE: acme/tracker#9\nWORKERS_MAX: 5\n\n## all\nALL-RULE\n## operator\nOP-RULE\n")
        open(self.cfg, "w").write("hub = acme/tracker\nsecond_operator = acme:client:~/.claude-acme\nbrowser_accounts = operator:me@example.com\n")
        self.check("github-hub.md", ROLES + ("operator-acme",))


class StateCases(Base):
    def setUp(self):
        super().setUp()
        self.duo()
        self.set([issue(1, "one"), issue(2, "two", labels=["needs-info"])], [issue(5, "five")])

    def set(self, alpha, hub):
        self.e.set(data(**{"acme/alpha": alpha, "acme/bankish": [], "acme/hub": hub, "me/proj": [issue(9, "n")]}))

    def edit(self, fn):
        d = json.load(open(self.e.data))
        fn(d)
        self.e.set(d)

    def state(self, *a):
        p = self.crew("state", *(a or ("duo",)))
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout.strip()

    def test_stable_and_nonempty(self):
        self.assertTrue(re.fullmatch(r"[0-9a-f]{12}", self.state()))
        self.assertEqual(self.state(), self.state())

    def test_scope_includes_repos_and_shared(self):
        self.state()
        search = [c for c in self.e.calls() if c[:2] == ["search", "issues"]][-1]
        for r in ("acme/alpha", "acme/bankish", "acme/hub"):
            self.assertIn(r, search)

    def test_default_project_is_this_repo(self):
        self.assertEqual(self.state("me/proj"), self.state("proj"))
        p = self.crew("state")
        self.assertEqual(p.stdout.strip(), self.state("me/proj"))

    def test_changes_on_open_close_relabel(self):
        base = self.state()
        self.edit(lambda d: d["repos"]["acme/alpha"]["issues"].append(issue(3, "three")))
        opened = self.state()
        self.assertNotEqual(opened, base)
        self.edit(lambda d: d["repos"]["acme/alpha"]["issues"][-1].update(state="CLOSED"))
        self.assertEqual(self.state(), base)
        self.edit(lambda d: d["repos"]["acme/alpha"]["issues"][0].update(labels=["ready-for-human"]))
        self.assertNotEqual(self.state(), base)

    def test_needs_info_update_changes_other_update_does_not(self):
        base = self.state()
        self.edit(lambda d: d["repos"]["acme/alpha"]["issues"][0].update(updated="2027-01-01T00:00:00Z"))
        self.assertEqual(self.state(), base)
        self.edit(lambda d: d["repos"]["acme/alpha"]["issues"][1].update(updated="2027-01-01T00:00:00Z"))
        self.assertNotEqual(self.state(), base)

    def test_empty_repo_has_state(self):
        self.assertTrue(self.state("me/proj"))
        self.e.set(data(**{"me/proj": []}))
        self.assertTrue(self.state("me/proj"))

    def test_gh_failure_is_not_a_state(self):
        self.edit(lambda d: d.update(fail="boom"))
        p = self.crew("state", "duo")
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(p.stdout, "")

    def test_watch_stale_baseline_returns_at_once(self):
        p = subprocess.run([sys.executable, CAOS, "crew", "watch", "duo", "000000000000"], cwd=self.e.repo,
                           env=self.runenv(), capture_output=True, text=True, timeout=10)
        self.assertEqual(p.returncode, 0)
        self.assertIn("changed: " + self.state(), p.stdout)

    def runenv(self):
        return dict(os.environ, PATH=self.e.bin + os.pathsep + os.environ["PATH"], GH_STUB_DATA=self.e.data,
                    GH_STUB_LOG=self.e.log, **self.env)

    def watcher(self, base):
        return subprocess.Popen([sys.executable, CAOS, "crew", "watch", "duo", base], cwd=self.e.repo,
                                env=self.runenv(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def test_watch_waits_then_exits_on_change(self):
        base = self.state()
        w = self.watcher(base)
        time.sleep(0.5)
        self.assertIsNone(w.poll())
        self.edit(lambda d: d["repos"]["acme/alpha"]["issues"].append(issue(3, "three")))
        out, err = w.communicate(timeout=10)
        self.assertEqual(w.returncode, 0, err)
        self.assertEqual(out.strip(), "changed: " + self.state())

    def test_watch_ignores_non_needs_info_update(self):
        w = self.watcher(self.state())
        self.edit(lambda d: d["repos"]["acme/alpha"]["issues"][0].update(updated="2027-01-01T00:00:00Z"))
        time.sleep(0.6)
        self.assertIsNone(w.poll())
        w.kill()
        w.communicate()

    def test_watch_gh_failure_is_not_a_change(self):
        base = self.state()
        self.edit(lambda d: d.update(fail="boom"))
        w = self.watcher(base)
        time.sleep(0.6)
        self.assertIsNone(w.poll())
        self.edit(lambda d: d.pop("fail"))
        self.edit(lambda d: d["repos"]["acme/hub"]["issues"].clear())
        out, _ = w.communicate(timeout=10)
        self.assertEqual(w.returncode, 0)
        self.assertIn("changed:", out)

    def test_watch_needs_two_args(self):
        self.assertNotEqual(self.crew("watch", "duo").returncode, 0)


if __name__ == "__main__":
    unittest.main()
