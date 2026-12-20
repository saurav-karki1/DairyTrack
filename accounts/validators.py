"""
DairyTrack – Custom authentication and password validators.
"""

import re
from django.core.exceptions import ValidationError


def get_password_complexity_error(password: str):
    """Return a user-facing error message if password fails complexity rules, else None."""
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Z]", password):
        return "Password must contain at least one uppercase letter (A-Z)."
    if not re.search(r"[a-z]", password):
        return "Password must contain at least one lowercase letter (a-z)."
    if not re.search(r"[0-9]", password):
        return "Password must contain at least one number (0-9)."
    if not re.search(r"[^A-Za-z0-9]", password):
        return "Password must contain at least one special character (e.g. @, #, $, !, _)."
    return None


class PasswordComplexityValidator:
    """Django AUTH_PASSWORD_VALIDATORS plugin enforcing uppercase, lowercase, digit, and symbol."""

    def validate(self, password, user=None):
        err = get_password_complexity_error(password)
        if err:
            raise ValidationError(err, code="password_complexity")

    def get_help_text(self):
        return (
            "Your password must be at least 8 characters long and include at least "
            "one uppercase letter, one lowercase letter, one number, and one special character."
        )

