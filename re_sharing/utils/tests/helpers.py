import base64
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from reportlab.pdfgen import canvas


def png_bytes(size=(40, 20)) -> bytes:
    output = BytesIO()
    Image.new("RGBA", size, (0, 0, 0, 255)).save(output, format="PNG")
    return output.getvalue()


def data_url(content: bytes, mime="image/png") -> str:
    return f"data:{mime};base64,{base64.b64encode(content).decode()}"


def signature_data(name="Ada Example") -> dict:
    """Form data of a typed name and a drawn signature."""
    return {"signature_name": name, "signature_image": data_url(png_bytes())}


def pdf_bytes(pages=1) -> bytes:
    """A PDF that can be read, with ``Source page <n>`` on each page."""
    output = BytesIO()
    pdf = canvas.Canvas(output)
    for number in range(pages):
        pdf.drawString(72, 720, f"Source page {number + 1}")
        pdf.showPage()
    pdf.save()
    return output.getvalue()


def readable_pdf_file(name="signed.pdf", pages=1):
    return SimpleUploadedFile(name, pdf_bytes(pages), content_type="application/pdf")


def image_file(  # noqa: PLR0913
    name=None,
    size=(40, 20),
    mode="RGB",
    color=None,
    image_format="PNG",
    orientation=None,
    *,
    noise=False,
) -> SimpleUploadedFile:
    """
    An uploaded image. ``noise`` fills it with random pixels, so it does not
    compress to almost nothing. ``orientation`` sets the EXIF orientation.
    """
    if noise:
        image = Image.effect_noise(size, 80).convert(mode)
    elif color is None:
        image = Image.new(mode, size)
    else:
        image = Image.new(mode, size, color)
    options = {}
    if orientation is not None:
        exif = Image.Exif()
        exif[0x0112] = orientation
        options["exif"] = exif
    output = BytesIO()
    image.save(output, format=image_format, **options)
    extension = image_format.lower()
    return SimpleUploadedFile(
        name or f"image.{extension}",
        output.getvalue(),
        content_type=f"image/{extension}",
    )
