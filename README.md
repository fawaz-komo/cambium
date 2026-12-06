<div align="center">

# cambium

**Dendrochronology for software repositories.**

<img src="docs/hero.png" width="880" alt="A tree-ring cross-section of the requests repository: 16 annual rings, two fire scars, and a dormant outer edge">

<sub><code>requests/requests</code> · 16 rings · 2011–2026 · the big wound is a single commit that deleted 26,324 lines</sub>

</div>

---

A tree keeps every year in its wood. A repository keeps every year in its commits.

The tree language is an interpretive analogy, not a claim that repositories
literally grow or heal. It is a visual heuristic for exploring commit history,
not a measure of a project's health, value, or productivity.

`cambium` reads git that way. One calendar year becomes one ring; commit volume
becomes width; a catastrophic deletion becomes a fire scar; a year with no
commits becomes a missing ring. Then it draws the plate, writes the field
report, and dates fragments.

- **No dependencies.** Python 3.9+ standard library only.
- **Deterministic.** The same repository always produces the same plate.
- **Portable.** Rings export to Tucson RWL, the format real tree-ring
  chronologies have used since the 1970s. It reads that format too.

## Quick start

```console
$ git clone https://github.com/fawaz-komo/cambium && cd cambium
$ python3 -m cambium ring ~/code/your-project -o your-project.svg
$ open your-project.svg
$ python3 -m cambium report ~/code/your-project
```

Or install the `cambium` command:

```console
$ pip install .
$ cambium --help
```

No clone at all, if you have [uv](https://docs.astral.sh/uv/):

```console
$ uvx --from git+https://github.com/fawaz-komo/cambium cambium ring . -o plate.svg
```

<sub>PyPI distribution name: `cambium-dendro` (plain `cambium` was taken). The
command is `cambium` either way.</sub>

## What a ring is

| In a tree | In a repository |
| --- | --- |
| ring width | non-merge commits in the year, log-scaled and normalized within this repository to 0.30–4.00 mm |
| earlywood → latewood | work landed after 1 November darkens the close of the season |
| pith | the first commit |
| fire scar | a season whose largest single deletion is at least 2.5× the median year's deletions |
| drought ring | a season at or below 30% of the median |
| missing ring | a calendar year with no commits at all |
| partial ring | a season cut off at either end of the core |
| false ring | a 45-day sprint wearing a season's clothes |

Merge commits carry no tissue of their own (git reports no numstat for them), so
they are excluded by default. Years are UTC. Dates are author dates: when the
work happened, not when it landed. The archive's `generated` date is the latest
included author date; `source` records the input path or identifier.

These are descriptive heuristics, not biological diagnoses: widths are
log-scaled from each specimen's own non-missing annual commit range, so widths
are comparable within a repository, not across repositories. Missing years use
a fixed 0.12 mm width. A fire-scar label uses a single deletion at least
`max(500, 2.5 × median annual deletions)`; dormancy uses annual commits at or
below `max(1, round(0.3 × median annual commits))`. A false ring requires at
least 80 commits in a season and 55% of them within 45 days. These labels
describe git activity and deletion patterns; they do not measure project
health, value, or productivity.

## What you are looking at

- The disc is the repository's whole life, pith to bark: 2011 to 2026, 16 rings.
- Ring thickness is honest. 2012 is fat because 915 commits landed. 2025 is a
  hairline because 37 did.
- The two dark wedges are **fire scars**: 2012 and 2017, each a single commit
  that tore out an enormous amount of tissue (11,369 and 26,324 lines). The
  wedge is widest at its own year and narrows as later rings heal over it,
  because that is what a real catface looks like.
- The pale, thin outer rings are 2021–2025: a dormant stretch that never cleared
  58 commits a year.
- The column at right is the measurement sheet a plate would carry: specimen,
  span, increments, tissue, and the ring-width profile.

## The field report

```console
$ cambium report ../requests
CAMBIUM FIELD REPORT
──────────────────────────────────────────────────────────────────────────
specimen      requests/requests
source        ../requests
latest date   2026-12-03  (UTC author date)
rings         16  (2011–2026)
increments    4,885 commits by 794 authors
tissue        8,043 file-touches

RING PROFILE  (width = log-scaled increments)
  2011  ██████████████████████   1,106
  2012  █████████████████████·     915  wound
  ...
  2021  ████··················      58  dormant
  2022  ██····················      41  dormant
  2023  ██████················      84
  2024  ███···················      50  dormant
  2025  ██····················      37  dormant
  2026  ████████··············     110

READING
  16 rings from 2011 to 2026. The fattest is 2011 (1,106 increments);
  the leanest, 2025 (37).
  2017 carries a fire scar: 26,324 lines removed in one commit, “delete
  packages”.
  Dormancy closed the core: 2021–2022, 2024–2025 stayed at or below 58
  increments.
  2019 is a false ring: a 45-day sprint, not a season.
```

Everything in that report is computed, not narrated by hand: the sentences are
templates selected by the data, so an unusual repository gets an unusual report.
The activity and deletion counts are not health or productivity scores, and the
ring widths are normalized to that repository's own observed range.

## Cross-dating, honestly

Dendrochronology does not trust single rings; it trusts patterns. `cambium`
uses the cross-dating analogy as a heuristic: it slides a fragment across a
master chronology, correlates the overlapping widths, and scores the fit with
Student's *t*.

A raw *t* is not enough. With four or five rings a lucky alignment reaches
t = 10 by chance, and there are dozens of alignments to try, so every match also
gets a **family-wise p-value**: the two-sided probability of that correlation,
multiplied by the number of lags searched, and floored by the chance of an exact
short-pattern match (a six-ring fragment admits only 720 orderings). When
partial edge rings are considered for trimming, the result is also adjusted
for the trim options tried. Dating requires at least eight overlapping rings
and p ≤ 0.01.

Treat these p-values as approximate evidence, not calibrated dating
probabilities. The lag-search correction addresses trying multiple alignments;
it does not address serial autocorrelation in commit-derived annual widths,
which can make the usual Student's *t* evidence too optimistic. The score is
not a guarantee that a match is real; unrelated controls and domain context
matter.

```console
$ cambium crossdate ../requests ../requests-2019
master    requests/requests                2011–2026  (16 rings)
fragment  requests/requests                2011–2019  (9 rings, 1 partial edge ring)

DATED 2011–2019  —  dated: secure match (t=325.2, p=0.000843) after trimming a partial ring
  lag +0, overlap 8 rings, r=1.00, t=325.2, p=0.000843, skeleton=0%, dated 2011–2019
```

Two details do the real work here:

- **Partial rings.** The fragment is `requests` at tag `v2.22.0`, cut off in
  February 2019. Its final ring is a stub — far too narrow for a real 2019 — and
  that stub drags the best alignment to a spurious one-year offset. The core
  flags partial rings at its edges, and the matcher may trim them.
- **A null result worth as much as the positive one.** `requests` and
  `urllib3` grew in the same years but share no history. The tool refuses to
  date them, rather than finding a 13-ring alignment that looks convincing:

```console
$ cambium crossdate ../requests ../urllib3
NOT DATED  —  not dated: best p=0.33 is above the acceptance threshold (p ≤ 0.01)
  lag -5, overlap 13 rings, r=0.71, t=3.4, p=0.33, skeleton=0%
```

The fragment above is the same tree, so r = 1.00: it is a test of the dating
machinery, not evidence about `requests`. The control is the interesting one.
The skeleton-plot agreement column does the old-fashioned check: mark the
narrowest rings, align, and count how many markers survive.

## Tucson RWL

```console
$ cambium rwl ../requests
REQUES20112026
2011400379315260253277313211237103
2021 78 41118 62 30148999
```

That is Tucson decadal format, unchanged since the 1970s: six-character site
code, first and last year, then widths in hundredths of a millimetre, ten per
line, terminated by `999`. Your repository's rings are now interchangeable with
a real tree-ring chronology — and because `cambium` reads RWL, the same plate
works on a genuine oak:

```console
$ cambium ring oak.rwl -o oak.svg
```

## Honest limits

- **Churn is not value.** A fire scar means a lot of lines disappeared. It does
  not mean anything important was lost, and a fat ring is not a productive year.
  The tree terms are interpretive analogies, not health or productivity
  measures. This is a naturalist's instrument, not a performance review.
- **Annual granularity.** Sub-year history is invisible except as a false ring.
- **Author dates are rewritable.** Rebase and squash change them; a repository
  with rewritten history is a tree with a graft.
- **Merge-heavy workflows thin out**, because merges contribute no tissue.
- **The thresholds are heuristics**, tuned on a handful of large repositories.
  They live in one place (`cambium/rings.py`) and are meant to be argued with.
- **Young repositories cannot be dated.** Fewer than eight rings is thin ice,
  and the tool says so instead of guessing.

## Prior art, and what is new

Adjacent work, all worth reading: [`git-of-theseus`](https://github.com/erikbern/git-of-theseus)
(age of code as stacked area), CodeCity (a repository as a 3D city), GitHub's
contribution heatmap, and in the other direction the real thing — Douglass's
cross-dating, Stokes & Smiley's skeleton plots, and the Tucson RWL format.

As far as I can tell, no one has modelled a repository as an annually ringed
organism, diagnosed its ring pathologies, and cross-dated it against another.
If a prior implementation exists, open an issue and it will be credited here.
That claim is the reason the project exists; the plate is the reason to look.

## Layout

```
cambium/
  cambium/
    gitlog.py      read git history (numstat, dates, tissue)
    rings.py       annual rings, widths, scars, droughts, partials
    crossdate.py   sliding correlation, t, family-wise p, skeleton plots
    rwl.py         Tucson decadal reader and writer
    interpret.py   field report and figure prose
    render.py      the plate (standalone SVG, no filters, no scripts)
    cli.py         ring / report / json / rwl / crossdate
  tests/           48 tests, stdlib unittest only
  docs/hero.svg    the plate above, as vector
  examples/        a ring archive (.json) and an RWL core
```

## Tests

```console
$ python3 -m unittest discover -s tests -t . -v
...
Ran 48 tests in 3.6s
OK
```

The suite builds throwaway repositories with known pathologies — a missing year,
a partial season, a 6,000-line deletion — and checks the archive, the RWL
round-trip, the renderer's XML, the CLI exit codes, and that cross-dating
recovers known offsets while refusing unrelated material.

## License

MIT © 2026 Fawaz Komolafe. See [LICENSE](LICENSE). The plate is yours; put it in your README.

<div align="center"><sub>cambium · <i>the cambium is the living layer that makes the rings</i></sub></div>
