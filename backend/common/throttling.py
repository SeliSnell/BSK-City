from rest_framework.throttling import SimpleRateThrottle


class AuthRateThrottle(SimpleRateThrottle):
    """
    Rate throttle specifically for authentication endpoints
    (login, registration, password reset) to prevent credential stuffing
    and brute-force attacks.
    """
    scope = "auth"

    def get_cache_key(self, request, view):
        # Identify requester by IP address
        ident = self.get_ident(request)
        return self.cache_format % {
            "scope": self.scope,
            "ident": ident,
        }

