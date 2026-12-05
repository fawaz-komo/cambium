"""Ring formation: aggregation, pathologies, archival."""

from __future__ import annotations

import os
import tempfile
import unittest

from tests.helpers import SCARRED_HISTORY, make_repo

from cambium.rings import Record, Ring, build_record


class RingFormationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.repo = make_repo(os.path.join(cls.tmp.name, "specimen"), SCARRED_HISTORY)
        cls.record = build_record(cls.repo, name="test/specimen")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def ring(self, year: int) -> Ring:
        return next(r for r in self.record.rings if r.year == year)

    def test_every_calendar_year_gets_a_ring(self) -> None:
        self.assertEqual([r.year for r in self.record.rings], list(range(2014, 2023)))

    def test_year_without_commits_is_a_missing_ring(self) -> None:
        gap = self.ring(2020)
        self.assertTrue(gap.missing)
        self.assertEqual(gap.commits, 0)
        self.assertEqual(self.record.missing_years, [2020])
        self.assertEqual(gap.width_mm, min(r.width_mm for r in self.record.rings))

    def test_commits_are_counted_and_attributed(self) -> None:
        self.assertEqual(self.ring(2019).commits, 10)
        self.assertEqual(self.ring(2019).authors, 1)
        self.assertEqual(self.record.commits_total, len(SCARRED_HISTORY))
        self.assertEqual(self.record.authors_total, 1)

    def test_width_is_monotone_in_commits(self) -> None:
        present = [r for r in self.record.rings if not r.missing]
        by_commits = sorted(present, key=lambda r: r.commits)
        by_width = sorted(present, key=lambda r: r.width_mm)
        self.assertEqual([r.year for r in by_commits], [r.year for r in by_width])
        self.assertEqual(self.record.widest.year, 2019)
        self.assertEqual(self.record.narrowest.year, 2021)

    def test_widths_are_bounded(self) -> None:
        for ring in self.record.rings:
            self.assertGreater(ring.width_mm, 0)
            self.assertLessEqual(ring.width_mm, 4.0 + 1e-9)

    def test_a_huge_deletion_is_a_fire_scar(self) -> None:
        wound = self.ring(2021)
        self.assertTrue(wound.scar)
        self.assertEqual(wound.max_deletion, 6000)
        self.assertEqual(wound.deletions, 6000)
        self.assertIn("delete vendored table", wound.max_deletion_subject)
        self.assertEqual(self.record.scar_years, [2021])

    def test_quiet_season_is_drought(self) -> None:
        self.assertTrue(self.ring(2021).drought)
        self.assertEqual(self.record.drought_years, [2021])

    def test_core_sampled_mid_season_is_partial(self) -> None:
        self.assertTrue(self.record.rings[-1].partial)
        self.assertFalse(self.ring(2019).partial)

    def test_ring_record_roundtrips_through_json(self) -> None:
        restored = Record.from_dict(self.record.as_dict())
        self.assertEqual(restored.name, self.record.name)
        self.assertEqual(restored.widths, self.record.widths)
        self.assertEqual(restored.scar_years, self.record.scar_years)
        self.assertEqual(restored.missing_years, self.record.missing_years)
        self.assertEqual(restored.rings[-1].partial, self.record.rings[-1].partial)

    def test_formations_are_deterministic(self) -> None:
        again = build_record(self.repo, name="test/specimen")
        self.assertEqual(again.widths, self.record.widths)
        self.assertEqual(again.generated, self.record.generated)

    def test_empty_specimen_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty = make_repo(os.path.join(tmp, "empty"), [])
            with self.assertRaises(ValueError):
                build_record(empty)


if __name__ == "__main__":
    unittest.main()
