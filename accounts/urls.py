from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordChangeDoneView,
    PasswordChangeView,
)
from django.urls import path

from accounts.forms import EmailAuthenticationForm
from accounts.views import (
    BrevoPasswordResetView,
    account_settings,
    github_oauth_callback,
    github_oauth_start,
    github_unlink,
    register,
    resend_verification,
    verify_email,
)


app_name = "accounts"

urlpatterns = [
    path("register/", register, name="register"),
    path(
        "login/",
        LoginView.as_view(
            template_name="accounts/login.html",
            form_class=EmailAuthenticationForm,
        ),
        name="login",
    ),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("settings/", account_settings, name="settings"),
    path("verify-email/", verify_email, name="verify_email"),
    path("verify-email/resend/", resend_verification, name="resend_verification"),
    path("github/start/", github_oauth_start, name="github_start"),
    path("github/callback/", github_oauth_callback, name="github_callback"),
    path("github/link/", github_oauth_start, {"link": "1"}, name="github_link"),
    path("github/unlink/", github_unlink, name="github_unlink"),
    path(
        "password/reset/",
        BrevoPasswordResetView.as_view(template_name="accounts/password_reset.html"),
        name="password_reset",
    ),
    path(
        "password/reset/done/",
        PasswordResetDoneView.as_view(template_name="accounts/password_reset_done.html"),
        name="password_reset_done",
    ),
    path(
        "password/reset/<uidb64>/<token>/",
        PasswordResetConfirmView.as_view(
            template_name="accounts/password_reset_confirm.html",
            success_url="/accounts/password/reset/complete/",
        ),
        name="password_reset_confirm",
    ),
    path(
        "password/reset/complete/",
        PasswordResetCompleteView.as_view(template_name="accounts/password_reset_complete.html"),
        name="password_reset_complete",
    ),
    path(
        "password/",
        PasswordChangeView.as_view(
            template_name="accounts/password_change.html",
            success_url="/accounts/password/done/",
        ),
        name="password_change",
    ),
    path(
        "password/done/",
        PasswordChangeDoneView.as_view(
            template_name="accounts/password_change_done.html"
        ),
        name="password_change_done",
    ),
]
