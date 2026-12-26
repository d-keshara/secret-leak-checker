"""Turn on or off a Git hook that checks staged changes before each commit."""

import os
import shlex
import sys
from pathlib import Path

from . import git

MARKER = "# Installed by secret-leak-checker"


def hook_file(folder):
    return Path(folder).resolve() / git.text(folder, "rev-parse", "--git-path", "hooks") / "pre-commit"


def is_ours(hook):
    return hook.is_file() and MARKER in hook.read_text(encoding="utf-8", errors="replace")


def is_installed(folder):
    return is_ours(hook_file(folder))


def install(folder, script):
    try:
        git.text(folder, "config", "--get", "core.hooksPath")
    except git.GitError:
        pass  # not set, which is what we want
    else:
        # That folder may be shared by many repos, so do not change it.
        raise git.GitError("This repo uses a custom hooks folder (core.hooksPath). Add the hook there by hand.")

    hook = hook_file(folder)
    if hook.exists() and not is_ours(hook):
        raise git.GitError(f"A different pre-commit hook already exists, so nothing was changed: {hook}")

    # Full paths: a hook must never run a file that happens to be in the repo being checked.
    python = shlex.quote(Path(sys.executable).as_posix())
    program = shlex.quote(Path(script).resolve().as_posix())
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(f"#!/bin/sh\n{MARKER}\nexec {python} {program} staged\n", encoding="utf-8", newline="\n")
    os.chmod(hook, 0o755)


def remove(folder):
    """Delete our hook. Return False if it was not there. Other hooks are never touched."""
    hook = hook_file(folder)
    if not is_ours(hook):
        return False
    hook.unlink()
    return True
