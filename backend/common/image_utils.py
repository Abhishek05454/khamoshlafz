import warnings
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from PIL import Image, UnidentifiedImageError

MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000

validate_bcp47_language = RegexValidator(
    regex=(
        r"^(?:[A-Za-z]{2,3}(?:-[A-Za-z]{3}){0,3}|[A-Za-z]{4}|[A-Za-z]{5,8})"
        r"(?:-[A-Za-z]{4})?(?:-(?:[A-Za-z]{2}|[0-9]{3}))?"
        r"(?:-(?:[A-Za-z0-9]{5,8}|[0-9][A-Za-z0-9]{3}))*"
        r"(?:-[A-WY-Za-wy-z0-9](?:-[A-Za-z0-9]{2,8})+)*"
        r"(?:-x(?:-[A-Za-z0-9]{1,8})+)?$"
    ),
    message="Enter a valid BCP 47 language tag.",
    code="invalid_language_tag",
)

_IMAGE_FORMATS = {
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "WEBP": ("image/webp", ".webp"),
}


def inspect_image(uploaded_file):
    size = getattr(uploaded_file, "size", None)
    if size is None or size > MAX_IMAGE_SIZE:
        raise ValidationError("Image files must be no larger than 5 MB.")

    try:
        uploaded_file.seek(0)
        submitted_mime = getattr(uploaded_file, "content_type", None)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(uploaded_file) as image:
                image_format = image.format
                dimensions = image.size
                format_details = _IMAGE_FORMATS.get(image_format)
                if format_details is None:
                    raise ValidationError("Only JPEG, PNG, and WebP images are supported.")
                if submitted_mime and submitted_mime.lower() != format_details[0]:
                    raise ValidationError("The uploaded image MIME type does not match its content.")
                if (
                    dimensions[0] < 1
                    or dimensions[1] < 1
                    or dimensions[0] * dimensions[1] > MAX_IMAGE_PIXELS
                ):
                    raise ValidationError("Image dimensions are invalid or exceed 25 megapixels.")
                image.verify()
        return image_format
    except ValidationError:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        SyntaxError,
        UnidentifiedImageError,
        ValueError,
    ) as error:
        raise ValidationError("Upload a valid JPEG, PNG, or WebP image.") from error
    finally:
        try:
            uploaded_file.seek(0)
        except (AttributeError, OSError, ValueError):
            pass


def validate_image(uploaded_file):
    inspect_image(uploaded_file)


def profile_image_upload_to(instance, filename):
    extension = _IMAGE_FORMATS[inspect_image(instance.profile_image)][1]
    return f"profile-images/{uuid4().hex}{extension}"


def featured_image_upload_to(instance, filename):
    extension = _IMAGE_FORMATS[inspect_image(instance.featured_image)][1]
    return f"shayari-images/{uuid4().hex}{extension}"