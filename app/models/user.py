from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db, login_manager

class Role(db.Model):
    __tablename__ = "roles"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), unique=True, nullable=False)
    users = db.relationship("User", back_populates="role")

class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    role = db.relationship("Role", back_populates="users")

    @property
    def is_admin(self):
        return bool(self.role and self.role.name == "admin")

    @property
    def is_customer(self):
        return bool(self.role and self.role.name == "customer")

    def set_password(self, password):
        if not isinstance(password, str):
            raise ValueError("Password must be text.")
        if len(password) > 256:
            raise ValueError("Password must contain no more than 256 characters.")
        if len(password) < 8:
            raise ValueError("Password must contain at least 8 characters.")
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return isinstance(password, str) and check_password_hash(self.password_hash, password)

@login_manager.user_loader
def load_user(user_id):
    try:
        user = db.session.get(User, int(user_id))
        # Inactive accounts must lose access on their next request, including
        # sessions created before an administrator disabled the account.
        return user if user is not None and user.is_active else None
    except (TypeError, ValueError):
        return None
