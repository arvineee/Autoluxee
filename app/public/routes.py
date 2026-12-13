from flask import current_app, jsonify, render_template, request, abort, redirect, url_for, flash
from sqlalchemy import or_

from app.models import Category, Product, Enquiry
from app.extensions import limiter
from . import public_bp


def _catalogue_query():
    query = Product.query.join(Category).filter(
        Product.is_available.is_(True),
        Category.is_active.is_(True),
    )
    category_slug = request.args.get("category", "").strip()[:120]
    search = request.args.get("q", "").strip()[:100]
    if category_slug:
        query = query.filter(Category.slug == category_slug)
    if search:
        term = f"%{search}%"
        query = query.filter(or_(Product.name.ilike(term), Product.description.ilike(term)))
    return query, category_slug, search


@public_bp.get("/")
def home():
    featured_products = Product.query.filter_by(
        is_available=True, is_featured=True
    ).order_by(Product.created_at.desc()).limit(6).all()
    categories = Category.query.filter_by(is_active=True).order_by(Category.name).all()
    return render_template(
        "public/home.html",
        featured_products=featured_products,
        categories=categories,
    )


@public_bp.get("/catalogue")
def catalogue():
    categories = Category.query.filter_by(is_active=True).order_by(Category.name).all()
    query, category_slug, search = _catalogue_query()
    products = query.order_by(Product.is_featured.desc(), Product.created_at.desc()).all()
    return render_template(
        "public/catalogue.html",
        products=products,
        categories=categories,
        selected_category=category_slug,
        search=search,
    )


@public_bp.get("/catalogue/search")
def catalogue_search():
    """Small JSON endpoint used by the catalogue's progressive AJAX filter."""
    query, _category_slug, _search = _catalogue_query()
    products = query.order_by(Product.is_featured.desc(), Product.created_at.desc()).limit(60).all()
    results = []
    for product in products:
        image = product.images[0] if product.images else None
        results.append({
            "name": product.name,
            "slug": product.slug,
            "category": product.category.name,
            "description": product.description[:220],
            "price": product.price_kes if product.is_price_visible else None,
            "price_visible": bool(product.is_price_visible and product.price_kes is not None),
            "image": (
                current_app.static_url_path + "/uploads/" + image.filename
                if image else None
            ),
            "alt": image.alt_text if image else product.name,
            "featured": bool(product.is_featured),
        })
    return jsonify({"products": results, "count": len(results)})


@public_bp.get("/product/<slug>")
def product_detail(slug):
    product = Product.query.filter_by(slug=slug, is_available=True).first_or_404()
    if not product.category.is_active:
        abort(404)
    related_products = Product.query.filter(
        Product.category_id == product.category_id,
        Product.id != product.id,
        Product.is_available.is_(True),
    ).order_by(Product.created_at.desc()).limit(4).all()
    return render_template(
        "public/product_detail.html",
        product=product,
        related_products=related_products,
    )


@public_bp.get("/about")
def about():
    return render_template("public/about.html")


@public_bp.route("/contact", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def contact():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip().lower() or None
        subject = request.form.get("subject", "").strip()
        message = request.form.get("message", "").strip()
        if (not name or len(name) > 120 or not phone or len(phone) > 30
                or (email and (len(email) > 254 or "@" not in email))
                or not subject or len(subject) > 180 or not message or len(message) > 4000):
            flash("Please check the enquiry details and try again.", "error")
        else:
            db_enquiry = Enquiry(name=name, phone=phone, email=email, subject=subject, message=message)
            from app.extensions import db
            db.session.add(db_enquiry)
            db.session.commit()
            flash("Thank you. Your enquiry has been received.", "success")
            return redirect(url_for("public.contact"))
    return render_template("public/contact.html")


@public_bp.app_context_processor
def inject_business_settings():
    return {
        "business_name": current_app.config["BUSINESS_NAME"],
        "business_currency": current_app.config["BUSINESS_CURRENCY"],
        "whatsapp_number": current_app.config["WHATSAPP_NUMBER"],
    }
