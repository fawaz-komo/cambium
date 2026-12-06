"""The plate: a repository drawn as a polished cross-section.

Design notes, because taste is a spec too:

* Nothing is perfectly circular. Ring boundaries are wobbled by a few
  deterministic harmonics, and the disc is squashed 6% vertically, the way a
  real stem is rarely round and rarely seen dead-on.
* Width is honest: ring thickness is proportional to log-scaled increments, so
  a dormant year really is a hairline and 2012 really is fat.
* Latewood is the darker line at the close of each season, thicker when a year
  ended busy.
* A fire scar is a charred wedge cutting in from the bark, because that is
  what fire does to a tree: it wounds from the outside in, and the tree heals
  around it for decades.
* The measurement column is set like a plate caption: small caps label, serif
  numeral, hairline rules. No chartjunk.
"""

from __future__ import annotations

import math
import random
from typing import Iterable, Sequence

from .interpret import annotations, figure_reading
from .rings import Record, Ring

# -- palette ---------------------------------------------------------------
PAPER = "#f3ebd9"
INK = "#2c2218"
INK_SOFT = "#5c4c3a"
OXBLOOD = "#8e3b26"
WOOD = ["#e6d0a9", "#e2c99f", "#ead6b2", "#e5cfa6"]
LATEWOOD = "#8d6039"
DROUGHT_WOOD = "#d8cdb4"
MISSING_WOOD = "#eae0ca"
BARK = "#4a3524"
PITH = "#6d4a2e"
CHAR = "#241408"

SERIF = (
    "'Iowan Old Style', 'Palatino Linotype', Palatino, Georgia, "
    "'Times New Roman', serif"
)
SANS = "'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "'SF Mono', SFMono-Regular, Menlo, Consolas, monospace"


def _num(value: int | float) -> str:
    return f"{int(value):,}"


def _attr(**kwargs: object) -> str:
    out = []
    for key, value in kwargs.items():
        if value is None:
            continue
        name = key.rstrip("_").replace("_", "-")
        if isinstance(value, float):
            value = f"{value:.2f}".rstrip("0").rstrip(".")
        out.append(f'{name}="{value}"')
    return " ".join(out)


def _text(
    x: float,
    y: float,
    content: str,
    *,
    size: float = 14,
    family: str = SERIF,
    fill: str = INK,
    weight: int | str | None = None,
    anchor: str = "start",
    spacing: float | None = None,
    opacity: float | None = None,
    style: str | None = None,
    transform: str | None = None,
) -> str:
    content = (
        content.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    )
    attrs = _attr(
        x=round(x, 1),
        y=round(y, 1),
        font_size=size,
        font_family=family,
        fill=fill,
        font_weight=weight,
        text_anchor=anchor,
        letter_spacing=spacing,
        opacity=opacity,
        font_style=style,
        transform=transform,
    )
    return f"<text {attrs}>{content}</text>"


def _rule(x1: float, y1: float, x2: float, y2: float, *, color: str = INK, width: float = 1.0, opacity: float = 0.28) -> str:
    return (
        f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
        f'stroke="{color}" stroke-width="{width}" opacity="{opacity}" />'
    )


# -- geometry --------------------------------------------------------------
class Disc:
    """Ring boundary geometry, shared by fills, bands and annotations."""

    def __init__(self, record: Record, cx: float, cy: float, radius: float, pith: float = 8.0):
        self.cx, self.cy = cx, cy
        self.radius, self.pith = radius, pith
        self.rings = record.rings
        self.radii = self._radii()
        self.phases = [1.9 + i * 2.399963 for i in range(len(self.radii))]

    def _radii(self) -> list[float]:
        widths = [max(r.width_mm, 0.1) for r in self.rings]
        usable = self.radius - self.pith
        radii = [self.pith]
        for _ in range(4):
            total = sum(widths)
            position = self.pith
            radii = [self.pith]
            for weight in widths:
                position += usable * weight / total
                radii.append(position)
            thin = [
                i
                for i in range(len(widths))
                if radii[i + 1] - radii[i] < 3.0
            ]
            if not thin:
                break
            for i in thin:
                widths[i] *= 1.7
        return radii

    # boundary i is the *inner* edge of ring i
    def boundary(self, index: int, n: int = 360, wobble: float = 1.0) -> list[tuple[float, float]]:
        base = self.radii[index]
        phase = self.phases[index]
        points = []
        for k in range(n):
            theta = 2 * math.pi * k / n
            wave = (
                1
                + 0.0065 * math.sin(3 * theta + phase)
                + 0.0035 * math.sin(7 * theta + 1.7 * phase)
                + 0.0018 * math.sin(13 * theta + 2.9 * phase)
            )
            radius = base * (1 + (wave - 1) * wobble)
            points.append(
                (
                    self.cx + radius * math.cos(theta),
                    self.cy + radius * math.sin(theta) * 0.94,
                )
            )
        return points

    def outer_edge(self, n: int = 360, bump: float = 0.0) -> list[tuple[float, float]]:
        base = self.radii[-1]
        points = []
        for k in range(n):
            theta = 2 * math.pi * k / n
            wave = (
                1
                + 0.010 * math.sin(5 * theta + 0.7)
                + 0.006 * math.sin(11 * theta + 2.1)
                + 0.004 * math.sin(23 * theta + 4.2)
            )
            radius = base + bump + base * (wave - 1)
            points.append(
                (
                    self.cx + radius * math.cos(theta),
                    self.cy + radius * math.sin(theta) * 0.94,
                )
            )
        return points

    def point_at(self, radius: float, degrees: float) -> tuple[float, float]:
        theta = math.radians(degrees)
        return (
            self.cx + radius * math.cos(theta),
            self.cy + radius * math.sin(theta) * 0.94,
        )


def _ring_path(outer: Sequence[tuple[float, float]], inner: Sequence[tuple[float, float]]) -> str:
    def fmt(points: Iterable[tuple[float, float]]) -> str:
        return "L".join(f"{x:.0f},{y:.0f}" for x, y in points)

    return f"M {fmt(outer)} L {fmt(list(reversed(inner)))} Z"


def _band_thickness(ring: Ring) -> float:
    """Latewood is a thin dark line, fatter when the season closed busy."""
    return 1.5 + 2.5 * min(1.0, ring.latewood * 2.0)


def _wood_tone(ring: Ring, index: int) -> str:
    if ring.missing:
        return MISSING_WOOD
    if ring.drought:
        return DROUGHT_WOOD
    return WOOD[index % len(WOOD)]


# -- sections --------------------------------------------------------------
def _paper(width: int, height: int, seed: str) -> list[str]:
    rng = random.Random(seed)
    out = [f'<rect x="0" y="0" width="{width}" height="{height}" fill="{PAPER}" />']
    for _ in range(320):
        x = rng.uniform(8, width - 8)
        y = rng.uniform(8, height - 8)
        r = rng.choice([0.6, 0.8, 1.0, 1.3])
        out.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{INK}" opacity="0.035" />'
        )
    return out


def _frame(width: int, height: int) -> list[str]:
    return [
        f'<rect x="26" y="26" width="{width - 52}" height="{height - 52}" fill="none" stroke="{INK}" stroke-width="1.1" opacity="0.45" />',
        f'<rect x="34" y="34" width="{width - 68}" height="{height - 68}" fill="none" stroke="{INK}" stroke-width="0.5" opacity="0.28" />',
    ]


def _cross_section(record: Record, disc: Disc) -> list[str]:
    out: list[str] = []
    widths = [max(r.width_mm, 0.01) for r in record.rings]

    # contact shadow, stacked for softness without filters
    for spread, opacity in ((16, 0.05), (9, 0.06), (4, 0.07)):
        out.append(
            f'<ellipse cx="{disc.cx + 6}" cy="{disc.cy + 18}" rx="{disc.radii[-1] + spread}" '
            f'ry="{(disc.radii[-1] + spread) * 0.94}" fill="{INK}" opacity="{opacity}" />'
        )

    # bark
    outer = disc.outer_edge()
    bark_outer = disc.outer_edge(bump=11.0)
    out.append(
        f'<path d="{_ring_path(bark_outer, outer)}" fill="{BARK}" stroke="{BARK}" stroke-width="1" />'
    )

    out.append(
        f'<path d="{_ring_path(disc.boundary(len(record.rings), wobble=0.4), disc.boundary(len(record.rings), wobble=0.2))}" '
        f'fill="none" stroke="#c69a63" stroke-width="1.2" opacity="0.45" />'
        f'<circle cx="{disc.cx}" cy="{disc.cy}" r="{max(1.0, disc.pith - 1.2)}" fill="{PITH}" opacity="0.85" />'
    )

    for index, ring in enumerate(record.rings):
        outer_pts = disc.boundary(index + 1)
        inner_pts = disc.boundary(index)
        tone = _wood_tone(ring, index)
        out.append(f'<path d="{_ring_path(outer_pts, inner_pts)}" fill="{tone}" />')

        if not ring.missing:
            thickness = _band_thickness(ring)
            edge = disc.radii[index + 1]
            late_outer = disc.boundary(index + 1)
            late_inner = [
                (
                    disc.cx + (edge - thickness) * math.cos(2 * math.pi * k / 360),
                    disc.cy + (edge - thickness) * math.sin(2 * math.pi * k / 360) * 0.94,
                )
                for k in range(360)
            ]
            out.append(
                f'<path d="{_ring_path(late_outer, late_inner)}" fill="{LATEWOOD}" '
                f'opacity="{0.28 + 0.42 * min(1.0, ring.latewood * 2.2):.2f}" />'
            )

    # medullary rays
    rng = random.Random(f"rays:{record.name}")
    for _ in range(46):
        angle = rng.uniform(0, 2 * math.pi)
        start = disc.pith + 6
        end = disc.radii[-1] - rng.uniform(10, 40)
        jitter = rng.uniform(-0.012, 0.012)
        mid = (start + end) / 2
        p0 = disc.point_at(start, math.degrees(angle))
        p1 = disc.point_at(mid, math.degrees(angle + jitter))
        p2 = disc.point_at(end, math.degrees(angle))
        out.append(
            f'<path d="M {p0[0]:.1f},{p0[1]:.1f} Q {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" '
            f'fill="none" stroke="{INK}" stroke-width="0.6" opacity="0.10" />'
        )

    # pith
    out.append(
        f'<circle cx="{disc.cx}" cy="{disc.cy}" r="{disc.pith - 1}" fill="{PITH}" opacity="0.9" />'
    )

    # fire scars
    for index, ring in enumerate(record.rings):
        if not ring.scar:
            continue
        angle = (ring.year * 47) % 360
        inner = disc.radii[max(1, index)]
        out.append(_scar_wedge(disc, inner, angle, arc_px=34.0, seed=f"scar:{ring.year}"))

    # dimensional shading
    out.append(
        f'<ellipse cx="{disc.cx}" cy="{disc.cy}" rx="{disc.radii[-1]:.1f}" '
        f'ry="{disc.radii[-1] * 0.94:.1f}" fill="url(#shade)" />'
    )
    return out


def _scar_wedge(disc: Disc, inner: float, angle: float, arc_px: float, seed: str) -> str:
    """A catface: a wound wide at its own year, healed narrow at the bark.

    Width is tapered in pixels rather than degrees: an angular taper at a small
    radius is invisible, which makes a wound read as a crack instead of a scar.
    """
    rng = random.Random(seed)
    outer = disc.radii[-1] + 9
    steps = 30
    left, right = [], []
    for k in range(steps + 1):
        t = k / steps
        radius = inner + (outer - inner) * t
        arc = arc_px * (1.0 - 0.84 * t)
        if t > 0.94:  # what the bark keeps: a notch
            arc = arc_px * 0.13
        half = math.degrees(math.asin(min(0.9, (arc / 2.0) / max(radius, 1.0))))
        jitter = rng.uniform(-0.5, 0.5) * (0.25 + t)
        left.append(disc.point_at(radius, angle - half + jitter))
        right.append(disc.point_at(radius, angle + half + jitter))
    points = left + list(reversed(right))
    path = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in points) + " Z"
    return (
        f'<path d="{path}" fill="{CHAR}" opacity="0.85" />'
        f'<path d="{path}" fill="none" stroke="{OXBLOOD}" stroke-width="0.6" opacity="0.30" />'
    )


def _callout(
    disc: Disc,
    box_x: float,
    box_y: float,
    label: str,
    detail: str,
    target_radius: float,
    target_angle: float,
    *,
    align_right: bool = False,
    width_chars: int = 30,
) -> list[str]:
    """A plate annotation: small caps, a wrapped detail, an elbow leader."""
    out: list[str] = []
    anchor = "end" if align_right else "start"
    out.append(
        _text(box_x, box_y, label, size=10.5, family=SANS, fill=OXBLOOD, weight=600, spacing=2.4, anchor=anchor)
    )
    lines = _wrap(detail, width_chars)
    for offset, line in enumerate(lines):
        out.append(
            _text(box_x, box_y + 20 + offset * 15, line, size=12.5, family=SERIF, fill=INK_SOFT, anchor=anchor)
        )

    tx, ty = disc.point_at(target_radius, target_angle)
    shoulder_x = box_x + (-6 if align_right else 6)
    shoulder_y = box_y + 6
    elbow_x = tx + (18 if tx > disc.cx else -18)
    out.append(
        f'<path d="M {shoulder_x:.1f},{shoulder_y:.1f} L {elbow_x:.1f},{ty:.1f} L {tx:.1f},{ty:.1f}" '
        f'fill="none" stroke="{INK}" stroke-width="0.75" opacity="0.45" />'
    )
    out.append(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="2.4" fill="{OXBLOOD}" opacity="0.85" />')
    return out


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


def _column(record: Record, x: float, width: float) -> list[str]:
    out: list[str] = []
    right = x + width
    out.append(_text(x, 96, "CAMBIUM  \u00b7  DENDROCHRONOLOGY FOR SOFTWARE", size=10.5, family=SANS, fill=INK_SOFT, spacing=2.6, opacity=0.8))

    name = record.name.rsplit("/", 1)[-1]
    org = record.name.rsplit("/", 1)[0] if "/" in record.name else ""
    title_size = min(82.0, (width * 0.97) / (0.60 * max(4, len(name))))
    out.append(_text(x - 2, 186, name.upper(), size=title_size, weight=500, spacing=-1.5))
    date_note = f"latest UTC author date {record.generated}" if record.generated else "width series"
    subtitle = f"{record.name} \u00b7 {date_note}"
    out.append(_text(x, 218, subtitle, size=15, style="italic", fill=INK_SOFT))
    out.append(_rule(x, 246, right, 246))

    if record.commits_total:
        stats = [
            ("SPAN", f"{record.first_year}\u2013{record.last_year}"),
            ("RINGS", str(len(record.rings))),
            ("INCREMENTS", _num(record.commits_total)),
            ("AUTHORS", _num(record.authors_total)),
            ("FILE TOUCHES", _num(record.files_total)),
            ("MEDIAN SEASON", _num(record.median_commits)),
        ]
    else:
        widths = record.widths
        stats = [
            ("SPAN", f"{record.first_year}\u2013{record.last_year}"),
            ("RINGS", str(len(record.rings))),
            ("TOTAL WIDTH", f"{sum(widths):.1f} mm"),
            ("MEAN RING", f"{sum(widths) / len(widths):.2f} mm"),
            ("WIDEST", f"{max(widths):.2f} mm"),
            ("NARROWEST", f"{min(widths):.2f} mm"),
        ]
    col_w = width / 2
    for index, (label, value) in enumerate(stats):
        cx = x + (index % 2) * col_w
        cy = 288 + (index // 2) * 62
        out.append(_text(cx, cy, label, size=9.5, family=SANS, fill=INK_SOFT, spacing=1.9, opacity=0.85))
        out.append(_text(cx, cy + 30, value, size=25, weight=500))

    out.append(_text(x, 500, "THE READING", size=9.5, family=SANS, fill=INK_SOFT, spacing=2.4, opacity=0.85))
    y = 528
    for sentence in figure_reading(record, limit=3):
        for line in _wrap(sentence, int(width / 7.6)):
            out.append(_text(x, y, line, size=15.5, fill=INK))
            y += 23
        y += 7

    out.append(_rule(x, 690, right, 690))
    out.append(_text(x, 716, "RING WIDTH", size=9.5, family=SANS, fill=INK_SOFT, spacing=2.4, opacity=0.85))
    out.append(_text(right, 716, "LOG-SCALED; NORMALIZED PER REPOSITORY", size=8.5, family=SANS, fill=INK_SOFT, anchor="end", spacing=1.2, opacity=0.6))
    out.extend(_profile(record, x, 740, width, 120))
    return out


def _profile(record: Record, x: float, top: float, width: float, height: float) -> list[str]:
    out: list[str] = []
    rings = record.rings
    n = len(rings)
    slot = width / n
    base = top + height
    peak = max(record.widths) or 1.0
    out.append(_rule(x, base, x + width, base, opacity=0.22))

    label_every = max(1, math.ceil(n / 16))
    for index, ring in enumerate(rings):
        bar_w = min(slot * 0.62, 26.0)
        bx = x + index * slot + (slot - bar_w) / 2
        bar_h = max(2.0, (ring.width_mm / peak) * height) if not ring.missing else 1.5
        by = base - bar_h
        if ring.scar:
            fill, opacity = INK, 0.88
        elif ring.missing:
            fill, opacity = MISSING_WOOD, 1.0
        elif ring.drought:
            fill, opacity = DROUGHT_WOOD, 1.0
        else:
            fill, opacity = LATEWOOD, 0.72
        out.append(
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" fill="{fill}" opacity="{opacity}" />'
        )
        if index % label_every == 0 or index == n - 1:
            label = str(ring.year) if len(str(ring.year)) == 4 else str(ring.year)[2:]
            out.append(
                _text(x + index * slot + slot / 2, base + 16, label, size=8.5, family=MONO, fill=INK_SOFT, anchor="middle", opacity=0.8)
            )
    return out


def _legend(record: Record, x: float, y: float) -> list[str]:
    out: list[str] = []
    items = []
    if record.scar_years:
        items.append(("WOUND", INK))
    if record.drought_years:
        items.append(("DORMANT", DROUGHT_WOOD))
    if record.missing_years:
        items.append(("MISSING RING", MISSING_WOOD))
    if not items:
        items.append(("GROWTH", LATEWOOD))
    for index, (label, color) in enumerate(items):
        cx = x + index * 132
        out.append(f'<rect x="{cx}" y="{y - 7}" width="9" height="9" fill="{color}" stroke="{INK}" stroke-width="0.4" opacity="0.9" />')
        out.append(_text(cx + 15, y + 1, label, size=8.5, family=SANS, fill=INK_SOFT, spacing=1.4))
    return out


def render_svg(record: Record, *, width: int = 1600, height: int = 1040) -> str:
    """Render the whole plate as a standalone SVG document."""
    disc = Disc(record, cx=562, cy=522, radius=306)
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">',
        "<defs>",
        f'<radialGradient id="shade" cx="0.38" cy="0.30" r="0.86">'
        f'<stop offset="0" stop-color="#ffffff" stop-opacity="0.20" />'
        f'<stop offset="0.45" stop-color="#ffffff" stop-opacity="0.0" />'
        f'<stop offset="1" stop-color="#3a2a18" stop-opacity="0.13" />'
        f"</radialGradient>",
        "</defs>",
        "<title>",
        f"{record.name}: {len(record.rings)} annual rings, {record.first_year}\u2013{record.last_year}",
        "</title>",
    ]
    parts.extend(_paper(width, height, f"paper:{record.name}"))
    parts.extend(_frame(width, height))
    parts.extend(_cross_section(record, disc))

    # annotations around the disc, borrowed from the record itself
    marks = {m["kind"]: m for m in annotations(record)}
    if "scar" in marks:
        mark = marks["scar"]
        ring_index = next(i for i, r in enumerate(record.rings) if r.year == mark["year"])
        parts.extend(
            _callout(
                disc,
                96,
                780,
                mark["label"],
                f"{mark['year']} \u00b7 {mark['detail']}",
                disc.radii[ring_index + 1],
                (mark["year"] * 47) % 360,
                width_chars=26,
            )
        )
    if "drought" in marks:
        mark = marks["drought"]
        parts.extend(
            _callout(
                disc,
                612,
                942,
                mark["label"],
                mark["detail"],
                disc.radii[-1] - 6,
                86,
                width_chars=22,
            )
        )

    parts.extend(_column(record, 944, 560))
    parts.extend(_legend(record, 944, 946))
    parts.append(
        _text(
            96,
            946,
            f"PLATE 01  \u00b7  N = {_num(record.commits_total)} INCREMENTS",
            size=9,
            family=SANS,
            fill=INK_SOFT,
            spacing=2.2,
            opacity=0.55,
        )
    )
    parts.append(
        _text(
            944,
            976,
            "ANALOGY ONLY \u00b7 ACTIVITY/DELETIONS ARE NOT HEALTH OR PRODUCTIVITY",
            size=8.5,
            family=SANS,
            fill=INK_SOFT,
            spacing=0.6,
            opacity=0.75,
        )
    )
    parts.append(
        _text(
            944,
            991,
            "WIDTHS NORMALIZED WITHIN THIS REPOSITORY"
            if record.commits_total
            else "WIDTHS ARE SUPPLIED MEASUREMENTS",
            size=8.5,
            family=SANS,
            fill=INK_SOFT,
            spacing=0.6,
            opacity=0.75,
        )
    )
    parts.append("</svg>")
    return "\n".join(parts)
