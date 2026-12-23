"""
DairyTrack – Authentication views.

Uses parameterised raw SQL via core.db for all user and business queries,
Django's PBKDF2 password hashing utilities (make_password / check_password),
and Django session middleware. Zero Django ORM queries are executed.
"""

from datetime import timedelta
import hashlib
import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import update_last_login
from django.contrib.auth.signals import user_logged_in
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from accounts.validators import get_password_complexity_error
from core import db as coredb

# Replace Django's default ORM-based last_login signal with raw SQL in login_view
user_logged_in.disconnect(update_last_login)


# ─────────────────────────────────────────────────────────────────────────────
# Login
# ─────────────────────────────────────────────────────────────────────────────

def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        email = (request.POST.get("email") or request.POST.get("username") or "").strip().lower()
        password = request.POST.get("password", "")
        remember = request.POST.get("remember_me") == "on"

        if not email or not password:
            return render(request, "accounts/login.html", {
                "error": "Email and password are required.",
                "email": email,
            })

        user = authenticate(request, username=email, password=password)
        if user is None:
            return render(request, "accounts/login.html", {
                "error": "Invalid email or password. Please try again.",
                "email": email,
            })

        admin = coredb.get_admin_by_auth_user(user.id)
        if admin is None or not admin["is_active"]:
            return render(request, "accounts/login.html", {
                "error": "Your account is inactive. Please contact support.",
                "email": email,
            })

        login(request, user)
        coredb.update_auth_user_last_login(user.id)
        if not remember:
            request.session.set_expiry(0)   # expires on browser close
        return redirect("dashboard")

    return render(request, "accounts/login.html")


# ─────────────────────────────────────────────────────────────────────────────
# Logout
# ─────────────────────────────────────────────────────────────────────────────

def logout_view(request):
    logout(request)
    return redirect("login")


# ─────────────────────────────────────────────────────────────────────────────
# Register
# ─────────────────────────────────────────────────────────────────────────────

def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        # Organisation fields
        org_name    = request.POST.get("org_name", "").strip()
        contact     = request.POST.get("contact_number", "").strip()
        address     = request.POST.get("address", "").strip()
        # Admin fields
        full_name   = request.POST.get("full_name", "").strip()
        email       = request.POST.get("email", "").strip().lower()
        password    = request.POST.get("password", "")
        confirm_pw  = request.POST.get("confirm_password", "")

        errors = {}
        if not org_name:
            errors["org_name"] = "Organisation name is required."
        if not contact:
            errors["contact_number"] = "Contact number is required."
        if not address:
            errors["address"] = "Address is required."
        if not full_name:
            errors["full_name"] = "Full name is required."
        if not email:
            errors["email"] = "Email address is required."
        elif len(email) > 150:
            errors["email"] = "Email address must be 150 characters or fewer."
        else:
            try:
                validate_email(email)
            except ValidationError:
                errors["email"] = "Please enter a valid email address."
            else:
                if coredb.auth_user_exists(email):
                    errors["email"] = "This email is already registered."

        pw_err = get_password_complexity_error(password)
        if pw_err:
            errors["password"] = pw_err
        elif password != confirm_pw:
            errors["confirm_password"] = "Passwords do not match."

        if errors:
            return render(request, "accounts/register.html", {
                "errors": errors,
                "form_data": request.POST,
            })

        try:
            with transaction.atomic():
                # 1. Create auth_user row via parameterised raw SQL + PBKDF2 hash
                password_hash = make_password(password)
                auth_user_id = coredb.create_auth_user(email, password_hash, full_name)
                # 2. Create cooperative row (raw SQL)
                coop_id = coredb.create_cooperative(org_name, contact, address)
                # 3. Create administrator_accounts row (raw SQL)
                coredb.create_admin_account(coop_id, auth_user_id, full_name)

        except Exception as exc:
            return render(request, "accounts/register.html", {
                "errors": {"general": f"Registration failed: {exc}"},
                "form_data": request.POST,
            })

        return render(request, "accounts/register.html", {"success": True})

    return render(request, "accounts/register.html")


# ─────────────────────────────────────────────────────────────────────────────
# Forgot & Reset Password
# ─────────────────────────────────────────────────────────────────────────────

def _hash_reset_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def forgot_password_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        error = None

        if not email:
            error = "Email address is required."
        else:
            try:
                validate_email(email)
            except ValidationError:
                error = "Please enter a valid email address."

        if error:
            return render(request, "accounts/forgot_password.html", {
                "error": error,
                "email": email,
            })

        user_row = coredb.get_auth_user_by_username(email)
        if user_row and user_row["is_active"]:
            admin = coredb.get_admin_by_auth_user(user_row["id"])
            if admin and admin["is_active"]:
                raw_token = secrets.token_urlsafe(32)
                token_hash = _hash_reset_token(raw_token)
                expires_at = timezone.now() + timedelta(minutes=30)
                coredb.create_password_reset_token(user_row["id"], token_hash, expires_at)

                reset_url = request.build_absolute_uri(
                    reverse("reset_password", args=[raw_token])
                )
                subject = "DairyTrack Password Reset Request"
                body = (
                    f"Hello {admin['full_name']},\n\n"
                    "We received a request to reset your DairyTrack administrator password.\n"
                    f"Open the link below to set a new password (valid for 30 minutes):\n\n"
                    f"{reset_url}\n\n"
                    "If you did not request this, you can safely ignore this email."
                )
                try:
                    send_mail(
                        subject,
                        body,
                        settings.DEFAULT_FROM_EMAIL,
                        [user_row["email"] or email],
                        fail_silently=False,
                    )
                except Exception as exc:
                    return render(request, "accounts/forgot_password.html", {
                        "error": f"Could not send reset email. Check SMTP settings ({exc}).",
                        "email": email,
                    })

        return render(request, "accounts/forgot_password.html", {
            "success": True,
            "email": email,
        })

    return render(request, "accounts/forgot_password.html")


def reset_password_view(request, token):
    if request.user.is_authenticated:
        return redirect("dashboard")

    token_hash = _hash_reset_token(token)
    token_row = coredb.get_valid_password_reset_token(token_hash)
    if not token_row:
        return render(request, "accounts/reset_password.html", {
            "invalid_token": True,
        })

    if request.method == "POST":
        password = request.POST.get("password", "")
        confirm_pw = request.POST.get("confirm_password", "")
        errors = {}

        pw_err = get_password_complexity_error(password)
        if pw_err:
            errors["password"] = pw_err
        elif password != confirm_pw:
            errors["confirm_password"] = "Passwords do not match."

        if errors:
            return render(request, "accounts/reset_password.html", {
                "errors": errors,
                "token": token,
            })

        password_hash = make_password(password)
        coredb.complete_password_reset(
            token_row["id"],
            token_row["auth_user_id"],
            password_hash,
        )
        return render(request, "accounts/reset_password.html", {
            "success": True,
        })

    return render(request, "accounts/reset_password.html", {
        "token": token,
    })


# ─────────────────────────────────────────────────────────────────────────────
# Administrator Handover / Transfer (in-page 6-digit OTP on My Profile)
# ─────────────────────────────────────────────────────────────────────────────

_TRANSFER_OTP_TTL_MINUTES = 10
_TRANSFER_OTP_MAX_ATTEMPTS = 5


def _hash_transfer_otp(auth_user_id: int, otp: str) -> str:
    return hashlib.sha256(f"{auth_user_id}:{otp}".encode("utf-8")).hexdigest()


def _render_profile_with_transfer(request, admin, errors=None, form_data=None):
    profile = coredb.get_administrator_profile(request.user.id)
    if not profile:
        return redirect("login")
    return render(request, "dashboard/profile.html", {
        "page_title": "My Profile",
        "active_nav": "profile",
        "admin": admin,
        "cooperative_name": admin["cooperative_name"],
        "profile": profile,
        "previous_admins": coredb.get_previous_administrators(admin["cooperative_id"]),
        "auth_user": request.user,
        "transfer_open": True,
        "transfer_errors": errors or {},
        "transfer_form_data": form_data or {},
    })


def send_admin_transfer_otp_view(request):
    if not request.user.is_authenticated:
        return redirect("login")
    if request.method != "POST":
        return redirect("profile")

    admin = coredb.get_admin_by_auth_user(request.user.id)
    if not admin or not admin["is_active"]:
        return redirect("login")

    recipient = (request.user.email or request.user.username).strip()
    otp = f"{secrets.randbelow(1_000_000):06d}"
    otp_hash = _hash_transfer_otp(request.user.id, otp)
    expires_at = timezone.now() + timedelta(minutes=_TRANSFER_OTP_TTL_MINUTES)
    coredb.create_password_reset_token(
        request.user.id, otp_hash, expires_at, purpose="admin_transfer"
    )
    request.session["transfer_otp_attempts"] = 0
    request.session["transfer_open"] = True

    subject = "DairyTrack Administrator Transfer OTP"
    body = (
        f"Hello {admin['full_name']},\n\n"
        f"Your 6-digit OTP to transfer administrator access for {admin['cooperative_name']} is:\n\n"
        f"    {otp}\n\n"
        f"This OTP expires in {_TRANSFER_OTP_TTL_MINUTES} minutes and can be used only once.\n"
        "If you did not request this, ignore this email and your account will remain active."
    )
    try:
        send_mail(
            subject,
            body,
            settings.DEFAULT_FROM_EMAIL,
            [recipient],
            fail_silently=False,
        )
    except Exception as exc:
        messages.error(request, f"Could not send OTP email. Check SMTP settings ({exc}).")
        return redirect("profile")

    messages.success(request, f"6-digit OTP sent to {recipient} (valid for {_TRANSFER_OTP_TTL_MINUTES} minutes).")
    return redirect("profile")


def complete_admin_transfer_view(request):
    if not request.user.is_authenticated:
        return redirect("login")
    if request.method != "POST":
        return redirect("profile")

    admin = coredb.get_admin_by_auth_user(request.user.id)
    if not admin or not admin["is_active"]:
        return redirect("login")

    otp = request.POST.get("otp", "").strip()
    full_name = request.POST.get("full_name", "").strip()
    email = request.POST.get("email", "").strip().lower()
    password = request.POST.get("password", "")
    confirm_pw = request.POST.get("confirm_password", "")

    errors = {}
    token_row = None
    if not otp.isdigit() or len(otp) != 6:
        errors["otp"] = "Enter the 6-digit OTP sent to your email."
    else:
        otp_hash = _hash_transfer_otp(request.user.id, otp)
        token_row = coredb.get_valid_password_reset_token(otp_hash, purpose="admin_transfer")
        if not token_row or token_row["auth_user_id"] != request.user.id:
            attempts = int(request.session.get("transfer_otp_attempts", 0)) + 1
            request.session["transfer_otp_attempts"] = attempts
            if attempts >= _TRANSFER_OTP_MAX_ATTEMPTS:
                coredb.invalidate_admin_transfer_tokens(request.user.id)
                request.session["transfer_otp_attempts"] = 0
                errors["otp"] = "Too many invalid attempts. OTP invalidated — please send a new OTP."
            else:
                remaining = _TRANSFER_OTP_MAX_ATTEMPTS - attempts
                errors["otp"] = f"Invalid or expired OTP ({remaining} attempt{'s' if remaining != 1 else ''} left)."

    if not full_name:
        errors["full_name"] = "Full name is required."
    if not email:
        errors["email"] = "Email address is required."
    elif len(email) > 150:
        errors["email"] = "Email address must be 150 characters or fewer."
    else:
        try:
            validate_email(email)
        except ValidationError:
            errors["email"] = "Please enter a valid email address."
        else:
            if coredb.auth_user_exists(email):
                errors["email"] = "This email is already registered."

    pw_err = get_password_complexity_error(password)
    if pw_err:
        errors["password"] = pw_err
    elif password != confirm_pw:
        errors["confirm_password"] = "Passwords do not match."

    if errors:
        return _render_profile_with_transfer(request, admin, errors=errors, form_data=request.POST)

    try:
        password_hash = make_password(password)
        coredb.complete_admin_transfer(
            token_row["id"],
            request.user.id,
            full_name,
            email,
            password_hash,
        )
    except ValueError as exc:
        return _render_profile_with_transfer(
            request, admin, errors={"general": str(exc)}, form_data=request.POST
        )

    logout(request)
    messages.success(
        request,
        f"Administrator transferred! Sign in with the new email ({email}) and password.",
    )
    return redirect("login")
