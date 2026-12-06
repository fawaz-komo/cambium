"""The plate must always be well-formed, even for strange specimens."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from cambium.render import render_svg
from cambium.rings import Record, Ring


def specimen(years: int = 12, *, name: str = "acme/widget", scar: bool = True, missing: bool = False) -> Record:
    rings = []
    for index in range(years):
        rings.append(
            Ring(
                year=1990 + index,
                commits=50 + index * 7,
                authors=3,
                insertions=400 + index,
                deletions=120 + index,
                files=9,
                width_mm=0.4 + (index % 6) * 0.6,
                latewood=(index % 5) / 6,
                scar=scar and index == years // 2,
                max_deletion=9000 if scar and index == years // 2 else 20,
                max_deletion_subject="delete the old tree",
                drought=index in (2, 3),
                missing=missing and index == 4,
                partial=index == years - 1,
            )
        )
    return Record(
        name=name,
        rings=rings,
        commits_total=sum(r.commits for r in rings),
        files_total=120,
        authors_total=7,
        generated="2026-12-05",
    )


class RenderTests(unittest.TestCase):
    def test_output_is_valid_svg(self) -> None:
        svg = render_svg(specimen())
        root = ET.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertEqual(root.get("width"), "1600")
        self.assertEqual(root.get("height"), "1040")

    def test_specimen_is_named_in_the_title(self) -> None:
        svg = render_svg(specimen(name="acme/widget"))
        self.assertIn("acme/widget", svg)

    def test_svg_discloses_heuristic_and_normalized_width_interpretation(self) -> None:
        svg = render_svg(specimen())
        self.assertIn("ANALOGY ONLY", svg)
        self.assertIn("NOT HEALTH OR PRODUCTIVITY", svg)
        self.assertIn("WIDTHS NORMALIZED WITHIN THIS REPOSITORY", svg)
        self.assertIn("LOG-SCALED; NORMALIZED PER REPOSITORY", svg)
        self.assertIn("latest UTC author date 2026-12-05", svg)

    def test_width_series_plate_labels_input_measurements(self) -> None:
        record = Record(
            name="oak",
            rings=[Ring(year=2000, width_mm=0.7), Ring(year=2001, width_mm=1.2)],
        )
        svg = render_svg(record)
        ET.fromstring(svg)
        self.assertIn("WIDTHS ARE SUPPLIED MEASUREMENTS", svg)
        self.assertNotIn("WIDTHS NORMALIZED WITHIN THIS REPOSITORY", svg)

    def test_render_is_deterministic(self) -> None:
        self.assertEqual(render_svg(specimen()), render_svg(specimen()))

    def test_one_ring_specimen_renders(self) -> None:
        record = specimen(years=1)
        record.rings[0].partial = True
        svg = render_svg(record)
        ET.fromstring(svg)

    def test_missing_ring_and_no_wound_still_renders(self) -> None:
        svg = render_svg(specimen(years=8, scar=False, missing=True))
        ET.fromstring(svg)
        self.assertNotIn("FIRE SCAR", svg)

    def test_long_repository_name_does_not_break_the_columns(self) -> None:
        svg = render_svg(specimen(name="organisation/a-very-long-repository-name-indeed"))
        ET.fromstring(svg)

    def test_no_literal_none_leaks_into_the_markup(self) -> None:
        self.assertNotIn(">None<", render_svg(specimen()))


if __name__ == "__main__":
    unittest.main()
