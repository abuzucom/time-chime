#!/usr/bin/env python3
"""Run the Node pin fixer against temporary workflows and local remotes."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXER = ROOT / "scripts" / "check-action-pins.mjs"
NODE = shutil.which("node")
TIMEOUT_SECONDS = 60
TEST_NAME = "Pin Test"
TEST_EMAIL = "pin-test@example.invalid"


@unittest.skipIf(NODE is None, "node is required to run the pin fixer")
class FixActionPinsTest(unittest.TestCase):
    """The fixer resolves tags and leaves commit pins alone."""

    def setUp(self):
        """Create a workflow tree and one tagged local action repository."""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        # The fixer runs only when its real path equals the invoked path. The
        # macOS temporary directory sits behind a symlink.
        self.base = Path(temporary.name).resolve()
        self.workflow = self.base / "project" / ".github" / "workflows" / "ci.yml"
        self.workflow.parent.mkdir(parents=True)
        self.fixer = self.base / "project" / "scripts" / FIXER.name
        self.fixer.parent.mkdir()
        shutil.copyfile(FIXER, self.fixer)
        # A Git hook sets GIT_DIR and related variables for its child
        # processes. Those values redirect the test commands.
        inherited = {
            name: value for name, value in os.environ.items()
            if not name.startswith("GIT_")
        }
        # The insteadOf rule sends github.com lookups to local repositories.
        self.environment = {
            **inherited,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": f"url.{(self.base / 'remotes').as_uri()}/.insteadOf",
            "GIT_CONFIG_VALUE_0": "https://github.com/",
            "GIT_AUTHOR_NAME": TEST_NAME,
            "GIT_AUTHOR_EMAIL": TEST_EMAIL,
            "GIT_COMMITTER_NAME": TEST_NAME,
            "GIT_COMMITTER_EMAIL": TEST_EMAIL,
        }
        self.commit = self._create_action()

    def _run(self, *command: str) -> subprocess.CompletedProcess:
        """Run one command in the isolated Git environment."""
        return subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8",
            env=self.environment, timeout=TIMEOUT_SECONDS, check=False)

    def _create_action(self) -> str:
        """Create the example/action remote with a v1.2.3 tag."""
        remote = str(self.base / "remotes" / "example" / "action.git")
        for arguments in (
                ("init", "--quiet", remote),
                ("-C", remote, "commit", "--quiet", "--allow-empty", "-m", "init"),
                ("-C", remote, "tag", "v1.2.3")):
            result = self._run("git", *arguments)
            self.assertEqual(result.returncode, 0, result.stderr)
        return self._run("git", "-C", remote, "rev-parse", "HEAD").stdout.strip()

    def _fix(self, *references: str) -> subprocess.CompletedProcess:
        """Write the references to the workflow and run the fixer."""
        lines = [f"      - uses: {reference}\n" for reference in references]
        self.workflow.write_text("".join(lines), encoding="utf-8")
        return self._run(NODE, str(self.fixer), "--fix")

    def test_uncommented_commit_pin_succeeds(self):
        """A commit pin without a version comment needs no tag lookup."""
        reference = f"example/action@{self.commit}"
        result = self._fix(reference)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(reference, result.stdout)
        self.assertEqual(
            self.workflow.read_text(encoding="utf-8"),
            f"      - uses: {reference}\n")

    def test_check_accepts_uncommented_commit(self):
        """The check mode notes a commit pin without a version comment."""
        reference = f"example/action@{self.commit}"
        self._fix(reference)
        result = self._run(NODE, str(self.fixer))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"note: no version comment: {reference}", result.stdout)

    def test_check_rejects_tag(self):
        """The check mode fails on a mutable tag."""
        self.workflow.write_text(
            "      - uses: example/action@v1.2.3\n", encoding="utf-8")
        result = self._run(NODE, str(self.fixer))
        self.assertEqual(result.returncode, 1)
        self.assertIn("example/action@v1.2.3", result.stderr)

    def test_tag_resolves_beside_commit(self):
        """A commit pin does not stop the fixer from pinning a tag."""
        pinned = f"example/action/nested@{self.commit}"
        result = self._fix(pinned, "example/action@v1.2.3")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.workflow.read_text(encoding="utf-8"),
            f"      - uses: {pinned}\n"
            f"      - uses: example/action@{self.commit} # v1.2.3\n")

    def test_unknown_tag_fails(self):
        """A tag that the remote lacks still fails the run."""
        result = self._fix("example/action@v9.9.9")
        self.assertEqual(result.returncode, 1)
        self.assertIn('no tag "v9.9.9"', result.stderr)


if __name__ == "__main__":
    unittest.main()
