from django.conf import settings
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from common.image_lifecycle import ImageLifecycleMixin
from common.image_utils import featured_image_upload_to, validate_bcp47_language, validate_image


class Category(models.Model):
    name = models.CharField(max_length=80)

    class Meta:
        ordering = ("name",)
        constraints = [
            models.UniqueConstraint(Lower("name"), name="shayari_category_name_ci_uniq"),
        ]

    def __str__(self):
        return self.name


class Tag(models.Model):
    name = models.CharField(max_length=50)

    class Meta:
        ordering = ("name",)
        constraints = [
            models.UniqueConstraint(Lower("name"), name="shayari_tag_name_ci_uniq"),
        ]

    def __str__(self):
        return self.name


class Shayari(ImageLifecycleMixin, models.Model):
    image_lifecycle_fields = ("featured_image",)

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"

    title = models.CharField(max_length=200, blank=True)
    content = models.TextField()
    language = models.CharField(max_length=35, validators=[validate_bcp47_language])
    slug = models.SlugField(max_length=220, unique=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(blank=True, null=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="shayari",
        db_index=False,
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        related_name="shayari",
        blank=True,
        null=True,
    )
    tags = models.ManyToManyField(Tag, related_name="shayari", blank=True)
    featured_image = models.ImageField(
        upload_to=featured_image_upload_to,
        validators=[validate_image],
        blank=True,
    )
    image_alt_text = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=("status", "published_at"), name="shayari_status_pub_idx"),
            models.Index(
                fields=("author", "status", "created_at"),
                name="shayari_auth_stat_created_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=("draft", "published")),
                name="shayari_status_valid",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.pk and self.published_at is None:
            previous_timestamp = (
                type(self)._base_manager.filter(pk=self.pk)
                .values_list("published_at", flat=True)
                .first()
            )
            if previous_timestamp is not None:
                self.published_at = previous_timestamp
        if self.status == self.Status.PUBLISHED and self.published_at is None:
            self.published_at = timezone.now()
            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = set(update_fields) | {"published_at"}
        if not self.featured_image and self.image_alt_text:
            self.image_alt_text = ""
            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = set(update_fields) | {"image_alt_text"}
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title or self.slug
