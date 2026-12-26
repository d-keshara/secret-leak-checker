"""These tests run the real program against real, temporary Git repos."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from leakcheck.git import added_lines
from tests import fakes

SCRIPT = Path(__file__).resolve().parent.parent / "leak_check.py"


class ProgramTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.repo = self.home / "my repo"  # the space is deliberate
        self.repo.mkdir()
        # Use empty Git settings, so the tests act the same on every computer.
        settings = self.home / "gitconfig"
        settings.write_text("[user]\nname = Test\nemail = test@example.com\n[core]\nautocrlf = false\n")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=str(settings), GIT_CONFIG_NOSYSTEM="1", PYTHONIOENCODING="utf-8")

    def git(self, *args, check=True):
        return subprocess.run(
            ["git", *args], cwd=self.repo, env=self.env, check=check,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )

    def write(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        return path

    def commit(self, message="change"):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def check(self, *args, answers=None):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), *args], cwd=self.repo, env=self.env, input=answers or "",
            capture_output=True, text=True, encoding="utf-8",
        )
        # True for every test: a full secret must never be printed.
        for secret in (fakes.PASSWORD, fakes.GOOGLE):
            self.assertNotIn(secret, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result


class ScanFiles(ProgramTest):
    def test_plain_folder(self):
        self.write("src/app.py", f'\nkey = "{fakes.GOOGLE}"\n')
        result = self.check("scan")
        self.assertEqual(result.returncode, 1)
        self.assertIn("[google-api-key] src/app.py, line 2", result.stdout)

    def test_clean_folder(self):
        self.write("app.py", "print('hello')\n")
        self.assertEqual(self.check("scan").returncode, 0)

    def test_empty_folder_is_not_called_clean(self):
        self.assertEqual(self.check("scan").returncode, 2)

    def test_missing_path_is_an_error(self):
        self.assertEqual(self.check("scan", "nowhere").returncode, 2)

    def test_gitignored_file_is_left_out_but_tracked_file_is_not(self):
        self.git("init", "-q")
        self.write(".gitignore", ".env\n")
        self.write(".env", f"PASSWORD={fakes.PASSWORD}\n")
        self.assertEqual(self.check("scan").returncode, 0)
        self.git("add", "-f", ".env")
        self.assertEqual(self.check("scan").returncode, 1)

    def test_utf16_file_from_powershell(self):
        (self.repo / "config.txt").write_text(f'password = "{fakes.PASSWORD}"', encoding="utf-16")
        self.assertEqual(self.check("scan").returncode, 1)

    def test_binary_file_is_reported_as_not_scanned(self):
        self.write("a.txt", "hello")
        (self.repo / "photo.png").write_bytes(b"\x89PNG\0\0" + fakes.GOOGLE.encode())
        result = self.check("scan")
        self.assertEqual(result.returncode, 0)
        self.assertIn("photo.png (binary file)", result.stdout)

    def test_ignore_file_accepts_ids_and_patterns(self):
        self.write("app.py", f'password = "{fakes.PASSWORD}"\n')
        self.write("samples/a.py", f'password = "{fakes.PASSWORD}"\n')
        self.write(".leakcheckignore", "# checked by hand\napp.py:hardcoded-password:1\nsamples/*\n")
        result = self.check("scan")
        self.assertEqual(result.returncode, 0)
        self.assertIn("2 finding(s) hidden", result.stdout)


class ScanHistory(ProgramTest):
    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")

    def test_deleted_secret_is_still_in_history(self):
        self.write("app.properties", f"db.password={fakes.PASSWORD}\n")
        self.commit("first")
        first = self.git("rev-parse", "HEAD").stdout.strip()
        self.write("app.properties", "db.password=${DB_PASSWORD}\n")
        self.commit("remove password")

        self.assertEqual(self.check("scan").returncode, 0)
        result = self.check("history")
        self.assertEqual(result.returncode, 1)
        self.assertIn(first[:12], result.stdout)
        self.assertIn("1 possible secret(s) found. Scanned 2 commits.", result.stdout)

    def test_secret_on_another_branch(self):
        self.write("a.txt", "hello\n")
        self.commit()
        self.git("checkout", "-q", "-b", "other")
        self.write("b.txt", fakes.GOOGLE + "\n")
        self.commit()
        self.git("checkout", "-q", "main")
        self.assertEqual(self.check("history").returncode, 1)

    def test_secret_added_while_merging(self):
        self.write("a.txt", "one\n")
        self.commit()
        self.git("checkout", "-q", "-b", "other")
        self.write("b.txt", "two\n")
        self.commit()
        self.git("checkout", "-q", "main")
        self.write("c.txt", "three\n")
        self.commit()
        self.git("merge", "-q", "--no-commit", "other")
        self.write("a.txt", fakes.GOOGLE + "\n")
        self.commit("merge")
        self.assertEqual(self.check("history").returncode, 1)

    def test_personal_git_settings_do_not_hide_secrets(self):
        self.git("config", "diff.noprefix", "true")
        self.git("config", "color.ui", "always")
        self.git("config", "diff.external", "echo")
        self.write("my file é.txt", fakes.GOOGLE + "\n")
        self.commit()
        result = self.check("history")
        self.assertEqual(result.returncode, 1)
        self.assertIn("] my file é.txt, line 1", result.stdout)

    def test_not_a_repo(self):
        self.assertEqual(self.check("history", str(self.home)).returncode, 2)


class EasyMode(ProgramTest):
    def make_repo_with_old_leak(self):
        self.git("init", "-q", "-b", "main")
        self.write("app.properties", f"db.password={fakes.PASSWORD}\n")
        self.commit()
        self.write("app.properties", "db.password=${DB_PASSWORD}\n")
        self.commit()

    def test_only_a_folder_checks_files_and_history(self):
        self.make_repo_with_old_leak()
        result = self.check(str(self.repo))
        self.assertEqual(result.returncode, 1)
        self.assertIn("In the files now: nothing found", result.stdout)
        self.assertIn("In old commits:   1", result.stdout)

    def test_folder_without_git(self):
        self.write("a.txt", "hello")
        result = self.check(str(self.repo))
        self.assertEqual(result.returncode, 0)
        self.assertIn("not a Git repo", result.stdout)

    def test_folder_git_does_not_trust_is_an_error(self):
        self.make_repo_with_old_leak()
        self.env["GIT_TEST_ASSUME_DIFFERENT_OWNER"] = "1"
        result = self.check(str(self.repo))
        self.assertEqual(result.returncode, 2)
        self.assertIn("dubious ownership", result.stderr)

    def test_version_shows_the_author(self):
        self.assertIn("by Dhananjana Keshara", self.check("--version").stdout)

    def test_new_repo_without_commits(self):
        self.git("init", "-q")
        self.write("a.txt", "hello")
        self.assertEqual(self.check(str(self.repo)).returncode, 0)

    def test_empty_or_missing_folder_is_not_called_clean(self):
        self.assertEqual(self.check(str(self.repo)).returncode, 2)
        self.assertEqual(self.check("nowhere").returncode, 2)

    def test_guided_mode(self):
        self.make_repo_with_old_leak()
        hook = self.repo / ".git/hooks/pre-commit"
        self.assertEqual(self.check(answers=f'"{self.repo}"\n\n').returncode, 1)
        self.assertFalse(hook.exists())  # Enter alone means no
        self.check(answers=f"{self.repo}\ny\n")
        self.assertTrue(hook.exists())
        self.assertIn("is ON", self.check(answers=f"{self.repo}\n\n").stdout)
        self.assertTrue(hook.exists())
        self.assertIn("Automatic check: OFF", self.check(answers=f"{self.repo}\ny\n").stdout)
        self.assertFalse(hook.exists())

    def test_guided_mode_without_answers(self):
        self.assertEqual(self.check().returncode, 2)
        self.assertEqual(self.check(answers="\n").returncode, 2)


class StagedAndHook(ProgramTest):
    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")

    def test_only_staged_content_is_checked(self):
        self.write("app.py", f'password = "{fakes.PASSWORD}"\n')
        self.assertEqual(self.check("staged").returncode, 0)
        self.git("add", "app.py")
        self.write("app.py", "clean now, but the staged copy is not\n")
        self.assertEqual(self.check("staged").returncode, 1)

    def test_hook_blocks_a_secret_and_allows_a_clean_commit(self):
        self.assertEqual(self.check("install-hook").returncode, 0)
        self.write("app.py", f'password = "{fakes.PASSWORD}"\n')
        self.git("add", "-A")
        blocked = self.git("commit", "-m", "leak", check=False)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("hardcoded-password", blocked.stdout + blocked.stderr)

        self.write("app.py", "import os\npassword = os.environ['DB_PASSWORD']\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "clean")
        self.assertEqual(self.git("rev-list", "--count", "HEAD").stdout.strip(), "1")

    def test_hook_does_not_run_code_from_the_repo(self):
        self.check("install-hook")
        self.write("leakcheck/__init__.py", "")
        self.write("leakcheck/cli.py", "open('hacked.txt', 'w').close()\n")
        self.commit()
        self.assertFalse((self.repo / "hacked.txt").exists())

    def test_after_turning_it_off_commits_are_not_checked(self):
        self.check("install-hook")
        self.assertEqual(self.check("remove-hook").returncode, 0)
        self.write("app.py", f'password = "{fakes.PASSWORD}"\n')
        self.commit()
        self.assertIn("was not on", self.check("remove-hook").stdout)

    def test_existing_hook_is_not_replaced_or_removed(self):
        hook = self.write(".git/hooks/pre-commit", "#!/bin/sh\necho mine\n")
        self.assertEqual(self.check("install-hook").returncode, 2)
        self.assertEqual(self.check("remove-hook").returncode, 0)
        self.assertIn("echo mine", hook.read_text())


class DiffReader(unittest.TestCase):
    def test_added_text_that_looks_like_a_header(self):
        diff = [b"+++ b/a.txt", b"@@ -0,0 +1,2 @@", b"+++ b/fake.txt", b"+last"]
        lines = [(path, number, text) for _, _, path, number, text in added_lines(diff)]
        self.assertEqual(lines, [("a.txt", 1, "++ b/fake.txt"), ("a.txt", 2, "last")])


if __name__ == "__main__":
    unittest.main()
