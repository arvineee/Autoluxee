import re

import pytest

from app import create_app
from app.extensions import db
from app.models import Category, Product, Role, User
from app.security import make_reset_token
from tests.test_smoke import TestConfig

PASSWORD = "A-strong-test-password-2026"


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        role = Role(name="admin")
        user = User(email="owner@example.com", role=role)
        user.set_password(PASSWORD)
        category = Category(name="Seat Covers", slug="seat-covers")
        db.session.add_all([role, user, category])
        db.session.flush()
        db.session.add(Product(name="Quilted Seat Covers", slug="quilted-seat-covers",
                               category=category, price_kes=8500, description="Premium fit"))
        db.session.commit()
    return app


def sign_in(client, remember=False, next_url=""):
    data = {"email": "owner@example.com", "password": PASSWORD, "next": next_url}
    if remember:
        data["remember"] = "on"
    return client.post("/login", data=data)


def test_login_page_and_wrong_password(app):
    client = app.test_client()
    assert client.get("/login").status_code == 200
    response = client.post("/login", data={"email": "owner@example.com", "password": "nope"})
    assert response.status_code == 200
    assert client.get("/admin/products").status_code == 302


def test_login_redirects_to_dashboard_and_ignores_external_next(app):
    client = app.test_client()
    response = sign_in(client, next_url="https://evil.example/")
    assert response.status_code == 302
    assert "evil.example" not in response.headers["Location"]
    assert client.get("/admin/").status_code == 200


def test_login_returns_to_requested_page(app):
    response = sign_in(app.test_client(), next_url="/admin/products")
    assert response.headers["Location"].endswith("/admin/products")


def test_remember_me_sets_cookie_only_when_ticked(app):
    plain = sign_in(app.test_client())
    assert "remember_token" not in " ".join(plain.headers.getlist("Set-Cookie"))
    remembered = sign_in(app.test_client(), remember=True)
    assert "remember_token" in " ".join(remembered.headers.getlist("Set-Cookie"))


def test_customer_role_cannot_sign_in_while_accounts_disabled(app):
    with app.app_context():
        role = Role(name="customer")
        user = User(email="buyer@example.com", role=role)
        user.set_password(PASSWORD)
        db.session.add_all([role, user])
        db.session.commit()
    client = app.test_client()
    client.post("/login", data={"email": "buyer@example.com", "password": PASSWORD})
    assert client.get("/admin/").status_code == 302


def test_forgot_password_does_not_reveal_accounts(app):
    client = app.test_client()
    known = client.post("/forgot-password", data={"email": "owner@example.com"})
    unknown = client.post("/forgot-password", data={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 302
    assert known.headers["Location"] == unknown.headers["Location"]


def test_reset_flow_is_single_use(app):
    with app.app_context():
        user = User.query.filter_by(email="owner@example.com").first()
        token = make_reset_token(app.config["SECRET_KEY"], user.id, user.password_hash)
    client = app.test_client()
    assert client.get(f"/reset-password/{token}").status_code == 200
    weak = client.post(f"/reset-password/{token}", data={"password": "short", "confirm": "short"})
    assert weak.status_code == 200
    new = "Another-strong-password-77"
    done = client.post(f"/reset-password/{token}", data={"password": new, "confirm": new})
    assert done.status_code == 302
    assert client.get(f"/reset-password/{token}").status_code == 400
    assert client.post("/login", data={"email": "owner@example.com", "password": new}).status_code == 302


def test_product_edit_saves_changes_and_keeps_slug(app):
    client = app.test_client()
    sign_in(client)
    with app.app_context():
        product = Product.query.first()
        pid, cid = product.id, product.category_id
    assert client.get(f"/admin/products/{pid}/edit").status_code == 200
    response = client.post(f"/admin/products/{pid}/edit", data={
        "name": "Diamond Seat Covers", "category_id": cid, "description": "New text",
        "price_kes": "9900", "is_price_visible": "on", "is_available": "on"})
    assert response.status_code == 302
    with app.app_context():
        product = db.session.get(Product, pid)
        assert product.name == "Diamond Seat Covers"
        assert product.price_kes == 9900
        assert product.slug == "quilted-seat-covers"
        assert not product.is_featured


def test_product_edit_rejects_bad_price(app):
    client = app.test_client()
    sign_in(client)
    with app.app_context():
        product = Product.query.first()
        pid, cid = product.id, product.category_id
    response = client.post(f"/admin/products/{pid}/edit", data={
        "name": "X", "category_id": cid, "price_kes": "abc"})
    assert response.status_code == 200
    with app.app_context():
        assert db.session.get(Product, pid).price_kes == 8500


def test_toggle_and_bulk_actions(app):
    client = app.test_client()
    sign_in(client)
    with app.app_context():
        pid = Product.query.first().id
    client.post(f"/admin/products/{pid}/toggle", data={"field": "is_featured"})
    assert client.post(f"/admin/products/{pid}/toggle", data={"field": "bogus"}).status_code == 400
    with app.app_context():
        assert db.session.get(Product, pid).is_featured
    client.post("/admin/products/bulk", data={"ids": [pid], "action": "unavailable"})
    with app.app_context():
        assert not db.session.get(Product, pid).is_available
    client.post("/admin/products/bulk", data={"ids": [pid], "action": "delete"})
    with app.app_context():
        assert db.session.get(Product, pid) is None


def test_logout_requires_post(app):
    client = app.test_client()
    sign_in(client)
    assert client.get("/logout").status_code == 405
    assert client.post("/logout").status_code == 302
    assert client.get("/admin/").status_code == 302


def test_disabling_another_admin_revokes_their_existing_session(app):
    with app.app_context():
        role = Role.query.filter_by(name="admin").first()
        second = User(email="second-admin@example.com", role=role)
        second.set_password(PASSWORD)
        db.session.add(second)
        db.session.commit()
        second_id = second.id

    owner_client = app.test_client()
    sign_in(owner_client)

    second_client = app.test_client()
    response = second_client.post("/login", data={
        "email": "second-admin@example.com", "password": PASSWORD
    })
    assert response.status_code == 302
    assert second_client.get("/admin/").status_code == 200

    disabled = owner_client.post(f"/admin/team/{second_id}/toggle")
    assert disabled.status_code == 302
    assert second_client.get("/admin/").status_code == 302
