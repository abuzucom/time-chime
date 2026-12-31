#!/usr/bin/env python3
"""Test that bun.lock resolves packages at or above their patched versions."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCKFILE_PATH = ROOT / "bun.lock"
# A resolved entry reads `"<key>": ["<name>@<version>", ...]`. The key of a
# nested copy differs from its name. The pattern reads the resolved name.
RESOLVED_ENTRY_PATTERN = re.compile(r'(?m)^    "[^"\n]+": \["([^"\n]+)@(\d+)\.(\d+)\.(\d+)[^"\n]*"')
# Each floor clears every cited advisory.
PATCHED_VERSION_FLOORS = {
    # GHSA-97r2-qh9m-474h, GHSA-wp97-x4hv-qvhp, GHSA-7rv5-mrxv-xcr9,
    # GHSA-9wx9-5pv9-3349, GHSA-f86p-h4j2-7qgj.
    "seroval": (1, 6, 11),
    # GHSA-p4f5-76q4-ffq7: code execution through an exposed dev server.
    "vite": (8, 3, 7),
    # GHSA-ghv9-86vm-4v8m, GHSA-m6qr-m48x-3xhh, GHSA-w3gc-668g-rf8f.
    # 7.1.1 clears all three. 7.1.2 repairs its batch file path regression.
    "cross-spawn": (7, 1, 2),
}


def read_resolved_versions() -> dict[str, list[tuple[int, int, int]]]:
    """Return every resolved version in bun.lock, grouped by package name."""
    resolved_versions: dict[str, list[tuple[int, int, int]]] = {}
    lockfile_text = LOCKFILE_PATH.read_text(encoding="utf-8")
    for name, major, minor, patch in RESOLVED_ENTRY_PATTERN.findall(lockfile_text):
        resolved_versions.setdefault(name, []).append((int(major), int(minor), int(patch)))
    return resolved_versions


class LockfileSecurityFloorTest(unittest.TestCase):
    """Every resolved copy of a listed package must hold a patched release."""

    def test_resolved_copies_meet_floors(self) -> None:
        """Verify each resolved copy meets the patched version floor."""
        resolved_versions = read_resolved_versions()
        for package_name, version_floor in PATCHED_VERSION_FLOORS.items():
            with self.subTest(package=package_name):
                self.assertIn(package_name, resolved_versions)
                for resolved in resolved_versions[package_name]:
                    self.assertGreaterEqual(resolved, version_floor)


if __name__ == "__main__":
    unittest.main()
