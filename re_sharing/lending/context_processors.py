from django.conf import settings


def lending(request):
    """Tell templates whether lending is switched on."""
    return {"lending_enabled": settings.LENDING_ENABLED}
