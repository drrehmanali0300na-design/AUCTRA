from auctions.models import Category


def site_context(request):
    unread = 0
    if request.user.is_authenticated:
        unread = request.user.notifications.filter(is_read=False).count()
    return {
        "nav_categories": Category.objects.filter(is_active=True)[:8],
        "unread_notifications": unread,
    }
