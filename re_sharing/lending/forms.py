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
