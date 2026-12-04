from django.conf import settings
from django.core import signing


ORGANIZATION_INVITATION_SALT = "bsk-city.organization-invitation"


def create_organization_invitation_token(user, membership):
    return signing.dumps(
        {
            "user_id": str(user.pk),
            "membership_id": str(membership.pk),
            "revision": membership.updated_at.isoformat(),
        },
        salt=ORGANIZATION_INVITATION_SALT,
    )


def is_organization_invitation_token_valid(token, user, membership):
    try:
        payload = signing.loads(
            token,
            salt=ORGANIZATION_INVITATION_SALT,
            max_age=getattr(settings, "ORGANIZATION_INVITATION_TIMEOUT", 60 * 60 * 24 * 3),
        )
    except signing.BadSignature:
        return False

    return payload == {
        "user_id": str(user.pk),
        "membership_id": str(membership.pk),
        "revision": membership.updated_at.isoformat(),
    }
