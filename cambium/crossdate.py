"""Cross-dating: matching ring patterns to place a specimen in time.

Dendrochronologists do not trust single rings; they trust *patterns*. As a
heuristic analogy, a fragment is slid across a master chronology and scored on
how well narrow and wide rings line up. Student's t and the lag-search
correction quantify a conventional correlation test, not a fully calibrated
date: the test assumes independent observations, while commit-derived annual
series may be autocorrelated.

Conventional acceptance bands:

    t >= 3.5   acceptable
    t >= 6.0   secure
    t >= 10    very strong (rare outside same-tree material)

We also compute skeleton-plot agreement, the older, more robust method: mark
the narrowest rings, then count how many markers survive alignment. It is
coarser than t but far less bothered by outliers such as a single huge year.

A raw t-score is not enough when short series are slid across a whole master:
with four or five rings a lucky alignment reaches t = 10 by chance, and with
dozens of lags tested that happens often. So every match is also given a
family-wise p-value: the two-sided probability of the correlation under the
null, multiplied by the number of alignments tried. Dating requires
p < 0.01. Short cores therefore refuse to be dated, which is correct.

Two subtleties matter in practice, and both are handled here:

* **Partial rings.** A specimen cut mid-season ends in a partial ring that is
  far too narrow for its year. Correlating it against a complete ring produces
  a spurious one-year offset. Such rings are flagged when the core is built
  and may be trimmed from the ends of the fragment during matching.
* **Occam.** A trimmed match always has fewer degrees of freedom, so an
  untrimmed fit is preferred unless trimming buys a full t-unit of evidence.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, replace
from typing import Sequence

from .rings import Record

ACCEPT = 3.5  # conventional t threshold, kept for reference
SECURE = 6.0
P_ACCEPT = 0.01  # family-wise
P_SECURE = 0.001
MIN_DATING_OVERLAP = 8  # fewer rings than this cannot carry a date
NARROW_FRACTION = 0.75
TRIM_MARGIN = 1.0


@dataclass(frozen=True)
class Match:
    """One alignment of a fragment onto a master chronology."""

    lag: int  # index in the master series of the fragment's first ring
    overlap: int  # rings compared
    r: float
    t: float
    skeleton: float | None  # Jaccard agreement of narrow-ring markers, 0..1
    trim: tuple[int, int] = (0, 0)  # fragment rings excluded left/right
    p: float = 1.0  # family-wise two-sided p over every alignment tried

    @property
    def eligible(self) -> bool:
        """Enough rings to be worth dating at all."""
        return self.overlap >= MIN_DATING_OVERLAP

    @property
    def confidence(self) -> str:
        if not self.eligible:
            return "insufficient overlap"
        if self.p <= P_SECURE:
            return "secure"
        if self.p <= P_ACCEPT:
            return "acceptable"
        if self.p <= 0.05:
            return "possible"
        return "none"

    @property
    def first_offset(self) -> int:
        """Master index of fragment ring 0, accounting for trimming."""
        return self.lag - self.trim[0]


@dataclass
class CrossDate:
    """Result of dating one specimen against a master chronology."""

    best: Match | None
    candidates: list[Match]
    master_years: tuple[int, int] | None = None
    fragment_years: tuple[int, int] | None = None

    @property
    def dated(self) -> bool:
        return (
            self.best is not None
            and self.best.eligible
            and self.best.p <= P_ACCEPT
        )

    def dated_span(self) -> tuple[int, int] | None:
        if not self.dated or not self.master_years or not self.fragment_years:
            return None
        start = self.master_years[0] + self.best.first_offset
        length = self.fragment_years[1] - self.fragment_years[0]
        return start, start + length

    def verdict(self) -> str:
        if self.best is None:
            return "no alignment with sufficient overlap"
        if not self.best.eligible:
            return (
                f"not dated: only {self.best.overlap} overlapping rings "
                f"({MIN_DATING_OVERLAP} required)"
            )
        if not self.dated:
            return (
                f"not dated: best p={_fmt_p(self.best.p)} is above the "
                f"acceptance threshold (p \u2264 {P_ACCEPT})"
            )
        trimmed = " after trimming a partial ring" if self.best.trim != (0, 0) else ""
        return f"dated: {self.best.confidence} match (t={self.best.t:.1f}, p={_fmt_p(self.best.p)}){trimmed}"

    def summary(self) -> str:
        if self.best is None:
            return "no overlap possible"
        match = self.best
        span = self.dated_span()
        dated = f"; dated {span[0]}\u2013{span[1]}" if span else ""
        skeleton = "n/a" if match.skeleton is None else f"{match.skeleton:.0%}"
        return (
            f"lag {match.lag:+d}, overlap {match.overlap} rings, r={match.r:.2f}, "
            f"t={match.t:.1f}, p={_fmt_p(match.p)}, skeleton={skeleton}{dated}"
        )


def _fmt_p(p: float) -> str:
    return f"{p:.3g}" if p >= 0.0005 else "<0.001"


def _logs(widths: Sequence[float]) -> list[float]:
    return [math.log1p(max(0.0, w)) for w in widths]


def _pearson(a: Sequence[float], b: Sequence[float]) -> float:
    n = len(a)
    if n < 3:
        return 0.0
    mean_a, mean_b = statistics.fmean(a), statistics.fmean(b)
    da = [x - mean_a for x in a]
    db = [y - mean_b for y in b]
    num = sum(x * y for x, y in zip(da, db))
    den = math.sqrt(sum(x * x for x in da) * sum(y * y for y in db))
    return 0.0 if den == 0 else max(-1.0, min(1.0, num / den))


def _tstat(r: float, n: int) -> float:
    if n <= 2:
        return 0.0
    r = max(-0.999999, min(0.999999, r))
    return r * math.sqrt((n - 2) / (1.0 - r * r))


def _betacf(a: float, b: float, x: float, iterations: int = 240, eps: float = 3e-12) -> float:
    """Continued fraction for the incomplete beta function (Lentz's method)."""
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
    h = d
    for m in range(1, iterations + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        c = 1.0 + aa / c
        c = c if abs(c) > 1e-30 else 1e-30
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        c = 1.0 + aa / c
        c = c if abs(c) > 1e-30 else 1e-30
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    front = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def two_sided_p(t: float, df: int) -> float:
    """Two-sided p-value of Student's t: I_{df/(df+t^2)}(df/2, 1/2)."""
    if df <= 0:
        return 1.0
    if math.isinf(t):
        return 0.0
    t = abs(t)
    if t == 0.0:
        return 1.0
    return _betainc(df / 2.0, 0.5, df / (df + t * t))


def skeleton_markers(widths: Sequence[float]) -> set[int]:
    """Indices of rings narrow enough to be pencilled on a skeleton plot."""
    if not widths:
        return set()
    median = statistics.median(widths)
    if median <= 0:
        return set()
    return {i for i, w in enumerate(widths) if w <= NARROW_FRACTION * median}


def _skeleton_agreement(
    master_markers: set[int], fragment_markers: set[int], lag: int
) -> float | None:
    """Jaccard agreement, or None when a series has no narrow rings to plot."""
    if not master_markers or not fragment_markers:
        return None
    aligned = {i + lag for i in fragment_markers}
    union = aligned | master_markers
    return len(aligned & master_markers) / len(union)


def crossdate_series(
    master: Sequence[float],
    fragment: Sequence[float],
    *,
    min_overlap: int = 4,
    max_candidates: int = 5,
) -> list[Match]:
    """Every viable alignment of two bare width series, best first (by t)."""
    if len(master) < min_overlap or len(fragment) < min_overlap:
        return []
    m, f = _logs(master), _logs(fragment)
    m_markers = skeleton_markers(master)
    f_markers = skeleton_markers(fragment)

    matches: list[Match] = []
    for lag in range(-(len(f) - min_overlap), len(m) - min_overlap + 1):
        start = max(0, -lag)
        stop = min(len(f), len(m) - lag)
        if stop - start < min_overlap:
            continue
        a = m[lag + start : lag + stop]
        b = f[start:stop]
        r = _pearson(a, b)
        matches.append(
            Match(
                lag=lag,
                overlap=len(a),
                r=r,
                t=_tstat(r, len(a)),
                skeleton=_skeleton_agreement(m_markers, f_markers, lag),
            )
        )

    tests = max(1, len(matches))
    # The t approximation goes to zero for a perfect short alignment, which is
    # absurd: a six-ring fragment can line up exactly by luck in 1 of 720
    # orderings. Floor p at the chance of an exact pattern among the lags tried.
    matches = [
        replace(
            match,
            p=max(
                min(1.0, two_sided_p(match.t, match.overlap - 2) * tests),
                tests / math.factorial(match.overlap),
            ),
        )
        for match in matches
    ]
    matches.sort(key=lambda match: (-match.t, -match.overlap))
    return matches[:max_candidates]


def _trim_options(record: Record) -> list[tuple[int, int]]:
    options = [(0, 0)]
    if not record.rings:
        return options
    right = 1 if record.rings[-1].partial else 0
    left = 1 if record.rings[0].partial else 0
    if right:
        options.append((0, 1))
    if left:
        options.append((1, 0))
    if left and right:
        options.append((1, 1))
    return options


def crossdate(master: Record, fragment: Record, *, min_overlap: int = 4) -> CrossDate:
    """Date a fragment against a master chronology, trimming partial rings."""
    master_widths = master.widths
    found: list[Match] = []
    for left, right in _trim_options(fragment):
        end = len(fragment.widths) - right if right else len(fragment.widths)
        sub = fragment.widths[left:end]
        if len(sub) < min_overlap:
            continue
        for match in crossdate_series(
            master_widths, sub, min_overlap=min_overlap, max_candidates=8
        ):
            found.append(replace(match, trim=(left, right)))

    # Collapse duplicate alignments (same dated offset), keeping the best t.
    options = max(1, len(_trim_options(fragment)))
    by_offset: dict[int, Match] = {}
    for match in found:
        adjusted = replace(match, p=min(1.0, match.p * options))
        current = by_offset.get(adjusted.first_offset)
        if current is None or adjusted.t > current.t:
            by_offset[adjusted.first_offset] = adjusted
    candidates = sorted(by_offset.values(), key=lambda m: (-m.t, -m.overlap))

    best: Match | None = None
    if candidates:
        # Prefer a match that is long enough to carry a date; if none is, keep
        # the best evidence and let the verdict explain why it will not date.
        eligible = [m for m in candidates if m.eligible]
        pool = eligible or candidates
        untrimmed = [m for m in pool if m.trim == (0, 0)]
        best = pool[0]
        if untrimmed and best.trim != (0, 0):
            plain = untrimmed[0]
            if best.t - plain.t < TRIM_MARGIN:
                best = plain

    ordered = [best] + [m for m in candidates if m is not best] if best else []
    return CrossDate(
        best=best,
        candidates=ordered,
        master_years=(master.first_year, master.last_year),
        fragment_years=(fragment.first_year, fragment.last_year),
    )


def date_fragment(master: Record, fragment: Record, *, min_overlap: int = 4) -> CrossDate:
    """Alias with the intent spelled out."""
    return crossdate(master, fragment, min_overlap=min_overlap)
