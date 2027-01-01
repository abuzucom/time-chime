#!/usr/bin/env python3
"""Test the patched version of each major line that bun.lock resolves."""
import unittest

from tests.test_lockfile_security_floors import read_resolved_versions

# Each floor clears every advisory published for its major line by 2027-01-01.
PATCHED_LINE_FLOORS = {
    # GHSA-mh99-v99m-4gvg, GHSA-rgw5-rvv9-x895, GHSA-6j4f-fj2g-mc7p,
    # GHSA-qhr7-859c-m2p7, GHSA-q2hr-2g5m-vwhr.
    "brace-expansion": ((1, 1, 21), (2, 1, 7), (5, 0, 12)),
    # GHSA-c83g-rgw3-j3cx, GHSA-73wf-gq98-2v4g.
    "browserslist": ((4, 28, 7),),
    # GHSA-mc5p-3gj7-h877.
    "es-toolkit": ((1, 53, 1),),
    # GHSA-qw65-cvwx-89v3 and the earlier host and scheme confusion advisories.
    "fast-uri": ((3, 1, 9),),
    # GHSA-5p4m-2wfm-xmqj, GHSA-2883-xcg3-v3hh, GHSA-2xrw-5p2q-h55j.
    "js-yaml": ((4, 3, 3),),
    # GHSA-68fv-2mgg-jv7q.
    "source-map-js": ((1, 2, 2),),
}


def find_line_floor(
    version: tuple[int, int, int], line_floors: tuple[tuple[int, int, int], ...],
) -> tuple[int, int, int]:
    """Return the floor for the major line of a version.

    An unlisted major line gets the highest floor. An older unlisted line
    fails the comparison. A newer line passes.
    """
    for line_floor in line_floors:
        if line_floor[0] == version[0]:
            return line_floor
    return max(line_floors)


class LockfileReleaseLineTest(unittest.TestCase):
    """Every resolved copy must hold the patched version of its major line."""

    def test_resolved_copies_meet_lines(self) -> None:
        """Verify each resolved copy against the floor of its major line."""
        resolved_versions = read_resolved_versions()
        for package_name, line_floors in PATCHED_LINE_FLOORS.items():
            with self.subTest(package=package_name):
                self.assertIn(package_name, resolved_versions)
                for resolved in resolved_versions[package_name]:
                    self.assertGreaterEqual(resolved, find_line_floor(resolved, line_floors))


if __name__ == "__main__":
    unittest.main()
