from app.security import (fingerprint_matches, is_safe_redirect, make_reset_token,
                          password_problem, read_reset_token)

KEY = "unit-test-secret"


def test_safe_redirects_only_allow_local_paths():
    assert is_safe_redirect("/admin/products")
    for bad in ("", None, "//evil.com", "https://evil.com", "/\\evil.com", "javascript:alert(1)", "admin"):
        assert not is_safe_redirect(bad)


def test_reset_token_round_trip():
    token = make_reset_token(KEY, 7, "hash-a")
    user_id, fingerprint = read_reset_token(KEY, token, 3600)
    assert user_id == 7
    assert fingerprint_matches("hash-a", fingerprint)


def test_reset_token_stops_working_after_password_change():
    token = make_reset_token(KEY, 7, "hash-a")
    _, fingerprint = read_reset_token(KEY, token, 3600)
    assert not fingerprint_matches("hash-b", fingerprint)


def test_reset_token_rejects_tampering_wrong_key_and_expiry():
    token = make_reset_token(KEY, 7, "hash-a")
    assert read_reset_token(KEY, token + "x", 3600) is None
    assert read_reset_token("other-key", token, 3600) is None
    assert read_reset_token(KEY, token, -1) is None
    assert read_reset_token(KEY, "garbage", 3600) is None


def test_password_rules():
    assert password_problem("short")
    assert password_problem("a" * 300)
    assert password_problem("a-long-enough-password", "different")
    assert password_problem("password1234")
    assert password_problem("a-long-enough-password", "a-long-enough-password") is None
