"""Documents made from agreement data: the contract generated from the kind's
contract text, the kind's fillable contract template and the generated SEPA
mandate. Their text is German, like the contracts themselves."""

import re
from dataclasses import dataclass
from dataclasses import field
from datetime import date
from decimal import Decimal
from html.parser import HTMLParser
from io import BytesIO
from xml.sax.saxutils import escape

from django.conf import settings
from pypdf import PdfReader
from pypdf import PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas
from reportlab.platypus import ListFlowable
from reportlab.platypus import Paragraph
from reportlab.platypus import SimpleDocTemplate
from reportlab.platypus import Spacer
from reportlab.platypus import Table
from reportlab.platypus import TableStyle

from .fields import detail_items
from .fields import to_python

MARGIN = 20 * mm
WIDTH, HEIGHT = A4
TEXT_WIDTH = WIDTH - 2 * MARGIN

CHECKBOX_FIELDS = frozenset({"represented_by_person"})


def format_money(value) -> str:
    if value is None:
        return ""
    return (
        f"{Decimal(value):,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    )


def format_date(value) -> str:
    return value.strftime("%d.%m.%Y") if value else ""


def _format_detail(value) -> str:
    if value in (None, ""):
        return ""
    if isinstance(value, Decimal):
        return str(value).replace(".", ",")
    if isinstance(value, date):
        return format_date(value)
    return str(value)


def organization_address(organization) -> str:
    street = organization.street_and_housenb
    return f"{street}, {organization.zip_code} {organization.city}"


# =============================================================================
# Contract text
# =============================================================================

INLINE_TAGS = {"strong": "b", "b": "b", "em": "i", "i": "i"}
LIST_TAGS = frozenset({"ul", "ol"})
BLOCK_TAGS = frozenset(
    {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre", "tr"}
)
SKIPPED_TAGS = frozenset({"script", "style"})
WHITESPACE = re.compile(r"[ \t\r\n\f]+")


@dataclass
class RichList:
    """A list of the contract text. Each item is a list of blocks."""

    ordered: bool
    items: list = field(default_factory=list)


class _RichTextParser(HTMLParser):
    """Reads what the rich text editor writes: paragraphs, line breaks, bold,
    italics, lists and links. Other tags are dropped and their text kept."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        # Block lists being filled, the innermost last: the text itself and
        # the items of the lists that are open.
        self._targets = [self.blocks]
        # Open lists, each with whether one of its items is open.
        self._lists = []
        self._inline = []
        self._open = []
        self._has_text = False
        self._link = None
        self._skipping = 0

    def flush(self):
        """End the paragraph that is being read."""
        for name in reversed(self._open):
            self._inline.append(f"</{name}>")
        markup = "".join(self._inline).strip()
        if self._has_text:
            self._targets[-1].append(markup)
        self._inline, self._open = [], []
        self._has_text, self._link = False, None

    def _close_item(self):
        if self._lists and self._lists[-1][1]:
            self._targets.pop()
            self._lists[-1][1] = False

    def handle_starttag(self, tag, attrs):
        if tag in SKIPPED_TAGS:
            self._skipping += 1
        elif tag in INLINE_TAGS:
            self._inline.append(f"<{INLINE_TAGS[tag]}>")
            self._open.append(INLINE_TAGS[tag])
        elif tag == "br":
            self._inline.append("<br/>")
        elif tag == "a":
            self._link = (dict(attrs).get("href") or "", [])
        elif tag in LIST_TAGS:
            self.flush()
            rich_list = RichList(ordered=tag == "ol")
            self._targets[-1].append(rich_list)
            self._lists.append([rich_list, False])
        elif tag == "li":
            self.flush()
            if self._lists:
                self._close_item()
                item = []
                self._lists[-1][0].items.append(item)
                self._lists[-1][1] = True
                self._targets.append(item)
        elif tag in BLOCK_TAGS:
            self.flush()

    def handle_endtag(self, tag):
        if tag in SKIPPED_TAGS:
            self._skipping = max(self._skipping - 1, 0)
        elif tag in INLINE_TAGS:
            self._close_inline(INLINE_TAGS[tag])
        elif tag == "a":
            self._close_link()
        elif tag in LIST_TAGS:
            self.flush()
            if self._lists:
                self._close_item()
                self._lists.pop()
        elif tag == "li":
            self.flush()
            self._close_item()
        elif tag in BLOCK_TAGS:
            self.flush()

    def _close_inline(self, name):
        """Close ``name`` and what was opened inside it and not closed."""
        if name not in self._open:
            return
        while True:
            closed = self._open.pop()
            self._inline.append(f"</{closed}>")
            if closed == name:
                return

    def _close_link(self):
        """The address follows the link's text, unless that shows it."""
        if self._link is None:
            return
        href, pieces = self._link
        self._link = None
        address = href.removeprefix("mailto:")
        if address and address != "".join(pieces).strip():
            self._inline.append(f" ({escape(address)})")

    def handle_data(self, data):
        if self._skipping:
            return
        text = WHITESPACE.sub(" ", data)
        if text.strip():
            self._has_text = True
        elif not self._inline:
            return
        self._inline.append(escape(text))
        if self._link is not None:
            self._link[1].append(text)


def parse_rich_text(html: str) -> list:
    """The blocks of a rich text: paragraphs as reportlab markup, and lists."""
    parser = _RichTextParser()
    parser.feed(html or "")
    parser.close()
    parser.flush()
    return parser.blocks


# =============================================================================
# Generated contract
# =============================================================================

INTERVALS = {"yearly": "jährlich", "monthly": "monatlich"}
LABEL_WIDTH = 50 * mm

TITLE_STYLE = ParagraphStyle(
    "ContractTitle", fontName="Helvetica-Bold", fontSize=16, leading=20, spaceAfter=10
)
LABEL_STYLE = ParagraphStyle("ContractLabel", fontName="Helvetica", fontSize=9)
VALUE_STYLE = ParagraphStyle(
    "ContractValue", fontName="Helvetica", fontSize=11, leading=14
)
BODY_STYLE = ParagraphStyle(
    "ContractBody", fontName="Helvetica", fontSize=10, leading=14, spaceAfter=6
)


def contract_rows(agreement, person) -> list[tuple[str, str]]:
    """The agreement's data as label and value. ``person`` signs as the
    organization's representative. Values that are not set are left out."""
    organization = agreement.organization
    kind = agreement.kind
    interval = INTERVALS.get(kind.billing_interval, kind.billing_interval)
    deposit = agreement.deposit_amount
    rows = [
        ("Organisation", organization.name),
        ("Anschrift", organization_address(organization)),
        ("E-Mail", organization.email),
        ("Telefon", organization.phone),
        ("Vertreten durch", person.get_full_name()),
        ("Funktion", agreement.contact_person_function),
        ("E-Mail der Vertretung", person.email),
        ("Betrag", f"{format_money(agreement.amount)} € ({interval})"),
        ("Beginn", format_date(agreement.start_date)),
        ("Ende", format_date(agreement.end_date)),
        ("Kaution", f"{format_money(deposit)} €" if deposit else ""),
    ]
    rows += [(label, _format_detail(value)) for label, value in detail_items(agreement)]
    return [(label, value) for label, value in rows if value]


def _data_table(rows) -> Table:
    cells = [
        [Paragraph(escape(label), LABEL_STYLE), Paragraph(escape(value), VALUE_STYLE)]
        for label, value in rows
    ]
    table = Table(cells, colWidths=[LABEL_WIDTH, TEXT_WIDTH - LABEL_WIDTH])
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("LINEBELOW", (1, 0), (1, -1), 0.4, colors.black),
            ]
        )
    )
    return table


def _flowables(blocks) -> list:
    flowables = []
    for block in blocks:
        if not isinstance(block, RichList):
            flowables.append(Paragraph(block, BODY_STYLE))
        elif block.items:
            # An item without content still counts in a numbered list.
            items = [
                _flowables(item) or [Paragraph("", BODY_STYLE)] for item in block.items
            ]
            flowables.append(
                ListFlowable(
                    items,
                    bulletType="1" if block.ordered else "bullet",
                    start=None if block.ordered else "•",
                    bulletFormat="%s." if block.ordered else None,
                    bulletFontName="Helvetica",
                    bulletFontSize=10,
                    leftIndent=14,
                )
            )
    return flowables


def _page_number(pdf, document):
    pdf.saveState()
    pdf.setFont("Helvetica", 8)
    pdf.drawRightString(WIDTH - MARGIN, 12 * mm, f"Seite {document.page}")
    pdf.restoreState()


def render_contract(agreement, person) -> bytes:
    """The contract an online signature is made on: the kind's name, the
    agreement's data and the kind's contract text as it stands now. Also for
    an agreement that is not saved yet."""
    kind = agreement.kind
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
        title=kind.name,
    )
    story = [
        Paragraph(escape(kind.name), TITLE_STYLE),
        _data_table(contract_rows(agreement, person)),
        Spacer(1, 8 * mm),
        *_flowables(parse_rich_text(kind.contract_text)),
    ]
    document.build(story, onFirstPage=_page_number, onLaterPages=_page_number)
    return output.getvalue()


# =============================================================================
# Contract template
# =============================================================================


def _read_template(kind) -> bytes:
    with kind.contract_template.open("rb") as template:
        return template.read()


def template_field_names(kind) -> list[str]:
    """The form field names of the kind's template, in document order."""
    if not kind.contract_template:
        return []
    fields = PdfReader(BytesIO(_read_template(kind))).get_fields() or {}
    return list(fields)


def contract_values(agreement, person) -> dict[str, str]:
    """Values by field name. ``person`` is the representative, or None."""
    organization = agreement.organization
    values = {
        "organization_name": organization.name,
        "organization_address": organization_address(organization),
        "organization_phone": organization.phone,
        "organization_email": organization.email,
        "organization_website": organization.website,
        "represented_by_person": True,
        "representative_name": person.get_full_name() if person else "",
        "representative_function": agreement.contact_person_function,
        "representative_email": person.email if person else "",
        "amount": format_money(agreement.amount),
        "start_date": format_date(agreement.start_date),
        "end_date": format_date(agreement.end_date),
        "deposit_amount": format_money(agreement.deposit_amount),
        "kind_name": agreement.kind.name,
    }
    details = agreement.details or {}
    for definition in agreement.kind.fields_of_kind.all():
        stored = details.get(definition.key)
        values[f"detail_{definition.key}"] = _format_detail(
            to_python(definition, stored)
        )
    return values


def filled_field_names() -> frozenset[str]:
    """Names the system fills, apart from ``detail_<key>``."""
    return frozenset(
        {
            "organization_name",
            "organization_address",
            "organization_phone",
            "organization_email",
            "organization_website",
            "represented_by_person",
            "representative_name",
            "representative_function",
            "representative_email",
            "amount",
            "start_date",
            "end_date",
            "deposit_amount",
            "kind_name",
        }
    )


def is_filled_field(kind, name: str) -> bool:
    if name in filled_field_names():
        return True
    if name.startswith("detail_"):
        key = name.removeprefix("detail_")
        return kind.fields_of_kind.filter(key=key).exists()
    return False


def _checked_state(field) -> str:
    states = [state for state in field.get("/_States_", []) if state != "/Off"]
    return states[0] if states else "/Yes"


def prefilled_contract(agreement, person) -> bytes:
    """The kind's template with its fields filled; fields stay editable."""
    reader = PdfReader(BytesIO(_read_template(agreement.kind)))
    fields = reader.get_fields() or {}
    values = {}
    for name, value in contract_values(agreement, person).items():
        if name not in fields:
            continue
        if name in CHECKBOX_FIELDS:
            values[name] = _checked_state(fields[name]) if value else "/Off"
        else:
            values[name] = value
    writer = PdfWriter(clone_from=reader)
    if values:
        writer.update_page_form_field_values(None, values, auto_regenerate=False)
    writer.set_need_appearances_writer(True)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


# =============================================================================
# SEPA mandate
# =============================================================================


def _grouped_iban(iban: str) -> str:
    return " ".join(iban[i : i + 4] for i in range(0, len(iban), 4))


class _Page:
    def __init__(self, pdf):
        self.pdf = pdf
        self.y = HEIGHT - MARGIN

    def text(self, value, *, size=10, bold=False, gap=4):
        font = "Helvetica-Bold" if bold else "Helvetica"
        self.pdf.setFont(font, size)
        for line in simpleSplit(value, font, size, TEXT_WIDTH):
            self.y -= size * 1.3
            self.pdf.drawString(MARGIN, self.y, line)
        self.y -= gap

    def row(self, label, value):
        self.y -= 16
        self.pdf.setFont("Helvetica", 9)
        self.pdf.drawString(MARGIN, self.y, label)
        self.pdf.setFont("Helvetica", 11)
        self.pdf.drawString(MARGIN + 45 * mm, self.y, value)
        self.pdf.setLineWidth(0.4)
        self.pdf.line(MARGIN + 45 * mm, self.y - 3, WIDTH - MARGIN, self.y - 3)

    def signature_lines(self):
        self.y -= 50
        half = TEXT_WIDTH / 2 - 10 * mm
        self.pdf.setLineWidth(0.6)
        self.pdf.line(MARGIN, self.y, MARGIN + half, self.y)
        self.pdf.line(WIDTH - MARGIN - half, self.y, WIDTH - MARGIN, self.y)
        self.pdf.setFont("Helvetica", 9)
        self.pdf.drawString(MARGIN, self.y - 12, "Ort, Datum")
        self.pdf.drawString(WIDTH - MARGIN - half, self.y - 12, "Unterschrift")
        self.pdf.setFont("Helvetica", 8)
        self.pdf.drawString(
            WIDTH - MARGIN - half,
            self.y - 23,
            "kontoinhabende bzw. vertretungsberechtigte Person",
        )


def _mandate_paragraphs(creditor: str) -> tuple[str, str]:
    """The authorization and the refund notice of a recurring core direct
    debit mandate."""
    return (
        f"Ich ermächtige / Wir ermächtigen {creditor}, Zahlungen aus der oben "
        "genannten Vereinbarung von meinem / unserem Konto mittels Lastschrift "
        "einzuziehen. Zugleich weise ich mein / weisen wir unser Kreditinstitut "
        f"an, die von {creditor} auf mein / unser Konto gezogenen Lastschriften "
        "einzulösen. Über Betrag und Termin der Einzüge informieren wir vorab "
        "per E-Mail.",
        "Hinweis: Ich kann / Wir können innerhalb von acht Wochen, beginnend mit "
        "dem Belastungsdatum, die Erstattung des belasteten Betrages verlangen. "
        "Es gelten dabei die mit meinem / unserem Kreditinstitut vereinbarten "
        "Bedingungen.",
    )


def mandate_statement(agreement) -> list[str]:
    """What a mandate of the agreement says apart from the debtor's data and
    the reference. Shown where a mandate is signed online, so that the
    signer has its content in front of them."""
    creditor = settings.SEPA_CREDITOR_NAME
    return [
        f"Zahlungsempfänger: {creditor}, {settings.SEPA_CREDITOR_ADDRESS}",
        f"Gläubiger-Identifikationsnummer: {settings.SEPA_CREDITOR_ID}",
        f"Vereinbarung: {agreement.kind.name}",
        *_mandate_paragraphs(creditor),
    ]


@dataclass(frozen=True)
class MandateSigning:
    """Where, when and by whom a mandate is signed online."""

    place: str
    signed_on: date
    name: str


def render_mandate(mandate, signing: MandateSigning | None = None) -> bytes:
    """One page: creditor, reference, standard wording and debtor data.

    Without ``signing`` it ends with empty lines for place, date and
    signature, to be signed on paper. With it, place and date are filled in
    and the signature line points to the signature page that follows."""
    agreement = mandate.agreement
    organization = agreement.organization
    creditor = settings.SEPA_CREDITOR_NAME
    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4)
    pdf.setTitle(f"SEPA-Lastschriftmandat {mandate.reference}")
    page = _Page(pdf)

    page.text("SEPA-Lastschriftmandat", size=16, bold=True, gap=8)
    page.text("für wiederkehrende Zahlungen (SEPA-Basislastschrift)", gap=12)
    page.text("Zahlungsempfänger", size=9, bold=True, gap=0)
    page.text(creditor, gap=0)
    page.text(settings.SEPA_CREDITOR_ADDRESS, gap=0)
    page.text(f"Gläubiger-Identifikationsnummer: {settings.SEPA_CREDITOR_ID}", gap=0)
    page.text(f"Mandatsreferenz: {mandate.reference}", bold=True, gap=0)
    page.text(f"Vereinbarung: {agreement.kind.name}", gap=12)

    authorization, refund_notice = _mandate_paragraphs(creditor)
    page.text(authorization)
    page.text(refund_notice, gap=12)

    page.text("Zahlungspflichtige/r", size=9, bold=True, gap=0)
    page.row("Organisation", organization.name)
    page.row("Anschrift", organization_address(organization))
    page.row("Kontoinhaber*in", mandate.account_holder)
    page.row("Kreditinstitut", mandate.bank_name)
    page.row("IBAN", _grouped_iban(mandate.iban))
    page.row("BIC", mandate.bic)
    if signing is None:
        page.signature_lines()
    else:
        page.y -= 12
        page.row("Ort, Datum", f"{signing.place}, {format_date(signing.signed_on)}")
        page.row(
            "Unterschrift",
            f"Elektronisch unterzeichnet von {signing.name}, siehe Unterschriftsseite",
        )

    pdf.showPage()
    pdf.save()
    return output.getvalue()
