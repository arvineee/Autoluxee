from tests.test_smoke import make_app


def test_baseline_security_headers_are_present():
    response = make_app().test_client().get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert response.headers["Permissions-Policy"] == "camera=(), microphone=(), geolocation=()"


def test_auth_pages_do_not_suppress_https_referer():
    response = make_app().test_client().get("/register")
    assert response.status_code == 200
    assert b'name="referrer" content="no-referrer"' not in response.data
