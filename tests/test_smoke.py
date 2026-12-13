from app import create_app
from app.extensions import db
from app.models import Category, Product, Role, User


class TestConfig:
    TESTING = True
    SECRET_KEY = "test-only-secret-key-not-for-production"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_SECURE = False
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
    UPLOAD_FOLDER = "/tmp/autoluxe-test-uploads"
    ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
    BUSINESS_NAME = "AutoLuxe Interiors"
    BUSINESS_CURRENCY = "KES"
    WHATSAPP_NUMBER = "25481130536"


def make_app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
    return app


def test_public_pages_render():
    app = make_app()
    client = app.test_client()
    assert client.get("/").status_code == 200
    assert client.get("/catalogue").status_code == 200


def test_catalogue_uses_database_records():
    app = make_app()
    with app.app_context():
        category = Category(name="Seat Covers", slug="seat-covers")
        db.session.add(category)
        db.session.flush()
        db.session.add(Product(name="Quilted Seat Covers", slug="quilted-seat-covers",
                               category=category, price_kes=8500, description="Premium fit"))
        db.session.commit()
    response = app.test_client().get("/catalogue")
    assert response.status_code == 200
    assert b"Quilted Seat Covers" in response.data
    assert b"KES 8,500" in response.data


def test_admin_routes_require_authentication():
    app = make_app()
    response = app.test_client().get("/admin/products")
    assert response.status_code in (302, 401)


def test_contact_enquiry_is_saved():
    app = make_app()
    response = app.test_client().post("/contact", data={
        "name": "Jane Doe", "phone": "+254700000000", "email": "jane@example.com",
        "subject": "Seat covers", "message": "Please share available options.",
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"Your enquiry has been received" in response.data
    with app.app_context():
        from app.models import Enquiry
        assert Enquiry.query.count() == 1
        assert Enquiry.query.first().status == "new"


def test_admin_dashboard_and_team_are_protected():
    app = make_app()
    client = app.test_client()
    assert client.get("/admin/team").status_code == 302
    with app.app_context():
        role = Role(name="admin")
        db.session.add(role)
        user = User(email="owner@example.com", role=role)
        user.set_password("A-strong-test-password-2026")
        db.session.add(user)
        db.session.commit()
    login = client.post("/admin/login", data={
        "email": "owner@example.com", "password": "A-strong-test-password-2026"
    }, follow_redirects=True)
    assert login.status_code == 200
    assert b"Management console" in login.data
    assert client.get("/admin/team").status_code == 200
    assert client.get("/admin/activity").status_code == 200


def test_seo_and_icon_endpoints():
    client = make_app().test_client()
    icon = client.get("/favicon.ico")
    assert icon.status_code == 200 and icon.data[:4] == b"\x00\x00\x01\x00"
    robots = client.get("/robots.txt")
    assert b"Disallow: /admin/" in robots.data and b"sitemap.xml" in robots.data
    assert b"<urlset" in client.get("/sitemap.xml").data
    assert client.get("/site.webmanifest").get_json()["short_name"] == "AutoLuxe"
    home = client.get("/").data
    assert b'property="og:image"' in home and b'rel="canonical"' in home and b"application/ld+json" in home
