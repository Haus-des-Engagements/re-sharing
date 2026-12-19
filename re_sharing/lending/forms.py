from crispy_forms.helper import FormHelper
from crispy_forms.layout import Submit
from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Item
from .models import ItemImage


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ["name", "description", "quantity", "daily_rate", "managers_only"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.add_input(Submit("submit", _("Save")))


class ItemImageForm(forms.ModelForm):
    class Meta:
        model = ItemImage
        fields = ["image", "description"]
        labels = {
            "image": _("Image"),
            "description": _("Description"),
        }


class LoanLineForm(forms.Form):
    """A line a manager adds to a loan. Every item is offered, also those for
    managers only."""

    item = forms.ModelChoiceField(label=_("Item"), queryset=Item.objects.all())
    quantity = forms.IntegerField(label=_("Quantity"), min_value=1, initial=1)
    total_amount = forms.DecimalField(
        label=_("Amount"),
        required=False,
        min_value=0,
        max_digits=8,
        decimal_places=2,
        help_text=_("Leave empty to charge the daily price of the item."),
    )


class LoanLineAmountForm(forms.Form):
    total_amount = forms.DecimalField(
        label=_("Amount"), min_value=0, max_digits=8, decimal_places=2
    )


class LoanCommentForm(forms.Form):
    text = forms.CharField(
        label=_("Comment"),
        max_length=2048,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text=_(
            "The borrower can read the comments on the page of the booking. "
            "No email is sent."
        ),
    )
