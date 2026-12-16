"""The generated contract: the kind's contract text as PDF below the
agreement's data."""

from datetime import date
from decimal import Decimal
from io import BytesIO

from django.test import SimpleTestCase
from django.test import TestCase
from pypdf import PdfReader

from re_sharing.agreements import documents
from re_sharing.agreements.documents import RichList
from re_sharing.agreements.documents import parse_rich_text
from re_sharing.agreements.models import Agreement
from re_sharing.agreements.models import AgreementKindField
from re_sharing.agreements.tests.factories import AgreementFactory
from re_sharing.agreements.tests.factories import AgreementKindFactory
from re_sharing.agreements.tests.factories import AgreementKindFieldFactory
from re_sharing.agreements.tests.factories import MembershipKindFactory
from re_sharing.organizations.tests.factories import OrganizationFactory
from re_sharing.users.tests.factories import UserFactory


class RichTextTest(SimpleTestCase):
    def test_paragraphs(self):
        assert parse_rich_text("<p>One</p>\n<p>Two</p>") == ["One", "Two"]

    def test_line_break_and_emphasis(self):
        html = "<p>A <strong>bold</strong> and <em>slanted</em> word<br>next line</p>"

        assert parse_rich_text(html) == [
            "A <b>bold</b> and <i>slanted</i> word<br/>next line"
        ]

    def test_b_and_i_count_as_emphasis(self):
        assert parse_rich_text("<p><b>bold</b> <i>slanted</i></p>") == [
            "<b>bold</b> <i>slanted</i>"
        ]

    def test_bulleted_and_numbered_lists(self):
        html = "<ul><li>One</li><li>Two</li></ul><ol><li>First</li></ol>"

        assert parse_rich_text(html) == [
            RichList(ordered=False, items=[["One"], ["Two"]]),
            RichList(ordered=True, items=[["First"]]),
        ]

    def test_nested_list(self):
        html = "<ol><li>Outer<ul><li>Inner</li></ul></li><li>Second</li></ol>"

        assert parse_rich_text(html) == [
            RichList(
                ordered=True,
                items=[
                    ["Outer", RichList(ordered=False, items=[["Inner"]])],
                    ["Second"],
                ],
            )
        ]

    def test_text_around_a_list(self):
        html = "<p>Before</p><ul><li>Item</li></ul><p>After</p>"

        assert parse_rich_text(html) == [
            "Before",
            RichList(ordered=False, items=[["Item"]]),
            "After",
        ]

    def test_link_is_followed_by_its_address(self):
        html = '<p>See <a href="https://example.com/rules">the rules</a>.</p>'

        assert parse_rich_text(html) == ["See the rules (https://example.com/rules)."]

    def test_link_that_shows_its_address(self):
        html = (
            '<p><a href="https://example.com">https://example.com</a> or '
            '<a href="mailto:office@example.com">office@example.com</a></p>'
        )

        assert parse_rich_text(html) == ["https://example.com or office@example.com"]

    def test_closing_link_without_an_opening_one(self):
        assert parse_rich_text("<p>No link</a> here</p>") == ["No link here"]

    def test_unknown_tag_is_dropped_and_its_text_kept(self):
        html = '<h2>Title</h2><p>Text <span style="color: red">kept</span></p>'

        assert parse_rich_text(html) == ["Title", "Text kept"]

    def test_scripts_and_styles_are_dropped_with_their_content(self):
        html = "<p>Text</p><script>alert(1)</script><style>p {}</style>"

        assert parse_rich_text(html) == ["Text"]

    def test_special_characters_are_escaped(self):
        assert parse_rich_text("<p>Fish &amp; chips &lt; 5 € <b>&gt;</b></p>") == [
            "Fish &amp; chips &lt; 5 € <b>&gt;</b>"
        ]

    def test_text_without_markup(self):
        assert parse_rich_text("Just text") == ["Just text"]

    def test_empty_paragraphs_are_skipped(self):
        assert parse_rich_text("<p>&nbsp;</p><p></p><p> </p>") == []
        assert parse_rich_text("") == []

    def test_unclosed_emphasis_ends_with_its_paragraph(self):
        assert parse_rich_text("<p><strong>Bold</p><p>Next</em></p>") == [
            "<b>Bold</b>",
            "Next",
        ]

    def test_wrongly_nested_emphasis_is_balanced(self):
        assert parse_rich_text("<p><b>one <i>two</b> three</i></p>") == [
            "<b>one <i>two</i></b> three"
        ]

    def test_list_item_outside_a_list_is_a_paragraph(self):
        assert parse_rich_text("<li>Lost</li><p>Text</p>") == ["Lost", "Text"]


def _pages(content: bytes) -> list[str]:
    return [page.extract_text() for page in PdfReader(BytesIO(content)).pages]


def _text(content: bytes) -> str:
    return "\n".join(_pages(content))


class RenderContractTest(TestCase):
    def setUp(self):
        self.organization = OrganizationFactory(
            name="Example Club",
            street_and_housenb="Side Street 7",
            zip_code="12345",
            city="Example City",
            email="club@example.com",
            phone="0123 456789",
        )
        self.person = UserFactory(
            first_name="Ada", last_name="Example", email="ada@example.com"
        )

    def _agreement(self, kind=None, **kwargs):
        kind = kind or MembershipKindFactory(name="Membership")
        values = {
            "organization": self.organization,
            "kind": kind,
            "amount": Decimal("80.00"),
            "start_date": date(2027, 3, 1),
            "contact_person_function": "Board",
        }
        return AgreementFactory(**(values | kwargs))

    def test_contains_the_data_of_the_agreement(self):
        text = _text(documents.render_contract(self._agreement(), self.person))

        for expected in [
            "Membership",
            "Example Club",
            "Side Street 7, 12345 Example City",
            "club@example.com",
            "0123 456789",
            "Ada Example",
            "Board",
            "ada@example.com",
            "80,00 € (jährlich)",
            "01.03.2027",
        ]:
            assert expected in text, expected

    def test_monthly_interval(self):
        kind = AgreementKindFactory()

        text = _text(documents.render_contract(self._agreement(kind), self.person))

        assert "80,00 € (monatlich)" in text

    def test_end_date_and_deposit_only_when_set(self):
        kind = AgreementKindFactory(requires_deposit=True)
        without = self._agreement()
        with_both = self._agreement(
            kind, end_date=date(2028, 2, 29), deposit_amount=Decimal("1500.00")
        )

        plain = _text(documents.render_contract(without, self.person))
        full = _text(documents.render_contract(with_both, self.person))

        assert "Ende" not in plain
        assert "Kaution" not in plain
        assert "29.02.2028" in full
        assert "1.500,00 €" in full

    def test_values_that_are_not_set_are_left_out(self):
        self.organization.phone = ""
        self.organization.save()

        text = _text(documents.render_contract(self._agreement(), self.person))

        assert "Telefon" not in text

    def test_answers_of_the_kinds_fields_with_their_labels(self):
        kind = MembershipKindFactory()
        types = AgreementKindField.FieldType
        AgreementKindFieldFactory(
            kind=kind, key="desks", label="Desks", field_type=types.INTEGER
        )
        AgreementKindFieldFactory(
            kind=kind, key="area", label="Area in m²", field_type=types.DECIMAL
        )
        AgreementKindFieldFactory(
            kind=kind, key="since", label="Tenant since", field_type=types.DATE
        )
        AgreementKindFieldFactory(kind=kind, key="note", label="Remark", required=False)
        agreement = self._agreement(
            kind, details={"desks": 2, "area": "12.5", "since": "2026-05-01"}
        )

        text = _text(documents.render_contract(agreement, self.person))

        assert "Desks" in text
        assert "Area in m²" in text
        assert "12,5" in text
        assert "Tenant since" in text
        assert "01.05.2026" in text
        assert "Remark" not in text

    def test_contract_text_follows_the_data_in_its_order(self):
        kind = MembershipKindFactory(
            contract_text=(
                "<p>The parties agree on <strong>the following</strong> terms.</p>"
                "<ol><li>First duty</li><li>Second duty</li><li>Third duty</li></ol>"
                "<p>Closing sentence.</p>"
            )
        )

        text = _text(documents.render_contract(self._agreement(kind), self.person))

        positions = [
            text.index(part)
            for part in [
                "Example Club",
                "The parties agree on the following terms.",
                "First duty",
                "Second duty",
                "Third duty",
                "Closing sentence.",
            ]
        ]
        assert positions == sorted(positions)

    def test_kind_without_contract_text(self):
        kind = MembershipKindFactory(name="Membership", contract_text="")

        pages = _pages(documents.render_contract(self._agreement(kind), self.person))

        assert len(pages) == 1
        assert "Example Club" in pages[0]

    def test_long_text_continues_on_numbered_pages(self):
        paragraph = "<p>" + "A long clause of this contract. " * 12 + "</p>"
        kind = MembershipKindFactory(contract_text=paragraph * 40 + "<p>The end.</p>")

        pages = _pages(documents.render_contract(self._agreement(kind), self.person))

        assert len(pages) > 1
        assert "Seite 1" in pages[0]
        assert "Seite 2" in pages[1]
        assert "The end." in pages[-1]

    def test_long_list_continues_on_the_next_page(self):
        items = "".join(f"<li>Clause number {n} of many.</li>" for n in range(120))
        kind = MembershipKindFactory(contract_text=f"<ol>{items}</ol>")

        pages = _pages(documents.render_contract(self._agreement(kind), self.person))

        assert len(pages) > 1
        assert "Clause number 119 of many." in pages[-1]

    def test_agreement_that_is_not_saved(self):
        kind = MembershipKindFactory(contract_text="<p>Terms.</p>")
        agreement = Agreement(
            organization=self.organization,
            kind=kind,
            amount=Decimal(80),
            start_date=date(2027, 3, 1),
            contact_person_function="Board",
            details={},
        )

        text = _text(documents.render_contract(agreement, self.person))

        assert "Terms." in text
        assert not Agreement.objects.exists()

    def test_markup_characters_in_the_data_are_shown_as_text(self):
        self.organization.name = "Fish & Chips <Club>"
        self.organization.save()
        agreement = self._agreement(contact_person_function="Chair <b>")

        text = _text(documents.render_contract(agreement, self.person))

        assert "Fish & Chips <Club>" in text
        assert "Chair <b>" in text

    def test_characters_outside_the_fonts_do_not_fail(self):
        self.organization.name = "Żółw Łódź 東京"
        self.organization.save()
        kind = MembershipKindFactory(contract_text="<p>Grüße, „§ 1“ … 東京</p>")

        pages = _pages(documents.render_contract(self._agreement(kind), self.person))

        assert "Grüße, „§ 1“" in pages[0]

    def test_document_title_is_the_kinds_name(self):
        content = documents.render_contract(self._agreement(), self.person)

        assert PdfReader(BytesIO(content)).metadata.title == "Membership"
