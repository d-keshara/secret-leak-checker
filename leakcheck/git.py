"""Run Git and read the lines it says were added."""

import os
import re
import subprocess
import tempfile

HUNK = re.compile(rb"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
COMMIT_MARK = b"leakcheck-commit "

# Fixed options, so a person's own Git settings cannot change what we parse.
DIFF_OPTIONS = [
    "--patch", "--unified=0", "--inter-hunk-context=0", "--no-color", "--no-renames",
    "--no-ext-diff", "--no-textconv", "--submodule=short", "--src-prefix=a/", "--dst-prefix=b/",
]


class GitError(Exception):
    pass


def _command(folder, args):
    # fsmonitor is switched off because a repo's settings can use it to run a program.
    return ["git", "-C", str(folder), "-c", "core.fsmonitor=false", "-c", "core.quotePath=false", *args]


def _english():
    """Ask Git for English messages, because we look for one of them."""
    return {**os.environ, "LC_ALL": "C"}


def run(folder, *args):
    """Run a Git command and return its output as bytes."""
    try:
        result = subprocess.run(_command(folder, args), capture_output=True, env=_english())
    except FileNotFoundError:
        raise GitError("Git is not installed or not on PATH.") from None
    if result.returncode != 0:
        raise GitError(result.stderr.decode("utf-8", "replace").strip() or "Git command failed.")
    return result.stdout


def text(folder, *args):
    return run(folder, *args).decode("utf-8", "replace").strip()


def stream(folder, *args):
    """Yield output line by line, so a long history does not fill the memory."""
    with tempfile.TemporaryFile() as errors:
        try:
            process = subprocess.Popen(_command(folder, args), stdout=subprocess.PIPE, stderr=errors)
        except FileNotFoundError:
            raise GitError("Git is not installed or not on PATH.") from None
        with process:
            for line in process.stdout:
                yield line.rstrip(b"\n")
        if process.returncode != 0:
            errors.seek(0)
            raise GitError(errors.read().decode("utf-8", "replace").strip() or "Git command failed.")


def _clean_path(raw):
    path = raw.decode("utf-8", "replace").rstrip("\t").strip('"')
    return path[2:] if path.startswith("b/") else path


def added_lines(diff):
    """Read a Git diff and yield (commit, date, path, line number, text) for added lines.

    When a new commit starts, yield (commit, date, None, 0, "") so commits can be counted.
    """
    commit = date = path = ""
    old_left = new_left = line_number = 0

    for raw in diff:
        # Inside a hunk, count lines. An added line can itself start with "++ b/",
        # so guessing from the text alone would confuse it with a file header.
        if old_left or new_left:
            if raw.startswith(b"+"):
                yield commit, date, path, line_number, raw[1:].decode("utf-8", "replace")
                line_number += 1
                new_left -= 1
            elif raw.startswith(b"-"):
                old_left -= 1
            continue

        hunk = HUNK.match(raw)
        if hunk:
            old_left = int(hunk[1]) if hunk[1] is not None else 1
            line_number = int(hunk[2])
            new_left = int(hunk[3]) if hunk[3] is not None else 1
        elif raw.startswith(b"+++ "):
            path = _clean_path(raw[4:])
        elif raw.startswith(COMMIT_MARK):
            commit, date = raw[len(COMMIT_MARK):].decode().split(" ")
            yield commit, date, None, 0, ""


def staged_diff(folder):
    return stream(folder, "diff", "--cached", *DIFF_OPTIONS)


def history_diff(folder):
    # Oldest first, so the first match is the commit where the secret appeared.
    # -m also shows what merge commits changed.
    return stream(
        folder, "log", "--all", "--reverse", "-m", "--no-show-signature", "--no-notes",
        "--format=" + COMMIT_MARK.decode() + "%H %as", *DIFF_OPTIONS,
    )
