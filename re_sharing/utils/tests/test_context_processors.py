from django.test import TestCase
from django.test import override_settings
from django.urls import reverse


class PlausibleScriptTest(TestCase):
    @override_settings(PLAUSIBLE_SCRIPT_URL="https://analytics.example.com/js/pa-1.js")
    def test_script_is_included_when_url_is_set(self):
        response = self.client.get(reverse("account_login"))

        self.assertContains(
            response,
            '<script async src="https://analytics.example.com/js/pa-1.js"></script>',
            html=True,
        )
        self.assertContains(response, "plausible.init()")

    @override_settings(PLAUSIBLE_SCRIPT_URL="")
    def test_script_is_left_out_when_url_is_not_set(self):
        response = self.client.get(reverse("account_login"))

        self.assertNotContains(response, "plausible")
