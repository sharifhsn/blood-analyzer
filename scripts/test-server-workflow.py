"""Exercise the contributor CLI offline against a tiny, disposable upstream."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()


class Workflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="analyzer-test-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project with spaces"
        self.source = self.root / "server"
        self.work = self.root / "local/blood"
        self.cli = self.root / "scripts/server"
        self.cli.parent.mkdir(parents=True)
        shutil.copy(ROOT / "scripts/server", self.cli)
        upstream = self.root / "upstream"
        upstream.mkdir()
        git(upstream, "init", "-q")
        for name in ("drive/lsp/handler", "lsp/protocol", "drive/read/lazy", "other"):
            f = upstream / "compiler" / (name + ".blood")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("upstream\n")
            if name != "other":
                dst = self.source / f.relative_to(upstream)
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_text("analyzer\n")
        git(upstream, "add", ".")
        git(upstream, "-c", "user.name=Test", "-c", "user.email=test@example.org",
            "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
        (self.source / "upstream").write_text(git(upstream, "rev-parse", "HEAD") + "\n")
        self.env = dict(os.environ, GIT_CONFIG_COUNT="1",
                        GIT_CONFIG_KEY_0=f"url.{upstream.as_uri()}.insteadOf",
                        GIT_CONFIG_VALUE_0="https://github.com/anomalyco/blood.git",
                        GIT_ALLOW_PROTOCOL="file")

    def prepare(self, success=True):
        result = subprocess.run([self.cli, "prepare"], cwd=self.root, env=self.env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        if not success:
            self.assertIn("Preserve your work", result.stderr)

    def test_edit_rename_and_drop(self):
        self.prepare()
        rel = "compiler/drive/lsp/handler.blood"
        self.assertEqual((self.work / rel).read_text(), "analyzer\n")
        self.assertEqual((self.work / "compiler/other.blood").read_text(), "upstream\n")
        tree = git(self.work, "write-tree")
        self.prepare()
        self.assertEqual(git(self.work, "write-tree"), tree)
        (self.source / rel).write_text("edited\n")
        (self.source / "compiler/drive/read/lazy.blood").unlink()
        new = self.source / "compiler/syntax/recovery.blood"
        new.parent.mkdir()
        new.write_text("recovery\n")
        self.prepare()
        self.assertEqual((self.work / rel).read_text(), "edited\n")
        self.assertEqual((self.work / "compiler/drive/read/lazy.blood").read_text(), "upstream\n")
        self.assertTrue((self.work / "compiler/syntax/recovery.blood").is_file())
        new.unlink()
        (self.source / rel).rename(self.source / "compiler/drive/lsp/new.blood")
        self.prepare()
        self.assertFalse((self.work / rel).exists())
        self.assertFalse((self.work / "compiler/syntax/recovery.blood").exists())
        self.assertEqual((self.work / "compiler/drive/lsp/new.blood").read_text(), "edited\n")

    def test_generated_edits_are_preserved(self):
        self.prepare()
        f = self.work / "compiler/lsp/protocol.blood"
        f.write_text("manual edit\n")
        self.prepare(success=False)
        git(self.work, "add", str(f))
        self.prepare(success=False)
        self.assertEqual(f.read_text(), "manual edit\n")

    def test_untracked_file_is_preserved(self):
        self.prepare()
        name = "compiler/lsp/new.blood"
        (self.source / name).write_text("new code\n")
        (self.work / name).write_text("manual edit\n")
        self.prepare(success=False)
        self.assertEqual((self.work / name).read_text(), "manual edit\n")

    def test_unrelated_directory_is_preserved(self):
        self.work.mkdir(parents=True)
        marker = self.work / "notes"
        marker.write_text("keep\n")
        self.prepare(success=False)
        self.assertEqual(marker.read_text(), "keep\n")


if __name__ == "__main__":
    unittest.main()
