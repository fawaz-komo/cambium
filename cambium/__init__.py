"""cambium — dendrochronology for software repositories.

Read a git history as a tree cross-section: one ring per calendar year, width
from log-scaled increments, latewood from autumn commits, fire scars from the
biggest single deletions, droughts from dormant seasons. Then date fragments
against a master chronology the way a dendrochronologist would.

    >>> from cambium import build_record, render_svg
    >>> record = build_record("path/to/repo")
    >>> open("plate.svg", "w").write(render_svg(record))
"""

from .crossdate import CrossDate, Match, crossdate, crossdate_series
from .interpret import build_report, figure_reading
from .render import render_svg
from .rings import Record, Ring, build_record
from .rwl import read_rwl, write_rwl

__version__ = "0.1.0"

__all__ = [
    "CrossDate",
    "Match",
    "Record",
    "Ring",
    "build_record",
    "build_report",
    "crossdate",
    "crossdate_series",
    "figure_reading",
    "read_rwl",
    "render_svg",
    "write_rwl",
    "__version__",
]
