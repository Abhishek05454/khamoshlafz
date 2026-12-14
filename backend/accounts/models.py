from django.contrib.auth.models import AbstractUser
from django.db import models

from common.image_lifecycle import ImageLifecycleMixin
from common.image_utils import profile_image_upload_to, validate_image


class User(ImageLifecycleMixin, AbstractUser):
	image_lifecycle_fields = ("profile_image",)

	profile_image = models.ImageField(
		upload_to=profile_image_upload_to,
		validators=[validate_image],
		blank=True,
	)
