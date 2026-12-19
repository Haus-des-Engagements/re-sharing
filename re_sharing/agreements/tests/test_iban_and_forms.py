from datetime import date

import pytest
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase
from django.test import TestCase

from re_sharing.agreements.forms import ManagerMandateForm
from re_sharing.agreements.forms import UploadSignedDocumentForm
from re_sharing.agreements.iban import normalize_iban
from re_sharing.agreements.iban import validate_iban
from re_sharing.agreements.tests.factories import VALID_IBAN
from re_sharing.agreements.tests.factories import SepaMandateFactory
from re_sharing.agreements.tests.factories import pdf_file
from re_sharing.agreements.tests.helpers import signing_data


class IbanTest(SimpleTestCase):
    def test_normalize_removes_spaces_and_uppercases(self):
        assert normalize_iban(" de89 3704 0044 0532 0130 00 ") == VALID_IBAN

    def test_valid_iban(self):
        validate_iban(VALID_IBAN)
        validate_iban("DE02 1203 0000 0000 2020 51")

    def test_wrong_checksum(self):
        with pytest.raises(ValidationError):
            validate_iban("DE00370400440532013000")

    def test_wrong_format(self):
        with pytest.raises(ValidationError):
            validate_iban("12345")


class ManagerMandateFormTest(TestCase):
    def _data(self, **overrides):
        data = {
            "account_holder": "Example e.V.",
            "iban": "DE89 3704 0044 0532 0130 00",
            "bic": "cobadeffxxx",
        }
        data.update(overrides)
        return data

    def test_valid_without_signed_pdf(self):
        form = ManagerMandateForm(data=self._data())

        assert form.is_valid(), form.errors
        assert form.cleaned_data["iban"] == VALID_IBAN
        assert form.cleaned_data["bic"] == "COBADEFFXXX"

    def test_valid_with_signed_pdf_and_date(self):
        form = ManagerMandateForm(
            data=self._data(signed_on="2027-02-01"),
            files={"signed_document": pdf_file()},
        )

        assert form.is_valid(), form.errors
        assert form.cleaned_data["signed_on"] == date(2027, 2, 1)

    def test_invalid_iban(self):
        form = ManagerMandateForm(data=self._data(iban="DE00370400440532013000"))

        assert not form.is_valid()
        assert "iban" in form.errors

    def test_invalid_bic(self):
        form = ManagerMandateForm(data=self._data(bic="12"))

        assert "bic" in form.errors

    def test_pdf_without_date(self):
        form = ManagerMandateForm(
            data=self._data(), files={"signed_document": pdf_file()}
        )

        assert "signed_on" in form.errors

    def test_date_without_pdf(self):
        form = ManagerMandateForm(data=self._data(signed_on="2027-02-01"))

        assert "signed_document" in form.errors

    def test_non_pdf_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        form = ManagerMandateForm(
            data=self._data(signed_on="2027-02-01"),
            files={"signed_document": SimpleUploadedFile("a.pdf", b"hello")},
        )

        assert "signed_document" in form.errors

    def test_reference_is_optional_and_asked_first(self):
        form = ManagerMandateForm(data=self._data())

        assert form.is_valid(), form.errors
        assert form.cleaned_data["reference"] == ""
        assert next(iter(form.fields)) == "reference"

    def test_entered_reference_is_kept_without_surrounding_spaces(self):
        form = ManagerMandateForm(data=self._data(reference="  2019/M-17 a  "))

        assert form.is_valid(), form.errors
        assert form.cleaned_data["reference"] == "2019/M-17 a"

    def test_reference_of_another_mandate_rejected(self):
        SepaMandateFactory(reference="OLD-0042")

        for reference in ["OLD-0042", "old-0042"]:
            form = ManagerMandateForm(data=self._data(reference=reference))

            assert form.errors["reference"] == [
                "A mandate with this reference already exists."
            ]

    def test_reference_with_characters_a_sepa_file_refuses(self):
        for reference in ["OLD_0042", "Müller-1", "A&B", "#17"]:
            form = ManagerMandateForm(data=self._data(reference=reference))

            assert "reference" in form.errors, reference

    def test_reference_longer_than_a_sepa_file_allows(self):
        form = ManagerMandateForm(data=self._data(reference="A" * 36))

        assert "reference" in form.errors


class UploadSignedDocumentFormTest(TestCase):
    def test_requires_document(self):
        form = UploadSignedDocumentForm(data={"signed_on": ""})

        assert "signed_document" in form.errors

    def test_valid(self):
        form = UploadSignedDocumentForm(
            data={"signed_on": "2027-02-01"}, files={"signed_document": pdf_file()}
        )

        assert form.is_valid(), form.errors

    def test_requires_the_date(self):
        form = UploadSignedDocumentForm(data={}, files={"signed_document": pdf_file()})

        assert "signed_on" in form.errors

    def test_takes_no_signature(self):
        form = UploadSignedDocumentForm(
            data={"signed_on": "2027-02-01", **signing_data()},
            files={"signed_document": pdf_file()},
        )

        assert "signature_image" not in form.fields
        assert form.is_valid(), form.errors
        assert not hasattr(form, "signature")
