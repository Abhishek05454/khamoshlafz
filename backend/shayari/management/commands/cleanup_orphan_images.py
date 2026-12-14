from django.core.management.base import BaseCommand
from django.core.files.storage import default_storage

from accounts.models import User
from common.image_lifecycle import reconcile_unreferenced_images
from shayari.models import Shayari


class Command(BaseCommand):
    help = "Remove unreferenced profile and featured images older than a safety period."

    def add_arguments(self, parser):
        parser.add_argument(
            "--older-than-hours",
            type=int,
            default=24,
            help="Only delete unreferenced images older than this many hours (default: 24).",
        )

    def handle(self, *args, **options):
        older_than = max(options["older_than_hours"], 1) * 60 * 60
        deleted = []
        for model, field_name, prefix in (
            (User, "profile_image", "profile-images"),
            (Shayari, "featured_image", "shayari-images"),
        ):
            deleted.extend(
                reconcile_unreferenced_images(
                    default_storage,
                    model,
                    field_name,
                    prefix,
                    older_than,
                )
            )
        self.stdout.write(f"Removed {len(deleted)} unreferenced image file(s).")