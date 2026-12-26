"""Fake secrets. None of these has ever worked.

They are joined from parts, so scanners (including this one) do not flag the test files.
"""

GOOGLE = "AI" + "za" + "FakeKey0" * 4 + "abc"
AWS = "AK" + "IA" + "FAKE1234FAKE5678"
GITHUB = "gh" + "p_" + "Fake0Token" * 3 + "abc123"
SLACK = "xo" + "xb-" + "000000000000-fakefakefake"
STRIPE = "sk_" + "live_" + "FakeFake00001111"
PRIVATE_KEY = "-----BEGIN RSA " + "PRIVATE KEY-----"
PASSWORD = "Fake" + "Pass!42"
RANDOM = "q7Zk2" + "Lp9Xw4" + "Rt8Vb3Nc"
