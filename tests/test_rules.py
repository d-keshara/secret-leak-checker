import time
import unittest

from leakcheck.rules import entropy, find_secrets, mask
from tests import fakes


def names(line, path="app.py"):
    return [rule for rule, _ in find_secrets(line, path)]


class KnownFormats(unittest.TestCase):
    def test_each_known_format_is_found(self):
        cases = {
            "google-api-key": fakes.GOOGLE,
            "aws-access-key": fakes.AWS,
            "github-token": fakes.GITHUB,
            "slack-token": fakes.SLACK,
            "stripe-live-key": fakes.STRIPE,
            "private-key": fakes.PRIVATE_KEY,
        }
        for rule, secret in cases.items():
            with self.subTest(rule):
                self.assertEqual(find_secrets(f"x {secret} y", "notes.txt"), [(rule, secret)])

    def test_password_in_url(self):
        line = "postgres://admin:" + fakes.PASSWORD + "@db.local/shop"
        self.assertEqual(find_secrets(line, "notes.txt"), [("password-in-url", fakes.PASSWORD)])

    def test_normal_url_is_not_reported(self):
        self.assertEqual(names("see https://site.lk:8080/page and mail me@site.lk"), [])

    def test_one_secret_is_reported_once(self):
        self.assertEqual(names(f'api_key = "{fakes.GOOGLE}"'), ["google-api-key"])

    def test_very_long_line_with_many_secrets_is_not_slow(self):
        line = ("password=" + fakes.PASSWORD + " ") * 20_000
        start = time.perf_counter()
        self.assertEqual(len(names(line, ".env")), 20_000)
        self.assertLess(time.perf_counter() - start, 10)

    def test_two_secrets_on_one_line(self):
        self.assertEqual(len(names(f"{fakes.AWS} {fakes.GOOGLE}")), 2)


class Assignments(unittest.TestCase):
    def test_quoted_passwords_in_code(self):
        for line in (
            f'String password = "{fakes.PASSWORD}";',
            f"DB_PASSWORD = '{fakes.PASSWORD}'",
            f'"password": "{fakes.PASSWORD}"',
            f'if (password == "{fakes.PASSWORD}")',
        ):
            with self.subTest(line):
                self.assertEqual(names(line), ["hardcoded-password"])

    def test_unquoted_password_only_counts_in_config_files(self):
        line = "spring.datasource.password=" + fakes.PASSWORD
        for path in ("src/application.properties", ".env", ".env.local", "config/app.yml"):
            with self.subTest(path):
                self.assertEqual(names(line, path), ["hardcoded-password"])
        self.assertEqual(names("password = getPassword()", "App.java"), [])

    def test_random_secret_is_found_but_plain_words_are_not(self):
        self.assertEqual(names(f'client_secret = "{fakes.RANDOM}"'), ["hardcoded-secret"])
        self.assertEqual(names('token = "aaaaaaaaaaaaaaaaaaaa"'), [])
        self.assertEqual(names('token = "short"'), [])

    def test_placeholders_are_not_reported(self):
        for value in ("changeme", "your_password", "${DB_PASSWORD}", "<password>", "password", "********", "••••••••", "{password}"):
            with self.subTest(value):
                self.assertEqual(names(f"password={value}", ".env"), [])

    def test_allow_marker(self):
        self.assertEqual(names(f'password = "{fakes.PASSWORD}"  # leak-check: allow'), [])


class Helpers(unittest.TestCase):
    def test_mask_never_shows_the_whole_secret(self):
        self.assertEqual(mask(fakes.PASSWORD), "********")
        self.assertEqual(mask(fakes.GOOGLE), fakes.GOOGLE[:4] + "********")

    def test_entropy(self):
        self.assertEqual(entropy("aaaa"), 0)
        self.assertEqual(entropy("abcd"), 2)


if __name__ == "__main__":
    unittest.main()
