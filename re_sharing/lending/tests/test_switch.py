import pytest
from django.http import Http404
from django.http import HttpResponse
from django.test import RequestFactory
from django.test import SimpleTestCase
from django.test import override_settings

from re_sharing.lending.context_processors import lending
from re_sharing.lending.decorators import lending_enabled_required


@lending_enabled_required
def _view(request):
    return HttpResponse("ok")


class TestLendingEnabledRequired(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().get("/")

    @override_settings(LENDING_ENABLED=True)
    def test_passes_when_lending_is_on(self):
        assert _view(self.request).content == b"ok"

    @override_settings(LENDING_ENABLED=False)
    def test_not_found_when_lending_is_off(self):
        with pytest.raises(Http404):
            _view(self.request)


class TestLendingContextProcessor(SimpleTestCase):
    @override_settings(LENDING_ENABLED=True)
    def test_on(self):
        assert lending(RequestFactory().get("/")) == {"lending_enabled": True}

    @override_settings(LENDING_ENABLED=False)
    def test_off(self):
        assert lending(RequestFactory().get("/")) == {"lending_enabled": False}
