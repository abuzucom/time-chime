#!/usr/bin/env python3
"""Test how the ZAP workflow records its results."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "zap-baseline.yml"
SUMMARY_STEP = "Add results to the run summary"
TIMEOUT_SECONDS = 60
REPORT = {"site": [{"alerts": [{
    "name": "Example alert", "riskdesc": "Low (High)", "cweid": "1",
    "wascid": "2", "instances": [{}, {}],
}]}]}


class ZapBaselineWorkflowTest(unittest.TestCase):
    """The scan job records results on the run and pushes nothing."""

    def setUp(self):
        """Load the scan job from the workflow."""
        document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        self.job = document["jobs"]["baseline"]
        self.steps = self.job["steps"]

    def test_job_pushes_no_commit(self):
        """The job holds read access and runs no Git command."""
        self.assertEqual(self.job["permissions"]["contents"], "read")
        for step in self.steps:
            self.assertNotRegex(step.get("run", ""), r"\bgit\s")

    def test_checkout_drops_credentials(self):
        """The checkout step stores no token for a scan action to read."""
        checkout = next(
            step for step in self.steps
            if step.get("uses", "").startswith("actions/checkout@"))
        self.assertIs(checkout["with"]["persist-credentials"], False)

    @unittest.skipUnless(
        os.name == "posix" and shutil.which("node") and shutil.which("bash"),
        "the summary step runs in bash with node")
    def test_summary_holds_scan_results(self):
        """The summary step writes the target and the alert to the summary."""
        step = next(step for step in self.steps if step.get("name") == SUMMARY_STEP)
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            for relative in ("scripts/update-zap-report.mjs", "docs/COMPLIANCE.md"):
                target = workspace / relative
                target.parent.mkdir()
                shutil.copyfile(ROOT / relative, target)
            report = workspace / step["env"]["REPORT_JSON"]
            report.write_text(json.dumps(REPORT), encoding="utf-8")
            summary = workspace / "summary.md"
            result = subprocess.run(
                ["bash", "-e", "-c", step["run"]], cwd=workspace,
                capture_output=True, text=True, encoding="utf-8",
                env={**os.environ, "TARGET_URL": "https://example.invalid",
                     "REPORT_JSON": report.name, "RUN_URL": "",
                     "GITHUB_STEP_SUMMARY": str(summary)},
                timeout=TIMEOUT_SECONDS, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            text = summary.read_text(encoding="utf-8")
        self.assertIn("**Target:** https://example.invalid", text)
        self.assertIn("| Low | Example alert | 1 | 2 |", text)
        self.assertNotIn("Dependency remediation SLA", text)


if __name__ == "__main__":
    unittest.main()
