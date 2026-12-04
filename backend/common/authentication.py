from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.authtoken.models import Token
from apps.accounts.models import PortalSessionToken


def get_token_lifetime():
    """Retrieve configured token lifetime, defaulting to 30 days."""
    days = getattr(settings, "TOKEN_EXPIRE_DAYS", 30)
    hours = getattr(settings, "TOKEN_EXPIRE_HOURS", None)
    if hours is not None:
        return timedelta(hours=hours)
    return timedelta(days=days)


def is_token_expired(token):
    """Check if an authentication token has exceeded its lifetime."""
    time_elapsed = timezone.now() - token.created
    return time_elapsed > get_token_lifetime()


def get_token_remaining_seconds(token):
    """Return remaining seconds before token expires, or 0 if expired."""
    lifetime = get_token_lifetime()
    time_elapsed = timezone.now() - token.created
    remaining = (lifetime - time_elapsed).total_seconds()
    return max(0, int(remaining))


class ExpiringTokenAuthentication(BaseAuthentication):
    """
    Extends standard DRF TokenAuthentication with an automatic expiration window.
    Tokens older than settings.TOKEN_EXPIRE_DAYS (default 30 days) are rejected
    and automatically cleaned up.
    """

    keyword = "Token"

    def authenticate(self, request):
        authorization = get_authorization_header(request).split()
        if not authorization or authorization[0].lower() != self.keyword.lower().encode():
            return None
        if len(authorization) != 2:
            raise AuthenticationFailed("Invalid token header.")

        try:
            key = authorization[1].decode("ascii")
        except UnicodeError as error:
            raise AuthenticationFailed("Invalid token header.") from error

        token = PortalSessionToken.objects.select_related("user").filter(key=key).first()
        if token is None:
            token = Token.objects.select_related("user").filter(key=key).first()
        if token is None:
            raise AuthenticationFailed("Invalid token.")

        user = token.user

        if not user.is_active:
            raise AuthenticationFailed("User account is inactive or disabled.")

        if is_token_expired(token):
            token.delete()
            raise AuthenticationFailed("Authentication token has expired. Please log in again.")

        return user, token

    def authenticate_header(self, request):
        return self.keyword

