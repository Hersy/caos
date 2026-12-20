"""Seam: `scripts/publish <remote> [commit]` against a scratch source repo and a local bare remote."""
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLISH = os.path.join(HERE, "scripts", "publish")
TERMS = ".github/private-terms"
OWNER, MAIL = "Olive Owner", "olive@example.com"
FAKE_SECRET = "ghp_" + "x7Kq2mVb9TzR4wYc1NfL8sHd5GjP3aQe6UoB"


@unittest.skipUnless(shutil.which("gitleaks") or os.environ.get("CI"), "gitleaks not installed")
class Publish(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.t)
        self.src, self.pub = self.t + "/src", self.t + "/pub.git"
        self.env = dict(os.environ, GIT_AUTHOR_NAME=OWNER, GIT_AUTHOR_EMAIL=MAIL, GIT_COMMITTER_NAME=OWNER,
                        GIT_COMMITTER_EMAIL=MAIL, TZ="America/Argentina/Buenos_Aires")
        subprocess.run(["git", "init", "-q", "-b", "main", self.src], check=True)
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.pub], check=True)
        self.write(TERMS, "# made-up work terms\n\nzorb[l]at\n")
        self.write(".claude-plugin/plugin.json", '{\n  "name": "x",\n  "version": "1.2.3"\n}\n')
        self.write("a.txt", "one\n")
        self.write("dir/b.txt", "two\n")
        self.commit("secret plan one")

    def write(self, path, text):
        p = os.path.join(self.src, path)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)

    def git(self, *a, repo=None):
        return subprocess.run(["git", "-C", repo or self.src, *a], env=self.env, check=True,
                              capture_output=True, text=True).stdout.strip()

    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "-q", "--no-verify", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def publish(self, *commit, env=None):
        return subprocess.run([PUBLISH, self.pub, *commit], cwd=self.src, env=env or self.env,
                              capture_output=True, text=True)

    def ok(self, *commit):
        p = self.publish(*commit)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p

    def refused(self, says, **kw):
        """Nothing new on the remote, non-zero exit, the reason named."""
        before = self.git("for-each-ref", repo=self.pub)
        p = self.publish(**kw)
        out = p.stdout + p.stderr
        self.assertNotEqual(p.returncode, 0, out)
        self.assertIn(says, out)
        self.assertEqual(self.git("for-each-ref", repo=self.pub), before)
        return out

    def count(self):
        return int(self.git("rev-list", "--count", "main", repo=self.pub))

    def files(self):
        return self.git("ls-tree", "-r", "--name-only", "main", repo=self.pub).split("\n")

    def test_first_commit_has_no_parent_and_todays_files_only(self):
        self.write("gone.txt", "old\n")
        self.commit("secret plan two")
        os.remove(self.src + "/gone.txt")
        self.commit("secret plan three")
        self.ok()
        self.assertEqual(self.count(), 1)
        self.assertEqual(self.files(), [".claude-plugin/plugin.json", "a.txt", "dir/b.txt"])
        self.assertEqual(self.git("for-each-ref", "--format=%(refname)", repo=self.pub), "refs/heads/main")

    def test_change_adds_one_commit_and_no_change_adds_none(self):
        self.ok()
        first = self.git("rev-parse", "main", repo=self.pub)
        self.write("a.txt", "changed\n")
        self.commit("secret plan two")
        self.write("c.txt", "three\n")
        self.commit("secret plan three")
        self.ok()
        self.assertEqual(self.count(), 2)
        self.assertEqual(self.git("rev-parse", "main~1", repo=self.pub), first)
        self.write(TERMS, "zorb[l]at\nqu[u]x\n")
        self.commit("only the terms changed")
        self.ok()
        self.assertEqual(self.count(), 2)

    def test_deleted_file_is_deleted(self):
        self.ok()
        os.remove(self.src + "/dir/b.txt")
        self.commit("drop b")
        self.ok()
        self.assertEqual(self.files(), [".claude-plugin/plugin.json", "a.txt"])

    def test_history_holds_only_version_and_neutral_identity(self):
        src = [self.git("rev-parse", "HEAD")]
        self.ok()
        self.write("a.txt", "changed\n")
        src.append(self.commit("secret plan two"))
        self.ok()
        raw = "".join(self.git("cat-file", "commit", c, repo=self.pub) + "\n"
                      for c in self.git("rev-list", "main", repo=self.pub).split())
        for private in [OWNER, MAIL, "secret plan", "-0300"] + src + [s[:7] for s in src]:
            self.assertNotIn(private, raw)
        self.assertEqual(self.git("log", "--format=%B", "main", repo=self.pub).split(), ["caos", "1.2.3"] * 2)
        for s in src:
            self.assertNotEqual(subprocess.run(["git", "-C", self.pub, "cat-file", "-e", s],
                                               capture_output=True).returncode, 0)

    def test_named_commit_is_published_not_the_working_copy(self):
        old = self.git("rev-parse", "HEAD")
        self.write("a.txt", "newer\n")
        self.commit("newer")
        self.write("a.txt", "zorblat uncommitted\n")
        self.ok(old)
        self.assertEqual(self.git("show", "main:a.txt", repo=self.pub), "one")

    def test_rejected_push_fails_and_is_never_forced(self):
        self.ok()
        hook = self.pub + "/hooks/pre-receive"
        with open(hook, "w") as f:
            f.write("#!/bin/sh\nexit 1\n")
        os.chmod(hook, 0o755)
        self.write("a.txt", "changed\n")
        self.commit("c")
        self.refused("")
        with open(PUBLISH) as f:
            self.assertNotRegex(f.read(), r"push[^\n]*(--force|-f\b|\+\S*refs)")

    def test_private_term_in_a_file(self):
        self.ok()
        self.write("dir/b.txt", "two\nthe ZorbLat thing\n")
        self.commit("c")
        self.assertNotIn("the ZorbLat", self.refused("dir/b.txt:2"))

    def test_private_term_in_a_binary_file(self):
        self.write("blob", "\0\1 zorblat \0")
        self.commit("c")
        self.refused("blob")

    def test_private_term_in_a_file_name(self):
        self.write("docs/zorblat.md", "fine\n")
        self.commit("c")
        self.refused("docs/zorblat.md")

    def test_secret_in_a_file(self):
        self.write("conf.txt", "x\ntoken = %s\n" % FAKE_SECRET)
        self.commit("c")
        self.assertNotIn(FAKE_SECRET, self.refused("conf.txt:2"))

    def test_secret_cannot_be_excused_from_inside_the_repo(self):
        self.write("conf.txt", "token = %s # gitleaks:allow\n" % FAKE_SECRET)
        self.write(".gitleaks.toml", "[allowlist]\npaths = ['''.*''']\n")
        self.commit("c")
        self.refused("conf.txt:1")

    def test_attributes_cannot_hide_what_is_pushed(self):
        self.env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="filter.hide.smudge", GIT_CONFIG_VALUE_0="echo clean")
        for attr in ("working-tree-encoding=UTF-16LE", "filter=hide"):
            self.write(".gitattributes", "conf.txt %s\n" % attr)
            with open(self.src + "/conf.txt", "wb") as f:
                f.write(("zorblat\ntoken = %s\n" % FAKE_SECRET).encode("utf-16-le" if "UTF" in attr else "utf-8"))
            self.commit("c")
            out = self.refused("private term in conf.txt:1")
            self.assertIn("in conf.txt:2", out)

    def test_symlink_is_refused(self):
        os.symlink("zorblat", self.src + "/link")
        self.commit("c")
        self.refused("link")

    def test_terms_file_missing_empty_or_broken(self):
        os.remove(os.path.join(self.src, TERMS))
        self.commit("c")
        self.refused(TERMS)
        for text in ("", "# only a comment\n\n"):
            self.write(TERMS, text)
            self.commit("c")
            self.refused(TERMS)
        self.write(TERMS, "zorb[lat\n")
        self.commit("c")
        self.refused("cannot scan")

    def test_crlf_terms_still_match(self):
        self.write(TERMS, "zorb[l]at\r\n")
        self.write("a.txt", "zorblat\n")
        self.commit("c")
        self.refused("a.txt:1")

    def test_gitleaks_missing_or_failing(self):
        b = self.t + "/bin"
        os.mkdir(b)
        for tool in ("git", "sh", "sed", "grep", "mktemp", "rm", "mkdir", "cat", "tr", "python3", "dirname", "awk", "cut"):
            os.symlink(shutil.which(tool), b + "/" + tool)
        env = dict(self.env, PATH=b)
        self.refused("gitleaks", env=env)
        with open(b + "/gitleaks", "w") as f:
            f.write("#!/bin/sh\nexit 1\n")
        os.chmod(b + "/gitleaks", 0o755)
        self.refused("gitleaks", env=env)

    def test_unreachable_remote_fails(self):
        shutil.rmtree(self.pub)
        self.assertNotEqual(self.publish().returncode, 0)


class Workflows(unittest.TestCase):
    def test_jobs_that_write_run_only_in_the_private_repo(self):
        for name in ("publish.yml", "upstream-diff.yml"):
            with open(os.path.join(HERE, ".github", "workflows", name)) as f:
                self.assertIn("github.repository == 'Hersy/caos-skills'", f.read(), name)


if __name__ == "__main__":
    unittest.main()
