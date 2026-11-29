"""
DairyTrack – Authentication views.

Uses parameterised raw SQL via core.db for all user and business queries,
Django's PBKDF2 password hashing utilities (make_password / check_password),
and Django session middleware. Zero Django ORM queries are executed.
"""

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import update_last_login
from django.contrib.auth.signals import user_logged_in
from django.db import transaction
from django.shortcuts import redirect, render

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
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        remember  = request.POST.get("remember_me") == "on"

        user = authenticate(request, username=username, password=password)
        if user is None:
            return render(request, "accounts/login.html", {
                "error": "Invalid username or password. Please try again.",
                "username": username,
            })

        admin = coredb.get_admin_by_auth_user(user.id)
        if admin is None or not admin["is_active"]:
            return render(request, "accounts/login.html", {
                "error": "Your account is inactive. Please contact support.",
                "username": username,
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
        username    = request.POST.get("username", "").strip()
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
        if not username:
            errors["username"] = "Username is required."
        elif coredb.auth_user_exists(username):
            errors["username"] = "This username is already taken."
        if len(password) < 8:
            errors["password"] = "Password must be at least 8 characters."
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
                auth_user_id = coredb.create_auth_user(username, password_hash, full_name)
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
