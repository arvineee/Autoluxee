import os
import uuid
from datetime import datetime, time, timedelta
from functools import wraps
from pathlib import Path

from flask import (abort, current_app, flash, redirect, render_template, request, url_for)
from flask_login import current_user, login_required
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import func, or_
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import (AdminAuditLog, Category, Enquiry, Product, ProductImage, Role, SiteSetting, User)
from app.security import is_safe_redirect, password_problem
from app.utils import audit, make_slug, unique_slug, utcnow_naive  # noqa: F401  (re-exported for the CLI)
from . import admin_bp

PRODUCTS_PER_PAGE = 20
MAX_IMAGES_PER_PRODUCT = 8
ENQUIRY_STATUSES = ("new", "read", "closed")

@admin_bp.after_request
def _admin_no_store(response):
    """Prevent browsers and shared caches from retaining private admin pages."""
    response.headers["Cache-Control"] = "no-store"
    return response



# --------------------------------------------------------------------------- helpers
def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def back_to(default_endpoint, **values):
    """Redirect to the page the request came from (same-site only), else a default."""
    target = request.form.get("next") or request.args.get("next")
    if is_safe_redirect(target):
        return redirect(target)
    return redirect(url_for(default_endpoint, **values))


def upload_root():
    return Path(current_app.config["UPLOAD_FOLDER"]).resolve()


def remove_image_files(filenames):
    """Delete files from the upload folder unless another image row still uses them."""
    root = upload_root()
    for filename in set(filenames):
        if ProductImage.query.filter_by(filename=filename).count():
            continue
        path = (root / filename).resolve()
        if path.parent == root and path.is_file():
            os.remove(path)


def save_product_image(file_storage, product):
    if not file_storage or not file_storage.filename:
        return None
    original = secure_filename(file_storage.filename)
    extension = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if extension not in current_app.config["ALLOWED_IMAGE_EXTENSIONS"]:
        raise ValueError("Use a JPG, PNG or WEBP image.")

    # Decode and re-encode the image so untrusted uploads are not served as-is.
    try:
        file_storage.stream.seek(0)
        with Image.open(file_storage.stream) as source:
            if source.width * source.height > 20_000_000:
                raise ValueError("Image dimensions are too large. Use an image under 20 megapixels.")
            source.verify()
        file_storage.stream.seek(0)
        with Image.open(file_storage.stream) as source:
            source = ImageOps.exif_transpose(source)  # phone photos keep their upright orientation
            source = source.convert("RGB")
            source.thumbnail((1800, 1800))
            filename = f"{uuid.uuid4().hex}.webp"
            source.save(upload_root() / filename, "WEBP", quality=86, method=6)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("The uploaded file is not a valid image.") from exc

    image = ProductImage(product=product, filename=filename,
                         alt_text=f"{product.name} product image",
                         sort_order=len(product.images))
    db.session.add(image)
    return image


def save_product_images(files, product):
    selected = [item for item in files if item and item.filename]
    if len(selected) + len(product.images) > MAX_IMAGES_PER_PRODUCT:
        raise ValueError(f"A product can have at most {MAX_IMAGES_PER_PRODUCT} images.")
    for uploaded in selected:
        save_product_image(uploaded, product)


@admin_bp.context_processor
def admin_context():
    return {"new_enquiry_count": Enquiry.query.filter_by(status="new").count()}


# --------------------------------------------------------------------------- old URL
@admin_bp.get("/login")
def legacy_login():
    return redirect(url_for("auth.login", **request.args.to_dict()))


# --------------------------------------------------------------------------- dashboard
@admin_bp.get("/")
@admin_required
def dashboard():
    from app.seed import demo_slugs

    offset = current_app.config["DISPLAY_UTC_OFFSET_HOURS"]
    now = utcnow_naive()
    local_now = now + timedelta(hours=offset)
    week_ago = now - timedelta(days=7)

    product_total = Product.query.count()
    live_count = (Product.query.join(Category)
                  .filter(Product.is_available.is_(True), Category.is_active.is_(True)).count())
    hidden_count = Product.query.filter(Product.is_available.is_(False)).count()
    featured_count = Product.query.filter(Product.is_featured.is_(True), Product.is_available.is_(True)).count()
    new_this_week = Product.query.filter(Product.created_at >= week_ago).count()
    no_image_count = Product.query.filter(~Product.images.any()).count()
    no_price_count = Product.query.filter(Product.price_kes.is_(None)).count()
    enquiry_new = Enquiry.query.filter_by(status="new").count()
    enquiry_week = Enquiry.query.filter(Enquiry.created_at >= week_ago).count()
    category_total = Category.query.count()

    # Enquiries per local day for the last 14 days.
    today = local_now.date()
    first_day = today - timedelta(days=13)
    window_start = datetime.combine(first_day, time.min) - timedelta(hours=offset)
    buckets = {first_day + timedelta(days=i): 0 for i in range(14)}
    for (created,) in db.session.query(Enquiry.created_at).filter(Enquiry.created_at >= window_start):
        day = (created + timedelta(hours=offset)).date()
        if day in buckets:
            buckets[day] += 1
    peak = max(buckets.values()) or 1
    series = [{"label": day.strftime("%a %d %b"), "day": day.strftime("%d"), "count": count,
               "height": round(count / peak * 100), "today": day == today}
              for day, count in buckets.items()]

    by_category = (db.session.query(Category.id, Category.name, Category.is_active, func.count(Product.id))
                   .outerjoin(Product, Product.category_id == Category.id)
                   .group_by(Category.id)
                   .order_by(func.count(Product.id).desc(), Category.name).all())
    category_peak = max([row[3] for row in by_category] or [1]) or 1

    empty_categories = sum(1 for row in by_category if row[3] == 0)
    attention = []
    if enquiry_new:
        attention.append({"tone": "info", "count": enquiry_new, "text": "new enquiries waiting for a reply",
                          "url": url_for("admin.enquiries", status="new"), "cta": "Open enquiries"})
    if no_image_count:
        attention.append({"tone": "warn", "count": no_image_count, "text": "products have no photo",
                          "url": url_for("admin.products", issue="no_image"), "cta": "Add photos"})
    if hidden_count:
        attention.append({"tone": "muted", "count": hidden_count, "text": "products are hidden from the website",
                          "url": url_for("admin.products", status="unavailable"), "cta": "Review"})
    if no_price_count:
        attention.append({"tone": "muted", "count": no_price_count, "text": "products show “Price on enquiry”",
                          "url": url_for("admin.products", issue="no_price"), "cta": "Set prices"})
    if empty_categories:
        attention.append({"tone": "muted", "count": empty_categories, "text": "categories have no products",
                          "url": url_for("admin.categories"), "cta": "View categories"})

    hour = local_now.hour
    greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"

    return render_template(
        "admin/dashboard.html",
        greeting=greeting, today_label=local_now.strftime("%A, %d %B %Y"),
        product_total=product_total, live_count=live_count, hidden_count=hidden_count,
        featured_count=featured_count, new_this_week=new_this_week,
        enquiry_new=enquiry_new, enquiry_week=enquiry_week, category_total=category_total,
        series=series, series_total=sum(buckets.values()),
        by_category=by_category, category_peak=category_peak, attention=attention,
        recent_enquiries=Enquiry.query.order_by(Enquiry.created_at.desc()).limit(5).all(),
        recent_products=Product.query.order_by(Product.updated_at.desc()).limit(6).all(),
        recent_activity=AdminAuditLog.query.order_by(AdminAuditLog.created_at.desc()).limit(6).all(),
        demo_count=Product.query.filter(Product.slug.in_(demo_slugs())).count(),
    )


@admin_bp.post("/demo/remove")
@admin_required
def demo_remove():
    from app.seed import remove_demo_data

    products, enquiries = remove_demo_data()
    audit("demo.remove", f"Removed {products} demo products and {enquiries} demo enquiries")
    db.session.commit()
    flash(f"Demo data removed ({products} products, {enquiries} enquiries).", "success")
    return redirect(url_for("admin.dashboard"))


# --------------------------------------------------------------------------- categories
@admin_bp.get("/categories")
@admin_required
def categories():
    rows = (db.session.query(Category, func.count(Product.id))
            .outerjoin(Product, Product.category_id == Category.id)
            .group_by(Category.id).order_by(Category.name).all())
    return render_template("admin/categories.html", rows=rows)


def _category_values(category=None):
    if request.method == "POST":
        return {"name": request.form.get("name", "").strip(),
                "description": request.form.get("description", "").strip(),
                "is_active": request.form.get("is_active") == "on"}
    if category:
        return {"name": category.name, "description": category.description or "", "is_active": category.is_active}
    return {"name": "", "description": "", "is_active": True}


def _category_error(values, current_id=None):
    if not values["name"] or len(values["name"]) > 100:
        return "Enter a category name of up to 100 characters."
    clash = Category.query.filter(func.lower(Category.name) == values["name"].lower())
    if current_id:
        clash = clash.filter(Category.id != current_id)
    if clash.first():
        return "That category already exists."
    return None


@admin_bp.route("/categories/new", methods=["GET", "POST"])
@admin_required
def category_new():
    values = _category_values()
    if request.method == "POST":
        error = _category_error(values)
        if error:
            flash(error, "error")
        else:
            category = Category(name=values["name"], slug=unique_slug(Category, values["name"]),
                                description=values["description"], is_active=values["is_active"])
            db.session.add(category)
            audit("category.create", values["name"])
            db.session.commit()
            flash("Category created.", "success")
            return redirect(url_for("admin.categories"))
    return render_template("admin/category_form.html", category=None, values=values)


@admin_bp.route("/categories/<int:category_id>/edit", methods=["GET", "POST"])
@admin_required
def category_edit(category_id):
    category = db.get_or_404(Category, category_id)
    values = _category_values(category)
    if request.method == "POST":
        error = _category_error(values, category.id)
        if error:
            flash(error, "error")
        else:
            category.name = values["name"]
            category.slug = unique_slug(Category, values["name"], category.id)
            category.description = values["description"]
            category.is_active = values["is_active"]
            audit("category.update", category.name)
            db.session.commit()
            flash("Category updated.", "success")
            return redirect(url_for("admin.categories"))
    return render_template("admin/category_form.html", category=category, values=values)


@admin_bp.post("/categories/<int:category_id>/delete")
@admin_required
def category_delete(category_id):
    category = db.get_or_404(Category, category_id)
    if category.products:
        flash("Move or delete this category's products before deleting it.", "error")
    else:
        audit("category.delete", category.name)
        db.session.delete(category)
        db.session.commit()
        flash("Category deleted.", "success")
    return redirect(url_for("admin.categories"))


# --------------------------------------------------------------------------- products: list
SORTS = {
    "newest": lambda: Product.created_at.desc(),
    "updated": lambda: Product.updated_at.desc(),
    "name": lambda: func.lower(Product.name).asc(),
    "price_asc": lambda: func.coalesce(Product.price_kes, 2_000_000_000).asc(),
    "price_desc": lambda: func.coalesce(Product.price_kes, -1).desc(),
}


@admin_bp.get("/products")
@admin_required
def products():
    term = request.args.get("q", "").strip()[:100]
    category_id = request.args.get("category", type=int)
    status = request.args.get("status", "all")
    issue = request.args.get("issue", "")
    sort = request.args.get("sort", "newest")
    page = max(request.args.get("page", 1, type=int) or 1, 1)

    query = Product.query
    if term:
        like = f"%{term}%"
        query = query.filter(or_(Product.name.ilike(like), Product.description.ilike(like)))
    if category_id:
        query = query.filter(Product.category_id == category_id)
    if status == "available":
        query = query.filter(Product.is_available.is_(True))
    elif status == "unavailable":
        query = query.filter(Product.is_available.is_(False))
    elif status == "featured":
        query = query.filter(Product.is_featured.is_(True))
    if issue == "no_image":
        query = query.filter(~Product.images.any())
    elif issue == "no_price":
        query = query.filter(Product.price_kes.is_(None))
    order = SORTS.get(sort, SORTS["newest"])()
    pagination = query.order_by(order, Product.id.desc()).paginate(
        page=page, per_page=PRODUCTS_PER_PAGE, error_out=False)

    counts = {
        "all": Product.query.count(),
        "available": Product.query.filter(Product.is_available.is_(True)).count(),
        "unavailable": Product.query.filter(Product.is_available.is_(False)).count(),
        "featured": Product.query.filter(Product.is_featured.is_(True)).count(),
    }
    keep = {key: value for key, value in
            {"q": term, "category": category_id, "status": status if status != "all" else "",
             "issue": issue, "sort": sort if sort != "newest" else ""}.items() if value}
    return render_template(
        "admin/products.html", pagination=pagination, products=pagination.items,
        categories=Category.query.order_by(Category.name).all(), counts=counts,
        q=term, selected_category=category_id, status=status, issue=issue, sort=sort, keep=keep)


@admin_bp.post("/products/<int:product_id>/toggle")
@admin_required
def product_toggle(product_id):
    product = db.get_or_404(Product, product_id)
    field = request.form.get("field")
    labels = {"is_available": "availability", "is_featured": "featured status", "is_price_visible": "price visibility"}
    if field not in labels:
        abort(400)
    setattr(product, field, not getattr(product, field))
    audit("product.update", f"{product.name}: {labels[field]} set to {getattr(product, field)}")
    db.session.commit()
    flash(f"{product.name}: {labels[field]} updated.", "success")
    return back_to("admin.products")


@admin_bp.post("/products/bulk")
@admin_required
def product_bulk():
    ids = [int(value) for value in request.form.getlist("ids") if value.isdigit()]
    action = request.form.get("action", "")
    if not ids or action not in {"available", "unavailable", "feature", "unfeature", "delete"}:
        flash("Select at least one product and choose an action.", "error")
        return back_to("admin.products")
    selected = Product.query.filter(Product.id.in_(ids)).all()
    if action == "delete":
        filenames = [image.filename for product in selected for image in product.images]
        for product in selected:
            db.session.delete(product)
        audit("product.bulk_delete", f"Deleted {len(selected)} products")
        db.session.commit()
        remove_image_files(filenames)
        flash(f"Deleted {len(selected)} product(s).", "success")
    else:
        for product in selected:
            if action in {"available", "unavailable"}:
                product.is_available = action == "available"
            else:
                product.is_featured = action == "feature"
        audit("product.bulk_update", f"{action} applied to {len(selected)} products")
        db.session.commit()
        flash(f"Updated {len(selected)} product(s).", "success")
    return back_to("admin.products")


# --------------------------------------------------------------------------- products: edit
def _product_form_values(product=None):
    """Values shown in the form: what was just submitted, else the stored product, else defaults."""
    if request.method == "POST":
        return {"name": request.form.get("name", "").strip(),
                "category_id": request.form.get("category_id", type=int),
                "description": request.form.get("description", "").strip(),
                "price_kes": request.form.get("price_kes", "").strip(),
                "is_price_visible": request.form.get("is_price_visible") == "on",
                "is_available": request.form.get("is_available") == "on",
                "is_featured": request.form.get("is_featured") == "on"}
    if product:
        return {"name": product.name, "category_id": product.category_id, "description": product.description,
                "price_kes": "" if product.price_kes is None else product.price_kes,
                "is_price_visible": product.is_price_visible, "is_available": product.is_available,
                "is_featured": product.is_featured}
    return {"name": "", "category_id": request.args.get("category", type=int), "description": "",
            "price_kes": "", "is_price_visible": True, "is_available": True, "is_featured": False}


def _validate_product(values, product=None):
    """Return (errors, category, price). `errors` maps field name -> message."""
    errors = {}
    if not values["name"] or len(values["name"]) > 160:
        errors["name"] = "Enter a product name of up to 160 characters."
    category = db.session.get(Category, values["category_id"]) if values["category_id"] else None
    unchanged = product is not None and category is not None and category.id == product.category_id
    if not category or not (category.is_active or unchanged):
        errors["category_id"] = "Choose a visible category."
    price = None
    raw = str(values["price_kes"]).strip()
    if raw:
        try:
            price = int(raw)
            if price < 0 or price > 100_000_000:
                raise ValueError
        except ValueError:
            errors["price_kes"] = "Enter the price as a whole number of shillings, e.g. 8500."
    if len(values["description"]) > 5000:
        errors["description"] = "Keep the description under 5,000 characters."
    return errors, category, price


def _render_product_form(product, values, errors, categories):
    return render_template("admin/product_form.html", product=product, values=values, errors=errors,
                           categories=categories, max_images=MAX_IMAGES_PER_PRODUCT)


@admin_bp.route("/products/new", methods=["GET", "POST"])
@admin_required
def product_new():
    categories = Category.query.filter_by(is_active=True).order_by(Category.name).all()
    values = _product_form_values()
    errors = {}
    if request.method == "POST":
        errors, category, price = _validate_product(values)
        if not errors:
            product = Product(name=values["name"], slug=unique_slug(Product, values["name"]), category=category,
                              description=values["description"], price_kes=price,
                              is_price_visible=values["is_price_visible"], is_available=values["is_available"],
                              is_featured=values["is_featured"])
            db.session.add(product)
            try:
                save_product_images(request.files.getlist("images"), product)
                audit("product.create", product.name)
                db.session.commit()
            except ValueError as exc:
                db.session.rollback()
                errors["images"] = str(exc)
            else:
                flash("Product created. You can keep refining it here.", "success")
                return redirect(url_for("admin.product_edit", product_id=product.id))
        flash("Some details need attention. Check the highlighted fields.", "error")
    return _render_product_form(None, values, errors, categories)


@admin_bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def product_edit(product_id):
    product = db.get_or_404(Product, product_id)
    categories = Category.query.order_by(Category.name).all()
    values = _product_form_values(product)
    errors = {}
    if request.method == "POST":
        errors, category, price = _validate_product(values, product)
        if not errors:
            product.name = values["name"]  # the public URL (slug) stays stable on rename
            product.category = category
            product.description = values["description"]
            product.price_kes = price
            product.is_price_visible = values["is_price_visible"]
            product.is_available = values["is_available"]
            product.is_featured = values["is_featured"]
            for image in product.images:
                alt = request.form.get(f"alt_{image.id}")
                if alt is not None:
                    image.alt_text = alt.strip()[:255] or f"{product.name} product image"
            try:
                save_product_images(request.files.getlist("images"), product)
                audit("product.update", product.name)
                db.session.commit()
            except ValueError as exc:
                db.session.rollback()
                errors["images"] = str(exc)
                product = db.get_or_404(Product, product_id)
            else:
                flash("Changes saved.", "success")
                return redirect(url_for("admin.product_edit", product_id=product.id))
        flash("Some details need attention. Check the highlighted fields.", "error")
    return _render_product_form(product, values, errors, categories)


@admin_bp.post("/products/<int:product_id>/duplicate")
@admin_required
def product_duplicate(product_id):
    source = db.get_or_404(Product, product_id)
    name = f"{source.name} (copy)"[:160]
    copy = Product(name=name, slug=unique_slug(Product, name), category=source.category,
                   description=source.description, price_kes=source.price_kes,
                   is_price_visible=source.is_price_visible, is_available=False, is_featured=False)
    db.session.add(copy)
    audit("product.duplicate", f"{source.name} duplicated")
    db.session.commit()
    flash("Copy created. It is hidden from the website until you mark it available.", "success")
    return redirect(url_for("admin.product_edit", product_id=copy.id))


@admin_bp.post("/products/<int:product_id>/delete")
@admin_required
def product_delete(product_id):
    product = db.get_or_404(Product, product_id)
    filenames = [image.filename for image in product.images]
    audit("product.delete", product.name)
    db.session.delete(product)
    db.session.commit()
    remove_image_files(filenames)
    flash("Product deleted.", "success")
    return redirect(url_for("admin.products"))


def _image_for(product_id, image_id):
    product = db.get_or_404(Product, product_id)
    image = db.get_or_404(ProductImage, image_id)
    if image.product_id != product.id:
        abort(404)
    return product, image


@admin_bp.post("/products/<int:product_id>/images/<int:image_id>/main")
@admin_required
def product_image_main(product_id, image_id):
    product, image = _image_for(product_id, image_id)
    ordered = [image] + [item for item in product.images if item.id != image.id]
    for position, item in enumerate(ordered):
        item.sort_order = position
    audit("product.image_main", f"{product.name}: main image changed")
    db.session.commit()
    flash("Main image updated.", "success")
    return redirect(url_for("admin.product_edit", product_id=product.id))


@admin_bp.post("/products/<int:product_id>/images/<int:image_id>/delete")
@admin_required
def product_image_delete(product_id, image_id):
    product, image = _image_for(product_id, image_id)
    filename = image.filename
    db.session.delete(image)
    audit("product.image_delete", f"{product.name}: {filename}")
    db.session.commit()
    remove_image_files([filename])
    flash("Image removed.", "success")
    return redirect(url_for("admin.product_edit", product_id=product.id))


# --------------------------------------------------------------------------- enquiries
@admin_bp.get("/enquiries")
@admin_required
def enquiries():
    status = request.args.get("status", "all")
    query = Enquiry.query
    if status in ENQUIRY_STATUSES:
        query = query.filter_by(status=status)
    counts = {key: Enquiry.query.filter_by(status=key).count() for key in ENQUIRY_STATUSES}
    counts["all"] = sum(counts.values())
    return render_template("admin/enquiries.html", enquiries=query.order_by(Enquiry.created_at.desc()).all(),
                           selected_status=status, counts=counts)


@admin_bp.post("/enquiries/<int:enquiry_id>/status")
@admin_required
def enquiry_status(enquiry_id):
    enquiry = db.get_or_404(Enquiry, enquiry_id)
    status = request.form.get("status")
    if status not in ENQUIRY_STATUSES:
        abort(400)
    enquiry.status = status
    audit("enquiry.status", f"Enquiry #{enquiry.id} changed to {status}")
    db.session.commit()
    flash("Enquiry status updated.", "success")
    return back_to("admin.enquiries")


@admin_bp.post("/enquiries/<int:enquiry_id>/delete")
@admin_required
def enquiry_delete(enquiry_id):
    enquiry = db.get_or_404(Enquiry, enquiry_id)
    audit("enquiry.delete", f"Enquiry #{enquiry.id} from {enquiry.name}")
    db.session.delete(enquiry)
    db.session.commit()
    flash("Enquiry deleted.", "success")
    return back_to("admin.enquiries")


# --------------------------------------------------------------------------- team, activity, account
def _active_admin_count():
    return User.query.join(Role).filter(Role.name == "admin", User.is_active.is_(True)).count()


@admin_bp.get("/team")
@admin_required
def team():
    admins = User.query.join(Role).filter(Role.name == "admin").order_by(User.created_at.asc()).all()
    registration_setting = SiteSetting.query.filter_by(key="registration_enabled").first()
    registration_enabled = bool(registration_setting and registration_setting.value == "true")
    customer_count = User.query.join(Role).filter(Role.name == "customer").count()
    return render_template("admin/team.html", admins=admins,
                           registration_enabled=registration_enabled,
                           customer_count=customer_count)


@admin_bp.post("/team/registration")
@admin_required
def team_registration():
    enabled = request.form.get("enabled") == "on"
    setting = SiteSetting.query.filter_by(key="registration_enabled").first()
    if setting is None:
        setting = SiteSetting(key="registration_enabled", value="true" if enabled else "false")
        db.session.add(setting)
    else:
        setting.value = "true" if enabled else "false"
    audit("registration.enabled" if enabled else "registration.disabled", "Public customer registration enabled" if enabled else "Public customer registration disabled")
    db.session.commit()
    flash("Customer registration is now enabled." if enabled else "Customer registration is now disabled.", "success")
    return redirect(url_for("admin.team"))


@admin_bp.post("/team/new")
@admin_required
def team_new():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    if not email or len(email) > 254 or "@" not in email or User.query.filter_by(email=email).first():
        flash("Enter a valid, unused email address.", "error")
        return redirect(url_for("admin.team"))
    problem = password_problem(password)
    if problem:
        flash(problem, "error")
        return redirect(url_for("admin.team"))
    role = Role.query.filter_by(name="admin").first()
    if not role:
        role = Role(name="admin")
        db.session.add(role)
        db.session.flush()
    user = User(email=email, role=role)
    user.set_password(password)
    db.session.add(user)
    audit("admin.create", f"Created administrator {email}")
    db.session.commit()
    flash("Administrator account created.", "success")
    return redirect(url_for("admin.team"))


@admin_bp.post("/team/<int:user_id>/toggle")
@admin_required
def team_toggle(user_id):
    user = db.get_or_404(User, user_id)
    if not user.is_admin:
        abort(404)
    if user.id == current_user.id:
        flash("You cannot deactivate your own account.", "error")
        return redirect(url_for("admin.team"))
    if user.is_active and _active_admin_count() <= 1:
        flash("At least one active administrator must remain.", "error")
        return redirect(url_for("admin.team"))
    user.is_active = not user.is_active
    audit("admin.activate" if user.is_active else "admin.deactivate", user.email)
    db.session.commit()
    flash("Administrator status updated.", "success")
    return redirect(url_for("admin.team"))


@admin_bp.get("/activity")
@admin_required
def activity():
    logs = AdminAuditLog.query.order_by(AdminAuditLog.created_at.desc()).limit(200).all()
    return render_template("admin/activity.html", logs=logs)


@admin_bp.route("/account", methods=["GET", "POST"])
@admin_required
def account():
    if request.method == "POST":
        current = request.form.get("current_password", "")
        new = request.form.get("password", "")
        problem = password_problem(new, request.form.get("confirm", ""))
        if not current_user.check_password(current):
            flash("Your current password is not correct.", "error")
        elif problem:
            flash(problem, "error")
        else:
            current_user.set_password(new)
            audit("auth.password_change", "Changed own password")
            db.session.commit()
            flash("Password updated.", "success")
            return redirect(url_for("admin.account"))
    return render_template("admin/account.html")
