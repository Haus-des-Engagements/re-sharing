from functools import wraps

from django.conf import settings
from django.http import Http404
from django.http import HttpRequest


def lending_enabled_required(view_func):
    """Answer "not found" when lending is switched off for this deployment."""

    @wraps(view_func)
    def _wrapped_view(request: HttpRequest, *args, **kwargs):
        if not settings.LENDING_ENABLED:
            raise Http404
        return view_func(request, *args, **kwargs)

    return _wrapped_view
