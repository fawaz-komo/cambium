"""Tucson RWL — the lingua franca of dendrochronology, since 1970-something.

Writing repositories into RWL means a git history can be filed in the same
format as an 8,000-year oak chronology, and cross-dated against one.

    line 1 : site id (cols 1-6), first year (7-10), last year (11-14)
    then   : 4-digit year, then up to ten 3-digit widths in 0.01 mm,
             terminated by the sentinel 999

We round to hundredths of a millimetre so nothing is lost on the way back in.
"""

from __future__ import annotations

import re
from typing import Sequence

from .rings import Record, Ring

SENTINEL = "999"
PER_LINE = 10
_TOKEN = re.compile(r"^-?\d+$")


def site_code(name: str, length: int = 6) -> str:
    """A short, human-readable site id: 'requests' -> 'REQUES'."""
    letters = re.sub(r"[^A-Za-z0-9]", "", name.upper())
    return (letters or "CAMBIA")[:length]


def write_rwl(record: Record, site: str | None = None) -> str:
    """Serialise a record to Tucson decadal format."""
    if not record.rings:
        return ""
    code = (site or site_code(record.name.rsplit("/", 1)[-1]))[:6]
    values = [max(0, int(round(r.width_mm * 100))) for r in record.rings]
    tokens = [f"{v:3d}" for v in values]

    lines = [f"{code:<6}{record.first_year:>4}{record.last_year:>4}"]
    for start in range(0, len(tokens), PER_LINE):
        chunk = tokens[start : start + PER_LINE]
        lines.append(f"{record.first_year + start:4d}{''.join(chunk)}")

    if len(tokens) % PER_LINE == 0:
        lines.append(f"{'':4d}{SENTINEL}")
    else:
        lines[-1] += SENTINEL
    return "\n".join(lines) + "\n"


def read_rwl(text: str) -> tuple[str, int, int, list[int]]:
    """Parse Tucson decadal format. Returns (site, first_year, last_year, widths)."""
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        raise ValueError("empty RWL file")
    header = lines[0]
    site = header[:6].strip() or "UNKNOWN"
    try:
        first = int(header[6:10])
        last = int(header[10:14])
    except ValueError as exc:
        raise ValueError(f"bad RWL header: {header!r}") from exc

    widths: list[int] = []
    for line in lines[1:]:
        payload = line[4:]
        for index in range(0, len(payload) - 2, 3):
            token = payload[index : index + 3].strip()
            if not token:
                continue
            if token == SENTINEL:
                return site, first, last, widths
            if not _TOKEN.match(token):
                continue
            widths.append(int(token))
    return site, first, last, widths


def rwl_series(text: str) -> tuple[str, int, list[float]]:
    """Parse RWL into (site, first_year, widths_mm)."""
    site, first, _last, values = read_rwl(text)
    return site, first, [v / 100.0 for v in values]


def rwl_from_widths(site: str, first_year: int, widths: Sequence[float]) -> str:
    """Write a bare width series (any series, tree or repository)."""
    fake = Record(
        name=site,
        rings=[Ring(year=first_year + i, width_mm=w) for i, w in enumerate(widths)],
    )
    return write_rwl(fake, site=site)
