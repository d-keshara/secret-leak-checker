# Secret Leak Checker: User Manual

| | |
|---|---|
| **Version** | 1.0.0 |
| **Date** | December 2026 |
| **Author** | Dhananjana Keshara (D. Kezara) |
| **Repository** | [github.com/d-keshara/secret-leak-checker](https://github.com/d-keshara/secret-leak-checker) |
| **Licence** | MIT |

## Contents

1. [What the tool does](#1-what-the-tool-does)
2. [Requirements](#2-requirements)
3. [Installation](#3-installation)
4. [Quick start](#4-quick-start)
5. [Reading the results](#5-reading-the-results)
6. [What to do when a secret is found](#6-what-to-do-when-a-secret-is-found)
7. [The automatic check](#7-the-automatic-check)
8. [False alarms](#8-false-alarms)
9. [Command reference](#9-command-reference)
10. [Troubleshooting](#10-troubleshooting)
11. [Privacy and limits](#11-privacy-and-limits)
12. [Updating and removing](#12-updating-and-removing)
13. [Support](#13-support)

## 1. What the tool does

Secret Leak Checker looks for passwords, API keys and tokens left in a software project. It checks:

- the files as they are now
- every old commit in the Git history
- if you turn it on, each new commit before it is saved

Old commits matter because deleting a secret from a file does not delete it from Git.

## 2. Requirements

| Item | Needed |
|---|---|
| Python | 3.10 or newer |
| Git | A recent version, available on PATH |
| Other packages | None |
| Internet | Only to download the tool |

To check what you have:

```text
python --version
git --version
```

On some Linux and macOS systems, the command is `python3`.

## 3. Installation

```text
git clone https://github.com/d-keshara/secret-leak-checker.git
```

Or choose **Code > Download ZIP** on GitHub and extract it.

Keep the folder in a permanent place. The automatic check remembers where it is.

To see the tool work on a safe, made-up example, open the folder in a terminal and run:

```text
python demo.py
```

## 4. Quick start

### Windows, without commands

1. Double-click `Leak Check.bat`.
2. Drag your project folder into the window and press Enter.
3. Read the result.

You can also drop the project folder straight on `Leak Check.bat`.

### Any system, in a terminal

```text
python leak_check.py PATH
```

Replace `PATH` with your project folder. Put quotes around it if it contains spaces.

## 5. Reading the results

Each match looks like this:

```text
[hardcoded-password] application.properties, line 1
  commit: 576d45f915fb (2026-12-26)
  value:  ********
  id:     576d45f915fb:application.properties:hardcoded-password:1
```

| Part | Meaning |
|---|---|
| `[hardcoded-password]` | The rule that matched |
| `application.properties, line 1` | Where it is |
| `commit` | For old commits, where it first appeared in that file |
| `value` | The hidden value. Long ones show their first four characters. |
| `id` | A name you can use to ignore this match |

The full check ends with a summary:

```text
RESULT
  In the files now: nothing found
  In old commits:   1
```

A match is a **possible** secret. The tool cannot know whether it is real, so a person must decide. "Nothing found" does not prove that a project has no secrets.

## 6. What to do when a secret is found

1. **Was it ever pushed or shared?** Revoke or change it first, on the service that issued it.
2. **Check for misuse** in that service's activity or billing page.
3. **Move the new secret** to an environment variable or a file listed in `.gitignore`.
4. **Run the check again.**
5. Rewriting the Git history is optional. It affects everyone who uses the repo and does not make an exposed secret safe again.

If it was never pushed, remove it before you push. If it is already in a local commit, changing the secret is still the safest choice.

## 7. The automatic check

When this is on, the tool checks each commit in that project. If it finds a possible secret, the commit stops and nothing is lost.

| Action | Without commands (Windows) | Command |
|---|---|---|
| Turn on | Double-click `Leak Check.bat`, choose the project, answer `y` | `python leak_check.py install-hook PATH` |
| Turn off | Do the same again and answer `y` | `python leak_check.py remove-hook PATH` |
| Skip once | Not available | `git commit --no-verify` |

It is set for one project on one computer. Teammates must turn it on for themselves.

## 8. False alarms

**One line:** add the marker in a comment.

```text
password = "local-demo-only"  # leak-check: allow
```

**One finding, or many files:** create a file named `.leakcheckignore` in the top folder of the project.

```text
# One finding, using its ID
app.py:hardcoded-password:12

# Every file in a folder
tests/*
```

Ignored findings are still counted in the output. Check that a value is not real before you ignore it. An ID includes a line number, so it stops matching if the line moves.

## 9. Command reference

| Command | Purpose |
|---|---|
| `python leak_check.py` | Guided questions |
| `python leak_check.py PATH` | Check files and history |
| `python leak_check.py scan PATH` | Check files only |
| `python leak_check.py history PATH` | Check old commits only |
| `python leak_check.py staged PATH` | Check changes staged for commit |
| `python leak_check.py install-hook PATH` | Turn on the automatic check |
| `python leak_check.py remove-hook PATH` | Turn off the automatic check |
| `python leak_check.py --version` | Show the version |
| `python leak_check.py --help` | Show help |

### Exit codes

Scripts and build systems can use these to decide what to do next.

| Code | Meaning |
|---|---|
| 0 | Nothing found, or the action succeeded |
| 1 | Possible secrets found |
| 2 | The check could not be completed |

## 10. Troubleshooting

| Problem | What to do |
|---|---|
| "Python was not found" | Install Python and tick **Add python.exe to PATH**, then open a new window. |
| "Git is not installed or not on PATH" | Install Git, then open a new window. |
| "This is not a Git repo" | Choose the project's top folder, the one that contains `.git`. |
| "detected dubious ownership" | Git does not trust a folder owned by another user. Follow Git's message only if you trust the folder. |
| "A different pre-commit hook already exists" | The project has its own hook. The tool leaves it alone, so add the check to it by hand. |
| "This repo uses a custom hooks folder" | Add the check by hand to the folder set in `core.hooksPath`. |
| Every commit fails after moving the tool | Turn the automatic check on again from the new location. |
| "This is a shallow clone" | Run `git fetch --unshallow` in the project, then check again. |
| A `.env` file was not checked | Files hidden by `.gitignore` are left out because Git will not push them. |

## 11. Privacy and limits

- The tool works offline and sends nothing anywhere.
- It never prints a full secret and does not save its results.
- File names, line numbers and commit IDs are shown, so check the output before sharing it.
- It can miss secrets and give false alarms. The [README](../README.md#limitations) lists the known limits.
- Check only code you own or have permission to check.

## 12. Updating and removing

**Update:** run `git pull` in the tool's folder, or download the new ZIP to the same place. See the [changelog](../CHANGELOG.md).

**Remove:** turn off the automatic check in each project first, then delete the tool's folder. If you delete the folder first, commits in those projects will fail until you delete their `.git/hooks/pre-commit` file.

## 13. Support

Open an [issue on GitHub](https://github.com/d-keshara/secret-leak-checker/issues) with the version, your system, the command and the error message.

**Never include a real secret in an issue.** Use a made-up example.

---

Written by **Dhananjana Keshara (D. Kezara)** · [GitHub](https://github.com/d-keshara) · [Portfolio](https://portfolio.dkezara.com)
