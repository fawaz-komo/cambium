"""Build throwaway git repositories with known histories."""

from __future__ import annotations

import os
import subprocess


def _git(repo: str, *args: str, env: dict | None = None) -> str:
    environment = os.environ.copy()
    environment.update(env or {})
    result = subprocess.run(
        ["git", "-C", repo, *args],
        check=True,
        capture_output=True,
        text=True,
        env=environment,
    )
    return result.stdout


def make_repo(path: str, commits: list[dict]) -> str:
    """Create a repo from a list of commit descriptions.

    Each commit is ``{"date": "YYYY-MM-DD", "message": str,
    "write": {path: content}, "delete": [paths]}``.
    """
    os.makedirs(path, exist_ok=True)
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.email", "cambium@example.test")
    _git(path, "config", "user.name", "Cambium Test")

    for index, spec in enumerate(commits):
        for name, content in spec.get("write", {}).items():
            target = os.path.join(path, name)
            os.makedirs(os.path.dirname(target), exist_ok=True) if os.path.dirname(target) else None
            with open(target, "w", encoding="utf-8") as handle:
                handle.write(content)
        for name in spec.get("delete", []):
            target = os.path.join(path, name)
            if os.path.exists(target):
                os.remove(target)
        _git(path, "add", "-A")
        stamp = f"{spec['date']}T12:00:{index % 60:02d}+0000"
        env = {"GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}
        _git(path, "commit", "-q", "-m", spec.get("message", f"commit {index}"), env=env)
    return path


SCARRED_HISTORY = [
    # 2014: the seed falls
    {"date": "2014-01-19", "write": {"README.md": "cambium test tree\n"}, "message": "seed"},
    {"date": "2014-09-30", "write": {"setup.py": "name='specimen'\n"}, "message": "packaging"},
    # 2015-2016: two quiet founding seasons
    {"date": "2015-04-02", "write": {"README.md": "seed\n\n" * 40}, "message": "initial commit"},
    {"date": "2015-09-18", "write": {"lib.py": "def f():\n    return 1\n"}, "message": "first library"},
    {"date": "2016-03-11", "write": {"cli.py": "print('hi')\n"}, "message": "first cli"},
    {"date": "2016-08-01", "write": {"lib.py": "def f():\n    return 2\n"}, "message": "fix lib"},
    {"date": "2016-12-24", "write": {"NOTES.md": "late\n"}, "message": "notes"},
    # 2017: a pause, then a vendored table
    {"date": "2017-01-23", "write": {"TODO.md": "- things\n"}, "message": "todo"},
    {"date": "2017-07-14", "write": {"lib.py": "def f():\n    return 4\n"}, "message": "tidy"},
    # 2018: a quiet year (3 increments), including a vendored table
    {"date": "2018-02-01", "write": {"docs.md": "guide\n"}, "message": "docs"},
    {"date": "2018-05-12", "write": {"lib.py": "def f():\n    return 3\n"}, "message": "add library"},
    {"date": "2018-11-20", "write": {"big.txt": "line\n" * 6000}, "message": "vendor a large table"},
    # 2019: ten increments
    *[
        {
            "date": f"2019-{month:02d}-10",
            "write": {f"work/{month}.txt": f"month {month}\n"},
            "message": f"work {month}",
        }
        for month in range(1, 11)
    ],
    # 2020: nothing at all, a missing ring
    # 2021: one increment, and it is a wound
    {"date": "2021-02-15", "delete": ["big.txt"], "message": "delete vendored table"},
    # 2022: six increments, cut off mid-season (partial ring)
    *[
        {
            "date": f"2022-{month:02d}-05",
            "write": {f"late/{month}.txt": f"{month}\n"},
            "message": f"late work {month}",
        }
        for month in range(1, 7)
    ],
]
