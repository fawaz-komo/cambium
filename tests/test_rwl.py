"""Tucson RWL: the format a repository and an oak chronology can share."""

from __future__ import annotations

import unittest

from cambium.rings import Record, Ring
from cambium.rwl import read_rwl, rwl_from_widths, rwl_series, site_code, write_rwl

WIDTHS = [4.0, 3.79, 3.15, 2.6, 2.53, 2.77, 3.13, 2.11, 2.37, 1.03, 0.78, 0.41, 1.18, 0.62, 0.3, 1.48]


def sample() -> Record:
    return Record(
        name="requests/requests",
        rings=[Ring(year=2011 + i, width_mm=w) for i, w in enumerate(WIDTHS)],
    )


class HeaderTests(unittest.TestCase):
    def test_site_code_is_six_characters(self) -> None:
        self.assertEqual(site_code("requests/requests"), "REQUES")
        self.assertEqual(site_code("my-repo!"), "MYREPO")
        self.assertEqual(site_code(""), "CAMBIA")

    def test_header_carries_site_and_span(self) -> None:
        header = write_rwl(sample()).splitlines()[0]
        self.assertEqual(header[:6], "REQUES")
        self.assertEqual(header[6:10], "2011")
        self.assertEqual(header[10:14], "2026")

    def test_bad_header_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            read_rwl("nonsense\n")


class RoundTripTests(unittest.TestCase):
    def test_roundtrip_preserves_hundredths(self) -> None:
        record = sample()
        site, first, last, values = read_rwl(write_rwl(record))
        self.assertEqual(site, "REQUES")
        self.assertEqual((first, last), (2011, 2026))
        self.assertEqual(values, [round(w * 100) for w in record.widths])

    def test_ten_values_per_line_then_sentinel(self) -> None:
        lines = write_rwl(sample()).splitlines()
        self.assertEqual(len(lines[1][4:]), 30)
        self.assertEqual(len(lines[2][4:]), 21)  # 6 values + 999
        self.assertTrue(lines[-1].endswith("999"))

    def test_widths_reconstruct_millimetres(self) -> None:
        site, first, widths = rwl_series(write_rwl(sample()))
        self.assertEqual(first, 2011)
        self.assertEqual([round(w, 2) for w in widths], WIDTHS)

    def test_bare_series_can_be_written(self) -> None:
        text = rwl_from_widths("OAK", 1650, [1.2, 1.4, 0.9, 2.0])
        site, first, _last, values = read_rwl(text)
        self.assertEqual((site, first, values), ("OAK", 1650, [120, 140, 90, 200]))

    def test_sentinel_mid_stream_stops_reading(self) -> None:
        text = "OAKS  1900  1902\n1900120140999\n"
        _site, _first, _last, values = read_rwl(text)
        self.assertEqual(values, [120, 140])


if __name__ == "__main__":
    unittest.main()
