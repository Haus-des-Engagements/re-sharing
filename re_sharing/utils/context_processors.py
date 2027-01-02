from django.conf import settings


def analytics(request):
    """Expose the address of the Plausible script; empty means no analytics."""
    return {"plausible_script_url": settings.PLAUSIBLE_SCRIPT_URL}
