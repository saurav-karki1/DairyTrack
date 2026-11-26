"""
Frontend-only authentication views for DairyTrack.

NOTE: Backend authentication, session handling, password hashing, and MySQL
persistence are intentionally NOT implemented in this stage and will be added
in a later backend stage.
"""

from django.shortcuts import render


def login_view(request):
    """Render the cooperative administrator login page (frontend UI only)."""
    return render(request, 'accounts/login.html')


def register_view(request):
    """Render the cooperative registration page (frontend UI only)."""
    return render(request, 'accounts/register.html')

