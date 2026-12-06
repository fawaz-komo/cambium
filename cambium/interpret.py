"""The field report: what a dendrochronologist would write about the core.

Everything here is derived, deterministic and testable. The voice is borrowed
from survey notes: terse, factual, faintly amused by the tree.
"""

from __future__ import annotations

from typing import Iterable, Sequence

from .rings import Record, Ring

BAR_CHARS = "\u2588"
EMPTY_CHAR = "\u00b7"


def _n(value: int | float) -> str:
    return f"{int(value):,}"


def _truncate(text: str, limit: int = 62) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "\u2026"


def ring_bars(record: Record, width: int = 22) -> list[tuple[Ring, str]]:
    """A tiny in-terminal ring profile, one bar per year."""
    top = max(record.widths) or 1.0
    rows = []
    for ring in record.rings:
        if ring.missing:
            bar = EMPTY_CHAR * width
        else:
            filled = max(1, round(width * ring.width_mm / top))
            bar = BAR_CHARS * filled + EMPTY_CHAR * (width - filled)
        rows.append((ring, bar))
    return rows


def ring_flags(ring: Ring) -> str:
    flags = []
    if ring.missing:
        flags.append("missing")
    if ring.scar:
        flags.append("wound")
    if ring.drought:
        flags.append("dormant")
    if ring.false_ring:
        flags.append("false ring")
    if ring.partial:
        flags.append("partial")
    return ", ".join(flags)


def contiguous_ranges(years: Iterable[int]) -> list[tuple[int, int]]:
    ordered = sorted(set(years))
    if not ordered:
        return []
    ranges = [[ordered[0], ordered[0]]]
    for year in ordered[1:]:
        if year == ranges[-1][1] + 1:
            ranges[-1][1] = year
        else:
            ranges.append([year, year])
    return [(a, b) for a, b in ranges]


def _ranges_text(years: Sequence[int]) -> str:
    parts = []
    for start, end in contiguous_ranges(years):
        parts.append(str(start) if start == end else f"{start}\u2013{end}")
    return ", ".join(parts)


def figure_reading(record: Record, limit: int = 3) -> list[str]:
    """Two or three sentences for the plate. Data-driven, never invented."""
    present = record.present
    if not present:
        return ["An empty core: no growth recorded."]
    if record.commits_total == 0:
        # A bare width series (RWL): there are no increments to talk about.
        widest, narrowest = record.widest, record.narrowest
        return [
            f"{len(record.rings)} rings from {record.first_year} to {record.last_year}. "
            f"The widest is {widest.year} ({widest.width_mm:.2f} mm); "
            f"the narrowest, {narrowest.year} ({narrowest.width_mm:.2f} mm)."
        ]
    sentences: list[str] = []

    widest = record.widest
    narrowest = record.narrowest
    sentences.append(
        f"{len(record.rings)} rings from {record.first_year} to {record.last_year}. "
        f"The fattest is {widest.year} ({_n(widest.commits)} increments); "
        f"the leanest, {narrowest.year} ({_n(narrowest.commits)})."
    )

    if record.scar_years:
        wounded = max((r for r in record.rings if r.scar), key=lambda r: r.max_deletion)
        sentences.append(
            f"{wounded.year} carries a fire scar: {_n(wounded.max_deletion)} lines "
            f"removed in one commit, \u201c{_truncate(wounded.max_deletion_subject, 48)}\u201d."
        )
    elif len(present) >= 6:
        first, *_, last = present
        sentences.append(
            f"No wounds on the core: the largest single deletion is "
            f"{_n(max(r.max_deletion for r in present))} lines."
        )

    if record.drought_years:
        dormant = [r for r in record.rings if r.drought]
        cut = max(r.commits for r in dormant)
        sentences.append(
            f"Dormancy closed the core: {_ranges_text(record.drought_years)} "
            f"stayed at or below {_n(cut)} increments."
        )
    elif len(present) >= 6:
        heading = present[0].commits
        sentences.append(
            f"Growth never stalled; every season cleared {_n(min(r.commits for r in present))} increments."
        )

    if record.false_ring_years:
        year = record.false_ring_years[-1]
        ring = next(r for r in record.rings if r.year == year)
        sentences.append(
            f"{year} is a false ring: a {ring.burst_days}-day sprint, not a season."
        )
    return sentences[:limit]


def annotations(record: Record) -> list[dict]:
    """The callouts the plate can carry, worst and best rings first."""
    out: list[dict] = []
    if record.scar_years:
        ring = max((r for r in record.rings if r.scar), key=lambda r: r.max_deletion)
        out.append(
            {
                "kind": "scar",
                "year": ring.year,
                "label": "FIRE SCAR",
                "detail": f"{_n(ring.max_deletion)} lines removed in one commit",
            }
        )
    widest = record.widest
    detail = (
        f"{_n(widest.commits)} increments in one season"
        if record.commits_total
        else f"{widest.width_mm:.2f} mm of wood"
    )
    out.append({"kind": "wide", "year": widest.year, "label": "WIDEST RING", "detail": detail})
    if record.drought_years:
        out.append(
            {
                "kind": "drought",
                "year": record.drought_years[-1],
                "label": "DROUGHT",
                "detail": _ranges_text(record.drought_years),
            }
        )
    return out


def build_report(record: Record) -> str:
    """The full terminal field report."""
    width_only = record.commits_total == 0
    lines: list[str] = []
    add = lines.append
    add("CAMBIUM FIELD REPORT")
    add("\u2500" * 74)
    add(f"specimen      {record.name}")
    if record.source:
        add(f"source        {record.source}")
    if width_only:
        add("latest date   \u2014  (bare width series, no author-date metadata)")
        add(f"rings         {len(record.rings)}  ({record.span})")
        add(
            f"widths        {sum(record.widths):.1f} mm total, "
            f"{sum(record.widths) / len(record.widths):.2f} mm mean"
        )
    else:
        add(f"latest date   {record.generated}  (UTC author date)")
        add(f"rings         {len(record.rings)}  ({record.span})")
        add(f"increments    {_n(record.commits_total)} commits by {_n(record.authors_total)} authors")
        add(f"tissue        {_n(record.files_total)} file-touches")
    if record.missing_years:
        add(f"missing       {_ranges_text(record.missing_years)} (no growth recorded)")
    add("")
    add("RING PROFILE  " + ("(width in 0.01 mm)" if width_only else "(width = log-scaled increments)"))
    for ring, bar in ring_bars(record):
        flags = ring_flags(ring)
        note = f"  {flags}" if flags else ""
        amount = f"{ring.width_mm * 100:6.0f}" if width_only else f"{_n(ring.commits):>6}"
        add(f"  {ring.year}  {bar}  {amount}{note}")
    add("")
    add("READING")
    for sentence in figure_reading(record, limit=6):
        for wrapped in _wrap(sentence, 70):
            add(f"  {wrapped}")
    if not width_only:
        add("")
        add("AUTUMN GROWTH  (share of the season's commits after 1 November)")
        for ring in sorted(record.present, key=lambda r: -r.latewood)[:3]:
            add(f"  {ring.year}  {ring.latewood:.0%}")
        add("")
        add(f"median season {_n(record.median_commits)} increments")
    add("")
    add("INTERPRETATION")
    add("  Tree-ring labels are analogies and heuristics, not health or productivity measures.")
    if width_only:
        add("  Ring widths come from the supplied series; no repository activity is inferred.")
    else:
        add("  Activity and deletion metrics describe recorded git history, not project value.")
        add("  Ring widths are log-scaled and normalized within this repository.")
        add("  Dates use UTC author dates; merge commits are excluded by default.")
        add("  Scar, dormancy, and sprint labels use heuristics (see README for thresholds).")
    return "\n".join(lines)


def _wrap(text: str, width: int) -> list[str]:
    words, lines, current = text.split(), [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]
