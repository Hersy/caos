"""Seam: `caos hub`, `caos settings` and the Estimate mirror as a subprocess against the stub gh (see test_caos_pending)."""
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_caos_pending import CAOS, Env, ROOT  # noqa: E402

README = open(os.path.join(ROOT, "README.md")).read()


def hubdata(owner, org):
    def iss(repo, n, title):
        return {"number": n, "id": "I_%s_%d" % (repo, n), "databaseId": 1000 + n + len(repo), "state": "OPEN",
                "title": title, "body": "", "parent": None}
    return {"login": "me", "orgs": [owner] if org else [], "next": 100, "projects": [], "repos": {
        owner + "/tracker": {"id": "R_tracker", "issues": []},
        owner + "/app": {"id": "R_app", "issues": [iss("app", 1, "App one"), iss("app", 2, "App two"), iss("app", 3, "App three")]},
        owner + "/lib": {"id": "R_lib", "issues": [iss("lib", 9, "Lib nine")]}}}


class Base(unittest.TestCase):
    def setUp(self):
        self.e = Env(self, hubdata("acme" if self.ORG else "me", self.ORG))
        self.cfg = os.path.join(self.e.dir, "settings")
        open(self.cfg, "w").write("hub = %s/tracker\n" % self.OWNER)

    def hub(self, *args):
        return self.e.run("hub", *args, env={"CAOS_CONFIG": self.cfg})

    def ok(self, *args):
        p = self.hub(*args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p

    def state(self):
        return json.load(open(self.e.data))

    def issue(self, repo, n):
        return [i for i in self.state()["repos"][self.OWNER + "/" + repo]["issues"] if i["number"] == n][0]

    def project(self, title):
        return [p for p in self.state()["projects"] if p["title"] == title][0]

    def field(self, p, name):
        return [f for f in p["fields"] if f["name"] == name][0]

    def value(self, title, content, name):
        p = self.project(title)
        v = [it for it in p["items"] if it["content"] == content][0]["values"].get(self.field(p, name)["id"])
        if v is None:
            return None
        return v["number"] if "number" in v else [o["name"] for o in self.field(p, name)["options"] if o["id"] == v["singleSelectOptionId"]][0]

    def ref(self, repo, n):
        return "%s/%s#%d" % (self.OWNER, repo, n)


class HubCases:
    def test_new(self):
        spec = os.path.join(self.e.dir, "spec.md")
        open(spec, "w").write("Spec body.\n")
        p = self.ok("new", "cross", "Cross thing", "--body-file", spec)
        t = self.issue("tracker", 1)
        self.assertEqual(t["title"], "Cross thing")
        self.assertIn("Spec body.", t["body"])
        self.assertIn("<!-- initiative: cross -->", t["body"])
        pr = self.project("Cross thing")
        custom = [(f["name"], f["dataType"]) for f in pr["fields"] if f["dataType"] not in ("TITLE", "ASSIGNEES")]
        self.assertEqual(custom, [("Status", "SINGLE_SELECT"), ("Estimate", "NUMBER")])
        self.assertEqual([o["name"] for o in self.field(pr, "Status")["options"]], ["Todo", "In progress", "In review", "Done"])
        self.assertEqual(pr["owner"], self.OWNER)
        self.assertIn(self.ref("tracker", 1), p.stdout)
        self.assertIn(pr["url"], p.stdout)
        self.assertIn(("/orgs/" if self.ORG else "/users/") + self.OWNER + "/", pr["url"])

    def test_new_refuses_existing_slug(self):
        self.ok("new", "cross", "Cross thing")
        p = self.hub("new", "cross", "Again")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("already exists", p.stderr)
        self.assertEqual(len(self.state()["repos"][self.OWNER + "/tracker"]["issues"]), 1)

    def test_add_with_parent(self):
        self.ok("new", "cross", "Cross thing")
        self.ok("add", self.ref("app", 1), "--parent", self.ref("tracker", 1))
        a, t = self.issue("app", 1), self.issue("tracker", 1)
        self.assertEqual(a["parent"], t["id"])
        self.assertEqual(self.value("Cross thing", a["id"], "Status"), "Todo")
        self.assertIn(self.OWNER + "/app", self.project("Cross thing")["repositories"])
        n = len(self.project("Cross thing")["items"])
        self.ok("add", self.ref("app", 1), "--parent", self.ref("tracker", 1))
        self.assertEqual(len(self.project("Cross thing")["items"]), n)

    def test_add_without_parent_creates_catch_all_once(self):
        self.ok("add", self.ref("app", 1))
        self.ok("add", self.ref("app", 2))
        iss = self.state()["repos"][self.OWNER + "/tracker"]["issues"]
        self.assertEqual([i["title"] for i in iss], ["Maintenance"])
        self.assertIn("<!-- initiative: maintenance -->", iss[0]["body"])
        self.assertEqual(self.issue("app", 1)["parent"], iss[0]["id"])
        self.assertEqual(self.issue("app", 2)["parent"], iss[0]["id"])
        self.assertEqual(self.value("Maintenance", self.issue("app", 2)["id"], "Status"), "Todo")

    def test_add_refuses_other_parent(self):
        self.ok("new", "a", "A")
        self.ok("new", "b", "B")
        self.ok("add", self.ref("app", 1), "--parent", self.ref("tracker", 1))
        p = self.hub("add", self.ref("app", 1), "--parent", self.ref("tracker", 2))
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("already a sub-issue", p.stderr)

    def test_status(self):
        self.ok("new", "cross", "Cross thing")
        self.ok("add", self.ref("app", 1), "--parent", self.ref("tracker", 1))
        self.ok("status", self.ref("app", 1), "in-review")
        self.assertEqual(self.value("Cross thing", self.issue("app", 1)["id"], "Status"), "In review")
        self.ok("status", self.ref("app", 1), "done")
        self.assertEqual(self.value("Cross thing", self.issue("app", 1)["id"], "Status"), "Done")
        p = self.hub("status", self.ref("app", 1), "nope")
        self.assertNotEqual(p.returncode, 0)

    def test_ls_counts_leaf_estimates_only(self):
        self.ok("new", "cross", "Cross thing")
        for n in (1, 2, 3):
            self.ok("add", self.ref("app", n), "--parent", self.ref("tracker", 1))
        s = self.state()
        lib, app3 = s["repos"][self.OWNER + "/lib"]["issues"][0], s["repos"][self.OWNER + "/app"]["issues"][2]
        lib["parent"] = app3["id"]
        p = [x for x in s["projects"] if x["title"] == "Cross thing"][0]
        p["items"].append({"id": "PVTI_lib", "content": lib["id"], "values": {}})
        est, st = self.field(p, "Estimate")["id"], self.field(p, "Status")
        done = [o["id"] for o in st["options"] if o["name"] == "Done"][0]
        by = {it["content"]: it for it in p["items"]}
        ids = [i["id"] for i in s["repos"][self.OWNER + "/app"]["issues"]]
        by[ids[0]]["values"] = {est: {"number": 3}, st["id"]: {"singleSelectOptionId": done}}
        by[ids[1]]["values"] = {est: {"number": 5}}
        by[ids[2]]["values"] = {est: {"number": 8}}
        by[lib["id"]]["values"] = {est: {"number": 2}}
        s["projects"] += [
            {"id": "PVT_old", "number": 8, "title": "Old", "closed": True, "owner": self.OWNER, "repositories": [], "fields": [], "items": []},
            {"id": "PVT_misc", "number": 9, "title": "Misc", "closed": False, "owner": self.OWNER, "repositories": [], "fields": [], "items": []}]
        json.dump(s, open(self.e.data, "w"))
        out = self.ok("ls").stdout.splitlines()
        self.assertEqual(out, ["%s  3/10  Cross thing" % self.ref("tracker", 1)])

    def test_estimate_sets_field_when_on_project(self):
        self.ok("new", "cross", "Cross thing")
        self.ok("add", self.ref("app", 1), "--parent", self.ref("tracker", 1))
        p = self.e.run("estimate", self.ref("app", 1), "5", "why")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.value("Cross thing", self.issue("app", 1)["id"], "Estimate"), 5)
        self.assertIn("<!-- estimate -->**Estimate:** 5. why", self.issue("app", 1)["body"])

    def test_estimate_off_project_writes_body_only(self):
        self.ok("new", "cross", "Cross thing")
        before = self.project("Cross thing")
        p = self.e.run("estimate", self.ref("app", 2), "3", "why")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("**Estimate:** 3. why", self.issue("app", 2)["body"])
        self.assertEqual(self.project("Cross thing"), before)

    def seed_tree(self):
        self.ok("new", "a", "Alpha")
        self.ok("new", "b", "Beta")
        self.ok("add", self.ref("app", 1), "--parent", self.ref("tracker", 1))
        self.ok("add", self.ref("app", 2), "--parent", self.ref("tracker", 1))
        s = self.state()
        a1, a2 = s["repos"][self.OWNER + "/app"]["issues"][:2]
        a2["parent"] = a1["id"]
        p = [x for x in s["projects"] if x["title"] == "Alpha"][0]
        est, st = self.field(p, "Estimate")["id"], self.field(p, "Status")
        opt = lambda n: [o["id"] for o in st["options"] if o["name"] == n][0]
        by = {it["content"]: it for it in p["items"]}
        by[a1["id"]]["values"] = {est: {"number": 5}, st["id"]: {"singleSelectOptionId": opt("Done")}}
        by[a2["id"]]["values"] = {est: {"number": 3}, st["id"]: {"singleSelectOptionId": opt("In review")}}
        json.dump(s, open(self.e.data, "w"))
        return a1["id"], a2["id"]

    def test_move_carries_subtree_values_and_leaves_old_project(self):
        a1, a2 = self.seed_tree()
        p = self.ok("move", self.ref("app", 1), "--parent", self.ref("tracker", 2))
        self.assertEqual(self.issue("app", 1)["parent"], self.issue("tracker", 2)["id"])
        for c, est, st in ((a1, 5, "Done"), (a2, 3, "In review")):
            self.assertEqual(self.value("Beta", c, "Estimate"), est)
            self.assertEqual(self.value("Beta", c, "Status"), st)
            self.assertNotIn(c, [it["content"] for it in self.project("Alpha")["items"]])
        self.assertEqual(self.issue("app", 2)["parent"], a1)
        self.assertIn(self.OWNER + "/app", self.project("Beta")["repositories"])
        self.assertIn("app#1", p.stdout)

    def test_move_by_slug_and_idempotent(self):
        self.seed_tree()
        self.ok("move", self.ref("app", 1), "--parent", "b")
        self.assertEqual(self.issue("app", 1)["parent"], self.issue("tracker", 2)["id"])
        self.ok("move", self.ref("app", 1), "--parent", "b")
        self.assertEqual(self.value("Beta", self.issue("app", 1)["id"], "Estimate"), 5)

    def test_move_refuses_unknown_slug_and_initiative(self):
        self.seed_tree()
        p = self.hub("move", self.ref("app", 1), "--parent", "nope")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no initiative nope", p.stderr)
        p = self.hub("move", self.ref("tracker", 1), "--parent", "b")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("is an initiative", p.stderr)

    def fill(self, title, closed, total=100):
        s = self.state()
        root = [i for i in s["repos"][self.OWNER + "/tracker"]["issues"] if i["title"] == title][0]
        p = [x for x in s["projects"] if x["title"] == title][0]
        done = [o["id"] for o in self.field(p, "Status")["options"] if o["name"] == "Done"][0]
        for n in range(101, 101 + total - sum(i["parent"] == root["id"] for r in s["repos"].values() for i in r["issues"])):
            i = {"number": n, "id": "I_fill_%d" % n, "databaseId": 90000 + n, "state": "CLOSED" if n in closed else "OPEN",
                 "closedAt": closed.get(n), "title": "Fill %d" % n, "body": "", "parent": root["id"]}
            s["repos"][self.OWNER + "/lib"]["issues"].append(i)
            p["items"].append({"id": "PVTI_fill_%d" % n, "content": i["id"], "values": {
                self.field(p, "Status")["id"]: {"singleSelectOptionId": done}, self.field(p, "Estimate")["id"]: {"number": 2}}})
        json.dump(s, open(self.e.data, "w"))
        return root["id"]

    def full_maintenance(self, closed):
        self.ok("new", "maintenance", "Maintenance")
        return self.fill("Maintenance", closed)

    def refused(self, parent, *args):
        before = self.state()
        p = self.hub(*args)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn(parent, p.stderr)
        self.assertIn("100 sub-issues", p.stderr)
        self.assertNotIn("HTTP 422", p.stderr)
        self.assertEqual(self.state(), before)

    CLOSED = {101: "2026-03-01T00:00:00Z", 150: "2026-01-01T00:00:00Z", 170: "2026-02-01T00:00:00Z"}

    def assert_made_room(self, p, root):
        self.assertIsNone(self.issue("lib", 150)["parent"])
        self.assertEqual(self.value("Maintenance", "I_fill_150", "Status"), "Done")
        self.assertEqual(self.value("Maintenance", "I_fill_150", "Estimate"), 2)
        for n in (101, 102, 170):
            self.assertEqual(self.issue("lib", n)["parent"], root)
        self.assertEqual(self.issue("app", 1)["parent"], root)
        self.assertEqual([l for l in p.stdout.splitlines() if "detached" in l],
                         ["%s: detached from %s" % (self.ref("lib", 150), self.ref("tracker", self.issue_number(root)))])

    def issue_number(self, iid):
        return [i["number"] for r in self.state()["repos"].values() for i in r["issues"] if i["id"] == iid][0]

    def test_stub_refuses_the_101st_sub_issue(self):
        self.full_maintenance({})
        p = subprocess.run([os.path.join(self.e.dir, "bin", "gh"), "api", "-X", "POST",
                            "repos/%s/tracker/issues/1/sub_issues" % self.OWNER, "--input", "-"],
                           input=json.dumps({"sub_issue_id": self.issue("app", 1)["databaseId"]}), capture_output=True, text=True,
                           env=dict(os.environ, GH_STUB_DATA=self.e.data, GH_STUB_LOG=os.devnull))
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("HTTP 422", p.stderr)
        self.assertIsNone(self.issue("app", 1)["parent"])

    def test_add_to_full_maintenance_detaches_the_oldest_closed(self):
        root = self.full_maintenance(self.CLOSED)
        self.assert_made_room(self.ok("add", self.ref("app", 1)), root)
        self.assertEqual(self.value("Maintenance", self.issue("app", 1)["id"], "Status"), "Todo")

    def test_add_detaches_as_many_closed_issues_as_needed(self):
        self.ok("new", "maintenance", "Maintenance")
        root = self.fill("Maintenance", self.CLOSED, total=101)
        self.ok("add", self.ref("app", 1))
        self.assertEqual([self.issue("lib", n)["parent"] for n in (150, 170, 101, 102)], [None, None, root, root])
        self.assertEqual(self.issue("app", 1)["parent"], root)

    def test_add_skips_closed_issues_of_archived_repos(self):
        root = self.full_maintenance({**self.CLOSED, 120: "2025-12-01T00:00:00Z"})
        s = self.state()
        moved = [i for i in s["repos"][self.OWNER + "/lib"]["issues"] if i["number"] == 120]
        s["repos"][self.OWNER + "/lib"]["issues"].remove(moved[0])
        s["repos"][self.OWNER + "/old"] = {"id": "R_old", "archived": True, "issues": moved}
        self.e.set(s)
        self.assert_made_room(self.ok("add", self.ref("app", 1)), root)
        self.assertEqual(self.issue("old", 120)["parent"], root)

    def test_add_to_full_maintenance_named_as_parent_makes_room(self):
        root = self.full_maintenance(self.CLOSED)
        self.assert_made_room(self.ok("add", self.ref("app", 1), "--parent", self.ref("tracker", 1)), root)

    def test_add_to_maintenance_full_of_open_issues_changes_nothing(self):
        self.full_maintenance({})
        self.refused(self.ref("tracker", 1), "add", self.ref("app", 1))

    def test_add_to_other_full_initiative_changes_nothing(self):
        self.ok("new", "cross", "Cross thing")
        self.fill("Cross thing", self.CLOSED)
        self.refused(self.ref("tracker", 1), "add", self.ref("app", 1), "--parent", self.ref("tracker", 1))

    def test_add_with_a_failed_link_leaves_no_project_item(self):
        self.ok("new", "cross", "Cross thing")
        self.e.set(dict(self.state(), refuse_link=True))
        before = self.state()
        self.assertNotEqual(self.hub("add", self.ref("app", 1), "--parent", self.ref("tracker", 1)).returncode, 0)
        self.assertEqual(self.state(), before)

    def test_add_already_under_full_maintenance_detaches_nothing(self):
        self.ok("add", self.ref("app", 1))
        self.fill("Maintenance", self.CLOSED)
        before = self.state()
        self.assertIn("already in place", self.ok("add", self.ref("app", 1)).stdout)
        self.assertEqual(self.state(), before)

    def test_move_to_full_initiative_keeps_old_parent(self):
        self.seed_tree()
        self.fill("Beta", self.CLOSED)
        self.refused(self.ref("tracker", 2), "move", self.ref("app", 1), "--parent", self.ref("tracker", 2))
        self.assertEqual(self.issue("app", 1)["parent"], self.issue("tracker", 1)["id"])

    def test_move_to_full_maintenance_makes_room(self):
        self.seed_tree()
        root = self.full_maintenance(self.CLOSED)
        self.assert_made_room(self.ok("move", self.ref("app", 1), "--parent", "maintenance"), root)
        self.assertEqual(self.value("Maintenance", self.issue("app", 1)["id"], "Estimate"), 5)

    def test_move_to_maintenance_full_of_open_issues_keeps_old_parent(self):
        self.seed_tree()
        self.full_maintenance({})
        self.refused(self.ref("tracker", 3), "move", self.ref("app", 1), "--parent", "maintenance")
        self.assertEqual(self.issue("app", 1)["parent"], self.issue("tracker", 1)["id"])

    def test_ls_names_the_initiative_when_a_detached_hub_issue_comes_first(self):
        self.ok("new", "maintenance", "Maintenance")
        s = self.state()
        s["repos"][self.OWNER + "/tracker"]["issues"].append(
            {"number": 12, "id": "I_detached", "databaseId": 12, "state": "CLOSED", "title": "Old", "body": "", "parent": None})
        s["projects"][0]["items"].insert(0, {"id": "PVTI_detached", "content": "I_detached", "values": {}})
        json.dump(s, open(self.e.data, "w"))
        self.assertEqual(self.ok("ls").stdout, "%s  0/0  Maintenance\n" % self.ref("tracker", 1))

    def items_file(self, out, number):
        return json.load(open(os.path.join(out, "project-%d.json" % number)))

    def test_backup_out_writes_one_file_per_initiative(self):
        self.seed_tree()
        out = os.path.join(self.e.dir, "out")
        self.ok("backup", "--out", out)
        self.assertEqual(sorted(os.listdir(out)), ["project-1.json", "project-2.json"])
        a = self.items_file(out, 1)
        self.assertEqual(a["project"]["title"], "Alpha")
        rows = {i["ref"]: i for i in a["items"]}
        self.assertEqual(set(rows), {self.ref("tracker", 1), self.ref("app", 1), self.ref("app", 2)})
        self.assertEqual(rows[self.ref("app", 1)], {"ref": self.ref("app", 1), "title": "App one", "state": "OPEN",
                                                    "status": "Done", "estimate": 5})
        self.assertEqual(rows[self.ref("app", 2)]["status"], "In review")
        self.assertEqual(self.items_file(out, 2)["items"][0]["estimate"], None)

    def hub_clone(self):
        bare, clone = os.path.join(self.e.dir, "remote.git"), os.path.join(self.e.dir, "clone")
        git = lambda *a, **k: subprocess.run(["git", *a], check=True, capture_output=True, text=True, **k)
        git("init", "-q", "--bare", bare)
        git("clone", "-q", bare, clone)
        git("-C", clone, "config", "user.name", "t")
        git("-C", clone, "config", "user.email", "t@t")
        open(os.path.join(clone, "README"), "w").write("hub\n")
        git("-C", clone, "add", "README")
        git("-C", clone, "commit", "-q", "-m", "init")
        git("-C", clone, "push", "-q", "-u", "origin", "HEAD")
        open(self.cfg, "a").write("hub_dir = %s\n" % clone)
        return bare, clone, git

    def test_backup_default_dir_is_backup_in_hub_clone(self):
        self.seed_tree()
        _, clone, _ = self.hub_clone()
        self.ok("backup")
        self.assertTrue(os.path.isfile(os.path.join(clone, "backup", "project-1.json")))

    def test_backup_without_out_or_setting_says_what_to_set(self):
        self.seed_tree()
        before = len(self.e.calls())
        p = self.hub("backup")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("hub_dir", p.stderr)
        self.assertEqual(len(self.e.calls()), before)

    def test_close_backs_up_commits_pushes_and_closes(self):
        a1, _ = self.seed_tree()
        s = self.state()
        for i in s["repos"][self.OWNER + "/app"]["issues"][:2]:
            i["state"] = "CLOSED"
        json.dump(s, open(self.e.data, "w"))
        bare, clone, git = self.hub_clone()
        p = self.ok("close", "a")
        self.assertEqual(self.issue("tracker", 1)["state"], "CLOSED")
        self.assertTrue(self.project("Alpha")["closed"])
        self.assertFalse(self.project("Beta")["closed"])
        self.assertEqual(self.issue("tracker", 2)["state"], "OPEN")
        self.assertIn("backup", git("-C", clone, "log", "-1", "--format=%s").stdout.lower())
        files = git("-C", clone, "show", "--name-only", "--format=", "HEAD").stdout.split()
        self.assertIn("backup/project-1.json", files)
        branch = git("-C", clone, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
        self.assertEqual(git("--git-dir", bare, "rev-parse", branch).stdout, git("-C", clone, "rev-parse", "HEAD").stdout)
        self.assertEqual(git("-C", clone, "status", "--porcelain").stdout, "")

    def test_close_refuses_open_sub_issue(self):
        self.seed_tree()
        bare, clone, git = self.hub_clone()
        head = git("-C", clone, "rev-parse", "HEAD").stdout
        p = self.hub("close", "a")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("open sub-issue", p.stderr)
        self.assertEqual(self.issue("tracker", 1)["state"], "OPEN")
        self.assertFalse(self.project("Alpha")["closed"])
        self.assertEqual(git("-C", clone, "rev-parse", "HEAD").stdout, head)
        self.assertFalse(os.path.exists(os.path.join(clone, "backup")))

    def test_close_refuses_catch_all(self):
        self.ok("add", self.ref("app", 1))
        self.hub_clone()
        for target in ("maintenance", self.ref("tracker", 1)):
            p = self.hub("close", target)
            self.assertNotEqual(p.returncode, 0, target)
            self.assertIn("never closed", p.stderr)
        self.assertEqual(self.issue("tracker", 1)["state"], "OPEN")
        self.assertFalse(self.project("Maintenance")["closed"])

    def test_close_without_hub_dir_says_what_to_set(self):
        self.ok("new", "a", "Alpha")
        p = self.hub("close", "a")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("hub_dir", p.stderr)
        self.assertEqual(self.issue("tracker", 1)["state"], "OPEN")


class UserHub(HubCases, Base):
    OWNER, ORG = "me", False


class OrgHub(HubCases, Base):
    OWNER, ORG = "acme", True


class NoHub(unittest.TestCase):
    def run_with(self, content, *args):
        e = Env(self, {"login": "me", "repos": {"me/proj": {"issues": []}}})
        cfg = os.path.join(e.dir, "settings")
        if content is not None:
            open(cfg, "w").write(content)
        return e, e.run(*args, env={"CAOS_CONFIG": cfg})

    def test_every_subcommand_says_no_hub_and_touches_nothing(self):
        for content in (None, "# nothing\nother = x\n"):
            for args in (("new", "s", "T"), ("add", "app#1"), ("status", "app#1", "done"), ("ls",), ("move", "app#1", "--parent", "s"), ("backup",), ("close", "s")):
                e, p = self.run_with(content, "hub", *args)
                self.assertNotEqual(p.returncode, 0, args)
                self.assertIn("no hub configured", p.stderr)
                self.assertEqual(e.calls(), [])

    def test_pending_and_estimate_unchanged(self):
        e = Env(self, {"login": "me", "repos": {"me/proj": {"issues": [
            {"number": 1, "title": "t", "labels": ["ready-for-agent"], "body": ""}]}}})
        env = {"CAOS_CONFIG": os.path.join(e.dir, "absent")}
        self.assertIn("#1  t", e.run("pending", env=env).stdout)
        p = e.run("estimate", "1", "2", "r", env=env)
        self.assertEqual(p.returncode, 0, p.stderr)


class Settings(unittest.TestCase):
    def settings(self, content):
        e = Env(self, {})
        cfg = os.path.join(e.dir, "settings")
        if content is not None:
            open(cfg, "w").write(content)
        return e.run("settings", env={"CAOS_CONFIG": cfg})

    def test_hub_unset(self):
        for content in (None, "# c\n"):
            p = self.settings(content)
            self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "hub = (unset)\nhub_dir = (unset)\nsubagent_model = sonnet\nrole_modes = (unset)\nrole_models = (unset)\nnever_here = (unset)\nworker_model = sonnet\nwrangler_status = (unset)\nwrangler_opening = (unset)\npace_command = (unset)\ntracker_dir_command = (unset)\ntracker_root = (unset)\ntracker_status_command = (unset)\nunblocking_statuses = done,wontfix\nclaude_config_dir = (unset)\nsecond_operator = (unset)\nbrowser_accounts = (unset)\neffort = (unset)\ndoer_model = sonnet\n", ""))

    def test_hub_value(self):
        p = self.settings("hub = o/r\n")
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "hub = o/r\nhub_dir = (unset)\nsubagent_model = sonnet\nrole_modes = (unset)\nrole_models = (unset)\nnever_here = (unset)\nworker_model = sonnet\nwrangler_status = (unset)\nwrangler_opening = (unset)\npace_command = (unset)\ntracker_dir_command = (unset)\ntracker_root = (unset)\ntracker_status_command = (unset)\nunblocking_statuses = done,wontfix\nclaude_config_dir = (unset)\nsecond_operator = (unset)\nbrowser_accounts = (unset)\neffort = (unset)\ndoer_model = sonnet\n", ""))

    def test_subagent_model_value(self):
        p = self.settings("subagent_model = opus\nrole_modes = (unset)\nrole_models = (unset)\nnever_here = (unset)\n")
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "hub = (unset)\nhub_dir = (unset)\nsubagent_model = opus\nrole_modes = (unset)\nrole_models = (unset)\nnever_here = (unset)\nworker_model = sonnet\nwrangler_status = (unset)\nwrangler_opening = (unset)\npace_command = (unset)\ntracker_dir_command = (unset)\ntracker_root = (unset)\ntracker_status_command = (unset)\nunblocking_statuses = done,wontfix\nclaude_config_dir = (unset)\nsecond_operator = (unset)\nbrowser_accounts = (unset)\neffort = (unset)\ndoer_model = sonnet\n", ""))

    def test_unknown_key_warns_and_known_still_apply(self):
        p = self.settings("hub = o/r\nbogus = 1\n")
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stdout, "hub = o/r\nhub_dir = (unset)\nsubagent_model = sonnet\nrole_modes = (unset)\nrole_models = (unset)\nnever_here = (unset)\nworker_model = sonnet\nwrangler_status = (unset)\nwrangler_opening = (unset)\npace_command = (unset)\ntracker_dir_command = (unset)\ntracker_root = (unset)\ntracker_status_command = (unset)\nunblocking_statuses = done,wontfix\nclaude_config_dir = (unset)\nsecond_operator = (unset)\nbrowser_accounts = (unset)\neffort = (unset)\ndoer_model = sonnet\n")
        self.assertIn("bogus", p.stderr)

    def test_readme_documents_every_printed_key(self):
        keys = [l.split(" = ")[0] for l in self.settings(None).stdout.splitlines()]
        self.assertTrue(keys)
        ref = README.split("## Settings", 1)[1].split("\n## ", 1)[0]
        for k in keys:
            self.assertIn("`%s`" % k, ref, "README settings reference lacks %s" % k)

    def test_source_names_no_author(self):
        self.assertNotIn("Hersy", open(CAOS).read())


if __name__ == "__main__":
    unittest.main()
