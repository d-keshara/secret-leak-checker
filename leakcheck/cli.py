"""The command line: read the arguments, run a scan and print the result."""

import argparse
import sys
from pathlib import Path

from . import __author__, __version__, hook, scanner
from .git import GitError

CLEAN, FOUND, ERROR = 0, 1, 2
COMMANDS = ("check", "scan", "staged", "history", "install-hook", "remove-hook")

ADVICE = """
What to do:
  1. If the secret was ever pushed or shared, revoke or change it first.
     Deleting the line is not enough, because old commits still contain it.
  2. Move it to an environment variable or a file listed in .gitignore.
  3. False alarm? Add "leak-check: allow" to the line, or its ID to .leakcheckignore."""


def safe(text):
    """Replace control characters, so a strange file name cannot affect the terminal."""
    return "".join(c if c.isprintable() else "?" for c in text)


def build_parser():
    parser = argparse.ArgumentParser(prog="leak_check.py", description="Find exposed secrets before they are pushed.")
    parser.add_argument("--version", action="version", version=f"Secret Leak Checker {__version__} by {__author__}")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in [
        ("check", "scan the files and the Git history together (the default)"),
        ("scan", "scan a file or folder"),
        ("staged", "scan changes that are staged for commit"),
        ("history", "scan every commit on every branch"),
        ("install-hook", "turn on the automatic check before every commit"),
        ("remove-hook", "turn off the automatic check"),
    ]:
        command = commands.add_parser(name, help=text, description=text.capitalize() + ".")
        command.add_argument("path", nargs="?", default=".", help="default: the current folder")
    return parser


def print_report(report, advice=True):
    for finding in report.findings:
        print(f"\n[{finding.rule}] {safe(finding.path)}, line {finding.line}")
        if finding.commit:
            print(f"  commit: {finding.commit[:12]} ({finding.date})")
        print(f"  value:  {safe(finding.preview)}")
        print(f"  id:     {safe(finding.id)}")

    if report.findings and advice:
        print(ADVICE)
    print(f"\n{len(report.findings)} possible secret(s) found. Scanned {report.scanned} {report.unit}.")
    if report.ignored:
        print(f"{report.ignored} finding(s) hidden by {scanner.IGNORE_FILE}.")
    if report.skipped:
        print(f"{len(report.skipped)} file(s) not scanned:")
        for path, reason in report.skipped[:10]:
            print(f"  {safe(path)} ({reason})")
        if len(report.skipped) > 10:
            print(f"  and {len(report.skipped) - 10} more")
    for warning in report.warnings:
        print(f"Warning: {warning}")


def check_all(path):
    """Scan the files, then the history, and finish with a short summary."""
    print("Checking the files...")
    files = scanner.scan_files(path)
    print_report(files, advice=False)

    if scanner.repo_root(path) is None:
        history = None
        print("\nThis is not a Git repo, so there is no history to check.")
    else:
        print("\nChecking the Git history...")
        history = scanner.scan_history(path)
        print_report(history, advice=False)

    old = history.findings if history else []
    if files.findings or old:
        print(ADVICE)

    if files.scanned == 0 and not (history and history.scanned):
        print("Error: nothing was scanned, so this is not a clean result.", file=sys.stderr)
        return ERROR
    print("\nRESULT")
    print(f"  In the files now: {len(files.findings) or 'nothing found'}")
    if history:
        print(f"  In old commits:   {len(old) or 'nothing found'}")
    return FOUND if files.findings or old else CLEAN


def said_yes(question):
    return input(question).strip().lower() in ("y", "yes")


def turn_on(path, script):
    hook.install(path, script)
    print("Automatic check: ON")


def turn_off(path):
    if hook.remove(path):
        print("Automatic check: OFF")
    else:
        print("The automatic check was not on, so nothing was changed.")


def guided(script):
    """Ask simple questions, for people who do not want to type commands."""
    print("Secret Leak Checker")
    print("Drag a project folder into this window (or paste its path), then press Enter.")
    answer = input("Folder: ").strip().strip("\"'")
    if not answer:
        print("No folder given, so nothing was checked.")
        return ERROR
    path = existing_folder(answer)
    result = check_all(path)

    if scanner.repo_root(path) is not None:
        if hook.is_installed(path):
            print("\nThe automatic check before every commit is ON for this project.")
            if said_yes("Turn it off? (y/N): "):
                turn_off(path)
        else:
            print("\nThe tool can also check this project automatically before every commit.")
            print("You can turn it off here again at any time.")
            if said_yes("Turn that on? (y/N): "):
                turn_on(path, script)
    return result


def existing_folder(text):
    path = Path(text)
    if not path.exists():
        raise GitError(f"Path not found: {path}")
    if not path.is_dir():
        raise GitError(f"Not a folder: {path}")
    return path


def run(arguments, script):
    if not arguments:
        return guided(script)
    if arguments[0] not in COMMANDS and not arguments[0].startswith("-"):
        arguments = ["check", *arguments]  # only a folder was given

    options = build_parser().parse_args(arguments)
    if options.command == "scan" and Path(options.path).is_file():
        path = Path(options.path)
    else:
        path = existing_folder(options.path)

    if options.command == "check":
        return check_all(path)
    if options.command == "install-hook":
        turn_on(path, script)
        return CLEAN
    if options.command == "remove-hook":
        turn_off(path)
        return CLEAN

    scan = {"scan": scanner.scan_files, "staged": scanner.scan_staged, "history": scanner.scan_history}
    report = scan[options.command](path)
    print_report(report)
    if report.findings:
        return FOUND
    if report.scanned == 0 and options.command != "staged":
        print("Error: nothing was scanned, so this is not a clean result.", file=sys.stderr)
        return ERROR
    return CLEAN


def main(arguments=None, script="leak_check.py"):
    for output in (sys.stdout, sys.stderr):
        if hasattr(output, "reconfigure"):
            output.reconfigure(errors="replace")
    try:
        return run(sys.argv[1:] if arguments is None else arguments, script)
    except (GitError, OSError) as error:
        print(f"Error: {safe(str(error))}", file=sys.stderr)
        return ERROR
    except (EOFError, KeyboardInterrupt):
        print("\nStopped.", file=sys.stderr)
        return ERROR
