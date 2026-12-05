"""Aggregate increments into annual rings.

A ring records one calendar year of growth. Trees grow fast in spring
(earlywood: pale, wide, cheap) and slowly in late summer (latewood: dark,
dense, expensive). Repositories behave much the same, so the model carries
four readings per ring:

    width      how much tissue was laid down      -> commits, log-scaled
    latewood   how much of it landed late in the season -> autumn push
    scar       a catastrophic wound               -> one enormous deletion
    drought    a season the cambium barely stirred -> near-silence

A calendar year with no commits at all is a *missing ring*: the section simply
has nothing to show for that year, exactly as in a stressed tree.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Iterable, Sequence

from .gitlog import Commit, load_commits, repo_name

MISSING_WIDTH_MM = 0.12
MIN_WIDTH_MM = 0.30
MAX_WIDTH_MM = 4.00
LATEWOOD_DAYS = 60
BURST_WINDOW_DAYS = 45


def _utc(stamp: int) -> datetime:
    return datetime.fromtimestamp(stamp, tz=timezone.utc)


def utc_year(stamp: int) -> int:
    return _utc(stamp).year


def _iso_day(stamp: int) -> str:
    return _utc(stamp).date().isoformat()


@dataclass
class Ring:
    """One year of growth."""

    year: int
    commits: int = 0
    authors: int = 0
    insertions: int = 0
    deletions: int = 0
    files: int = 0
    max_deletion: int = 0
    max_deletion_subject: str = ""
    first_day: str = ""
    last_day: str = ""
    width_mm: float = MISSING_WIDTH_MM
    latewood: float = 0.0
    scar: bool = False
    drought: bool = False
    false_ring: bool = False
    missing: bool = False
    partial: bool = False
    burst_days: int = 0
    busiest_day: str = ""
    busiest_day_commits: int = 0

    @property
    def churn(self) -> int:
        return self.insertions + self.deletions

    @property
    def label(self) -> str:
        return "missing ring" if self.missing else f"{self.width_mm:.2f} mm"

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class Record:
    """A complete core sample: every ring from pith to bark."""

    name: str
    rings: list[Ring]
    commits_total: int = 0
    files_total: int = 0
    authors_total: int = 0
    generated: str = ""
    source: str = ""
    notes: list[str] = field(default_factory=list)

    # -- shape -----------------------------------------------------------
    @property
    def first_year(self) -> int:
        return self.rings[0].year

    @property
    def last_year(self) -> int:
        return self.rings[-1].year

    @property
    def span(self) -> str:
        return f"{self.first_year}\u2013{self.last_year}"

    @property
    def widths(self) -> list[float]:
        return [r.width_mm for r in self.rings]

    @property
    def present(self) -> list[Ring]:
        return [r for r in self.rings if not r.missing]

    @property
    def median_commits(self) -> float:
        return statistics.median([r.commits for r in self.present]) if self.present else 0.0

    @property
    def missing_years(self) -> list[int]:
        return [r.year for r in self.rings if r.missing]

    @property
    def scar_years(self) -> list[int]:
        return [r.year for r in self.rings if r.scar]

    @property
    def drought_years(self) -> list[int]:
        return [r.year for r in self.rings if r.drought]

    @property
    def false_ring_years(self) -> list[int]:
        return [r.year for r in self.rings if r.false_ring]

    @property
    def widest(self) -> Ring:
        return max(self.present, key=lambda r: r.width_mm)

    @property
    def narrowest(self) -> Ring:
        return min(self.present, key=lambda r: r.width_mm)

    # -- serialisation ---------------------------------------------------
    def as_dict(self) -> dict:
        return {
            "format": "cambium/1",
            "name": self.name,
            "source": self.source,
            "generated": self.generated,
            "commits_total": self.commits_total,
            "files_total": self.files_total,
            "authors_total": self.authors_total,
            "notes": list(self.notes),
            "rings": [r.as_dict() for r in self.rings],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Record":
        rings = [Ring(**r) for r in data.get("rings", [])]
        return cls(
            name=data.get("name", "unknown"),
            rings=rings,
            commits_total=data.get("commits_total", 0),
            files_total=data.get("files_total", 0),
            authors_total=data.get("authors_total", 0),
            generated=data.get("generated", ""),
            source=data.get("source", ""),
            notes=list(data.get("notes", [])),
        )

    def to_json(self, *, indent: int | None = 2) -> str:
        import json

        return json.dumps(self.as_dict(), indent=indent, ensure_ascii=False)


def _burst_share(stamps: Sequence[int], window_days: int = BURST_WINDOW_DAYS) -> tuple[float, int]:
    """Largest fraction of a year's commits landing inside one window."""
    if not stamps:
        return 0.0, 0
    ordered = sorted(stamps)
    span = window_days * 86400
    best = 1
    left = 0
    for right, stamp in enumerate(ordered):
        while ordered[left] < stamp - span:
            left += 1
        best = max(best, right - left + 1)
    return best / len(ordered), window_days


def _summarise(year: int, commits: Sequence[Commit]) -> Ring:
    if not commits:
        return Ring(year=year, missing=True, width_mm=MISSING_WIDTH_MM)

    ring = Ring(year=year, commits=len(commits))
    ring.authors = len({c.email or c.author for c in commits})
    ring.insertions = sum(c.insertions for c in commits)
    ring.deletions = sum(c.deletions for c in commits)
    ring.files = sum(c.files for c in commits)

    biggest = max(commits, key=lambda c: c.deletions)
    ring.max_deletion = biggest.deletions
    ring.max_deletion_subject = biggest.subject

    stamps = [c.timestamp for c in commits]
    ring.first_day = _iso_day(min(stamps))
    ring.last_day = _iso_day(max(stamps))

    days: dict[str, int] = {}
    for stamp in stamps:
        day = _iso_day(stamp)
        days[day] = days.get(day, 0) + 1
    ring.busiest_day, ring.busiest_day_commits = max(days.items(), key=lambda kv: (kv[1], kv[0]))

    # latewood: growth in the last stretch of the season (Nov 1 -> Dec 31)
    season_end = datetime(year, 11, 1, tzinfo=timezone.utc).timestamp()
    ring.latewood = sum(1 for s in stamps if s >= season_end) / len(stamps)

    share, window = _burst_share(stamps)
    ring.false_ring = ring.commits >= 80 and share >= 0.55
    ring.burst_days = window if ring.false_ring else 0
    return ring


def _assign_widths(rings: list[Ring]) -> None:
    present = [r for r in rings if not r.missing]
    if not present:
        return
    logs = [math.log1p(r.commits) for r in present]
    lo, hi = min(logs), max(logs)
    for ring in present:
        if hi - lo < 1e-9:
            ring.width_mm = round((MIN_WIDTH_MM + MAX_WIDTH_MM) / 2, 2)
        else:
            ramp = (math.log1p(ring.commits) - lo) / (hi - lo)
            ring.width_mm = round(MIN_WIDTH_MM + (MAX_WIDTH_MM - MIN_WIDTH_MM) * ramp, 2)


def build_record(
    source: str,
    *,
    name: str | None = None,
    commits: Iterable[Commit] | None = None,
) -> Record:
    """Core the specimen: commits in, rings out."""
    if commits is None:
        commits = load_commits(source)
    commits = list(commits)
    if not commits:
        raise ValueError(f"no commits found in {source!r}")

    by_year: dict[int, list[Commit]] = {}
    for commit in commits:
        by_year.setdefault(utc_year(commit.timestamp), []).append(commit)

    years = range(min(by_year), max(by_year) + 1)
    rings = [_summarise(year, by_year.get(year, [])) for year in years]
    _assign_widths(rings)

    # A wound: one commit that tore out a great deal more than the specimen
    # normally loses in a whole season. Trees record fire this way.
    annual_deletions = [r.deletions for r in rings if not r.missing]
    deletion_cut = max(500.0, 2.5 * statistics.median(annual_deletions or [0]))
    median = statistics.median([r.commits for r in rings if not r.missing]) if len(rings) > 1 else 1.0
    drought_cut = max(1.0, round(0.3 * median))
    for ring in rings:
        if ring.missing:
            continue
        ring.scar = ring.max_deletion >= deletion_cut
        ring.drought = ring.commits <= drought_cut

    # Edge seasons: a core sampled mid-season ends in a partial ring, and a
    # specimen that starts in spring began with a partial one.
    first_stamp = min(c.timestamp for c in commits)
    last_stamp = max(c.timestamp for c in commits)
    rings[0].partial = first_stamp > datetime(rings[0].year, 3, 1, tzinfo=timezone.utc).timestamp()
    rings[-1].partial = last_stamp < datetime(rings[-1].year, 11, 1, tzinfo=timezone.utc).timestamp()

    stamps = [c.timestamp for c in commits]
    return Record(
        name=name or repo_name(source),
        rings=rings,
        commits_total=len(commits),
        files_total=sum(c.files for c in commits),
        authors_total=len({c.email or c.author for c in commits}),
        generated=_iso_day(max(stamps)),
        source=str(source),
    )
