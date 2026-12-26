"""What a secret looks like, and how to find one in a single line of text."""

import math
import re
from collections import Counter

# Keys with a fixed, recognisable shape. These give few false alarms.
# Each pattern has one group: the secret itself.
KNOWN_FORMATS = [
    ("private-key", re.compile(r"(-----BEGIN (?:[A-Z0-9]+ ){0,3}PRIVATE KEY(?: BLOCK)?-----)")),
    ("aws-access-key", re.compile(r"\b((?:AKIA|ASIA)[A-Z0-9]{16})\b")),
    ("google-api-key", re.compile(r"\b(AIza[A-Za-z0-9_-]{35})(?![A-Za-z0-9_-])")),
    ("github-token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{36,255}|github_pat_[A-Za-z0-9_]{50,255})\b")),
    ("slack-token", re.compile(r"\b(xox[abprs]-[A-Za-z0-9-]{10,250})")),
    ("stripe-live-key", re.compile(r"\b([sr]k_live_[A-Za-z0-9]{16,250})\b")),
    ("password-in-url", re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]{1,20}://[^\s:/@\"']{0,100}:([^\s/@\"']{3,200})@")),
]

# Names that suggest the value beside them is a secret.
PASSWORD_NAME = r"(?:password|passwd|pwd)"
SECRET_NAME = r"(?:secret|token|api[_-]?key|access[_-]?key)(?:[_-]?(?:key|value))?"
ASSIGN = r"[\"']?\s{0,10}(?:=>|:=|={1,3}|:)\s{0,10}"
QUOTED = r"(?:\"([^\"\s]{4,500})\"|'([^'\s]{4,500})')"
UNQUOTED = r"([^\s\"'#]{4,500})"


def _assignment(name, value):
    return re.compile(name + ASSIGN + value, re.IGNORECASE)


# In code, only a quoted value counts: password = getPassword() is fine.
IN_CODE = [
    ("hardcoded-password", _assignment(PASSWORD_NAME, QUOTED)),
    ("hardcoded-secret", _assignment(SECRET_NAME, QUOTED)),
]
# Config files often have no quotes: spring.datasource.password=...
IN_CONFIG = IN_CODE + [
    ("hardcoded-password", _assignment(PASSWORD_NAME, UNQUOTED)),
    ("hardcoded-secret", _assignment(SECRET_NAME, UNQUOTED)),
]
CONFIG_ENDINGS = (".env", ".properties", ".yml", ".yaml", ".ini", ".cfg", ".conf", ".toml")

# Values that are clearly not real secrets.
PLACEHOLDER_PARTS = (
    "${", "{{", "example", "placeholder", "changeme", "change-me", "change_me",
    "your-", "your_", "yourpassword", "xxxx", "****", "process.env", "os.environ", "getenv",
)
PLACEHOLDER_WORDS = {
    "password", "passwd", "secret", "token", "string", "text", "null", "none",
    "true", "false", "undefined", "required", "optional",
}

ALLOW_MARKER = "leak-check: allow"


def is_config_file(path):
    name = path.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return name.endswith(CONFIG_ENDINGS) or name.startswith(".env.")


def is_placeholder(value):
    value = value.lower()
    return (
        value in PLACEHOLDER_WORDS
        or value.startswith("<")
        or (value.startswith("{") and value.endswith("}"))  # a template such as {password}
        or len(set(value)) == 1  # one repeated character, such as ********
        or any(part in value for part in PLACEHOLDER_PARTS)
    )


def entropy(value):
    """Shannon entropy in bits per character. Random text scores higher than words."""
    total = len(value)
    return -sum(n / total * math.log2(n / total) for n in Counter(value).values())


def looks_random(value):
    return len(value) >= 16 and entropy(value) >= 3.0


def mask(secret):
    """Never show a full secret. Short ones are hidden completely."""
    return "********" if len(secret) < 20 else secret[:4] + "********"


def find_secrets(line, path):
    """Return a list of (rule name, secret) found in one line."""
    if ALLOW_MARKER in line:
        return []

    found = []
    used = bytearray(len(line))  # marks characters already reported, so nothing is reported twice
    rules = KNOWN_FORMATS + (IN_CONFIG if is_config_file(path) else IN_CODE)
    for name, pattern in rules:
        for match in pattern.finditer(line):
            group = match.lastindex
            secret = match.group(group)
            start, end = match.span(group)
            if any(used[start:end]):
                continue
            if is_placeholder(secret):
                continue
            if name == "hardcoded-secret" and not looks_random(secret):
                continue
            used[start:end] = b"\1" * (end - start)
            found.append((name, secret))
    return found
