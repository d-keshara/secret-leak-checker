"""Show the checker working on a small temporary repo with a fake password.

Run: python demo.py
"""

import subprocess
import sys
import tempfile
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "leak_check.py"
FAKE_PASSWORD = "FakePass!42"  # leak-check: allow


def git(folder, *args):
    subprocess.run(
        ["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.com",
         "-c", "commit.gpgsign=false", "-c", "core.hooksPath=no-hooks", *args],
        cwd=folder, check=True, capture_output=True,
    )


def check(folder, command):
    print(f"\n$ python leak_check.py {command}", flush=True)
    subprocess.run([sys.executable, str(TOOL), command], cwd=folder)


with tempfile.TemporaryDirectory() as folder:
    settings = Path(folder) / "application.properties"
    git(folder, "init", "-q")

    settings.write_text(f"db.password={FAKE_PASSWORD}\n")
    git(folder, "add", "-A")
    git(folder, "commit", "-m", "Add settings")

    settings.write_text("db.password=${DB_PASSWORD}\n")
    git(folder, "commit", "-am", "Remove password")

    print("The password was committed, then removed in the next commit.")
    check(folder, "scan")
    check(folder, "history")
