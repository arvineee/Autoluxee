"""Demo-data helpers used by the CLI and the dashboard's "Remove demo data" button."""
import shutil
from datetime import timedelta
from pathlib import Path

from flask import current_app

from app.extensions import db
from app.models import Category, Enquiry, Product, ProductImage
from app.seed_data import CATEGORIES, ENQUIRIES, PRODUCTS
from app.utils import unique_slug, utcnow_naive

SEED_IMAGE_DIR = Path(__file__).resolve().parent / "seed" / "images"
DEMO_EMAIL_DOMAIN = "@example.com"


def demo_slugs():
    return [item["slug"] for item in PRODUCTS]


def _upload_dir():
    path = Path(current_app.config["UPLOAD_FOLDER"])
    path.mkdir(parents=True, exist_ok=True)
    return path


def seed_demo(with_enquiries=True):
    """Add the demo catalogue. Existing products (by slug) are left untouched."""
    now = utcnow_naive()
    upload_dir = _upload_dir()
    stats = {"categories": 0, "products": 0, "skipped": 0, "images": 0, "enquiries": 0}

    categories = {}
    for name, description in CATEGORIES:
        category = Category.query.filter_by(name=name).first()
        if not category:
            category = Category(name=name, slug=unique_slug(Category, name), description=description)
            db.session.add(category)
            stats["categories"] += 1
        elif not category.description:
            category.description = description
        categories[name] = category
    db.session.flush()

    for index, item in enumerate(PRODUCTS):
        if Product.query.filter_by(slug=item["slug"]).first():
            stats["skipped"] += 1
            continue
        stamp = now - timedelta(days=index * 1.4 + 0.2)
        product = Product(
            name=item["name"], slug=item["slug"], category=categories[item["cat"]],
            description=item["desc"], price_kes=item["price"], is_price_visible=True,
            is_available=item.get("available", True), is_featured=item["featured"],
            created_at=stamp, updated_at=stamp)
        db.session.add(product)
        for position in range(item["images"]):
            source = SEED_IMAGE_DIR / f"{item['slug']}-{position + 1}.webp"
            if not source.is_file():
                continue
            filename = f"demo-{item['slug']}-{position + 1}.webp"
            shutil.copyfile(source, upload_dir / filename)
            alt = f"{item['name']}" + ("" if position == 0 else f" (detail {position})")
            db.session.add(ProductImage(product=product, filename=filename, alt_text=alt, sort_order=position))
            stats["images"] += 1
        stats["products"] += 1

    if with_enquiries and not Enquiry.query.filter(Enquiry.email.like(f"%{DEMO_EMAIL_DOMAIN}")).count():
        for name, phone, email, subject, message, status, days_ago in ENQUIRIES:
            stamp = now - timedelta(days=days_ago, hours=(len(name) % 7) + 1)
            db.session.add(Enquiry(name=name, phone=phone, email=email, subject=subject, message=message,
                                   status=status, created_at=stamp))
            stats["enquiries"] += 1
    db.session.commit()
    return stats


def remove_demo_data():
    """Delete demo products (and their images) and demo enquiries. Returns (products, enquiries)."""
    products = Product.query.filter(Product.slug.in_(demo_slugs())).all()
    filenames = [image.filename for product in products for image in product.images]
    for product in products:
        db.session.delete(product)
    enquiries = Enquiry.query.filter(Enquiry.email.like(f"%{DEMO_EMAIL_DOMAIN}")).all()
    for enquiry in enquiries:
        db.session.delete(enquiry)
    db.session.commit()

    root = _upload_dir().resolve()
    for filename in set(filenames):
        if ProductImage.query.filter_by(filename=filename).count():
            continue
        path = (root / filename).resolve()
        if path.parent == root and path.is_file():
            path.unlink()
    return len(products), len(enquiries)
