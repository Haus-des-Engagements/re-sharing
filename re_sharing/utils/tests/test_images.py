from io import BytesIO

import pytest
from django.core.files.base import ContentFile
from PIL import Image

from re_sharing.utils.images import resize_image
from re_sharing.utils.tests.helpers import image_file

MAX_EDGE = 512


def open_result(result: ContentFile) -> Image.Image:
    return Image.open(BytesIO(result.read()))


class TestResizeImage:
    def test_large_image_is_scaled_down_keeping_its_proportions(self):
        result = resize_image(image_file(size=(2000, 1000)), max_edge=MAX_EDGE)

        assert open_result(result).size == (512, 256)

    def test_small_image_is_not_enlarged(self):
        result = resize_image(image_file(size=(100, 60)), max_edge=MAX_EDGE)

        assert open_result(result).size == (100, 60)

    def test_result_is_a_webp_file(self):
        result = resize_image(image_file(image_format="JPEG"), max_edge=MAX_EDGE)

        assert result.name.endswith(".webp")
        assert open_result(result).format == "WEBP"

    def test_result_is_much_smaller_than_a_large_upload(self):
        upload = image_file(size=(3000, 3000), noise=True)
        original_size = upload.size

        result = resize_image(upload, max_edge=MAX_EDGE)

        assert result.size < original_size / 10

    def test_transparency_is_kept(self):
        upload = image_file(size=(800, 800), mode="RGBA", color=(255, 0, 0, 0))

        image = open_result(resize_image(upload, max_edge=MAX_EDGE))

        assert image.mode == "RGBA"
        assert image.getpixel((0, 0))[3] == 0

    def test_palette_image_is_converted(self):
        upload = image_file(size=(800, 400), mode="P", image_format="GIF")

        image = open_result(resize_image(upload, max_edge=MAX_EDGE))

        assert image.size == (512, 256)

    def test_orientation_from_the_camera_is_applied(self):
        # Orientation 6: the stored pixels are rotated, a viewer turns them.
        upload = image_file(size=(800, 400), image_format="JPEG", orientation=6)

        image = open_result(resize_image(upload, max_edge=MAX_EDGE))

        assert image.size == (256, 512)

    def test_metadata_is_dropped(self):
        upload = image_file(size=(800, 400), image_format="JPEG", orientation=1)

        image = open_result(resize_image(upload, max_edge=MAX_EDGE))

        assert not image.getexif()

    def test_file_that_is_no_image_is_refused(self):
        with pytest.raises(ValueError, match="image"):
            resize_image(ContentFile(b"not an image", name="logo.png"), MAX_EDGE)
