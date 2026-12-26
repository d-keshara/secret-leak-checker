"""Scan files, staged changes or Git history."""

import codecs
import os
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path

from . import git
from .rules import find_secrets, mask

IGNORE_FILE = ".leakcheckignore"
SKIP_FOLDERS = {".git", "node_modules", "venv", ".venv", "__pycache__", "target", "build", "dist"}
MAX_FILE_BYTES = 5_000_000


@dataclass
class Finding:
    rule: str
    path: str
    line: int
    secret: str = field(repr=False)  # kept out of logs and error messages
    commit: str = ""
    date: str = ""

    @property
    def id(self):
        """A name for this finding. It is built without the secret, so it is safe to save."""
        start = self.commit[:12] + ":" if self.commit else ""
        return f"{start}{self.path}:{self.rule}:{self.line}"

    @property
    def preview(self):
        return mask(self.secret)


@dataclass
class Report:
    findings: list = field(default_factory=list)
    scanned: int = 0
    unit: str = "files"
    ignored: int = 0
    skipped: list = field(default_factory=list)  # (path, reason)
    warnings: list = field(default_factory=list)


def load_ignores(root):
    """Read finding IDs and path patterns that a person has chosen to ignore."""
    file = Path(root) / IGNORE_FILE
    if not file.is_file():
        return []
    lines = (line.strip() for line in file.read_text(encoding="utf-8-sig").splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def is_ignored(finding, ignores):
    return any(
        rule in (finding.id, finding.path) or fnmatchcase(finding.path, rule) for rule in ignores
    )


def _add(report, finding, ignores):
    if is_ignored(finding, ignores):
        report.ignored += 1
    else:
        report.findings.append(finding)


def repo_root(folder):
    """Return the top folder of the Git repo, or None if this is not a repo."""
    try:
        return Path(git.text(folder, "rev-parse", "--show-toplevel"))
    except git.GitError as error:
        if "not a git repository" in str(error):
            return None
        raise  # for example, a folder Git does not trust: do not pretend it has no history


def list_files(target, root):
    """List the files to scan.

    In a Git repo, files hidden by .gitignore are left out because they will not be pushed.
    """
    if target.is_file():
        return [target]
    if root:
        output = git.run(target, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        names = {name.decode("utf-8", "replace") for name in output.split(b"\0") if name}
        return sorted(target / name for name in names)
    files = []
    for folder, subfolders, names in os.walk(target):
        subfolders[:] = [name for name in subfolders if name not in SKIP_FOLDERS]
        files += [Path(folder) / name for name in names]
    return sorted(files)


def read_text(path):
    """Return (text, None), or (None, reason) if the file cannot be scanned."""
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None, "larger than 5 MB"
        data = path.read_bytes()
    except OSError as error:
        return None, error.strerror or "cannot be read"
    # Windows PowerShell can save text as UTF-16, which looks like a binary file.
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", "replace"), None
    if b"\0" in data[:8000]:
        return None, "binary file"
    return data.decode("utf-8", "replace"), None


def scan_files(target):
    target = Path(target).resolve()
    folder = target if target.is_dir() else target.parent
    root = repo_root(folder)
    base = root.resolve() if root else folder
    ignores = load_ignores(base)
    report = Report()

    for file in list_files(target, root):
        if file.is_symlink() or not file.is_file():
            continue  # links, submodules and files deleted but not yet committed
        path = file.relative_to(base).as_posix()
        content, problem = read_text(file)
        if problem:
            report.skipped.append((path, problem))
            continue
        report.scanned += 1
        for number, line in enumerate(content.split("\n"), start=1):
            for rule, secret in find_secrets(line, path):
                _add(report, Finding(rule, path, number, secret), ignores)
    return report


def _scan_diff(diff, ignores, unit):
    report = Report(unit=unit)
    commits, files, seen = set(), set(), set()
    for commit, date, path, number, line in git.added_lines(diff):
        if path is None:
            commits.add(commit)
            continue
        files.add(path)
        for rule, secret in find_secrets(line, path):
            # Report a secret once per file, at the place it first appeared.
            if commit and (rule, path, secret) in seen:
                continue
            seen.add((rule, path, secret))
            _add(report, Finding(rule, path, number, secret, commit, date), ignores)
    report.scanned = len(commits) if unit == "commits" else len(files)
    return report


def _require_repo(folder):
    root = repo_root(folder)
    if root is None:
        raise git.GitError(f"Not a Git repository: {folder}")
    return root


def scan_staged(folder):
    root = _require_repo(folder)
    return _scan_diff(git.staged_diff(root), load_ignores(root), "staged files")


def scan_history(folder):
    root = _require_repo(folder)
    report = _scan_diff(git.history_diff(root), load_ignores(root), "commits")
    if git.text(root, "rev-parse", "--is-shallow-repository") == "true":
        report.warnings.append("This is a shallow clone, so older commits were not scanned.")
    return report
