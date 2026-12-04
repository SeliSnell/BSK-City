from apps.accounts.models import ResidentNotificationPreference

from .models import Notification, NotificationCategory


def create_notification(
    *,
    organization,
    user,
    category,
    title,
    message,
    action_url="",
    dedupe_key=None,
):
    if category not in NotificationCategory.values:
        raise ValueError(f"Unsupported notification category: {category}")

    preferences = ResidentNotificationPreference.objects.filter(user=user).values(
        category
    ).first()
    if preferences is not None and not preferences[category]:
        return None

    values = {
        "category": category,
        "title": title,
        "message": message,
        "action_url": action_url,
    }
    if dedupe_key:
        notification, _ = Notification.objects.get_or_create(
            organization=organization,
            user=user,
            dedupe_key=dedupe_key,
            defaults=values,
        )
        return notification

    return Notification.objects.create(
        organization=organization,
        user=user,
        **values,
    )
