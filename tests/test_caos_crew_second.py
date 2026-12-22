"""Seam: the second operator and the browser pre-check through `caos crew` as a subprocess against stub gh and orca."""
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_crew_up import CAOS, Up  # noqa: E402
from test_caos_pending import issue  # noqa: E402

SECOND = "second_operator = acme:client:~/.claude-acme\n"
ROLE = "operator-acme"
SESSION = "proj-operator-acme"
PEERS = ("orchestrator", "operator", "unlocker", "planner", "worker")


class Second(Up):
    def setUp(self):
        super().setUp()
        self.env["HOME"] = self.e.dir
        self.settings(SECOND)

    def settings(self, text):
        with open(self.cfg, "w") as f:
            f.write(text)

    def ok(self, *a, **k):
        p = self.crew(*a, **k)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def sessions(self, out):
        return re.findall(r"claude -n (\S+)", out)


class Launch(Second):
    def test_line_carries_the_second_configuration_directory(self):
        self.settings(SECOND + "claude_config_dir = /x/stock\nrole_modes = operator-acme:auto\nrole_models = operator-acme:sonnet\n")
        out = self.dry(ROLE)
        self.assertEqual(self.sessions(out), [SESSION])
        self.assertIn("CLAUDE_CONFIG_DIR=%s/.claude-acme CREW_ROLE=operator-acme" % self.e.dir, out)
        self.assertNotIn("/x/stock", out)
        self.assertIn("--permission-mode auto", out)
        self.assertIn("--model sonnet", out)
        self.assertIn("CLAUDE_CONFIG_DIR=/x/stock", self.dry("operator"))

    def test_without_a_directory_it_runs_on_the_crews_configuration(self):
        self.settings("second_operator = acme:client\n")
        self.assertNotIn("CLAUDE_CONFIG_DIR", self.dry(ROLE))
        self.assertNotIn("your own Claude Code configuration", self.ok("prompt", ROLE))
        self.settings("second_operator = acme:client\nclaude_config_dir = /x/stock\n")
        self.assertIn("CLAUDE_CONFIG_DIR=/x/stock CREW_ROLE=operator-acme", self.dry(ROLE))

    def test_bare_caos_runs_claude_without_an_inherited_directory(self):
        stub = os.path.join(self.e.dir, "stub")
        os.makedirs(stub)
        with open(os.path.join(stub, "claude"), "w") as f:
            f.write('#!/bin/sh\necho "[${CLAUDE_CONFIG_DIR-unset}] $*"\n')
        os.chmod(f.name, 0o755)
        env = dict(self.env, CLAUDE_CONFIG_DIR="/x/other", CAOS_CONFIG=self.cfg, PATH=stub + os.pathsep + os.environ["PATH"])
        run = lambda *a: subprocess.run([sys.executable, CAOS, *a], env=env, capture_output=True, text=True).stdout.strip()
        self.assertEqual(run("--resume", "x y"), "[unset] --resume x y")
        self.settings("claude_config_dir = /x/stock\n")
        self.assertEqual(run(), "[/x/stock]")

    def test_started_by_a_labelled_runnable_ticket_and_the_first_operator_is_not(self):
        self.board([issue(1, "x", labels=["ready-for-agent", "Client"])])
        self.assertEqual(self.sessions(self.dry()), ["proj-orchestrator", SESSION])

    def test_not_started_without_a_labelled_runnable_ticket(self):
        for i in (issue(1, "x"), issue(1, "x", labels=["ready-for-agent", "client"], blocked_by=["OPEN"]),
                  issue(1, "x", labels=["needs-triage", "client"])):
            self.board([i])
            self.assertNotIn(SESSION, self.sessions(self.dry()))

    def test_unset_the_role_does_not_exist(self):
        self.settings("")
        self.board([issue(1, "x", labels=["ready-for-agent", "client"])])
        self.assertEqual(self.sessions(self.dry()), ["proj-orchestrator"])
        self.assertIn("unknown role", self.crew("up", "me/proj", ROLE).stderr)
        self.assertNotIn("operator-", self.ok("status"))

    def test_malformed_setting_is_refused_with_the_expected_form(self):
        for v in ("acme", "acme:", "acme:/abs/dir", "acme:~/x", "acme::~/x", ":client:~/x", "acme:client:relative/dir", "a b:client:~/x"):
            self.settings("second_operator = %s\n" % v)
            for verb in (("up", "operator"), ("status",), ("down",), ("prompt", "operator")):
                p = self.crew(*verb)
                self.assertNotEqual(p.returncode, 0, (v, verb))
                self.assertIn("<name>:<label>:<config dir>", p.stderr)
        self.assertEqual(self.creates(), [])

    def test_malformed_browser_accounts_is_refused_before_a_session_opens(self):
        self.settings("browser_accounts = nosuch:me\n")
        p = self.crew("up", "operator")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("browser_accounts", p.stderr)
        self.assertEqual(self.creates(), [])


class Running(Second):
    def test_status_and_down_with_the_role_running(self):
        self.orca([self.e.repo], [{"handle": "t1", "title": "proj-orchestrator"}, {"handle": "t2", "title": SESSION},
                                  {"handle": "t3", "title": "other-operator-acme"}])
        rows = {l.split()[0]: l.split()[1] for l in self.ok("status").splitlines()}
        self.assertEqual((rows[ROLE], rows["operator"]), ("running", "down"))
        self.assertIn(SESSION, self.ok("status", cwd=self.e.dir))
        self.assertIn("operator-acme already running (t2)", self.ok("up", ROLE))
        self.ok("down", "operator")
        self.assertEqual(self.closes(), [])
        self.ok("down", ROLE)
        self.assertEqual(self.closes(), ["t2"])
        open(self.olog, "w").close()
        self.ok("down")
        self.assertEqual(self.closes(), ["t2", "t1"])

    def test_shared_repo_preflight_counts_the_session_as_its_crew(self):
        self.duo()
        self.profile("rival", "REPOS: acme/alpha\n")
        known = [self.a, self.b, self.e.repo, os.path.join(self.e.dir, "w4/hubdir")]
        self.orca(known, [{"handle": "t9", "title": "rival-operator-acme"}])
        p = self.crew("up", "duo", "operator")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("crew rival is running", p.stderr)
        self.orca(known, [{"handle": "t9", "title": "duo-operator-acme"}])
        self.ok("up", "duo", "operator")


class Prompts(Second):
    def prompt(self, role, *a):
        out = self.ok("prompt", role, *a)
        self.assertNotIn("@@", out)
        self.assertNotIn("{{", out)
        return out

    def test_second_operator_works_only_labelled_tickets_and_prefers_a_connector(self):
        out = self.prompt(ROLE)
        self.assertIn("You are proj-operator-acme:", out)
        self.assertIn("Work only tickets labelled `client`", out)
        self.assertIn("Prefer a connector over the browser", out)
        self.assertNotIn("Skip every ticket labelled", out)
        self.assertIn("PER TICKET", out)

    def test_first_operator_skips_them(self):
        out = self.prompt("operator")
        self.assertIn("You are proj-operator:", out)
        self.assertIn("Skip every ticket labelled `client`: proj-operator-acme works them", out)
        self.assertNotIn("Work only tickets labelled", out)

    def test_orchestrator_never_dispatches_them_and_routes_operate(self):
        out = self.prompt("orchestrator")
        (line,) = [l for l in out.splitlines() if "never dispatch it, " in l and "`client`" in l]
        self.assertIn("caos crew up me/proj operator-acme", line)
        self.assertIn("OPERATE", line)

    def test_unlocker_and_planner_label_tickets_and_create_the_label(self):
        for r in ("unlocker", "planner"):
            (line,) = [l for l in self.prompt(r).splitlines() if 'gh label create "client"' in l]
            self.assertIn("the project does not own", line)

    def test_every_role_knows_the_peer(self):
        for r in PEERS + (ROLE,):
            self.assertIn("SECOND OPERATOR: proj-operator-acme", self.prompt(r), r)

    def test_profile_section_reaches_that_role_only(self):
        self.profile("duo", "REPOS: alpha\nOWNER: acme\n\n## operator\nFIRST-RULE\n## operator-acme\nSECOND-RULE\n")
        out = self.prompt(ROLE, "duo")
        self.assertIn("SECOND-RULE", out)
        self.assertNotIn("FIRST-RULE", out)
        for r in PEERS:
            self.assertNotIn("SECOND-RULE", self.prompt(r, "duo"), r)

    def test_unset_no_prompt_mentions_it(self):
        self.settings("")
        for r in PEERS:
            out = self.prompt(r)
            self.assertIsNone(re.search(r"second operator|operator-|client|labelled `|gh label create", out, re.I), r)
        self.assertNotEqual(self.crew("prompt", ROLE).returncode, 0)


class PreCheck(Second):
    def test_without_an_account_only_the_one_browser_check(self):
        for r in ("operator", ROLE):
            out = self.ok("prompt", r)
            self.assertIn("BROWSER PRE-CHECK", out)
            self.assertIn("exactly one must be connected", out)
            self.assertIn('"Owner step" to reconnect', out)
            self.assertNotIn("expected account", out)
            self.assertNotIn("several", out)

    def test_with_an_account_for_each_role(self):
        self.settings(SECOND + "browser_accounts = operator:me@home.test, operator-acme:Acme Work\n")
        one, two = self.ok("prompt", "operator"), self.ok("prompt", ROLE)
        self.assertIn("expected account: me@home.test.", one)
        self.assertNotIn("Acme Work", one)
        self.assertIn("expected account: Acme Work.", two)
        self.assertIn("select the one named `Acme Work`", two)

    def test_account_of_the_other_role_does_not_leak(self):
        self.settings(SECOND + "browser_accounts = operator-acme:Acme Work\n")
        self.assertNotIn("expected account", self.ok("prompt", "operator"))

    def test_operators_only(self):
        self.assertNotIn("BROWSER PRE-CHECK", self.ok("prompt", "orchestrator"))


if __name__ == "__main__":
    unittest.main()
