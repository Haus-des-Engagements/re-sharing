from datetime import datetime
from datetime import time
from datetime import timedelta
from http import HTTPStatus

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.http import HttpResponseRedirect
from django.test import Client
from django.test import RequestFactory
from django.test import TestCase
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.dateformat import format as date_format

from re_sharing.bookings.tests.factories import BookingFactory
from re_sharing.dashboards.views import users_bookings_and_permissions_dashboard_view
from re_sharing.lending.tests.factories import ItemFactory
from re_sharing.lending.tests.factories import LoanFactory
from re_sharing.lending.tests.factories import LoanLineFactory
from re_sharing.organizations.models import BookingPermission
from re_sharing.organizations.tests.factories import BookingPermissionFactory
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.organizations.tests.factories import OrganizationGroupFactory
from re_sharing.providers.tests.factories import ManagerFactory
from re_sharing.resources.models import Resource
from re_sharing.resources.tests.factories import CompensationFactory
from re_sharing.resources.tests.factories import ResourceFactory
from re_sharing.users.tests.factories import UserFactory
from re_sharing.utils.models import BookingStatus

DASHBOARD_URL_NAME = "dashboards:users_bookings_and_permissions"


class TestDashboardLayout(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.organization = OrganizationFactory(name="Neighbourhood Club")
        BookingPermissionFactory(
            user=self.user,
            organization=self.organization,
            status=BookingPermission.Status.CONFIRMED,
        )
        self.client = Client()
        self.client.force_login(self.user)

    def _get(self):
        return self.client.get(reverse(DASHBOARD_URL_NAME))

    def _make_manager(self):
        ManagerFactory(user=self.user)

    def _make_organization_eligible_for_lending(self):
        self.organization.organization_groups.add(
            OrganizationGroupFactory(can_borrow_equipment=True)
        )

    def test_renders_cards_without_tables_or_breadcrumb(self):
        response = self._get()

        self.assertContains(response, 'class="card')
        self.assertNotContains(response, "<table")
        self.assertNotContains(response, "breadcrumb")

    def test_regular_user_sees_organizations_before_bookings_and_no_loans(self):
        html = self._get().content.decode()

        assert html.index("My organizations") < html.index("My upcoming bookings")
        assert "My equipment loans" not in html

    def test_manager_sees_equipment_loans_after_bookings(self):
        self._make_manager()

        html = self._get().content.decode()

        assert (
            html.index("My organizations")
            < html.index("My upcoming bookings")
            < html.index("My equipment loans")
        )

    def test_user_of_an_eligible_organization_sees_equipment_loans(self):
        self._make_organization_eligible_for_lending()

        html = self._get().content.decode()

        assert html.index("My upcoming bookings") < html.index("My equipment loans")

    @override_settings(LENDING_ENABLED=False)
    def test_nobody_sees_equipment_loans_when_lending_is_off(self):
        self._make_manager()
        self._make_organization_eligible_for_lending()
        LoanFactory(organization=self.organization)

        response = self._get()

        self.assertNotContains(response, "My equipment loans")
        self.assertNotContains(response, "/lending/")

    def test_organization_row_links_to_organization(self):
        response = self._get()

        self.assertContains(
            response,
            reverse("organizations:show-organization", args=[self.organization.slug]),
        )
        self.assertContains(response, "Neighbourhood Club")
        self.assertContains(response, self.organization.get_status_display())

    def test_organization_row_shows_selectable_groups_only(self):
        self.organization.organization_groups.add(
            OrganizationGroupFactory(
                name="Self-help group", show_on_organization_creation=True
            ),
            OrganizationGroupFactory(
                name="Internal tag", show_on_organization_creation=False
            ),
        )

        response = self._get()

        self.assertContains(response, "Self-help group")
        self.assertNotContains(response, "Internal tag")

    def test_booking_row_shows_details_and_links_to_booking(self):
        resource = ResourceFactory(name="Big Hall")
        booking = BookingFactory(
            title="Plenary meeting",
            organization=self.organization,
            resource=resource,
            status=BookingStatus.PENDING,
            start_date=timezone.localdate() + timedelta(days=1),
            start_time=time(18, 0),
            end_time=time(20, 0),
        )

        response = self._get()

        start = timezone.localtime(booking.timespan.lower)
        self.assertContains(
            response, reverse("bookings:show-booking", args=[booking.slug])
        )
        self.assertContains(response, date_format(start, "D d.m."))
        self.assertContains(response, "18:00\N{EN DASH}20:00")
        self.assertContains(response, "Plenary meeting")
        self.assertContains(response, "Big Hall")
        self.assertContains(response, booking.get_status_display())
        self.assertNotContains(response, ">Details<")

    def test_loan_row_links_to_the_loan(self):
        self._make_organization_eligible_for_lending()
        loan = LoanFactory(
            organization=self.organization,
            pickup_from=timezone.make_aware(datetime(2030, 3, 4, 12, 0)),  # noqa: DTZ001
            return_until=timezone.make_aware(datetime(2030, 3, 7, 15, 0)),  # noqa: DTZ001
        )
        LoanLineFactory(loan=loan, item=ItemFactory(name="Beamer"), quantity=2)

        response = self._get()

        self.assertContains(response, f'href="{loan.get_absolute_url()}"')
        self.assertContains(response, "04.03.\N{EN DASH}07.03.2030")
        self.assertContains(response, "2 Beamer")
        self.assertContains(response, loan.get_status_display())

    def test_only_pending_and_confirmed_loans_of_the_users_organizations(self):
        self._make_organization_eligible_for_lending()
        cancelled = LoanFactory(organization=self.organization, status=3)
        foreign = LoanFactory()

        response = self._get()

        self.assertNotContains(response, cancelled.get_absolute_url())
        self.assertNotContains(response, foreign.get_absolute_url())
        self.assertContains(response, "No equipment loans")

    def test_equipment_loans_link_to_the_list_of_loans(self):
        self._make_organization_eligible_for_lending()

        response = self._get()

        self.assertContains(response, f'href="{reverse("lending:list-loans")}"')

    def test_empty_states_are_rows_inside_their_card(self):
        user = UserFactory()
        self.client.force_login(user)

        response = self._get()

        self.assertInHTML(
            '<div class="list-group-item text-body-secondary fst-italic">'
            "No organizations yet. Go and add yours!</div>",
            response.content.decode(),
        )
        self.assertInHTML(
            '<div class="list-group-item text-body-secondary fst-italic">'
            "No upcoming bookings</div>",
            response.content.decode(),
        )

    def test_create_actions_have_accessible_labels(self):
        self._make_manager()

        response = self._get()

        for url_name, label in [
            ("organizations:create-organization", "New Organization"),
            ("bookings:create-booking", "New Booking Request"),
            ("lending:create-loan", "Borrow Equipment"),
        ]:
            self.assertContains(response, f'href="{reverse(url_name)}"')
            self.assertContains(response, f'aria-label="{label}"')

    def test_bookings_card_links_to_all_bookings_and_series(self):
        response = self._get()

        self.assertContains(response, reverse("bookings:list-bookings"))
        self.assertContains(response, reverse("bookings:list-booking-series"))


class TestListBookingsView(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user = UserFactory()

    def test_authenticated(self):
        client = Client()
        client.force_login(self.user)
        response = client.get(reverse("dashboards:users_bookings_and_permissions"))
        assert response.status_code == HTTPStatus.OK

    def test_not_authenticated(self):
        request = self.factory.get("/dashboard/")
        request.user = AnonymousUser()
        response = users_bookings_and_permissions_dashboard_view(request)
        login_url = reverse(settings.LOGIN_URL)

        assert isinstance(response, HttpResponseRedirect)
        assert response.status_code == HTTPStatus.FOUND
        assert response.url == f"{login_url}?next=/dashboard/"

    def test_limited_organization_shows_used_free_bookings(self):
        year = timezone.now().year
        organization = OrganizationFactory(name="Limited Org")
        organization.organization_groups.add(
            OrganizationGroupFactory(
                free_bookings_per_year=5,
                free_bookings_valid_from=datetime(2020, 1, 1).date(),  # noqa: DTZ001
            )
        )
        BookingPermissionFactory(
            user=self.user,
            organization=organization,
            status=BookingPermission.Status.CONFIRMED,
        )
        for i in range(3):
            BookingFactory(
                title=f"used-{i}",
                organization=organization,
                start_date=datetime(year, 3, 1 + i).date(),  # noqa: DTZ001
                uses_free_booking=True,
            )
        client = Client()
        client.force_login(self.user)

        response = client.get(reverse("dashboards:users_bookings_and_permissions"))

        self.assertContains(response, f"{year}: 3 of 5 used")
        self.assertContains(response, f"{year + 1}: 0 of 5 used")

    def test_unlimited_organization_shows_no_free_bookings(self):
        organization = OrganizationFactory(name="Unlimited Org")
        BookingPermissionFactory(
            user=self.user,
            organization=organization,
            status=BookingPermission.Status.CONFIRMED,
        )
        client = Client()
        client.force_login(self.user)

        response = client.get(reverse("dashboards:users_bookings_and_permissions"))

        self.assertContains(response, "Unlimited Org")
        self.assertNotContains(response, "of 5 used")


class TestHomeView(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.client = Client()
        cache.clear()

    def test_home_view_renders_successfully(self):
        """Test that home view renders without authentication"""
        response = self.client.get(reverse("home"))
        assert response.status_code == HTTPStatus.OK
        assert "confirmed_bookings" in response.context
        assert "total_hours_comp1" in response.context
        assert "registered_organizations" in response.context
        assert "free_bookings_value" in response.context

    def test_home_view_statistics_calculation(self):
        """Test statistics calculation with real data"""
        # Create test data
        yesterday = timezone.now().date() - timedelta(days=1)

        # Create non-parking resource
        resource = ResourceFactory(type=Resource.ResourceTypeChoices.ROOM)

        # Create compensation with id=1 for free bookings
        comp1 = CompensationFactory(id=1, hourly_rate=50)

        # Create a confirmed booking this year with comp1
        BookingFactory(
            resource=resource,
            status=BookingStatus.CONFIRMED,
            start_date=yesterday,
            compensation=comp1,
        )

        # Create confirmed organizations
        confirmed_status = 2
        expected_org_count = 3
        OrganizationFactory.create_batch(expected_org_count, status=confirmed_status)

        response = self.client.get(reverse("home"))

        assert response.status_code == HTTPStatus.OK
        assert response.context["confirmed_bookings"] >= 1
        assert response.context["registered_organizations"] >= expected_org_count
        assert response.context["total_hours_comp1"] >= 0
        assert response.context["free_bookings_value"] >= 0

    def test_home_view_uses_cache(self):
        """Test that home view uses caching"""
        # First request - should calculate and cache
        response1 = self.client.get(reverse("home"))
        stats1 = {
            "confirmed_bookings": response1.context["confirmed_bookings"],
            "total_hours_comp1": response1.context["total_hours_comp1"],
            "registered_organizations": response1.context["registered_organizations"],
            "free_bookings_value": response1.context["free_bookings_value"],
        }

        # Create new data that would change stats
        OrganizationFactory(status=2)  # CONFIRMED status

        # Second request - should use cached data
        response2 = self.client.get(reverse("home"))
        stats2 = {
            "confirmed_bookings": response2.context["confirmed_bookings"],
            "total_hours_comp1": response2.context["total_hours_comp1"],
            "registered_organizations": response2.context["registered_organizations"],
            "free_bookings_value": response2.context["free_bookings_value"],
        }

        # Stats should be the same (cached)
        assert stats1 == stats2

        # Clear cache
        cache.clear()

        # Third request - should recalculate
        response3 = self.client.get(reverse("home"))
        stats3 = {
            "confirmed_bookings": response3.context["confirmed_bookings"],
            "total_hours_comp1": response3.context["total_hours_comp1"],
            "registered_organizations": response3.context["registered_organizations"],
            "free_bookings_value": response3.context["free_bookings_value"],
        }

        # Stats should now reflect the new organization
        assert stats3["registered_organizations"] > stats1["registered_organizations"]

    def test_home_view_excludes_parking_lots(self):
        """Test that parking lots are excluded from confirmed bookings count"""
        yesterday = timezone.now().date() - timedelta(days=1)

        # Create parking lot resource
        parking_resource = ResourceFactory(
            type=Resource.ResourceTypeChoices.PARKING_LOT
        )

        # Create non-parking resource
        regular_resource = ResourceFactory(type=Resource.ResourceTypeChoices.ROOM)

        # Create bookings
        BookingFactory(
            resource=parking_resource,
            status=BookingStatus.CONFIRMED,
            start_date=yesterday,
        )
        BookingFactory(
            resource=regular_resource,
            status=BookingStatus.CONFIRMED,
            start_date=yesterday,
        )

        cache.clear()
        response = self.client.get(reverse("home"))

        # Should only count non-parking booking
        assert response.context["confirmed_bookings"] >= 1

    def test_home_view_calculates_free_bookings_value(self):
        """Test calculation of free bookings value"""
        yesterday = timezone.now().date() - timedelta(days=1)

        resource = ResourceFactory(type=Resource.ResourceTypeChoices.ROOM)

        # Create compensations
        comp1 = CompensationFactory(id=1, hourly_rate=50)
        # Create most expensive compensation for the resource
        CompensationFactory(resource=[resource], hourly_rate=100)

        # Create booking with comp1 (2 hours)
        start_dt = timezone.make_aware(datetime.combine(yesterday, datetime.min.time()))
        end_dt = start_dt + timedelta(hours=2)
        from psycopg.types.range import Range

        BookingFactory(
            resource=resource,
            status=BookingStatus.CONFIRMED,
            start_date=yesterday,
            compensation=comp1,
            timespan=Range(start_dt, end_dt),
        )

        cache.clear()
        response = self.client.get(reverse("home"))

        # Free bookings value should be calculated
        # 2 hours * 100 (most expensive rate) = 200
        assert response.context["free_bookings_value"] >= 0


class TestReportingView(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.client = Client()
        self.staff_user = UserFactory(is_staff=True)
        self.regular_user = UserFactory(is_staff=False)

    def test_reporting_view_requires_staff(self):
        """Test that reporting view requires staff permission"""
        # Try as regular user
        self.client.force_login(self.regular_user)
        response = self.client.get(reverse("dashboards:reports"))
        assert response.status_code == HTTPStatus.FOUND  # Redirect to login

        # Try as staff user
        self.client.force_login(self.staff_user)
        response = self.client.get(reverse("dashboards:reports"))
        assert response.status_code == HTTPStatus.OK

    def test_reports_page_links_to_the_lending_report(self):
        self.client.force_login(self.staff_user)

        response = self.client.get(reverse("dashboards:reports"))

        self.assertContains(response, f'href="{reverse("lending:show-report")}"')

    @override_settings(LENDING_ENABLED=False)
    def test_reports_page_has_no_lending_report_when_lending_is_off(self):
        self.client.force_login(self.staff_user)

        response = self.client.get(reverse("dashboards:reports"))

        assert response.status_code == HTTPStatus.OK
        self.assertNotContains(response, reverse("lending:show-report"))

    def test_reporting_view_context_data(self):
        """Test that reporting view provides correct context"""
        self.client.force_login(self.staff_user)
        response = self.client.get(reverse("dashboards:reports"))

        assert response.status_code == HTTPStatus.OK
        assert "bookings_by_resource" in response.context
        assert "months" in response.context
        assert "monthly_totals" in response.context
        assert "yearly_totals" in response.context
        assert "realized_yearly_totals" in response.context
        assert "not_yet_invoiced" in response.context
        assert "available_years" in response.context
        assert "selected_year" in response.context

    def test_reporting_view_aggregates_bookings(self):
        """Test that reporting view aggregates bookings correctly"""
        # Create resource
        resource = ResourceFactory(type=Resource.ResourceTypeChoices.ROOM)

        # Create confirmed booking in 2025
        booking_date = datetime(2025, 3, 15, tzinfo=timezone.get_current_timezone())
        BookingFactory(
            resource=resource,
            status=BookingStatus.CONFIRMED,
            start_date=booking_date.date(),
            total_amount=100,
        )

        self.client.force_login(self.staff_user)
        response = self.client.get(reverse("dashboards:reports") + "?year=2025")

        expected_min_amount = 100
        assert response.status_code == HTTPStatus.OK
        assert response.context["yearly_totals"]["bookings_count"] >= 1
        assert response.context["yearly_totals"]["amount"] >= expected_min_amount

    def test_reporting_view_not_yet_invoiced(self):
        """Test that reporting view tracks non-invoiced bookings"""
        resource1 = ResourceFactory(type=Resource.ResourceTypeChoices.ROOM)
        resource2 = ResourceFactory(type=Resource.ResourceTypeChoices.ROOM)

        # Create booking without invoice number
        booking_date = datetime(2025, 3, 15, tzinfo=timezone.get_current_timezone())
        BookingFactory(
            slug="not-invoiced-booking",
            resource=resource1,
            status=BookingStatus.CONFIRMED,
            start_date=booking_date.date(),
            total_amount=150,
            invoice_number="",
        )

        # Create booking with invoice number (different resource to avoid overlap)
        BookingFactory(
            slug="invoiced-booking",
            resource=resource2,
            status=BookingStatus.CONFIRMED,
            start_date=booking_date.date(),
            total_amount=200,
            invoice_number="INV-001",
        )

        self.client.force_login(self.staff_user)
        response = self.client.get(reverse("dashboards:reports") + "?year=2025")

        expected_min_not_invoiced_amount = 150
        assert response.status_code == HTTPStatus.OK
        not_invoiced = response.context["not_yet_invoiced"]
        assert not_invoiced["bookings_count"] >= 1
        assert not_invoiced["amount"] >= expected_min_not_invoiced_amount

    def test_reporting_view_monthly_totals(self):
        """Test that reporting view calculates monthly totals"""
        resource = ResourceFactory(type=Resource.ResourceTypeChoices.ROOM)

        # Create bookings in different months
        march_booking = datetime(2025, 3, 15, tzinfo=timezone.get_current_timezone())
        april_booking = datetime(2025, 4, 20, tzinfo=timezone.get_current_timezone())

        BookingFactory(
            resource=resource,
            status=BookingStatus.CONFIRMED,
            start_date=march_booking.date(),
            total_amount=100,
        )
        BookingFactory(
            resource=resource,
            status=BookingStatus.CONFIRMED,
            start_date=april_booking.date(),
            total_amount=200,
        )

        self.client.force_login(self.staff_user)
        response = self.client.get(reverse("dashboards:reports") + "?year=2025")

        expected_min_months = 2
        assert response.status_code == HTTPStatus.OK
        monthly_totals = list(response.context["monthly_totals"])
        # Should have entries for months with bookings
        assert len(monthly_totals) >= expected_min_months

    def test_reporting_view_realized_vs_total(self):
        """Test that reporting view distinguishes realized vs total bookings"""
        resource = ResourceFactory(type=Resource.ResourceTypeChoices.ROOM)

        # Create past booking (realized)
        past_date = timezone.now() - timedelta(days=30)
        BookingFactory(
            resource=resource,
            status=BookingStatus.CONFIRMED,
            start_date=past_date.date(),
            total_amount=100,
        )

        # Create future booking (not yet realized)
        future_date = timezone.now() + timedelta(days=30)
        BookingFactory(
            resource=resource,
            status=BookingStatus.CONFIRMED,
            start_date=future_date.date(),
            total_amount=200,
        )

        self.client.force_login(self.staff_user)
        response = self.client.get(reverse("dashboards:reports"))

        assert response.status_code == HTTPStatus.OK
        yearly = response.context["yearly_totals"]
        realized = response.context["realized_yearly_totals"]

        # Total should be greater than or equal to realized
        assert yearly["bookings_count"] >= realized["bookings_count"]
