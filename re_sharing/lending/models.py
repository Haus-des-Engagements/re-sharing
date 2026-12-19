import uuid

from auditlog.models import AuditlogHistoryField
from auditlog.registry import auditlog
from django.core.files.storage import storages
from django.core.validators import FileExtensionValidator
from django.db.models import CASCADE
from django.db.models import PROTECT
from django.db.models import BooleanField
from django.db.models import CharField
from django.db.models import DateField
from django.db.models import DateTimeField
from django.db.models import DecimalField
from django.db.models import ForeignKey
from django.db.models import ImageField
from django.db.models import Index
from django.db.models import IntegerChoices
from django.db.models import IntegerField
from django.db.models import PositiveIntegerField
from django.db.models import TextChoices
from django.db.models import TimeField
from django.db.models import UUIDField
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_extensions.db.fields import AutoSlugField
from tinymce.models import HTMLField

from re_sharing.organizations.models import Organization
from re_sharing.users.models import User
from re_sharing.utils.models import TimeStampedModel

WEEKDAY_CHOICES = [
    (0, _("Monday")),
    (1, _("Tuesday")),
    (2, _("Wednesday")),
    (3, _("Thursday")),
    (4, _("Friday")),
    (5, _("Saturday")),
    (6, _("Sunday")),
]

WEEKDAY_SHORT_NAMES = {
    0: _("Mon"),
    1: _("Tue"),
    2: _("Wed"),
    3: _("Thu"),
    4: _("Fri"),
    5: _("Sat"),
    6: _("Sun"),
}


def select_default_storage():
    return storages["default"]


class Item(TimeStampedModel):
    """Something that can be borrowed, with a stock and one daily price."""

    uuid = UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = CharField(_("Title"), max_length=160)
    slug = AutoSlugField(populate_from="name")
    description = HTMLField(_("Description"), max_length=5000, blank=True)
    quantity = PositiveIntegerField(
        _("Quantity available"),
        default=1,
        help_text=_("Number of items in stock."),
    )
    daily_rate = DecimalField(
        _("Daily Rate"),
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Price per calendar day. Leave empty if the item is free."),
    )
    managers_only = BooleanField(
        _("Managers only"),
        default=False,
        help_text=_("Only managers see this item and can lend it out."),
    )

    class Meta:
        verbose_name = _("Item")
        verbose_name_plural = _("Items")
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("lending:manager-show-item", kwargs={"slug": self.slug})


class ItemImage(TimeStampedModel):
    item = ForeignKey(
        Item,
        verbose_name=_("Item"),
        on_delete=CASCADE,
        related_name="itemimages_of_item",
        related_query_name="itemimage_of_item",
    )
    image = ImageField(
        upload_to="lending/item_images/",
        validators=[FileExtensionValidator(allowed_extensions=["png", "jpg", "jpeg"])],
        storage=select_default_storage,
    )
    description = CharField(verbose_name=_("Description"), max_length=250, blank=True)

    class Meta:
        verbose_name = _("Item image")
        verbose_name_plural = _("Item images")
        ordering = ["id"]

    def __str__(self):
        return self.item.name + ": " + self.description


class Loan(TimeStampedModel):
    """Items borrowed together by an organization for one period."""

    class Status(IntegerChoices):
        # The values are those of BookingStatus, so the status badges and the
        # converted data need no mapping.
        PENDING = 1, _("Pending")
        CONFIRMED = 2, _("Confirmed")
        CANCELLED = 3, _("Cancelled")

    history = AuditlogHistoryField()
    uuid = UUIDField(default=uuid.uuid4, unique=True, editable=False)
    slug = AutoSlugField(populate_from="uuid", editable=False)
    organization = ForeignKey(
        Organization,
        verbose_name=_("Organization"),
        on_delete=PROTECT,
        related_name="loans_of_organization",
        related_query_name="loan_of_organization",
    )
    user = ForeignKey(
        User,
        verbose_name=_("User"),
        on_delete=PROTECT,
        related_name="loans_of_user",
        related_query_name="loan_of_user",
    )
    status = IntegerField(verbose_name=_("Status"), choices=Status.choices)
    pickup_from = DateTimeField(
        _("Pickup from"), help_text=_("Start of the pickup slot on the pickup day.")
    )
    return_until = DateTimeField(
        _("Return until"), help_text=_("End of the return slot on the return day.")
    )
    invoice_number = CharField(_("Invoice number"), max_length=160, blank=True)

    class Meta:
        verbose_name = _("Loan")
        verbose_name_plural = _("Loans")
        ordering = ["-created"]
        indexes = [
            Index(fields=["pickup_from", "return_until"]),
            Index(fields=["organization"]),
        ]

    def __str__(self):
        return str(self.slug)

    def get_absolute_url(self):
        return reverse("lending:show-loan", kwargs={"slug": self.slug})

    @property
    def pickup_date(self):
        return timezone.localtime(self.pickup_from).date()

    @property
    def return_date(self):
        return timezone.localtime(self.return_until).date()

    @property
    def total_amount(self):
        """Sum of the lines that are not cancelled."""
        return sum(
            line.total_amount
            for line in self.loanlines_of_loan.all()
            if not line.is_cancelled
        )

    def get_items_summary(self):
        """E.g. '2 Projector, 1 Screen'. Cancelled lines are left out, unless
        all lines are cancelled."""
        lines = list(self.loanlines_of_loan.all())
        active_lines = [line for line in lines if not line.is_cancelled]
        return ", ".join(
            f"{line.quantity} {line.item.name}" for line in active_lines or lines
        )

    def has_started(self):
        return self.pickup_from <= timezone.now()

    def is_cancelable(self):
        """The borrower's rule: until the period starts."""
        return self.status != self.Status.CANCELLED and not self.has_started()

    def is_cancelable_by_manager(self):
        """Managers correct a loan also after its period."""
        return self.status != self.Status.CANCELLED

    def is_confirmable(self):
        return self.status == self.Status.PENDING and not self.has_started()


class LoanLine(TimeStampedModel):
    """One item of a loan with its quantity and amount."""

    history = AuditlogHistoryField()
    uuid = UUIDField(default=uuid.uuid4, unique=True, editable=False)
    loan = ForeignKey(
        Loan,
        verbose_name=_("Loan"),
        on_delete=CASCADE,
        related_name="loanlines_of_loan",
        related_query_name="loanline_of_loan",
    )
    item = ForeignKey(
        Item,
        verbose_name=_("Item"),
        on_delete=PROTECT,
        related_name="loanlines_of_item",
        related_query_name="loanline_of_item",
    )
    quantity = PositiveIntegerField(_("Quantity"), default=1)
    daily_rate = DecimalField(
        _("Daily Rate"),
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Daily price of the item when it was borrowed."),
    )
    total_amount = DecimalField(
        _("Total amount"), max_digits=8, decimal_places=2, default=0
    )
    cancelled_at = DateTimeField(_("Cancelled at"), null=True, blank=True)

    class Meta:
        verbose_name = _("Loan line")
        verbose_name_plural = _("Loan lines")
        ordering = ["id"]

    def __str__(self):
        return f"{self.quantity} {self.item.name}"

    @property
    def is_cancelled(self):
        return self.cancelled_at is not None

    @property
    def status(self):
        """A line is cancelled or shares the status of its loan."""
        if self.is_cancelled:
            return Loan.Status.CANCELLED
        return Loan.Status(self.loan.status)

    def get_status_display(self):
        return str(self.status.label)

    def is_cancelable(self):
        """The borrower's rule: until the period of the loan starts."""
        return not self.is_cancelled and self.loan.is_cancelable()

    def is_cancelable_by_manager(self):
        return not self.is_cancelled


class LoanComment(TimeStampedModel):
    """What a manager notes on a loan. The borrower reads it on the page of
    the loan. A comment is never changed, so it is not in the audit log."""

    loan = ForeignKey(
        Loan,
        verbose_name=_("Loan"),
        on_delete=CASCADE,
        related_name="loancomments_of_loan",
        related_query_name="loancomment_of_loan",
    )
    user = ForeignKey(
        User,
        verbose_name=_("User"),
        on_delete=PROTECT,
        related_name="loancomments_of_user",
        related_query_name="loancomment_of_user",
    )
    text = CharField(_("Comment"), max_length=2048)

    class Meta:
        verbose_name = _("Loan comment")
        verbose_name_plural = _("Loan comments")
        ordering = ["created", "id"]

    def __str__(self):
        return self.text


class LendingTimeSlot(TimeStampedModel):
    """When items can be picked up or returned."""

    class SlotType(TextChoices):
        PICKUP = "pickup", _("Pickup")
        RETURN = "return", _("Return")

    slot_type = CharField(_("Slot type"), max_length=10, choices=SlotType.choices)
    weekday = IntegerField(_("Weekday"), choices=WEEKDAY_CHOICES)
    start_time = TimeField(_("Start time"))
    end_time = TimeField(_("End time"))
    is_active = BooleanField(_("Active"), default=True)

    class Meta:
        verbose_name = _("Lending time slot")
        verbose_name_plural = _("Lending time slots")
        unique_together = [("slot_type", "weekday")]
        ordering = ["slot_type", "weekday"]

    def __str__(self):
        slot_type = self.get_slot_type_display()
        weekday = self.get_weekday_display()
        time_range = f"{self.start_time:%H:%M}-{self.end_time:%H:%M}"
        return f"{slot_type} - {weekday} ({time_range})"

    def get_weekday_short_name(self):
        return WEEKDAY_SHORT_NAMES.get(self.weekday, "")


class LendingClosure(TimeStampedModel):
    """Days on which nothing can be picked up or returned."""

    start_date = DateField(
        _("Start date"),
        null=True,
        blank=True,
        help_text=_("First day of the closure. Leave empty for no beginning."),
    )
    end_date = DateField(
        _("End date"),
        null=True,
        blank=True,
        help_text=_("Last day of the closure. Leave empty for no end."),
    )
    days_of_week = CharField(
        _("Days of week"),
        max_length=13,
        default="0,1,2,3,4,5,6",
        help_text=_("Comma-separated list of weekday numbers (0=Monday, 6=Sunday)."),
    )
    message = CharField(_("Message"), max_length=512)
    is_active = BooleanField(_("Active"), default=True)

    class Meta:
        verbose_name = _("Lending closure")
        verbose_name_plural = _("Lending closures")
        ordering = ["id"]

    def __str__(self):
        return self.message

    def get_weekdays(self) -> list[int]:
        return [int(day.strip()) for day in self.days_of_week.split(",") if day.strip()]

    def applies_to_date(self, date) -> bool:
        if self.start_date and date < self.start_date:
            return False
        if self.end_date and date > self.end_date:
            return False
        return date.weekday() in self.get_weekdays()


class LendingPause(TimeStampedModel):
    """While a pause is active nobody gets a new loan, and the borrow page
    shows its message."""

    message = CharField(
        _("Message"),
        max_length=512,
        help_text=_("Shown at the top of the borrow page while the pause is active."),
    )
    is_active = BooleanField(
        _("Active"),
        default=True,
        help_text=_(
            "While a pause is active, the items are listed but nothing can be "
            "borrowed. Existing loans are not affected."
        ),
    )

    class Meta:
        verbose_name = _("Lending pause")
        verbose_name_plural = _("Lending pauses")
        ordering = ["id"]

    def __str__(self):
        return self.message


auditlog.register(Loan, exclude_fields=["created", "updated"])
auditlog.register(LoanLine, exclude_fields=["created", "updated"])
