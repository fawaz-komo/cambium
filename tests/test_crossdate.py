"""Cross-dating: offsets, partial rings, and honest failures."""

from __future__ import annotations

import math
import random
import unittest

from cambium.crossdate import (
    P_ACCEPT,
    crossdate,
    crossdate_series,
    skeleton_markers,
    two_sided_p,
)
from cambium.rings import Record, Ring


def series(length: int, seed: int = 7) -> list[float]:
    """A growth rhythm: a slow cycle with weather noise on top."""
    rng = random.Random(seed)
    return [1.6 + 0.9 * math.sin(i / 2.7) + rng.uniform(-0.25, 0.25) for i in range(length)]


def noise(length: int, seed: int = 7) -> list[float]:
    """No rhythm at all: the null hypothesis, made visible."""
    rng = random.Random(seed)
    return [rng.uniform(0.4, 3.2) for _ in range(length)]


def autocorrelated_noise(length: int, seed: int) -> list[float]:
    """A positive-valued, independent AR(1) control series."""
    rng = random.Random(seed)
    value = 0.0
    result = []
    for _ in range(length):
        value = 0.85 * value + rng.gauss(0, 0.35)
        result.append(2.0 + value)
    return result


def record(name: str, widths: list[float], first_year: int = 1900, **kwargs) -> Record:
    rings = [
        Ring(year=first_year + i, width_mm=w, commits=max(1, int(w * 10)), **kwargs)
        for i, w in enumerate(widths)
    ]
    return Record(name=name, rings=rings)


class SkeletonTests(unittest.TestCase):
    def test_narrow_rings_are_marked(self) -> None:
        widths = [2.0, 2.0, 0.4, 2.0, 1.9, 0.5]
        self.assertEqual(skeleton_markers(widths), {2, 5})

    def test_empty_series_has_no_markers(self) -> None:
        self.assertEqual(skeleton_markers([]), set())


class OffsetTests(unittest.TestCase):
    def test_recovers_a_known_offset(self) -> None:
        master = series(60)
        fragment = master[20:35]
        best = crossdate_series(master, fragment)[0]
        self.assertEqual(best.lag, 20)
        self.assertEqual(best.overlap, 15)
        self.assertGreater(best.t, 20)

    def test_recovers_offset_despite_noise(self) -> None:
        master = series(60, seed=11)
        rng = random.Random(3)
        fragment = [w + rng.uniform(-0.35, 0.35) for w in master[33:48]]
        best = crossdate_series(master, fragment)[0]
        self.assertEqual(best.lag, 33)
        self.assertLessEqual(best.p, P_ACCEPT)

    def test_unrelated_series_are_not_dated(self) -> None:
        master = noise(40, seed=1)
        stranger = noise(14, seed=99)
        best = crossdate_series(master, stranger)[0]
        self.assertGreater(best.p, P_ACCEPT)

    def test_independent_autocorrelated_series_are_not_dated(self) -> None:
        master = record("master", autocorrelated_noise(48, seed=2))
        stranger = record("stranger", autocorrelated_noise(16, seed=20))
        result = crossdate(master, stranger)
        self.assertFalse(result.dated)
        self.assertGreater(result.best.p, P_ACCEPT)

    def test_short_overlap_is_refused(self) -> None:
        self.assertEqual(crossdate_series([1.0, 2.0], [1.0, 2.0], min_overlap=4), [])

    def test_matches_are_sorted_by_evidence(self) -> None:
        matches = crossdate_series(series(50), series(50, seed=5)[10:30])
        self.assertEqual(matches, sorted(matches, key=lambda m: (-m.t, -m.overlap)))


class PartialRingTests(unittest.TestCase):
    def test_partial_edge_ring_is_trimmed(self) -> None:
        master = series(50, seed=4)
        fragment = record("fragment", master[12:27], first_year=1)
        fragment.rings.append(Ring(year=16, width_mm=0.12, partial=True))
        result = crossdate(record("master", master), fragment)
        self.assertTrue(result.dated)
        self.assertEqual(result.best.lag, 12)
        self.assertIn(1, result.best.trim)
        span = result.dated_span()
        self.assertEqual(span, (1912, 1927))

    def test_untrimmed_fit_wins_when_it_is_close(self) -> None:
        master = series(40, seed=6)
        fragment = record("fragment", master[5:25], first_year=1)
        fragment.rings[-1].partial = True
        result = crossdate(record("master", master), fragment)
        self.assertEqual(result.best.trim, (0, 0))
        self.assertEqual(result.best.lag, 5)


class PValueTests(unittest.TestCase):
    def test_matches_textbook_values(self) -> None:
        self.assertAlmostEqual(two_sided_p(2.228, 10), 0.05, places=4)
        self.assertAlmostEqual(two_sided_p(12.706, 1), 0.05, places=4)

    def test_degenerate_values(self) -> None:
        self.assertEqual(two_sided_p(0.0, 10), 1.0)
        self.assertEqual(two_sided_p(float("inf"), 10), 0.0)

    def test_short_overlaps_need_extreme_evidence(self) -> None:
        # r=0.99 on four rings is p~0.08 before correction, so it cannot date.
        stark = [1.0, 5.0, 1.0, 5.0]
        best = crossdate_series(stark * 4, stark)[0]
        self.assertGreater(best.p, P_ACCEPT)


class VerdictTests(unittest.TestCase):
    def test_strong_match_is_secure(self) -> None:
        master = series(50, seed=8)
        result = crossdate(record("master", master), record("frag", master[10:30], first_year=1))
        self.assertTrue(result.dated)
        self.assertEqual(result.best.confidence, "secure")
        self.assertIn("dated", result.verdict().lower())
        self.assertLessEqual(result.best.p, 0.001)

    def test_weak_match_says_so(self) -> None:
        result = crossdate(record("master", noise(40, seed=1)), record("frag", noise(14, seed=99)))
        self.assertFalse(result.dated)
        self.assertIn("not dated", result.verdict().lower())


if __name__ == "__main__":
    unittest.main()
