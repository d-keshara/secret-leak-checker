# Secret Leak Checker

[![Tests](https://github.com/d-keshara/secret-leak-checker/actions/workflows/tests.yml/badge.svg)](https://github.com/d-keshara/secret-leak-checker/actions/workflows/tests.yml)

A small command-line tool that finds API keys, tokens and passwords in your code **and in your Git history**, before someone else does.

Deleting a password from a file does not delete it from Git. Every old commit still has it. This tool shows where.

- Plain Python with no packages to install
- Works offline and sends nothing anywhere
- Never prints a full secret
- Can block a commit that contains a secret

## Example

`python demo.py` makes a temporary repo, commits a fake password, then removes it in the next commit:

```text
$ python leak_check.py scan

0 possible secret(s) found. Scanned 1 files.

$ python leak_check.py history

[hardcoded-password] application.properties, line 1
  commit: 13d0c1a92f4e (2026-12-26)
  value:  ********
  id:     13d0c1a92f4e:application.properties:hardcoded-password:1

1 possible secret(s) found. Scanned 2 commits.
```

The files look clean, but the password is still in the history. The real output also explains what to do next.

## Use it

You need Python 3.10 or newer, and Git.

```text
git clone https://github.com/d-keshara/secret-leak-checker.git
cd secret-leak-checker
```

### The easy way (Windows)

- **Drop a project folder** on `Leak Check.bat`, or
- **Double-click** `Leak Check.bat` and follow the questions.

It checks the files and the Git history, then shows a short result:

```text
RESULT
  In the files now: nothing found
  In old commits:   1
```

### The easy way (any system)

```text
python leak_check.py PATH
```

This does the same full check. Run `python leak_check.py` alone for the guided questions.

### Single commands

| Command | What it checks |
|---|---|
| `python leak_check.py scan PATH` | Files in a folder. In a Git repo, files hidden by `.gitignore` are left out. |
| `python leak_check.py history PATH` | Every commit on every local branch, remote-tracking branch and tag |
| `python leak_check.py staged PATH` | Only what is staged for the next commit |
| `python leak_check.py install-hook PATH` | Turns on the automatic check before every commit in that repo |
| `python leak_check.py remove-hook PATH` | Turns it off |

`PATH` is your project folder. With the single commands, leave it out to use the current folder.

The hook stores the full path of this tool, so run `install-hook` again if you move it. To turn it off, use `remove-hook`, or double-click `Leak Check.bat`, choose the project and answer `y`. Turning it off never touches a hook made by another tool.

**Exit codes:** `0` nothing found, `1` possible secrets found, `2` the scan could not be completed.

## What it finds

| Rule | Looks for |
|---|---|
| `private-key` | Private key headers |
| `aws-access-key` | AWS access key IDs |
| `google-api-key` | Google API keys |
| `github-token` | GitHub tokens |
| `slack-token` | Slack tokens |
| `stripe-live-key` | Stripe live keys |
| `password-in-url` | `scheme://user:password@host` |
| `hardcoded-password` | A value given to a name such as `password` or `pwd` |
| `hardcoded-secret` | A random-looking value given to a name such as `secret`, `token` or `api_key` |

## If it finds something

1. **Revoke or change the secret first** if it was ever pushed or shared. Assume it has been copied.
2. Move the new one to an environment variable or a file listed in `.gitignore`.
3. Cleaning the Git history is optional and comes last. It does not make an exposed secret safe again.

**False alarm?** Add `leak-check: allow` to the line, or put the finding's ID or a path pattern in `.leakcheckignore`:

```text
# Fake passwords used in tests
tests/*
```

IDs never contain the secret, so this file is safe to commit.

## Limitations

- This is a learning project. [Gitleaks](https://github.com/gitleaks/gitleaks) and [TruffleHog](https://github.com/trufflesecurity/trufflehog) cover far more. Use one of them for important work.
- It gives false alarms, mostly for test passwords and local development settings.
- It misses secrets split over several lines, encoded secrets, unknown formats, and values that look like placeholders.
- It does not check whether a key still works. Some keys it reports, such as browser keys, may be meant to be public.
- It skips binary files and files over 5 MB. `scan` lists what it skipped, but `staged` and `history` do not.
- A commit hook can be skipped with `git commit --no-verify`, so it is a safety net, not a security control.

## Documentation

- [User manual](docs/manual.md): installation, results, false alarms and troubleshooting
- [How it works](docs/how-it-works.md): the design and the reasons behind it
- [Changelog](CHANGELOG.md)

## Tests

```text
python -m unittest
```

The tests use fake secrets and run the real program on temporary Git repos.

## Author and licence

Made by [Dhananjana Keshara (D. Kezara)](https://github.com/d-keshara). Released under the [MIT License](LICENSE).

Scan only code you own or have permission to check.
