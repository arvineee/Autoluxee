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


def test_admin_pages_are_not_cached():
    app = make_app()
    with app.app_context():
        from app.models import Role, User
        from app.extensions import db
        role = Role(name="admin")
        user = User(email="cache-test@example.com", role=role)
        user.set_password("A-strong-test-password-2026")
        db.session.add_all([role, user])
        db.session.commit()
    client = app.test_client()
    client.post("/login", data={
        "email": "cache-test@example.com",
        "password": "A-strong-test-password-2026",
    })
    response = client.get("/admin/")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
