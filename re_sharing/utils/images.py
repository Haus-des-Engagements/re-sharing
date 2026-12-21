"""Helpers for images uploaded by users."""

from io import BytesIO
from pathlib import Path

from django.core.files.base import ContentFile
from PIL import Image
from PIL import ImageOps
from PIL import UnidentifiedImageError

WEBP_QUALITY = 85


def resize_image(file, max_edge: int) -> ContentFile:
    """
    Return ``file`` as a WebP image whose longer edge is at most ``max_edge``
    pixels. Smaller images keep their size. Transparency is kept, the
    orientation set by a camera is applied and all metadata is dropped. Of an
    animation only the first frame is kept.

    Raises ``ValueError`` when ``file`` is not an image Pillow can read.
    """
    file.seek(0)
    try:
        image = Image.open(file)
        image = ImageOps.exif_transpose(image)
        has_alpha = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
        image = image.convert("RGBA" if has_alpha else "RGB")
    except (UnidentifiedImageError, OSError) as error:
        message = "The file is not an image that can be read."
        raise ValueError(message) from error

    image.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)

    output = BytesIO()
    image.save(output, format="WEBP", quality=WEBP_QUALITY, method=6)
    name = Path(getattr(file, "name", None) or "image").stem
    return ContentFile(output.getvalue(), name=f"{name}.webp")
