from functools import partial

from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", partial(views.auth_view, mode="login"), name="login"),
    path("register/", partial(views.auth_view, mode="register"), name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("google/", views.google_auth, name="google"),
    path("password-reset/", auth_views.PasswordResetView.as_view(success_url=reverse_lazy("accounts:password_reset_done"), email_template_name="registration/password_reset_email.html", subject_template_name="registration/password_reset_subject.txt"), name="password_reset"),
    path("password-reset/sent/", auth_views.PasswordResetDoneView.as_view(), name="password_reset_done"),
    path("reset/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(success_url=reverse_lazy("accounts:password_reset_complete")), name="password_reset_confirm"),
    path("reset/done/", auth_views.PasswordResetCompleteView.as_view(), name="password_reset_complete"),
]
