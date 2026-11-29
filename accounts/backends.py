"""
DairyTrack – Raw SQL Authentication Backend.

Authenticates and loads users from `auth_user` via parameterised raw SQL
in `core.db` (zero Django ORM queries), while preserving Django's secure
password verification (`check_password`) and session-based `@login_required`.
"""

from django.contrib.auth.backends import BaseBackend
from django.contrib.auth.hashers import check_password
from django.contrib.auth.models import User

from core import db as coredb


def _row_to_user(row):
    """Build an in-memory Django User object from a raw SQL auth_user dict."""
    if not row:
        return None
    return User(
        id=row["id"],
        password=row["password"],
        last_login=row["last_login"],
        is_superuser=bool(row["is_superuser"]),
        username=row["username"],
        first_name=row["first_name"],
        last_name=row["last_name"],
        email=row["email"],
        is_staff=bool(row["is_staff"]),
        is_active=bool(row["is_active"]),
        date_joined=row["date_joined"],
    )


class RawSQLAuthBackend(BaseBackend):
    """Authenticate against auth_user using parameterised raw SQL."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None
        row = coredb.get_auth_user_by_username(username)
        if not row:
            return None
        if not row["is_active"]:
            return None
        if not check_password(password, row["password"]):
            return None
        return _row_to_user(row)

    def get_user(self, user_id):
        row = coredb.get_auth_user_by_id(user_id)
        if not row or not row["is_active"]:
            return None
        return _row_to_user(row)

