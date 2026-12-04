from django.urls import path
from .views import (
    RegisterView,
    LoginView,
    LogoutView,
    UserProfileView,
    ResidentNotificationPreferenceView,
    ChangePasswordView,
    VerifyTokenView,
    PasswordResetRequestView,
    PasswordResetValidateTokenView,
    PasswordResetConfirmView,
    TenantInvitationValidateView,
    TenantInvitationAcceptView,
    OrganizationInvitationValidateView,
    OrganizationInvitationAcceptView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", UserProfileView.as_view(), name="auth-me"),
    path(
        "notification-preferences/",
        ResidentNotificationPreferenceView.as_view(),
        name="auth-notification-preferences",
    ),
    path("change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    path("token/verify/", VerifyTokenView.as_view(), name="auth-token-verify"),
    path("password-reset/", PasswordResetRequestView.as_view(), name="auth-password-reset"),
    path(
        "password-reset/validate-token/",
        PasswordResetValidateTokenView.as_view(),
        name="auth-password-reset-validate",
    ),
    path(
        "password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="auth-password-reset-confirm",
    ),
    path(
        "tenant-invitation/validate/",
        TenantInvitationValidateView.as_view(),
        name="auth-tenant-invitation-validate",
    ),
    path(
        "tenant-invitation/accept/",
        TenantInvitationAcceptView.as_view(),
        name="auth-tenant-invitation-accept",
    ),
    path(
        "organization-invitation/validate/",
        OrganizationInvitationValidateView.as_view(),
        name="auth-organization-invitation-validate",
    ),
    path(
        "organization-invitation/accept/",
        OrganizationInvitationAcceptView.as_view(),
        name="auth-organization-invitation-accept",
    ),
]

