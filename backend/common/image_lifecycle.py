import logging

from django.db import models, transaction
from django.db.models.signals import post_delete, post_save, pre_save

logger = logging.getLogger(__name__)


def _delete_storage_file(storage, name):
    try:
        storage.delete(name)
    except Exception as error:
        logger.error(
            "Could not delete a replaced or removed image from storage (%s).",
            type(error).__name__,
        )


def schedule_file_deletion(storage, name, using=None):
    if name:
        transaction.on_commit(
            lambda: _delete_storage_file(storage, name),
            using=using,
        )


class ImageLifecycleMixin:
    image_lifecycle_fields = ()

    def save(self, *args, **kwargs):
        pending_uploads = []
        for field_name in self.image_lifecycle_fields:
            image = getattr(self, field_name)
            if image and not image._committed:
                pending_uploads.append(image)

        try:
            return super().save(*args, **kwargs)
        except Exception:
            for image in pending_uploads:
                if image._committed and image.name:
                    _delete_storage_file(image.storage, image.name)
            raise


def connect_image_lifecycle(model, field_names):
    def remember_previous_files(
        sender, instance, using, raw=False, update_fields=None, **kwargs
    ):
        previous = {}
        fields_to_persist = set(update_fields) if update_fields is not None else set(field_names)
        instance._image_fields_to_persist = fields_to_persist.intersection(field_names)
        if instance.pk and not raw and instance._image_fields_to_persist:
            values = (
                sender._base_manager.using(using)
                .filter(pk=instance.pk)
                .values_list(*instance._image_fields_to_persist)
                .first()
            )
            if values is not None:
                previous = dict(zip(instance._image_fields_to_persist, values))
        instance._previous_image_names = previous

    def delete_replaced_files(sender, instance, using, **kwargs):
        previous = getattr(instance, "_previous_image_names", {})
        for field_name in getattr(instance, "_image_fields_to_persist", ()):
            old_name = previous.get(field_name)
            new_name = getattr(instance, field_name).name
            if old_name and old_name != new_name:
                storage = sender._meta.get_field(field_name).storage
                schedule_file_deletion(storage, old_name, using=using)
        instance._previous_image_names = {}
        instance._image_fields_to_persist = set()

    def delete_removed_files(sender, instance, using, **kwargs):
        for field_name in field_names:
            name = getattr(instance, field_name).name
            if name:
                storage = sender._meta.get_field(field_name).storage
                schedule_file_deletion(storage, name, using=using)

    prefix = f"image-lifecycle-{model._meta.label_lower}"
    pre_save.connect(
        remember_previous_files,
        sender=model,
        weak=False,
        dispatch_uid=f"{prefix}-pre-save",
    )
    post_save.connect(
        delete_replaced_files,
        sender=model,
        weak=False,
        dispatch_uid=f"{prefix}-post-save",
    )
    post_delete.connect(
        delete_removed_files,
        sender=model,
        weak=False,
        dispatch_uid=f"{prefix}-post-delete",
    )


def reconcile_unreferenced_images(storage, model, field_name, prefix, older_than):
    """Delete aged storage objects in a managed prefix that no row references."""
    import posixpath
    from datetime import timedelta

    from django.utils import timezone

    cutoff = timezone.now() - timedelta(seconds=older_than)
    referenced_names = set(
        model._base_manager.exclude(**{f"{field_name}__exact": ""})
        .values_list(field_name, flat=True)
    )
    deleted = []

    def walk(directory):
        directories, files = storage.listdir(directory)
        for filename in files:
            name = posixpath.join(directory, filename)
            if name in referenced_names:
                continue
            try:
                if storage.get_modified_time(name) < cutoff:
                    storage.delete(name)
                    deleted.append(name)
            except (NotImplementedError, OSError):
                continue
        for child in directories:
            walk(posixpath.join(directory, child))

    try:
        walk(prefix)
    except (FileNotFoundError, NotImplementedError):
        return deleted
    return deleted