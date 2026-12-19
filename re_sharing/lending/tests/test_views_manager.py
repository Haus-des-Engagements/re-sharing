from datetime import datetime
from datetime import time
from datetime import timedelta
from decimal import Decimal
from http import HTTPStatus

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape

from re_sharing.lending.models import Item
from re_sharing.lending.models import ItemImage
from re_sharing.lending.models import Loan
from re_sharing.lending.models import LoanComment
from re_sharing.lending.tests.factories import ItemFactory
from re_sharing.lending.tests.factories import ItemImageFactory
from re_sharing.lending.tests.factories import LoanCommentFactory
from re_sharing.lending.tests.factories import LoanFactory
from re_sharing.lending.tests.factories import LoanLineFactory
from re_sharing.lending.tests.helpers import MONDAY
from re_sharing.lending.tests.helpers import create_manager
from re_sharing.lending.tests.helpers import upcoming
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.users.tests.factories import UserFactory

HTMX = {"HX-Request": "true"}
LOGIN_URL = reverse("account_login")
# a 1x1 PNG
PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06"
    b"\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\xcf\xc0\xf0\x1f\x00"
    b"\x05\x00\x01\xff\x89\x99=\x1d\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _loan_on(pickup_in_days, days=2, **kwargs):
    pickup_from = timezone.now() + timedelta(days=pickup_in_days)
    return LoanFactory(
        pickup_from=pickup_from,
        return_until=pickup_from + timedelta(days=days),
        **kwargs,
    )


def _local_time(moment):
    return timezone.localtime(moment).strftime("%d.%m.%Y %H:%M")


class ManagerTestCase(TestCase):
    def setUp(self):
        self.manager = create_manager()
        self.client.force_login(self.manager)


class TestManagerListOfLoans(ManagerTestCase):
    url = reverse("lending:manager-list-loans")

    def setUp(self):
        super().setUp()
        self.upcoming = _loan_on(7)
        self.cancelled = _loan_on(7, status=Loan.Status.CANCELLED)
        self.past = _loan_on(-9)

    def _loans(self, **query):
        return set(self.client.get(self.url, query).context["loans"])

    def test_default_shows_confirmed_loans_that_have_not_ended(self):
        assert self._loans() == {self.upcoming}

    def test_running_loan_is_shown(self):
        running = _loan_on(-1)

        assert self._loans() == {self.upcoming, running}

    def test_past_loans_on_request(self):
        assert self._loans(show_past_bookings="on") == {self.upcoming, self.past}

    def test_status_filter(self):
        assert self._loans(status="3") == {self.cancelled}
        assert self._loans(status="all") == {self.upcoming, self.cancelled}
        assert self._loans(status="nonsense") == {self.upcoming}

    def test_pickups_and_returns_of_a_day(self):
        returned_that_day = _loan_on(5)
        day = timezone.localtime(self.upcoming.pickup_from).date()
        assert timezone.localtime(returned_that_day.return_until).date() == day

        assert self._loans(date_filter=day, period_type="pickups") == {self.upcoming}
        assert self._loans(date_filter=day, period_type="returns") == {
            returned_that_day
        }
        assert self._loans(date_filter=day) == {self.upcoming, returned_that_day}

    def test_unreadable_date_is_ignored(self):
        assert self._loans(date_filter="soon") == {self.upcoming}

    def test_organization_search(self):
        garden = _loan_on(7, organization=OrganizationFactory(name="Garden Club"))

        assert self._loans(organization_search="arden") == {garden}

    def test_row_shows_the_loan(self):
        LoanLineFactory(
            loan=self.upcoming,
            item=ItemFactory(name="Projector"),
            quantity=2,
            total_amount=Decimal("30.00"),
        )

        content = self.client.get(self.url).content.decode()

        assert escape(self.upcoming.organization.name) in content
        assert escape(self.upcoming.user.get_full_name()) in content
        assert "2x Projector" in content
        assert (
            reverse("lending:manager-show-loan", args=[self.upcoming.slug]) in content
        )

    def test_filtering_updates_the_list_only(self):
        content = self.client.get(self.url, headers=HTMX).content.decode()

        assert "<html" not in content
        assert escape(self.upcoming.organization.name) in content

    def test_not_for_other_users(self):
        self.client.force_login(UserFactory())
        assert self.client.get(self.url).status_code == HTTPStatus.FORBIDDEN

        self.client.logout()
        assert self.client.get(self.url).url.startswith(LOGIN_URL)


class TestManagerLoanActions(ManagerTestCase):
    def setUp(self):
        super().setUp()
        self.loan = LoanFactory(status=Loan.Status.PENDING)
        self.line = LoanLineFactory(loan=self.loan, total_amount=Decimal("30.00"))
        self.cancelled_line = LoanLineFactory(
            loan=self.loan, cancelled_at=timezone.now()
        )
        self.page = reverse("lending:manager-show-loan", args=[self.loan.slug])
        self.confirm = reverse("lending:manager-confirm-loan", args=[self.loan.slug])
        self.cancel = reverse("lending:manager-cancel-loan", args=[self.loan.slug])
        self.cancel_line = reverse(
            "lending:manager-cancel-loan-line", args=[self.loan.slug, self.line.pk]
        )

    def test_manager_sees_the_loan_of_any_organization(self):
        response = self.client.get(self.page)

        assert response.status_code == HTTPStatus.OK
        content = response.content.decode()
        assert escape(self.loan.organization.name) in content
        assert self.loan.user.email in content
        assert self.line.item.name in content
        assert self.confirm in content
        assert self.cancel in content

    def test_unknown_loan_is_not_found(self):
        unknown = reverse("lending:manager-show-loan", args=["no-such-loan"])

        assert self.client.get(unknown).status_code == HTTPStatus.NOT_FOUND

    def test_confirm_keeps_cancelled_lines_cancelled(self):
        response = self.client.post(self.confirm, follow=True)

        self.loan.refresh_from_db()
        self.cancelled_line.refresh_from_db()
        self.assertRedirects(response, self.page)
        assert self.loan.status == Loan.Status.CONFIRMED
        assert self.cancelled_line.is_cancelled
        assert "Equipment booking confirmed." in response.content.decode()

    def test_confirm_from_the_list_updates_the_row(self):
        response = self.client.post(self.confirm, headers=HTMX)

        content = response.content.decode()
        assert response.status_code == HTTPStatus.OK
        assert "<html" not in content
        assert "text-bg-status-2" in content
        assert self.confirm not in content

    def test_cancel(self):
        response = self.client.post(self.cancel, follow=True)

        self.loan.refresh_from_db()
        self.assertRedirects(response, self.page)
        assert self.loan.status == Loan.Status.CANCELLED
        assert all(line.is_cancelled for line in self.loan.loanlines_of_loan.all())

    def test_cancel_a_line(self):
        response = self.client.post(self.cancel_line, headers=HTMX)

        self.line.refresh_from_db()
        self.loan.refresh_from_db()
        assert response.headers["HX-Redirect"] == self.page
        assert self.line.is_cancelled
        assert self.loan.status == Loan.Status.PENDING

    def test_confirming_is_refused_after_the_period_has_started(self):
        Loan.objects.filter(pk=self.loan.pk).update(
            pickup_from=timezone.now() - timedelta(hours=1)
        )

        response = self.client.post(self.confirm, follow=True)

        self.loan.refresh_from_db()
        assert "This booking cannot be confirmed" in response.content.decode()
        assert self.loan.status == Loan.Status.PENDING

    def test_cancelling_again_is_refused(self):
        again = reverse(
            "lending:manager-cancel-loan-line",
            args=[self.loan.slug, self.cancelled_line.pk],
        )

        line_response = self.client.post(again, follow=True)
        self.client.post(self.cancel)
        loan_response = self.client.post(self.cancel, follow=True)

        assert "This item cannot be cancelled" in line_response.content.decode()
        assert "This booking cannot be cancelled" in loan_response.content.decode()

    def test_not_for_other_users(self):
        self.client.force_login(self.loan.user)

        responses = [
            self.client.get(self.page),
            self.client.post(self.confirm),
            self.client.post(self.cancel),
            self.client.post(self.cancel_line),
        ]

        self.loan.refresh_from_db()
        assert {r.status_code for r in responses} == {HTTPStatus.FORBIDDEN}
        assert self.loan.status == Loan.Status.PENDING

    def test_actions_only_by_post(self):
        assert (
            self.client.get(self.confirm).status_code == HTTPStatus.METHOD_NOT_ALLOWED
        )


class TestManagerCancelsPastLoan(ManagerTestCase):
    """Managers cancel on the page of a loan also after its period."""

    def setUp(self):
        super().setUp()
        self.loan = _loan_on(-9)
        self.line = LoanLineFactory(loan=self.loan, total_amount=Decimal("30.00"))
        self.other_line = LoanLineFactory(loan=self.loan, total_amount=Decimal("20.00"))
        self.cancelled_line = LoanLineFactory(
            loan=self.loan, cancelled_at=timezone.now()
        )
        self.page = reverse("lending:manager-show-loan", args=[self.loan.slug])
        self.cancel = reverse("lending:manager-cancel-loan", args=[self.loan.slug])

    def _cancel_line_url(self, line):
        return reverse(
            "lending:manager-cancel-loan-line", args=[self.loan.slug, line.pk]
        )

    def test_page_offers_to_cancel_the_loan_and_each_active_line(self):
        content = self.client.get(self.page).content.decode()

        assert self.cancel in content
        assert self._cancel_line_url(self.line) in content
        assert self._cancel_line_url(self.other_line) in content
        assert self._cancel_line_url(self.cancelled_line) not in content

    def test_page_of_a_cancelled_loan_offers_no_cancelling(self):
        self.client.post(self.cancel)

        content = self.client.get(self.page).content.decode()

        assert self.cancel not in content
        assert self._cancel_line_url(self.line) not in content

    def test_borrowers_page_offers_nothing(self):
        self.client.force_login(self.loan.user)

        content = self.client.get(self.loan.get_absolute_url()).content.decode()

        assert "Cancel Entire Booking" not in content
        assert "/cancel/" not in content

    def test_row_in_the_list_offers_nothing(self):
        response = self.client.get(
            reverse("lending:manager-list-loans"), {"show_past_bookings": "on"}
        )

        assert self.loan in response.context["loans"]
        assert self.cancel not in response.content.decode()

    def test_cancel_the_loan(self):
        response = self.client.post(self.cancel, follow=True)

        self.loan.refresh_from_db()
        self.assertRedirects(response, self.page)
        assert self.loan.status == Loan.Status.CANCELLED
        assert all(line.is_cancelled for line in self.loan.loanlines_of_loan.all())

    def test_cancel_a_line(self):
        self.client.post(self._cancel_line_url(self.line))

        self.line.refresh_from_db()
        assert self.line.is_cancelled
        assert self.client.get(self.page).context["loan"].total_amount == Decimal(
            "20.00"
        )


class ManagerCorrectionTestCase(ManagerTestCase):
    """A confirmed loan over three days with 2 projectors at 5 € per day."""

    def setUp(self):
        super().setUp()
        pickup_from = timezone.make_aware(datetime.combine(upcoming(MONDAY), time(12)))
        self.loan = LoanFactory(
            pickup_from=pickup_from, return_until=pickup_from + timedelta(days=2)
        )
        self.projector = ItemFactory(
            name="Projector", quantity=5, daily_rate=Decimal("5.00")
        )
        self.line = LoanLineFactory(
            loan=self.loan,
            item=self.projector,
            quantity=2,
            daily_rate=Decimal("5.00"),
            total_amount=Decimal("30.00"),
        )
        self.page = reverse("lending:manager-show-loan", args=[self.loan.slug])

    def _cancel_the_loan(self):
        self.client.post(reverse("lending:manager-cancel-loan", args=[self.loan.slug]))

    def _assert_refused(self, response, text):
        self.assertRedirects(response, self.page)
        assert text in response.content.decode()


class TestManagerAddsLine(ManagerCorrectionTestCase):
    def setUp(self):
        super().setUp()
        self.screen = ItemFactory(name="Screen", daily_rate=None, managers_only=True)
        self.url = reverse("lending:manager-add-loan-line", args=[self.loan.slug])

    def _post(self, **overrides):
        data = {"item": self.screen.pk, "quantity": "2", "total_amount": "12.00"}
        data.update(overrides)
        return self.client.post(self.url, data, follow=True)

    def _added(self):
        return list(self.loan.loanlines_of_loan.exclude(pk=self.line.pk))

    def test_line_is_added(self):
        response = self._post()

        (line,) = self._added()
        self.assertRedirects(response, self.page)
        assert "Item added." in response.content.decode()
        assert (line.item, line.quantity, line.total_amount) == (
            self.screen,
            2,
            Decimal("12.00"),
        )
        assert response.context["loan"].total_amount == Decimal("42.00")

    def test_line_without_an_amount_is_priced(self):
        self._post(item=self.projector.pk, quantity="1", total_amount="")

        (line,) = self._added()
        assert (line.daily_rate, line.total_amount) == (
            Decimal("5.00"),
            Decimal("15.00"),
        )

    def test_quantity_of_zero_is_refused(self):
        self._assert_refused(self._post(quantity="0"), "Quantity:")
        assert not self._added()

    def test_negative_amount_is_refused(self):
        self._assert_refused(self._post(total_amount="-1"), "Amount:")
        assert not self._added()

    def test_unknown_item_is_refused(self):
        self._assert_refused(self._post(item="0"), "Item:")
        assert not self._added()

    def test_cancelled_loan_is_refused(self):
        self._cancel_the_loan()

        self._assert_refused(self._post(), "A cancelled booking cannot be changed")
        assert not self._added()

    def test_only_by_post(self):
        assert self.client.get(self.url).status_code == HTTPStatus.METHOD_NOT_ALLOWED

    def test_not_for_other_users(self):
        self.client.force_login(self.loan.user)

        assert self.client.post(self.url).status_code == HTTPStatus.FORBIDDEN
        assert not self._added()

    def test_page_offers_all_items(self):
        response = self.client.get(self.page)

        assert self.url in response.content.decode()
        assert set(response.context["line_form"].fields["item"].queryset) == {
            self.projector,
            self.screen,
        }

    def test_page_of_a_cancelled_loan_offers_no_form(self):
        self._cancel_the_loan()

        response = self.client.get(self.page)

        assert self.url not in response.content.decode()


class TestManagerSetsAmount(ManagerCorrectionTestCase):
    def setUp(self):
        super().setUp()
        self.cancelled_line = LoanLineFactory(
            loan=self.loan,
            daily_rate=Decimal("3.00"),
            total_amount=Decimal("9.00"),
            cancelled_at=timezone.now(),
        )
        self.url = self._url(self.line)

    def _url(self, line):
        return reverse(
            "lending:manager-set-loan-line-amount", args=[self.loan.slug, line.pk]
        )

    def _post(self, amount, line=None):
        return self.client.post(
            self._url(line or self.line), {"total_amount": amount}, follow=True
        )

    def _assert_unchanged(self):
        self.line.refresh_from_db()
        assert self.line.total_amount == Decimal("30.00")

    def test_amount_is_set(self):
        response = self._post("20.00")

        self.line.refresh_from_db()
        self.assertRedirects(response, self.page)
        assert "Amount changed." in response.content.decode()
        assert self.line.total_amount == Decimal("20.00")
        assert response.context["loan"].total_amount == Decimal("20.00")

    def test_negative_amount_is_refused(self):
        self._assert_refused(self._post("-1"), "Amount:")
        self._assert_unchanged()

    def test_missing_amount_is_refused(self):
        self._assert_refused(self._post(""), "Amount:")
        self._assert_unchanged()

    def test_cancelled_line_is_refused(self):
        self._assert_refused(
            self._post("20.00", line=self.cancelled_line),
            "The amount of a cancelled item cannot be changed",
        )

    def test_only_by_post(self):
        assert self.client.get(self.url).status_code == HTTPStatus.METHOD_NOT_ALLOWED

    def test_not_for_other_users(self):
        self.client.force_login(self.loan.user)

        response = self.client.post(self.url, {"total_amount": "20.00"})

        assert response.status_code == HTTPStatus.FORBIDDEN
        self._assert_unchanged()

    def test_page_has_an_amount_field_per_active_line(self):
        content = self.client.get(self.page).content.decode()

        assert self.url in content
        assert 'value="30.00"' in content
        assert self._url(self.cancelled_line) not in content

    def test_borrowers_page_shows_the_new_amount_and_no_daily_price(self):
        self._post("20.00")
        self.client.force_login(self.loan.user)

        response = self.client.get(self.loan.get_absolute_url())

        content = response.content.decode()
        (line, _cancelled) = response.context["lines"]
        assert (line.total_amount, line.daily_rate) == (Decimal("20.00"), None)
        assert "20.00 €" in content or "20,00 €" in content
        assert "5.00 €" not in content
        assert "5,00 €" not in content
        assert 'name="total_amount"' not in content


class TestManagerComments(ManagerTestCase):
    def setUp(self):
        super().setUp()
        self.loan = LoanFactory()
        self.page = reverse("lending:manager-show-loan", args=[self.loan.slug])
        self.url = reverse("lending:manager-add-loan-comment", args=[self.loan.slug])

    def _post(self, text="Returned a day late"):
        return self.client.post(self.url, {"text": text}, follow=True)

    def test_comment_is_shown_with_author_and_time(self):
        response = self._post()

        comment = LoanComment.objects.get()
        content = response.content.decode()
        self.assertRedirects(response, self.page)
        assert "Comment added." in content
        assert (comment.loan, comment.user) == (self.loan, self.manager)
        assert "Returned a day late" in content
        assert escape(self.manager.get_full_name()) in content
        assert _local_time(comment.created) in content

    def test_writing_a_comment_sends_no_email(self):
        self._post()

        assert LoanComment.objects.exists()
        assert mail.outbox == []

    def test_earlier_comment_is_listed_first(self):
        later = LoanCommentFactory(loan=self.loan)
        earlier = LoanCommentFactory(loan=self.loan)
        LoanComment.objects.filter(pk=earlier.pk).update(
            created=timezone.now() - timedelta(days=1)
        )

        response = self.client.get(self.page)

        assert list(response.context["comments"]) == [earlier, later]

    def test_empty_comment_is_refused(self):
        response = self._post("   ")

        self.assertRedirects(response, self.page)
        assert "Comment:" in response.content.decode()
        assert not LoanComment.objects.exists()

    def test_cancelled_loan_can_be_commented(self):
        self.client.post(reverse("lending:manager-cancel-loan", args=[self.loan.slug]))

        assert self.url in self.client.get(self.page).content.decode()
        self._post()

        assert LoanComment.objects.get().loan == self.loan

    def test_page_says_that_the_borrower_can_read_the_comments(self):
        content = self.client.get(self.page).content.decode()

        assert self.url in content
        assert "The borrower can read the comments" in content

    def test_only_by_post(self):
        assert self.client.get(self.url).status_code == HTTPStatus.METHOD_NOT_ALLOWED

    def test_not_for_other_users(self):
        self.client.force_login(self.loan.user)

        response = self.client.post(self.url, {"text": "Thank you"})

        assert response.status_code == HTTPStatus.FORBIDDEN
        assert not LoanComment.objects.exists()


class TestManagerItems(ManagerTestCase):
    list_url = reverse("lending:manager-list-items")
    create_url = reverse("lending:manager-create-item")

    def _data(self, **overrides):
        data = {
            "name": "Video Projector",
            "description": "<p>Bright</p>",
            "quantity": "5",
            "daily_rate": "4.50",
        }
        data.update(overrides)
        return data

    def test_list_shows_the_items_and_offers_to_create_one(self):
        ItemFactory(name="Projector", quantity=7, daily_rate=Decimal("4.50"))
        ItemFactory(name="Stage lighting", managers_only=True)

        response = self.client.get(self.list_url)

        content = response.content.decode()
        assert response.status_code == HTTPStatus.OK
        assert "Projector" in content
        assert "Stage lighting" in content
        assert "4.50" in content or "4,50" in content
        assert self.create_url in content
        assert [item.managers_only for item in response.context["items"]] == [
            False,
            True,
        ]

    def test_create_an_item(self):
        response = self.client.post(self.create_url, self._data())

        item = Item.objects.get()
        self.assertRedirects(
            response, reverse("lending:manager-show-item", args=["video-projector"])
        )
        assert (item.name, item.quantity, item.daily_rate, item.managers_only) == (
            "Video Projector",
            5,
            Decimal("4.50"),
            False,
        )

    def test_item_without_name_is_not_created(self):
        response = self.client.post(self.create_url, self._data(name=""))

        assert response.status_code == HTTPStatus.OK
        assert response.context["form"].errors["name"]
        assert not Item.objects.exists()

    def test_create_form_is_shown(self):
        assert self.client.get(self.create_url).status_code == HTTPStatus.OK

    def test_item_page_shows_the_item(self):
        item = ItemFactory(name="Projector", quantity=7)
        ItemImageFactory(item=item, description="From the front")

        response = self.client.get(item.get_absolute_url())

        content = response.content.decode()
        assert response.status_code == HTTPStatus.OK
        assert "Projector" in content
        assert "From the front" in content

    def test_changed_stock_limits_what_can_be_borrowed(self):
        item = ItemFactory(quantity=5)
        edit_url = reverse("lending:manager-edit-item", args=[item.slug])

        assert self.client.get(edit_url).status_code == HTTPStatus.OK
        response = self.client.post(
            edit_url, self._data(name=item.name, quantity="3", managers_only="on")
        )

        item.refresh_from_db()
        self.assertRedirects(response, item.get_absolute_url())
        assert (item.quantity, item.managers_only) == (3, True)
        (row,) = self.client.get(reverse("lending:create-loan")).context["items"]
        assert row["available"] == 3  # noqa: PLR2004

    def test_invalid_change_is_not_saved(self):
        item = ItemFactory(quantity=5)

        response = self.client.post(
            reverse("lending:manager-edit-item", args=[item.slug]),
            self._data(quantity="-1"),
        )

        item.refresh_from_db()
        assert response.context["form"].errors["quantity"]
        assert item.quantity == 5  # noqa: PLR2004

    def test_add_and_delete_an_image(self):
        item = ItemFactory()
        borrow_url = reverse("lending:create-loan")

        self.client.post(
            reverse("lending:manager-add-item-image", args=[item.slug]),
            {
                "image": SimpleUploadedFile("front.png", PNG, content_type="image/png"),
                "description": "From the front",
            },
        )

        image = ItemImage.objects.get()
        assert image.item == item
        assert image.image.url in self.client.get(borrow_url).content.decode()

        response = self.client.post(
            reverse("lending:manager-delete-item-image", args=[item.slug, image.pk])
        )

        self.assertRedirects(response, item.get_absolute_url())
        assert not ItemImage.objects.exists()
        assert image.image.url not in self.client.get(borrow_url).content.decode()

    def test_file_that_is_no_image_is_refused(self):
        item = ItemFactory()

        response = self.client.post(
            reverse("lending:manager-add-item-image", args=[item.slug]),
            {"image": SimpleUploadedFile("notes.txt", b"no image")},
            follow=True,
        )

        assert "Invalid image." in response.content.decode()
        assert not ItemImage.objects.exists()

    def test_image_of_another_item_is_not_deleted(self):
        image = ItemImageFactory()

        response = self.client.post(
            reverse(
                "lending:manager-delete-item-image", args=[ItemFactory().slug, image.pk]
            )
        )

        assert response.status_code == HTTPStatus.NOT_FOUND
        assert ItemImage.objects.exists()

    def test_not_for_other_users(self):
        item = ItemFactory()
        self.client.force_login(UserFactory())

        responses = [
            self.client.get(self.list_url),
            self.client.get(self.create_url),
            self.client.post(self.create_url, self._data()),
            self.client.get(item.get_absolute_url()),
            self.client.get(reverse("lending:manager-edit-item", args=[item.slug])),
            self.client.post(
                reverse("lending:manager-add-item-image", args=[item.slug])
            ),
        ]

        assert {r.status_code for r in responses} == {HTTPStatus.FORBIDDEN}
        assert Item.objects.count() == 1


class TestLendingReport(TestCase):
    url = reverse("lending:show-report")

    def setUp(self):
        self.client.force_login(UserFactory(is_staff=True))
        self.item = ItemFactory(name="Projector")
        self.year = timezone.localdate().year + 1

    def _loan_in(self, month, year=None, **kwargs):
        pickup_from = timezone.make_aware(
            timezone.datetime(year or self.year, month, 10, 12, 0)
        )
        return LoanFactory(
            pickup_from=pickup_from,
            return_until=pickup_from + timedelta(days=2),
            **kwargs,
        )

    def _line(self, loan, amount, **kwargs):
        return LoanLineFactory(
            loan=loan, item=self.item, total_amount=Decimal(amount), **kwargs
        )

    def _report(self, **query):
        query.setdefault("year", self.year)
        return self.client.get(self.url, query)

    def test_lines_of_a_month(self):
        self._line(self._loan_in(3, invoice_number="2027-001"), "30.00")
        self._line(self._loan_in(3), "20.00")

        response = self._report()

        (row,) = response.context["rows"]
        march = row["months"][2]
        assert row["item"] == self.item
        assert (march["lines_count"], march["amount"]) == (2, Decimal("50.00"))
        assert march["not_invoiced_amount"] == Decimal("20.00")
        assert row["months"][3]["lines_count"] == 0
        assert response.context["monthly_totals"][2]["amount"] == Decimal("50.00")
        assert response.context["yearly_totals"] == {
            "lines_count": 2,
            "amount": Decimal("50.00"),
            "not_invoiced_amount": Decimal("20.00"),
        }
        assert response.context["not_yet_invoiced"] == {
            "loans_count": 1,
            "amount": Decimal("20.00"),
        }

    def test_cancelled_lines_and_loans_do_not_count(self):
        counted = self._loan_in(3)
        self._line(counted, "30.00")
        self._line(counted, "99.00", cancelled_at=timezone.now())
        self._line(self._loan_in(3, status=Loan.Status.PENDING), "99.00")
        self._line(self._loan_in(3, status=Loan.Status.CANCELLED), "99.00")

        response = self._report()

        assert response.context["yearly_totals"]["lines_count"] == 1
        assert response.context["yearly_totals"]["amount"] == Decimal("30.00")

    def test_year_selection(self):
        self._line(self._loan_in(3), "30.00")
        self._line(self._loan_in(3, year=self.year - 2), "20.00")

        other_year = self._report(year=self.year - 2)

        assert other_year.context["selected_year"] == self.year - 2
        assert other_year.context["yearly_totals"]["amount"] == Decimal("20.00")
        assert self.year in other_year.context["available_years"]
        assert self.year - 2 in other_year.context["available_years"]

    def test_current_year_by_default(self):
        response = self.client.get(self.url)

        assert response.context["selected_year"] == timezone.localdate().year
        assert response.context["yearly_totals"]["lines_count"] == 0

    def test_loans_already_picked_up(self):
        this_year = timezone.localdate().year
        self._line(self._loan_in(1, year=this_year - 1), "30.00")
        self._line(self._loan_in(3), "20.00")

        last_year = self._report(year=this_year - 1)
        next_year = self._report()

        assert last_year.context["picked_up_totals"] == {
            "lines_count": 1,
            "amount": Decimal("30.00"),
        }
        assert next_year.context["picked_up_totals"]["lines_count"] == 0

    def test_free_lines_are_not_waiting_for_an_invoice(self):
        self._line(self._loan_in(3), "0.00")

        assert self._report().context["not_yet_invoiced"]["loans_count"] == 0

    def test_changing_the_year_updates_the_report_only(self):
        content = self._report().content.decode()
        partial = self.client.get(self.url, {"year": self.year}, headers=HTMX)

        assert "<html" in content
        assert "<html" not in partial.content.decode()
        assert "Projector" in partial.content.decode()

    def test_not_for_users_who_are_not_staff(self):
        self.client.force_login(create_manager())

        response = self.client.get(self.url)

        assert response.status_code == HTTPStatus.FOUND
        assert "login" in response.url
