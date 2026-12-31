"""Seam: `caos` as a subprocess, stub `gh` first on PATH serving a JSON file and logging calls."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAOS = os.path.join(ROOT, "bin", "caos")

STUB = '''#!%s
import json, os, re, sys
a = sys.argv[1:]
d = json.load(open(os.environ["GH_STUB_DATA"]))
with open(os.environ["GH_STUB_LOG"], "a") as f:
    f.write(json.dumps(a) + "\\n")
if a[:1] == ["--version"]:
    print("gh version %%s (2026-01-01)" %% d.get("version", "2.94.0")); sys.exit(0)
if a[:2] == ["auth", "status"]:
    if not d.get("authed", True):
        sys.stderr.write("You are not logged into any GitHub hosts.\\n"); sys.exit(1)
    sys.exit(0)
if d.get("fail"):
    sys.stderr.write(d["fail"] + "\\n"); sys.exit(1)
v = {}
for i, x in enumerate(a):
    if x in ("-f", "-F"):
        k, _, val = a[i + 1].partition("=")
        v[k] = val
def save():
    json.dump(d, open(os.environ["GH_STUB_DATA"], "w"))
def issues():
    return [i for r in d["repos"].values() for i in r["issues"]]
def repo_of(i):
    return next(k for k, r in d["repos"].items() if i in r["issues"])
def nid(p):
    d["next"] = d.get("next", 100) + 1
    return p + "_" + str(d["next"])
def kids(i):
    return i.get("sub_issues", 0) + sum(1 for x in issues() if i.get("id") and x.get("parent") == i["id"])
def gissue(i, repo):
    par = i.get("parent") and next(x for x in issues() if x.get("id") == i["parent"])
    return {"id": i.get("id"), "databaseId": i.get("databaseId"), "number": i["number"], "title": i["title"],
        "state": i.get("state", "OPEN"), "body": i.get("body", ""),
        "subIssues": {"totalCount": kids(i), "nodes": [{"id": x["id"], "databaseId": x.get("databaseId"), "number": x["number"],
            "state": x.get("state", "OPEN"), "closedAt": x.get("closedAt"), "repository": {"nameWithOwner": repo_of(x), "isArchived": bool(d["repos"][repo_of(x)].get("archived"))}} for x in issues() if i.get("id") and x.get("parent") == i["id"]]},
        "parent": par and {"id": par["id"], "number": par["number"], "repository": {"nameWithOwner": repo_of(par)}},
        "projectItems": {"nodes": [{"id": it["id"], "project": {k: p[k] for k in ("id", "title", "closed")}}
            for p in d.get("projects", []) for it in p["items"] if i.get("id") and it["content"] == i["id"]]}}
def proj(pid):
    return next(p for p in d["projects"] if p["id"] == pid)
def fval(p, it, name):
    f = next((f for f in p["fields"] if f["name"] == name), None)
    val = f and it["values"].get(f["id"])
    if val is None:
        return None
    if "number" in val:
        return {"number": val["number"]}
    return {"name": next(o["name"] for o in f["options"] if o["id"] == val["singleSelectOptionId"])}
def owner_id(login):
    return ("O_" if login in d.get("orgs", []) else "U_") + login
def hub_graphql(body):
    q, w = body["query"], body["variables"]
    op = q.split()[1].split("(")[0]
    def out(x):
        print(json.dumps({"data": x})); sys.exit(0)
    if op == "Owner":
        out({"repositoryOwner": {"id": owner_id(w["owner"])}, "repository": {"id": d["repos"][w["owner"] + "/" + w["name"]]["id"]}})
    if op == "Project":
        p = proj(w["id"])
        out({"node": {"id": p["id"], "number": p["number"], "title": p["title"], "closed": p["closed"], "url": p["url"],
            "fields": {"nodes": p["fields"]},
            "repositories": {"nodes": [{"id": d["repos"][r]["id"], "nameWithOwner": r} for r in p["repositories"]]}}})
    if op == "Items":
        p = proj(w["id"])
        nodes = []
        for it in p["items"]:
            i = next(x for x in issues() if x.get("id") == it["content"])
            nodes.append({"id": it["id"], "estimate": fval(p, it, "Estimate"), "status": fval(p, it, "Status"),
                "content": {"id": i["id"], "number": i["number"], "title": i["title"], "state": i.get("state", "OPEN"),
                    "parent": i.get("parent") and {"id": i["parent"]}, "subIssues": {"totalCount": kids(i)},
                    "repository": {"nameWithOwner": repo_of(i)}}})
        s = int(w.get("after") or 0)
        out({"node": {"items": {"pageInfo": {"hasNextPage": s + 2 < len(nodes), "endCursor": str(s + 2)}, "nodes": nodes[s:s + 2]}}})
    if op == "Projects":
        out({"repositoryOwner": {"projectsV2": {"pageInfo": {"hasNextPage": False, "endCursor": None},
            "nodes": [{k: p[k] for k in ("id", "number", "title", "closed")} for p in d["projects"] if p["owner"] == w["owner"]]}}})
    if op == "CreateProject":
        login = w["ownerId"][2:]
        n = len(d["projects"]) + 1
        p = {"id": nid("PVT"), "number": n, "title": w["title"], "closed": False, "owner": login, "items": [],
            "url": "https://github.com/" + ("orgs/" if w["ownerId"][0] == "O" else "users/") + login + "/projects/" + str(n),
            "repositories": [k for k, r in d["repos"].items() if r["id"] == w.get("repositoryId")],
            "fields": [{"id": nid("F"), "name": "Title", "dataType": "TITLE"},
                {"id": nid("F"), "name": "Assignees", "dataType": "ASSIGNEES"},
                {"id": nid("F"), "name": "Status", "dataType": "SINGLE_SELECT", "options": [
                    {"id": "o_todo", "name": "Todo"}, {"id": "o_prog", "name": "In Progress"}, {"id": "o_done", "name": "Done"}]}]}
        d["projects"].append(p); save()
        out({"createProjectV2": {"projectV2": {k: p[k] for k in ("id", "number", "title", "url")}}})
    if op == "UpdateField":
        f = next(f for p in d["projects"] for f in p["fields"] if f["id"] == w["fieldId"])
        f["options"] = [dict(o, id=o.get("id") or nid("o")) for o in w["options"]]; save()
        out({"updateProjectV2Field": {"projectV2Field": {"id": f["id"]}}})
    if op == "CreateField":
        f = {"id": nid("F"), "name": w["name"], "dataType": "NUMBER"}
        proj(w["projectId"])["fields"].append(f); save()
        out({"createProjectV2Field": {"projectV2Field": {"id": f["id"]}}})
    if op == "AddItem":
        p = proj(w["projectId"])
        it = next((it for it in p["items"] if it["content"] == w["contentId"]), None)
        if not it:
            it = {"id": nid("PVTI"), "content": w["contentId"], "values": {}}; p["items"].append(it); save()
        out({"addProjectV2ItemById": {"item": {"id": it["id"]}}})
    if op == "LinkRepo":
        proj(w["projectId"])["repositories"].append(next(k for k, r in d["repos"].items() if r["id"] == w["repositoryId"])); save()
        out({"linkProjectV2ToRepository": {"repository": {"id": w["repositoryId"]}}})
    if op == "SetValue":
        it = next(it for it in proj(w["projectId"])["items"] if it["id"] == w["itemId"])
        it["values"][w["fieldId"]] = w["value"]; save()
        out({"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": it["id"]}}})
    if op == "DeleteItem":
        p = proj(w["projectId"])
        p["items"] = [it for it in p["items"] if it["id"] != w["itemId"]]; save()
        out({"deleteProjectV2Item": {"deletedItemId": w["itemId"]}})
    if op == "CloseProject":
        proj(w["projectId"])["closed"] = True; save()
        out({"updateProjectV2": {"projectV2": {"id": w["projectId"]}}})
    sys.stderr.write("stub: unhandled graphql " + op + "\\n"); sys.exit(1)
def hub_rest():
    body = json.load(sys.stdin) if "--input" in a else {}
    method = a[a.index("-X") + 1] if "-X" in a else "GET"
    path = [x for x in a if x.startswith("repos/")][0]
    m = re.match(r"repos/([^/]+/[^/?]+)/issues(?:/(\d+))?(?:/([^?]*))?", path)
    repo, n, sub = d["repos"][m.group(1)], m.group(2) and int(m.group(2)), m.group(3)
    if method == "GET":
        print(json.dumps([[dict(i, state=i.get("state", "OPEN").lower()) for i in repo["issues"] if i.get("state", "OPEN") == "OPEN"]])); sys.exit(0)
    if method == "POST" and n is None:
        num = max([i["number"] for i in repo["issues"]] + [0]) + 1
        i = {"number": num, "id": nid("I"), "databaseId": 5000 + d["next"], "state": "OPEN",
            "title": body["title"], "body": body.get("body", ""), "parent": None}
        repo["issues"].append(i); save(); print(json.dumps(i)); sys.exit(0)
    if method == "POST" and sub == "sub_issues":
        parent = next(i for i in repo["issues"] if i["number"] == n)
        child = next(i for i in issues() if i.get("databaseId") == body["sub_issue_id"])
        if d.get("refuse_link"):
            sys.stderr.write("gh: refused (HTTP 422)\\n"); sys.exit(1)
        if child.get("parent") != parent["id"] and kids(parent) >= 100:
            sys.stderr.write("gh: Parent cannot have more than 100 sub-issues (HTTP 422)\\n"); sys.exit(1)
        child["parent"] = parent["id"]; save()
        print(json.dumps(parent)); sys.exit(0)
    if method == "DELETE" and sub == "sub_issue":
        child = next(i for i in issues() if i.get("databaseId") == body["sub_issue_id"])
        if d["repos"][repo_of(child)].get("archived"):
            sys.stderr.write("gh: Repository was archived so is read-only. (HTTP 403)\\n"); sys.exit(1)
        child["parent"] = None; save()
        print("{}"); sys.exit(0)
    if method == "PATCH" and n is not None and sub is None:
        i = next(i for i in repo["issues"] if i["number"] == n)
        i["state"] = body["state"].upper()
        i["closedAt"] = "2026-06-01T00:00:00Z" if i["state"] == "CLOSED" else None; save()
        print(json.dumps(i)); sys.exit(0)
    sys.stderr.write("stub: unhandled " + method + " " + path + "\\n"); sys.exit(1)
if a[:2] == ["search", "issues"]:
    want = [a[i + 1] for i, x in enumerate(a) if x == "--repo"]
    print(json.dumps([{"repository": {"name": r.split("/")[1], "nameWithOwner": r}, "number": i["number"],
        "labels": [{"name": l} for l in i.get("labels", [])], "updatedAt": i.get("updated", "2026-01-01T00:00:00Z")}
        for r in want for i in d["repos"].get(r, {"issues": []})["issues"] if i.get("state", "OPEN") == "OPEN"]))
    sys.exit(0)
if a[:2] == ["api", "graphql"] and "--input" in a:
    body = json.load(sys.stdin)
    if not body["query"].startswith(("query(", "query{viewer", "query Issue(")):
        hub_graphql(body)
    v = dict(body["variables"], query=body["query"])
elif a[:1] == ["api"] and ("--input" in a or "--slurp" in a):
    hub_rest()
if a[:1] == ["api"] and "PATCH" in a:
    r, n = [x for x in a if x.startswith("repos/")][0].split("/issues/")
    r = r[len("repos/"):]
    for i in d["repos"][r]["issues"]:
        if i["number"] == int(n):
            i["body"] = v["body"]
    json.dump(d, open(os.environ["GH_STUB_DATA"], "w"))
    print("{}"); sys.exit(0)
q = v["query"]
if "number" in v:
    r = v["owner"] + "/" + v["name"]
    if r not in d["repos"]:
        sys.stderr.write("Could not resolve to a Repository with the name '%%s'.\\n" %% r); sys.exit(1)
    i = [x for x in d["repos"][r]["issues"] if x["number"] == int(v["number"])]
    if not i:
        sys.stderr.write("Could not resolve to an issue with the number %%s.\\n" %% v["number"]); sys.exit(1)
    i = i[0]
    print(json.dumps({"data": {"repository": {"id": d["repos"][r].get("id"), "nameWithOwner": r, "issue": gissue(i, r)}}})); sys.exit(0)
def blob(r, full):
    info = d["repos"][r]
    n = int(d.get("page_size", 100))
    start = int(v.get("after") or 0)
    iss = [i for i in info["issues"] if i.get("state", "OPEN") == "OPEN"]
    page = iss[start:start + n]
    nodes = [{"number": i["number"], "title": i["title"], "body": i.get("body", ""), "createdAt": i.get("created", "2026-01-01T00:00:00Z"),
              "labels": {"nodes": [{"name": l} for l in i.get("labels", [])]},
              "assignees": {"totalCount": len(i.get("assignees", []))},
              "subIssues": {"totalCount": i.get("sub_issues", 0)},
              "comments": {"nodes": [{"body": c} for c in i.get("comments", [])]},
              "blockedBy": {"nodes": [{"state": s} for s in i.get("blocked_by", [])]},
              "blocking": {"nodes": [{"state": s} for s in i.get("blocking", [])]},
              "closedByPullRequestsReferences": {"totalCount": i.get("linked_prs", 0)}} for i in page]
    end = start + n
    return {"nameWithOwner": r, "issues": {"nodes": nodes,
            "pageInfo": {"hasNextPage": end < len(iss), "endCursor": str(end)}}}
if "viewer" in q:
    print(json.dumps({"data": {"viewer": {"login": d["login"], "repositories": {"nodes":
        [{"nameWithOwner": r} for r, i in d["repos"].items() if i.get("owner_type", "user") == "user" and r.split("/")[0] == d["login"]]}}}}))
else:
    r = v["owner"] + "/" + v["name"]
    if r not in d["repos"]:
        sys.stderr.write("Could not resolve to a Repository with the name '%%s'.\\n" %% r); sys.exit(1)
    print(json.dumps({"data": {"repository": blob(r, True)}}))
''' % sys.executable


def issue(n, title, **kw):
    d = {"number": n, "title": title, "labels": ["ready-for-agent"]}
    d.update(kw)
    return d


class Env:
    def __init__(self, tc, data, remote="https://github.com/me/proj.git"):
        self.dir = tempfile.mkdtemp()
        tc.addCleanup(shutil.rmtree, self.dir, True)
        self.bin = os.path.join(self.dir, "bin")
        os.mkdir(self.bin)
        gh = os.path.join(self.bin, "gh")
        with open(gh, "w") as f:
            f.write(STUB)
        os.chmod(gh, 0o755)
        self.data = os.path.join(self.dir, "data.json")
        self.log = os.path.join(self.dir, "log")
        self.set(data)
        self.repo = os.path.join(self.dir, "repo")
        os.mkdir(self.repo)
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        if remote:
            subprocess.run(["git", "-C", self.repo, "remote", "add", "origin", remote], check=True)

    def set(self, data):
        with open(self.data, "w") as f:
            json.dump(data, f)

    def run(self, *args, path=None, env=None, cwd=None, stdin=""):
        e = dict(os.environ, PATH=path or self.bin + os.pathsep + os.environ["PATH"],
                 GH_STUB_DATA=self.data, GH_STUB_LOG=self.log)
        e.update(env or {})
        p = subprocess.run([sys.executable, CAOS, *args], cwd=cwd or self.repo, env=e,
                           input=stdin, capture_output=True, text=True)
        return p

    def calls(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [json.loads(l) for l in f]


def data(*issues, repo="me/proj", **kw):
    d = {"login": "me", "repos": {repo: {"issues": list(issues)}}}
    d.update(kw)
    return d


class Pending(unittest.TestCase):
    def pending(self, *issues, **kw):
        e = Env(self, data(*issues, **kw))
        p = e.run("pending")
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def runnable(self, out):
        return out.split("waiting")[0]

    def test_runnable_section_and_waiting_section(self):
        out = self.pending(issue(1, "do it"), issue(2, "ask", labels=["ready-for-human"]))
        self.assertIn("runnable (1)", out)
        self.assertIn("#1  do it", out)
        self.assertIn("waiting on you (1)", out)
        self.assertIn("#2  ask", out.split("waiting")[1])

    def test_not_labelled_is_not_runnable(self):
        out = self.pending(issue(1, "x", labels=[]))
        self.assertIn("runnable (0)", out)

    def test_open_blocker_blocks(self):
        self.assertIn("runnable (0)", self.pending(issue(1, "x", blocked_by=["OPEN"])))

    def test_closed_blocker_does_not_block(self):
        self.assertIn("runnable (1)", self.pending(issue(1, "x", blocked_by=["CLOSED"])))

    def test_assignee_blocks(self):
        self.assertIn("runnable (0)", self.pending(issue(1, "x", assignees=["me"])))

    def test_linked_pr_blocks(self):
        self.assertIn("runnable (0)", self.pending(issue(1, "x", linked_prs=1)))

    def test_sub_issues_block(self):
        self.assertIn("runnable (0)", self.pending(issue(1, "x", sub_issues=2)))

    def test_closed_issue_ignored(self):
        self.assertIn("runnable (0)", self.pending(issue(1, "x", state="CLOSED")))

    def test_estimate_read_from_body_and_dash_when_none(self):
        out = self.pending(issue(1, "a", body="t\n\n<!-- estimate -->**Estimate:** 5. why"),
                           issue(2, "b", body="no estimate; **Estimate:** 8 unmarked"))
        self.assertIn("#1  a  [5]", out)
        self.assertIn("#2  b  [-]", out)

    def test_waiting_has_both_labels_most_blocking_first(self):
        out = self.pending(
            issue(1, "few", labels=["needs-info"], blocking=["OPEN"]),
            issue(2, "many", labels=["ready-for-human"], blocking=["OPEN", "OPEN", "CLOSED", "OPEN"]),
            issue(3, "none", labels=["needs-info"]))
        w = out.split("waiting on you (3)")[1]
        self.assertLess(w.index("#2"), w.index("#1"))
        self.assertLess(w.index("#1"), w.index("#3"))
        self.assertIn("(blocks 3)", w)

    def test_no_project_field_read(self):
        e = Env(self, data(issue(1, "x")))
        self.assertEqual(e.run("pending").returncode, 0)
        for c in e.calls():
            self.assertNotIn("project", " ".join(c).lower())

    def test_user_owned_repo(self):
        e = Env(self, data(issue(1, "x"), repo="me/proj"), "git@github.com:me/proj.git")
        p = e.run("pending")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("me/proj", p.stdout)

    def test_org_owned_repo(self):
        d = data(issue(1, "x"), repo="acme/proj")
        d["repos"]["acme/proj"]["owner_type"] = "org"
        e = Env(self, d, "https://github.com/acme/proj")
        p = e.run("pending")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("acme/proj", p.stdout)
        self.assertIn("runnable (1)", p.stdout)

    def test_named_repo(self):
        d = data(issue(1, "x"), repo="me/other")
        e = Env(self, d, remote=None)
        p = e.run("pending", "me/other")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("me/other", p.stdout)

    def test_bare_name_means_authenticated_user(self):
        e = Env(self, data(issue(1, "x"), repo="me/other"), remote=None)
        p = e.run("pending", "other")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("me/other", p.stdout)

    def test_all_covers_own_repos_only(self):
        d = data(issue(1, "a"), repo="me/one")
        d["repos"]["me/two"] = {"issues": [issue(2, "b", labels=["needs-info"])]}
        d["repos"]["acme/three"] = {"issues": [issue(3, "c")], "owner_type": "org"}
        e = Env(self, d, remote=None)
        p = e.run("pending", "--all")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("me/one", p.stdout)
        self.assertIn("me/two", p.stdout)
        self.assertNotIn("acme/three", p.stdout)
        self.assertIn("total: 1 runnable, 1 waiting on you, 2 repos", p.stdout)

    def test_pagination(self):
        d = data(*[issue(i, "t%d" % i) for i in range(1, 6)], page_size=2)
        e = Env(self, d)
        p = e.run("pending")
        self.assertIn("runnable (5)", p.stdout)

    def test_outside_repo(self):
        e = Env(self, data(), remote=None)
        p = e.run("pending", cwd=e.dir)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("not in a git repo", p.stderr)

    def test_repo_without_github_remote(self):
        e = Env(self, data(), remote="https://example.com/x/y.git")
        p = e.run("pending")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no GitHub remote", p.stderr)

    def test_gh_failure_message_passed_through(self):
        e = Env(self, data(issue(1, "x"), fail="HTTP 502 bad gateway"))
        p = e.run("pending")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("HTTP 502 bad gateway", p.stderr)

    def test_gh_missing(self):
        e = Env(self, data())
        only_git = os.path.join(e.dir, "only-git")
        os.mkdir(only_git)
        os.symlink(shutil.which("git"), os.path.join(only_git, "git"))
        p = e.run("pending", path=only_git)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("gh is not installed", p.stderr)

    def test_gh_too_old(self):
        e = Env(self, data(version="2.93.9"))
        p = e.run("pending")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("gh 2.93.9 is older than 2.94", p.stderr)

    def test_gh_unauthenticated(self):
        e = Env(self, data(authed=False))
        p = e.run("pending")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("gh is not authenticated", p.stderr)

    def test_python_floor_guard(self):
        e = Env(self, data())
        p = e.run("pending", env={"CAOS_PYTHON_FLOOR": "99.0"})
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("python 99.0 or newer is required", p.stderr)

    def test_unknown_subcommand(self):
        e = Env(self, data())
        p = e.run("bogus")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("usage", p.stderr)


if __name__ == "__main__":
    unittest.main()
