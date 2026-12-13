import click
from flask.cli import with_appcontext

from app.extensions import db
from app.models import Category, Role, User


def _admin_role():
    role = Role.query.filter_by(name="admin").first()
    if not role:
        role = Role(name="admin")
        db.session.add(role)
        db.session.flush()
    return role


def register_commands(app):
    @app.cli.command("create-admin")
    @click.option("--email", prompt="Administrator email", help="Sign-in email address.")
    @click.option("--password", prompt="Password (minimum 12 characters)", hide_input=True,
                  confirmation_prompt=True, help="Sign-in password (12+ characters).")
    @with_appcontext
    def create_admin(email, password):
        """Create an administrator account."""
        email = email.strip().lower()
        if User.query.filter_by(email=email).first():
            raise click.ClickException("An account with that email already exists.")
        try:
            user = User(email=email, role=_admin_role())
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
        except ValueError as exc:
            db.session.rollback()
            raise click.ClickException(str(exc))
        click.echo("Administrator account created.")

    @app.cli.command("reset-admin-password")
    @click.option("--email", prompt="Administrator email")
    @click.option("--password", prompt="New password (minimum 12 characters)", hide_input=True,
                  confirmation_prompt=True)
    @with_appcontext
    def reset_admin_password(email, password):
        """Set a new password from the server (use when email reset is not configured)."""
        user = User.query.filter_by(email=email.strip().lower()).first()
        if not user or not user.is_admin:
            raise click.ClickException("No administrator with that email.")
        try:
            user.set_password(password)
            user.is_active = True
            db.session.commit()
        except ValueError as exc:
            db.session.rollback()
            raise click.ClickException(str(exc))
        click.echo("Password updated. You can sign in now.")

    @app.cli.command("seed-categories")
    @with_appcontext
    def seed_categories():
        """Create the initial AutoLuxe catalogue categories if missing."""
        from app.seed_data import CATEGORIES
        from app.utils import unique_slug
        created = 0
        for name, description in CATEGORIES:
            if not Category.query.filter_by(name=name).first():
                db.session.add(Category(name=name, slug=unique_slug(Category, name), description=description))
                created += 1
        db.session.commit()
        click.echo(f"Created {created} categories; {len(CATEGORIES) - created} already existed.")

    @app.cli.command("seed-demo")
    @click.option("--no-enquiries", is_flag=True, help="Skip the sample customer enquiries.")
    @click.option("--reset", is_flag=True, help="Remove existing demo data first, then re-create it.")
    @with_appcontext
    def seed_demo_command(no_enquiries, reset):
        """Fill the catalogue with demo products, photos and sample enquiries."""
        from app.seed import remove_demo_data, seed_demo
        if reset:
            products, enquiries = remove_demo_data()
            click.echo(f"Removed {products} demo products and {enquiries} demo enquiries.")
        stats = seed_demo(with_enquiries=not no_enquiries)
        click.echo(f"Added {stats['products']} products ({stats['images']} images), "
                   f"{stats['categories']} new categories, {stats['enquiries']} enquiries; "
                   f"{stats['skipped']} products already existed.")

    @app.cli.command("remove-demo")
    @with_appcontext
    def remove_demo_command():
        """Delete only the demo products, their images and the sample enquiries."""
        from app.seed import remove_demo_data
        products, enquiries = remove_demo_data()
        click.echo(f"Removed {products} demo products and {enquiries} demo enquiries.")
