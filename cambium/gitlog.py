"""Read a git history into increments (commits) fit for ring formation.

A cambium ring is one calendar year of growth. We therefore need, per commit:
when it happened, who did it, how much tissue it added or removed, and how much
of the tree it touched. Everything else is decoration.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass

REC = "\x1e"  # record separator: starts a commit header
FIELD = "\x1f"  # field separator inside a header
LOG_FORMAT = f"%x1e%H{FIELD}%an{FIELD}%ae{FIELD}%ad{FIELD}%s"


class GitError(RuntimeError):
    """Raised when git cannot read the specimen."""


@dataclass(frozen=True)
class Commit:
    """A single increment of growth."""

    sha: str
    author: str
    email: str
    timestamp: int
    subject: str
    insertions: int
    deletions: int
    files: int

    @property
    def churn(self) -> int:
        return self.insertions + self.deletions


def _git(path: str | os.PathLike, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(path), *args],
        capture_output=True,
        text=True,
        errors="replace",
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise GitError(detail or f"git {' '.join(args)} failed")
    return proc.stdout


def repo_name(path: str | os.PathLike) -> str:
    """Best-effort human name for the specimen: org/repo, else directory name."""
    try:
        url = _git(path, "config", "--get", "remote.origin.url").strip()
    except GitError:
        url = ""
    if url:
        cleaned = url.rstrip("/")
        tail = cleaned.rsplit("/", 1)[-1]
        if tail.endswith(".git"):
            tail = tail[:-4]
        parts = cleaned.replace(":", "/").replace("\\", "/").split("/")
        if len(parts) >= 2 and parts[-2] not in ("", "~", "."):
            return f"{parts[-2]}/{tail}"
        return tail
    try:
        top = _git(path, "rev-parse", "--show-toplevel").strip()
    except GitError:
        top = os.path.abspath(str(path)).rstrip(os.sep)
    base = os.path.basename(top)
    return base[:-4] if base.endswith(".git") else base


def load_commits(path: str | os.PathLike, *, include_merges: bool = False) -> list[Commit]:
    """Parse ``git log --numstat`` for the whole specimen."""
    args = ["log", "--date=raw", "--numstat", f"--pretty=format:{LOG_FORMAT}"]
    if not include_merges:
        args.insert(1, "--no-merges")
    try:
        out = _git(path, *args)
    except GitError as exc:
        # An initialised but empty repository is a specimen with no rings yet.
        if "does not have any commits" in str(exc) or "bad default revision" in str(exc):
            return []
        raise
    commits: list[Commit] = []
    for chunk in out.split(REC):
        if not chunk.strip():
            continue
        header, _, body = chunk.partition("\n")
        fields = header.split(FIELD, 4)
        if len(fields) < 5:
            continue
        sha, author, email, date_raw, subject = fields
        parts = date_raw.split()
        stamp = int(parts[0]) if parts else 0
        insertions = deletions = files = 0
        for line in body.splitlines():
            if not line.strip():
                continue
            cols = line.split("\t")
            if len(cols) < 3:
                continue
            files += 1
            if cols[0] != "-":
                insertions += int(cols[0])
            if cols[1] != "-":
                deletions += int(cols[1])
        commits.append(
            Commit(
                sha=sha.strip(),
                author=author.strip(),
                email=email.strip().lower(),
                timestamp=stamp,
                subject=subject.strip(),
                insertions=insertions,
                deletions=deletions,
                files=files,
            )
        )
    return commits
