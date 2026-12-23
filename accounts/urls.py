from django.urls import path
from . import views

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("register/", views.register_view, name="register"),
    path("forgot-password/", views.forgot_password_view, name="forgot_password"),
    path("reset-password/<str:token>/", views.reset_password_view, name="reset_password"),
    path("profile/transfer-otp/", views.send_admin_transfer_otp_view, name="send_admin_transfer_otp"),
    path("profile/transfer-admin/", views.complete_admin_transfer_view, name="complete_admin_transfer"),
]
