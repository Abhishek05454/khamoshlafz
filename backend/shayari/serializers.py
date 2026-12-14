from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models.functions import Lower
from rest_framework import serializers

from .models import Category, Shayari, Tag


class CaseInsensitiveUniqueNameSerializer(serializers.ModelSerializer):
    def _raise_name_conflict(self, error):
        cause = error.__cause__
        constraint_name = getattr(getattr(cause, "diag", None), "constraint_name", None)
        expected_constraint = f"shayari_{self.Meta.model.__name__.lower()}_name_ci_uniq"
        if constraint_name == expected_constraint:
            raise serializers.ValidationError(
                {"name": "This name is already in use."}
            ) from error
        raise error

    def validate_name(self, value):
        queryset = self.Meta.model.objects.annotate(_normalized_name=Lower("name"))
        if self.instance is not None:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.filter(_normalized_name=value.lower()).exists():
            raise serializers.ValidationError("This name is already in use.")
        return value

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return super().create(validated_data)
        except IntegrityError as error:
            self._raise_name_conflict(error)

    def update(self, instance, validated_data):
        try:
            with transaction.atomic():
                return super().update(instance, validated_data)
        except IntegrityError as error:
            self._raise_name_conflict(error)


class ValidatedImageField(serializers.ImageField):
    def to_internal_value(self, data):
        try:
            return super().to_internal_value(data)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error


class CategorySerializer(CaseInsensitiveUniqueNameSerializer):
    class Meta:
        model = Category
        fields = ("id", "name")


class TagSerializer(CaseInsensitiveUniqueNameSerializer):
    class Meta:
        model = Tag
        fields = ("id", "name")


class ShayariSerializer(serializers.ModelSerializer):
    featured_image = ValidatedImageField(required=False)
    title = serializers.CharField(max_length=200, allow_blank=False, required=True)
    content = serializers.CharField(allow_blank=False, required=True)

    class Meta:
        model = Shayari
        fields = (
            "id",
            "title",
            "content",
            "language",
            "slug",
            "status",
            "published_at",
            "author",
            "category",
            "tags",
            "featured_image",
            "image_alt_text",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "status",
            "published_at",
            "author",
            "created_at",
            "updated_at",
        )