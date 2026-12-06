"""Command line: core, read, date, file.

    cambium report  <specimen>                 field report in the terminal
    cambium ring    <specimen> -o plate.svg    the plate
    cambium rwl     <specimen> -o core.rwl     Tucson decadal format
    cambium json    <specimen>                 archived ring record
    cambium crossdate <master> <fragment>      date one specimen against another

A specimen is a git repository (bare or working) or an archived ``.json``
record, so plates can be re-rendered and re-dated without the original repo.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .crossdate import crossdate
from .gitlog import GitError
from .interpret import build_report
from .render import render_svg
from .rings import Record, Ring, build_record
from .rwl import read_rwl, rwl_series, write_rwl

EPILOG = """examples:
  cambium report ../requests
  cambium ring ../requests -o docs/requests.svg
  cambium rwl ../requests > examples/reques.rwl
  cambium crossdate ../requests ../requests-2019
"""


def load_record(path: str) -> Record:
    """A specimen is a repository, an archived record, or a bare width series.

    RWL is the format real tree-ring chronologies use, so the same plate can be
    drawn for an oak -- the tool is not, in the end, about software only.
    """
    if path.endswith(".json"):
        return Record.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
    if path.endswith(".rwl"):
        site, first, widths = rwl_series(Path(path).read_text(encoding="utf-8"))
        return Record(
            name=site,
            rings=[Ring(year=first + i, width_mm=w) for i, w in enumerate(widths)],
        )
    return build_record(path)


def _write_or_print(text: str, destination: str | None) -> None:
    if destination:
        Path(destination).parent.mkdir(parents=True, exist_ok=True)
        Path(destination).write_text(text, encoding="utf-8")
        print(f"wrote {destination}", file=sys.stderr)
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")


def cmd_report(args: argparse.Namespace) -> int:
    record = load_record(args.specimen)
    _write_or_print(build_report(record), None)
    return 0


def cmd_ring(args: argparse.Namespace) -> int:
    record = load_record(args.specimen)
    if not record.rings:
        print("cambium: specimen has no rings", file=sys.stderr)
        return 2
    svg = render_svg(record, width=args.width, height=args.height)
    _write_or_print(svg, args.output)
    if args.json:
        _write_or_print(record.to_json(), args.json)
    return 0


def cmd_json(args: argparse.Namespace) -> int:
    record = load_record(args.specimen)
    _write_or_print(record.to_json(), args.output)
    return 0


def cmd_rwl(args: argparse.Namespace) -> int:
    if args.specimen.endswith(".rwl"):
        site, first, last, values = read_rwl(Path(args.specimen).read_text(encoding="utf-8"))
        print(f"{site}  {first}-{last}  {len(values)} rings  {min(values)}-{max(values)} (0.01 mm)")
        return 0
    record = load_record(args.specimen)
    _write_or_print(write_rwl(record), args.output)
    return 0


def cmd_crossdate(args: argparse.Namespace) -> int:
    master = load_record(args.master)
    fragment = load_record(args.fragment)
    result = crossdate(master, fragment, min_overlap=args.min_overlap)

    print(f"master    {master.name:<32} {master.span}  ({len(master.rings)} rings)")
    partials = [r for r in fragment.rings if r.partial]
    note = f", {len(partials)} partial edge ring" + ("s" if len(partials) != 1 else "") if partials else ""
    print(f"fragment  {fragment.name:<32} {fragment.span}  ({len(fragment.rings)} rings{note})")
    print()
    print("Caveat: the lag-search correction does not account for autocorrelation in commit-derived widths.")
    if result.best is None:
        print("no result: the series do not overlap enough to compare")
        return 1
    span = result.dated_span()
    if result.dated:
        print(f"DATED {span[0]}\u2013{span[1]}  \u2014  {result.verdict()}")
    else:
        print(f"NOT DATED  \u2014  {result.verdict()}")
    print(f"  {result.summary()}")
    print()
    print("CANDIDATES  (dated when p <= 0.01, corrected for searched lags and edge trims)")
    for match in result.candidates[:5]:
        trim = f"   trim {match.trim}" if match.trim != (0, 0) else ""
        p_text = f"{match.p:.3g}" if match.p >= 0.0005 else "<0.001"
        skeleton = "  n/a" if match.skeleton is None else f"{match.skeleton:4.0%}"
        print(
            f"  lag {match.lag:+3d}   n={match.overlap:2d}   r={match.r:+.2f}   "
            f"t={match.t:6.1f}   p={p_text:>6}   skeleton {skeleton}{trim}"
        )
    print()
    print("A negative lag means the fragment's first ring predates the master's;")
    print("short cores refuse to date, because a lucky alignment is easy to find.")
    return 0 if result.dated else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cambium",
        description="Dendrochronology for software repositories.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"cambium {__version__}")
    subs = parser.add_subparsers(dest="command", required=True)

    report = subs.add_parser("report", help="print a field report")
    report.add_argument("specimen", help="repository path or archived .json record")
    report.set_defaults(func=cmd_report)

    ring = subs.add_parser("ring", help="render the plate (SVG)")
    ring.add_argument("specimen")
    ring.add_argument("-o", "--output", help="write SVG here instead of stdout")
    ring.add_argument("--json", help="also archive the ring record here")
    ring.add_argument("--width", type=int, default=1600)
    ring.add_argument("--height", type=int, default=1040)
    ring.set_defaults(func=cmd_ring)

    dump = subs.add_parser("json", help="archive the ring record")
    dump.add_argument("specimen")
    dump.add_argument("-o", "--output")
    dump.set_defaults(func=cmd_json)

    rwl = subs.add_parser("rwl", help="write or inspect Tucson decadal format")
    rwl.add_argument("specimen")
    rwl.add_argument("-o", "--output")
    rwl.set_defaults(func=cmd_rwl)

    cross = subs.add_parser("crossdate", help="date a fragment against a master")
    cross.add_argument("master")
    cross.add_argument("fragment")
    cross.add_argument("--min-overlap", type=int, default=4)
    cross.set_defaults(func=cmd_crossdate)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except GitError as exc:
        print(f"cambium: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"cambium: no such specimen: {exc.filename}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"cambium: {exc}", file=sys.stderr)
        return 2
