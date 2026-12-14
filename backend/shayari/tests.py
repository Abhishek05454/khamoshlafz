from datetime import timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, models
from django.db.models.signals import post_delete, post_save, pre_save
from django.test import SimpleTestCase, override_settings
from django.test import TestCase as DatabaseTestCase
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.exceptions import ValidationError as SerializerValidationError
from rest_framework.test import APIClient

from common.image_lifecycle import (
	ImageLifecycleMixin,
	reconcile_unreferenced_images,
	schedule_file_deletion,
)
from common.image_utils import (
	MAX_IMAGE_PIXELS,
	MAX_IMAGE_SIZE,
	featured_image_upload_to,
	inspect_image,
	profile_image_upload_to,
	validate_image,
)
from .models import Category, Shayari, Tag
from .serializers import CategorySerializer, ShayariSerializer, TagSerializer


class CategoryApiTests(DatabaseTestCase):
	def setUp(self):
		self.category_url = "/api/categories/"
		self.admin_user = get_user_model().objects.create_user(
			username="category-admin",
			password="A-strong-Test-Password-467!",
			is_staff=True,
		)
		self.regular_user = get_user_model().objects.create_user(
			username="category-reader",
			password="A-strong-Test-Password-467!",
		)

	def test_public_listing_returns_id_and_name(self):
		category = Category.objects.create(name="Ghazal")
		response = self.client.get(self.category_url)
		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.json()["count"], 1)
		self.assertEqual(response.json()["results"], [{"id": category.pk, "name": "Ghazal"}])

	def test_public_listing_is_paginated_and_ordered(self):
		for name in ("Zindagi", "Ghazal", "Ishq"):
			Category.objects.create(name=name)
		response = self.client.get(self.category_url, {"page_size": 2})
		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.json()["count"], 3)
		self.assertEqual([item["name"] for item in response.json()["results"]], ["Ghazal", "Ishq"])
		self.assertIsNotNone(response.json()["next"])

	def test_public_detail_returns_category_and_missing_detail_is_404(self):
		category = Category.objects.create(name="Nazm")
		response = self.client.get(f"{self.category_url}{category.pk}/")
		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.json(), {"id": category.pk, "name": "Nazm"})
		self.assertEqual(self.client.get(f"{self.category_url}999999/").status_code, 404)

	def test_staff_can_create_update_and_delete_categories(self):
		self.client.force_login(self.admin_user)
		created = self.client.post(self.category_url, {"name": "Love"}, content_type="application/json")
		self.assertEqual(created.status_code, 201)
		category_id = created.json()["id"]

		updated = self.client.patch(
			f"{self.category_url}{category_id}/",
			{"name": "Romance"},
			content_type="application/json",
		)
		self.assertEqual(updated.status_code, 200)
		self.assertEqual(updated.json()["name"], "Romance")

		deleted = self.client.delete(f"{self.category_url}{category_id}/")
		self.assertEqual(deleted.status_code, 204)
		self.assertFalse(Category.objects.filter(pk=category_id).exists())

	def test_anonymous_and_non_staff_users_cannot_write(self):
		self.assertEqual(
			self.client.post(self.category_url, {"name": "Anonymous"}, content_type="application/json").status_code,
			403,
		)
		category = Category.objects.create(name="Existing")
		self.client.force_login(self.regular_user)
		self.assertEqual(
			self.client.post(self.category_url, {"name": "Reader"}, content_type="application/json").status_code,
			403,
		)
		self.assertEqual(
			self.client.patch(
				f"{self.category_url}{category.pk}/",
				{"name": "Changed"},
				content_type="application/json",
			).status_code,
			403,
		)
		self.assertEqual(self.client.delete(f"{self.category_url}{category.pk}/").status_code, 403)

	def test_duplicate_name_with_different_case_returns_validation_error(self):
		Category.objects.create(name="Ghazal")
		self.client.force_login(self.admin_user)
		response = self.client.post(
			self.category_url,
			{"name": "ghazal"},
			content_type="application/json",
		)
		self.assertEqual(response.status_code, 400)
		self.assertIn("name", response.json())

	def test_category_deletion_preserves_shayari_and_clears_category(self):
		category = Category.objects.create(name="Classic")
		shayari = Shayari.objects.create(
			title="A verse",
			content="Two lines of poetry",
			language="en",
			slug="a-verse",
			author=self.admin_user,
			category=category,
		)
		self.client.force_login(self.admin_user)
		response = self.client.delete(f"{self.category_url}{category.pk}/")
		self.assertEqual(response.status_code, 204)
		shayari.refresh_from_db()
		self.assertIsNone(shayari.category)


class TagApiTests(DatabaseTestCase):
	def setUp(self):
		self.tag_url = "/api/tags/"
		self.admin_user = get_user_model().objects.create_user(
			username="tag-admin",
			password="A-strong-Test-Password-467!",
			is_staff=True,
		)
		self.regular_user = get_user_model().objects.create_user(
			username="tag-reader",
			password="A-strong-Test-Password-467!",
		)

	def test_public_listing_returns_id_and_name(self):
		tag = Tag.objects.create(name="Romantic")
		response = self.client.get(self.tag_url)
		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.json()["count"], 1)
		self.assertEqual(response.json()["results"], [{"id": tag.pk, "name": "Romantic"}])

	def test_public_listing_is_paginated_and_ordered(self):
		for name in ("Zindagi", "Ghazal", "Ishq"):
			Tag.objects.create(name=name)
		response = self.client.get(self.tag_url, {"page_size": 2})
		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.json()["count"], 3)
		self.assertEqual([item["name"] for item in response.json()["results"]], ["Ghazal", "Ishq"])
		self.assertIsNotNone(response.json()["next"])

	def test_public_detail_returns_tag_and_missing_detail_is_404(self):
		tag = Tag.objects.create(name="Nazm")
		response = self.client.get(f"{self.tag_url}{tag.pk}/")
		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.json(), {"id": tag.pk, "name": "Nazm"})
		self.assertEqual(self.client.get(f"{self.tag_url}999999/").status_code, 404)

	def test_staff_can_create_update_and_delete_tags(self):
		self.client.force_login(self.admin_user)
		created = self.client.post(self.tag_url, {"name": "Love"}, content_type="application/json")
		self.assertEqual(created.status_code, 201)
		tag_id = created.json()["id"]

		updated = self.client.patch(
			f"{self.tag_url}{tag_id}/",
			{"name": "Romance"},
			content_type="application/json",
		)
		self.assertEqual(updated.status_code, 200)
		self.assertEqual(updated.json()["name"], "Romance")

		deleted = self.client.delete(f"{self.tag_url}{tag_id}/")
		self.assertEqual(deleted.status_code, 204)
		self.assertFalse(Tag.objects.filter(pk=tag_id).exists())

	def test_anonymous_and_non_staff_users_cannot_write(self):
		self.assertEqual(
			self.client.post(self.tag_url, {"name": "Anonymous"}, content_type="application/json").status_code,
			403,
		)
		tag = Tag.objects.create(name="Existing")
		self.client.force_login(self.regular_user)
		self.assertEqual(
			self.client.post(self.tag_url, {"name": "Reader"}, content_type="application/json").status_code,
			403,
		)
		self.assertEqual(
			self.client.patch(
				f"{self.tag_url}{tag.pk}/",
				{"name": "Changed"},
				content_type="application/json",
			).status_code,
			403,
		)
		self.assertEqual(self.client.delete(f"{self.tag_url}{tag.pk}/").status_code, 403)

	def test_duplicate_name_with_different_case_returns_validation_error(self):
		Tag.objects.create(name="Ghazal")
		self.client.force_login(self.admin_user)
		response = self.client.post(
			self.tag_url,
			{"name": "ghazal"},
			content_type="application/json",
		)
		self.assertEqual(response.status_code, 400)
		self.assertIn("name", response.json())

	def test_tag_deletion_removes_association_but_preserves_shayari(self):
		tag = Tag.objects.create(name="Classic")
		shayari = Shayari.objects.create(
			title="A verse",
			content="Two lines of poetry",
			language="en",
			slug="tagged-verse",
			author=self.admin_user,
		)
		shayari.tags.add(tag)
		self.client.force_login(self.admin_user)
		response = self.client.delete(f"{self.tag_url}{tag.pk}/")
		self.assertEqual(response.status_code, 204)
		shayari.refresh_from_db()
		self.assertTrue(Shayari.objects.filter(pk=shayari.pk).exists())
		self.assertEqual(shayari.tags.count(), 0)


class ShayariApiTests(DatabaseTestCase):
	def setUp(self):
		self.collection_url = "/api/shayari/"
		self.owner = get_user_model().objects.create_user(
			username="shayari-owner",
			password="A-strong-Test-Password-467!",
		)
		self.other_user = get_user_model().objects.create_user(
			username="shayari-other",
			password="A-strong-Test-Password-467!",
		)
		self.staff_user = get_user_model().objects.create_user(
			username="shayari-staff",
			password="A-strong-Test-Password-467!",
			is_staff=True,
		)

	def payload(self, slug="new-verse", **overrides):
		data = {
			"title": "A new verse",
			"content": "Words held softly",
			"language": "en",
			"slug": slug,
		}
		data.update(overrides)
		return data

	def create_shayari(self, *, author=None, slug="sample-verse", status=Shayari.Status.DRAFT):
		return Shayari.objects.create(
			title="Sample verse",
			content="A sample poem",
			language="en",
			slug=slug,
			author=author or self.owner,
			status=status,
		)

	def test_public_list_and_detail_expose_published_only(self):
		published = self.create_shayari(status=Shayari.Status.PUBLISHED)
		draft = self.create_shayari(slug="private-draft")

		listing = self.client.get(self.collection_url)
		self.assertEqual(listing.status_code, 200)
		self.assertEqual([item["id"] for item in listing.json()["results"]], [published.pk])
		self.assertEqual(self.client.get(f"{self.collection_url}{published.pk}/").status_code, 200)
		self.assertEqual(self.client.get(f"{self.collection_url}{draft.pk}/").status_code, 404)
		self.assertEqual(self.client.get(f"{self.collection_url}999999/").status_code, 404)

	def test_my_list_requires_auth_and_contains_only_current_authors_records(self):
		owned = self.create_shayari()
		self.create_shayari(author=self.other_user, slug="other-author-draft")
		self.assertEqual(self.client.get(f"{self.collection_url}my/").status_code, 403)

		self.client.force_login(self.owner)
		response = self.client.get(f"{self.collection_url}my/")
		self.assertEqual(response.status_code, 200)
		self.assertEqual([item["id"] for item in response.json()["results"]], [owned.pk])

	def test_create_forces_draft_and_ignores_author_and_publication_fields(self):
		self.client.force_login(self.owner)
		data = self.payload(
			status="published",
			author=self.other_user.pk,
			published_at="2020-01-01T00:00:00Z",
		)
		response = self.client.post(self.collection_url, data, content_type="application/json")
		self.assertEqual(response.status_code, 201)
		created = Shayari.objects.get(pk=response.json()["id"])
		self.assertEqual(created.author, self.owner)
		self.assertEqual(created.status, Shayari.Status.DRAFT)
		self.assertIsNone(created.published_at)
		self.assertNotIn("password", response.json())

	def test_create_requires_auth_title_content_and_valid_bcp47_language(self):
		self.assertEqual(
			self.client.post(self.collection_url, self.payload(), content_type="application/json").status_code,
			403,
		)
		self.client.force_login(self.owner)
		for data, expected_field in (
			(self.payload(title=""), "title"),
			(self.payload(content=""), "content"),
			(self.payload(language="en_US"), "language"),
		):
			with self.subTest(field=expected_field):
				response = self.client.post(self.collection_url, data, content_type="application/json")
				self.assertEqual(response.status_code, 400)
				self.assertIn(expected_field, response.json())

	def test_create_validates_category_tag_and_slug_references(self):
		self.client.force_login(self.owner)
		category = Category.objects.create(name="Ghazal")
		tag = Tag.objects.create(name="Romantic")
		created = self.client.post(
			self.collection_url,
			self.payload(category=category.pk, tags=[tag.pk]),
			content_type="application/json",
		)
		self.assertEqual(created.status_code, 201)
		item = Shayari.objects.get(pk=created.json()["id"])
		self.assertEqual(item.category, category)
		self.assertEqual(list(item.tags.all()), [tag])

		invalid_reference = self.client.post(
			self.collection_url,
			self.payload(slug="invalid-reference", category=999999, tags=[999999]),
			content_type="application/json",
		)
		self.assertEqual(invalid_reference.status_code, 400)
		self.assertIn("category", invalid_reference.json())
		self.assertIn("tags", invalid_reference.json())

		duplicate_slug = self.client.post(
			self.collection_url,
			self.payload(slug=item.slug),
			content_type="application/json",
		)
		self.assertEqual(duplicate_slug.status_code, 400)
		self.assertIn("slug", duplicate_slug.json())

	def test_owner_can_update_delete_but_other_users_and_staff_cannot(self):
		item = self.create_shayari()
		self.client.force_login(self.other_user)
		self.assertEqual(
			self.client.patch(
				f"{self.collection_url}{item.pk}/",
				{"title": "Taken over"},
				content_type="application/json",
			).status_code,
			404,
		)
		self.assertEqual(self.client.delete(f"{self.collection_url}{item.pk}/").status_code, 404)
		self.assertEqual(self.client.post(f"{self.collection_url}{item.pk}/publish/").status_code, 404)

		self.client.force_login(self.staff_user)
		self.assertEqual(self.client.delete(f"{self.collection_url}{item.pk}/").status_code, 404)

		self.client.force_login(self.owner)
		updated = self.client.patch(
			f"{self.collection_url}{item.pk}/",
			{"title": "Updated verse", "author": self.other_user.pk, "status": "published"},
			content_type="application/json",
		)
		self.assertEqual(updated.status_code, 200)
		item.refresh_from_db()
		self.assertEqual(item.title, "Updated verse")
		self.assertEqual(item.author, self.owner)
		self.assertEqual(item.status, Shayari.Status.DRAFT)
		self.assertIsNone(item.published_at)
		self.assertEqual(self.client.delete(f"{self.collection_url}{item.pk}/").status_code, 204)

	def test_publish_unpublish_preserves_first_publication_timestamp(self):
		item = self.create_shayari()
		self.client.force_login(self.owner)
		published = self.client.post(f"{self.collection_url}{item.pk}/publish/")
		self.assertEqual(published.status_code, 200)
		item.refresh_from_db()
		first_published_at = item.published_at
		self.assertEqual(item.status, Shayari.Status.PUBLISHED)
		self.assertIsNotNone(first_published_at)

		unpublished = self.client.post(f"{self.collection_url}{item.pk}/unpublish/")
		self.assertEqual(unpublished.status_code, 200)
		item.refresh_from_db()
		self.assertEqual(item.status, Shayari.Status.DRAFT)
		self.assertEqual(item.published_at, first_published_at)

		self.client.post(f"{self.collection_url}{item.pk}/publish/")
		item.refresh_from_db()
		self.assertEqual(item.published_at, first_published_at)

	def test_public_search_matches_title_and_content_case_insensitively(self):
		title_match = self.create_shayari(
			slug="title-search-match",
			status=Shayari.Status.PUBLISHED,
		)
		title_match.title = "Moonlit Ghazal"
		title_match.save(update_fields={"title"})
		content_match = self.create_shayari(
			slug="content-search-match",
			status=Shayari.Status.PUBLISHED,
		)
		content_match.content = "Whispers beside the RIVER"
		content_match.save(update_fields={"content"})
		self.create_shayari(slug="search-draft")

		for term, expected_id in (("MOONLIT", title_match.pk), ("river", content_match.pk)):
			with self.subTest(term=term):
				response = self.client.get(self.collection_url, {"search": term})
				self.assertEqual(response.status_code, 200)
				self.assertEqual([item["id"] for item in response.json()["results"]], [expected_id])

	def test_empty_search_returns_published_results(self):
		published = self.create_shayari(status=Shayari.Status.PUBLISHED)
		self.create_shayari(slug="empty-search-draft")
		response = self.client.get(self.collection_url, {"search": "   "})
		self.assertEqual(response.status_code, 200)
		self.assertEqual([item["id"] for item in response.json()["results"]], [published.pk])

	def test_category_id_filter_only_returns_published_matches(self):
		category = Category.objects.create(name="Ghazal")
		matched = self.create_shayari(slug="category-match", status=Shayari.Status.PUBLISHED)
		matched.category = category
		matched.save(update_fields={"category"})
		unmatched = self.create_shayari(slug="category-other", status=Shayari.Status.PUBLISHED)
		draft = self.create_shayari(slug="category-draft")
		draft.category = category
		draft.save(update_fields={"category"})

		response = self.client.get(self.collection_url, {"category": category.pk})
		self.assertEqual(response.status_code, 200)
		self.assertEqual([item["id"] for item in response.json()["results"]], [matched.pk])
		self.assertNotIn(unmatched.pk, [item["id"] for item in response.json()["results"]])

	def test_tag_filter_accepts_multiple_ids_and_deduplicates_results(self):
		first_tag = Tag.objects.create(name="Moon")
		second_tag = Tag.objects.create(name="Night")
		matched = self.create_shayari(slug="multi-tag-match", status=Shayari.Status.PUBLISHED)
		matched.tags.add(first_tag, second_tag)
		draft = self.create_shayari(slug="multi-tag-draft")
		draft.tags.add(first_tag, second_tag)

		response = self.client.get(
			self.collection_url,
			[("tag", str(first_tag.pk)), ("tag", str(second_tag.pk))],
		)
		self.assertEqual(response.status_code, 200)
		result_ids = [item["id"] for item in response.json()["results"]]
		self.assertEqual(result_ids, [matched.pk])
		self.assertEqual(len(result_ids), len(set(result_ids)))

	def test_tag_filter_accepts_comma_separated_ids(self):
		first_tag = Tag.objects.create(name="Dawn")
		second_tag = Tag.objects.create(name="Light")
		matched = self.create_shayari(slug="comma-tag-match", status=Shayari.Status.PUBLISHED)
		matched.tags.add(first_tag, second_tag)
		response = self.client.get(
			self.collection_url,
			{"tag": f"{first_tag.pk},{second_tag.pk}"},
		)
		self.assertEqual(response.status_code, 200)
		self.assertEqual([item["id"] for item in response.json()["results"]], [matched.pk])

	def test_language_filter_is_case_insensitive_and_excludes_drafts(self):
		matched = self.create_shayari(slug="language-match", status=Shayari.Status.PUBLISHED)
		matched.language = "en-US"
		matched.save(update_fields={"language"})
		draft = self.create_shayari(slug="language-draft")
		draft.language = "en-US"
		draft.save(update_fields={"language"})
		response = self.client.get(self.collection_url, {"language": "EN-us"})
		self.assertEqual(response.status_code, 200)
		self.assertEqual([item["id"] for item in response.json()["results"]], [matched.pk])

	def test_featured_endpoint_returns_only_published_items_with_images(self):
		featured = self.create_shayari(slug="featured-published", status=Shayari.Status.PUBLISHED)
		featured.featured_image = "shayari-images/featured.jpg"
		featured.save(update_fields={"featured_image"})
		self.create_shayari(slug="unfeatured-published", status=Shayari.Status.PUBLISHED)
		draft = self.create_shayari(slug="featured-draft")
		draft.featured_image = "shayari-images/draft.jpg"
		draft.save(update_fields={"featured_image"})

		response = self.client.get(f"{self.collection_url}featured/")
		self.assertEqual(response.status_code, 200)
		self.assertEqual([item["id"] for item in response.json()["results"]], [featured.pk])
		self.assertEqual(
			self.client.post(
				f"{self.collection_url}featured/",
				self.payload(slug="featured-post-not-allowed"),
				content_type="application/json",
			).status_code,
			405,
		)

	def test_ordering_accepts_newest_and_oldest_only(self):
		oldest = self.create_shayari(slug="oldest", status=Shayari.Status.PUBLISHED)
		middle = self.create_shayari(slug="middle", status=Shayari.Status.PUBLISHED)
		newest = self.create_shayari(slug="newest", status=Shayari.Status.PUBLISHED)
		oldest.published_at = timezone.now() - timedelta(days=3)
		oldest.save(update_fields={"published_at"})
		middle.published_at = timezone.now() - timedelta(days=2)
		middle.save(update_fields={"published_at"})
		newest.published_at = timezone.now() - timedelta(days=1)
		newest.save(update_fields={"published_at"})

		newest_response = self.client.get(self.collection_url)
		oldest_response = self.client.get(self.collection_url, {"ordering": "oldest"})
		self.assertEqual([item["id"] for item in newest_response.json()["results"]], [newest.pk, middle.pk, oldest.pk])
		self.assertEqual([item["id"] for item in oldest_response.json()["results"]], [oldest.pk, middle.pk, newest.pk])
		invalid = self.client.get(self.collection_url, {"ordering": "title"})
		self.assertEqual(invalid.status_code, 400)
		self.assertIn("ordering", invalid.json())

	def test_invalid_filter_values_return_validation_errors(self):
		for params, field in (
			({"category": "not-an-id"}, "category"),
			({"tag": "1,nope"}, "tag"),
			({"language": "en_US"}, "language"),
		):
			with self.subTest(params=params):
				response = self.client.get(self.collection_url, params)
				self.assertEqual(response.status_code, 400)
				self.assertIn(field, response.json())

	def test_pagination_and_anonymous_access_for_public_discovery(self):
		for index in range(3):
			self.create_shayari(
				slug=f"page-item-{index}",
				status=Shayari.Status.PUBLISHED,
			)
		self.create_shayari(slug="page-draft")
		for endpoint in (self.collection_url, f"{self.collection_url}featured/"):
			with self.subTest(endpoint=endpoint):
				response = self.client.get(endpoint, {"page_size": 2})
				self.assertEqual(response.status_code, 200)
				self.assertLessEqual(len(response.json()["results"]), 2)
				self.assertEqual(response.json()["count"], 3 if endpoint == self.collection_url else 0)
				self.assertTrue(
					all(item["status"] == Shayari.Status.PUBLISHED for item in response.json()["results"])
				)

	def test_every_public_discovery_path_keeps_drafts_private(self):
		published = self.create_shayari(slug="public-visible", status=Shayari.Status.PUBLISHED)
		draft = self.create_shayari(slug="public-private")
		endpoints = (
			(self.collection_url, {}),
			(self.collection_url, {"search": "Sample"}),
			(self.collection_url, {"language": "en"}),
			(f"{self.collection_url}featured/", {}),
		)
		for endpoint, params in endpoints:
			with self.subTest(endpoint=endpoint, params=params):
				response = self.client.get(endpoint, params)
				self.assertEqual(response.status_code, 200)
				ids = [item["id"] for item in response.json()["results"]]
				self.assertNotIn(draft.pk, ids)
				if endpoint == self.collection_url and not params:
					self.assertIn(published.pk, ids)

	def test_image_upload_replacement_and_no_replacement_preserve_lifecycle(self):
		with TemporaryDirectory() as media_root:
			storage_config = {
				"default": {
					"BACKEND": "django.core.files.storage.FileSystemStorage",
					"OPTIONS": {"location": media_root},
				},
				"staticfiles": settings.STORAGES["staticfiles"],
			}
			with override_settings(STORAGES=storage_config):
				from django.core.files.storage import storages

				storages._storages.clear()
				api_client = APIClient()
				api_client.force_login(self.owner)
				created = api_client.post(
					self.collection_url,
					self.payload(featured_image=make_image_upload()),
					format="multipart",
				)
				self.assertEqual(created.status_code, 201, created.data)
				item = Shayari.objects.get(pk=created.data["id"])
				field_storage = item.featured_image.storage
				old_name = item.featured_image.name
				self.assertTrue(field_storage.exists(old_name))

				unchanged = api_client.patch(
					f"{self.collection_url}{item.pk}/",
					data='{"title": "No image replacement"}',
					content_type="application/json",
				)
				self.assertEqual(unchanged.status_code, 200)
				item.refresh_from_db()
				self.assertEqual(item.featured_image.name, old_name)
				self.assertTrue(field_storage.exists(old_name))

				with self.captureOnCommitCallbacks(execute=True):
					replaced = api_client.patch(
						f"{self.collection_url}{item.pk}/",
						{"featured_image": make_image_upload()},
						format="multipart",
					)
				self.assertEqual(replaced.status_code, 200, replaced.data)
				item.refresh_from_db()
				new_name = item.featured_image.name
				self.assertNotEqual(new_name, old_name)
				self.assertFalse(field_storage.exists(old_name))
				self.assertTrue(field_storage.exists(new_name))

				with self.captureOnCommitCallbacks(execute=True):
					deleted = api_client.delete(f"{self.collection_url}{item.pk}/")
				self.assertEqual(deleted.status_code, 204)
				self.assertFalse(field_storage.exists(new_name))
				storages._storages.clear()


def make_image_upload(image_format="PNG", content_type="image/png", size=(2, 2)):
	image_buffer = BytesIO()
	image = Image.new("RGB", size, color="red")
	image.save(image_buffer, format=image_format)
	extension = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[image_format]
	return SimpleUploadedFile(
		f"user-supplied-name.{extension}",
		image_buffer.getvalue(),
		content_type=content_type,
	)


class ImageValidationTests(SimpleTestCase):
	def test_accepts_jpeg_png_and_webp(self):
		for image_format, content_type in (
			("JPEG", "image/jpeg"),
			("PNG", "image/png"),
			("WEBP", "image/webp"),
		):
			with self.subTest(image_format=image_format):
				self.assertEqual(inspect_image(make_image_upload(image_format, content_type)), image_format)

	def test_rejects_mime_type_that_does_not_match_image(self):
		with self.assertRaisesMessage(ValidationError, "MIME type does not match"):
			validate_image(make_image_upload("PNG", "image/jpeg"))

	def test_rejects_invalid_image_content(self):
		upload = SimpleUploadedFile("invalid.png", b"not an image", content_type="image/png")
		with self.assertRaisesMessage(ValidationError, "valid JPEG, PNG, or WebP"):
			validate_image(upload)

	def test_rejects_files_over_five_megabytes(self):
		upload = SimpleUploadedFile(
			"large.png",
			b"0" * (MAX_IMAGE_SIZE + 1),
			content_type="image/png",
		)
		with self.assertRaisesMessage(ValidationError, "no larger than 5 MB"):
			validate_image(upload)

	def test_rejects_images_over_dimension_limit(self):
		image = MagicMock()
		image.__enter__.return_value = image
		image.format = "PNG"
		image.size = (MAX_IMAGE_PIXELS + 1, 1)
		with patch("common.image_utils.Image.open", return_value=image):
			with self.assertRaisesMessage(ValidationError, "dimensions are invalid"):
				validate_image(SimpleUploadedFile("large.png", b"x", content_type="image/png"))

	def test_upload_paths_use_unique_uuids_and_detected_extensions(self):
		upload_one = make_image_upload()
		upload_two = make_image_upload()
		first_path = featured_image_upload_to(
			SimpleNamespace(featured_image=upload_one), "untrusted.png"
		)
		second_path = featured_image_upload_to(
			SimpleNamespace(featured_image=upload_two), "untrusted.png"
		)
		self.assertRegex(Path(first_path).name, r"^[0-9a-f]{32}\.png$")
		self.assertNotEqual(first_path, second_path)

	def test_profile_and_featured_images_use_separate_paths(self):
		profile_path = profile_image_upload_to(
			SimpleNamespace(profile_image=make_image_upload()), "profile.png"
		)
		featured_path = featured_image_upload_to(
			SimpleNamespace(featured_image=make_image_upload()), "featured.png"
		)
		self.assertTrue(profile_path.startswith("profile-images/"))
		self.assertTrue(featured_path.startswith("shayari-images/"))


class ModelSchemaTests(SimpleTestCase):
	def test_shayari_relationships_and_indexes(self):
		author_field = Shayari._meta.get_field("author")
		category_field = Shayari._meta.get_field("category")
		self.assertIs(author_field.remote_field.on_delete, models.PROTECT)
		self.assertIs(category_field.remote_field.on_delete, models.SET_NULL)
		self.assertTrue(category_field.null)
		self.assertTrue(Shayari._meta.get_field("slug").unique)
		self.assertEqual(
			{tuple(index.fields) for index in Shayari._meta.indexes},
			{("status", "published_at"), ("author", "status", "created_at")},
		)
		status_constraint = next(
			constraint
			for constraint in Shayari._meta.constraints
			if constraint.name == "shayari_status_valid"
		)
		self.assertIsInstance(status_constraint, models.CheckConstraint)

	def test_language_validator_accepts_bcp47_and_rejects_invalid_tags(self):
		validator = Shayari._meta.get_field("language").validators[0]
		for language in ("ur", "en-US", "zh-Hant-TW", "de-CH-1901", "en-x-private"):
			with self.subTest(language=language):
				validator(language)
		for language in ("en-US-123456789", "en--US", "en_US", "12"):
			with self.subTest(language=language):
				with self.assertRaises(ValidationError):
					validator(language)

	def test_optional_image_fields_and_user_image_exist(self):
		self.assertTrue(Shayari._meta.get_field("featured_image").blank)
		self.assertTrue(Shayari._meta.get_field("image_alt_text").blank)
		self.assertTrue(get_user_model()._meta.get_field("profile_image").blank)

	def test_category_and_tag_have_case_insensitive_unique_constraints(self):
		for model in (Category, Tag):
			with self.subTest(model=model.__name__):
				self.assertEqual(len(model._meta.constraints), 1)
				self.assertIsInstance(model._meta.constraints[0], models.UniqueConstraint)

	def test_serializers_expose_schema_fields_and_keep_managed_values_read_only(self):
		shayari_serializer = ShayariSerializer()
		self.assertIn("featured_image", shayari_serializer.fields)
		self.assertIn("image_alt_text", shayari_serializer.fields)
		self.assertTrue(shayari_serializer.fields["author"].read_only)
		self.assertTrue(shayari_serializer.fields["published_at"].read_only)
		self.assertEqual(tuple(CategorySerializer().fields), ("id", "name"))
		self.assertEqual(tuple(TagSerializer().fields), ("id", "name"))

	def test_shayari_serializer_rejects_invalid_image_upload(self):
		upload = SimpleUploadedFile(
			"invalid.png",
			b"not an image",
			content_type="image/png",
		)
		serializer = ShayariSerializer()
		with self.assertRaises(SerializerValidationError):
			serializer.fields["featured_image"].run_validation(upload)

	def test_category_and_tag_serializers_reject_case_insensitive_duplicates(self):
		for serializer_class, model in (
			(CategorySerializer, Category),
			(TagSerializer, Tag),
		):
			with self.subTest(model=model.__name__):
				queryset = MagicMock()
				queryset.annotate.return_value = queryset
				queryset.filter.return_value.exists.return_value = True
				with patch.object(model, "objects", queryset):
					with self.assertRaises(SerializerValidationError):
						serializer_class().validate_name("Poetry")

	def test_integrity_errors_are_only_mapped_for_name_constraints(self):
		serializer = CategorySerializer()
		duplicate_error = IntegrityError("unique conflict")
		database_cause = RuntimeError("database constraint error")
		database_cause.diag = SimpleNamespace(
			constraint_name="shayari_category_name_ci_uniq"
		)
		duplicate_error.__cause__ = database_cause
		with self.assertRaises(SerializerValidationError):
			serializer._raise_name_conflict(duplicate_error)

		other_error = IntegrityError("different integrity conflict")
		with self.assertRaises(IntegrityError):
			serializer._raise_name_conflict(other_error)

	def test_models_are_registered_in_admin_and_local_storage_is_default(self):
		self.assertTrue(admin.site.is_registered(get_user_model()))
		self.assertTrue(admin.site.is_registered(Shayari))
		self.assertTrue(admin.site.is_registered(Category))
		self.assertTrue(admin.site.is_registered(Tag))
		self.assertEqual(
			settings.STORAGES["default"]["BACKEND"],
			"django.core.files.storage.FileSystemStorage",
		)
		from .admin import ShayariAdmin

		self.assertEqual(ShayariAdmin.list_select_related, ("author", "category"))

	@patch("django.db.models.Model.save")
	def test_first_publication_sets_timestamp(self, save_parent):
		shayari = Shayari(status=Shayari.Status.PUBLISHED)
		shayari.save(update_fields={"status"})
		self.assertIsNotNone(shayari.published_at)
		save_parent.assert_called_once()
		self.assertIn("published_at", save_parent.call_args.kwargs["update_fields"])

	@patch("django.db.models.Model.save")
	def test_publication_timestamp_is_preserved_when_edited_or_unpublished(self, save_parent):
		original_time = timezone.now() - timedelta(days=1)
		shayari = Shayari(status=Shayari.Status.PUBLISHED, published_at=original_time)
		shayari.save()
		self.assertEqual(shayari.published_at, original_time)
		shayari.status = Shayari.Status.DRAFT
		shayari.save()
		self.assertEqual(shayari.published_at, original_time)
		self.assertEqual(save_parent.call_count, 2)

	@patch("django.db.models.Model.save")
	def test_alt_text_is_cleared_when_featured_image_is_removed(self, save_parent):
		shayari = Shayari(image_alt_text="A description")
		shayari.save(update_fields={"content"})
		self.assertEqual(shayari.image_alt_text, "")
		self.assertIn("image_alt_text", save_parent.call_args.kwargs["update_fields"])


class ImageLifecycleTests(SimpleTestCase):
	def test_update_fields_excluding_image_never_queries_or_deletes_old_image(self):
		shayari = Shayari(pk=42, featured_image="old.png")
		with patch.object(Shayari._base_manager, "using") as using:
			pre_save.send(
				Shayari,
				instance=shayari,
				using="default",
				raw=False,
				update_fields=frozenset({"content"}),
			)
			using.assert_not_called()
			with patch("common.image_lifecycle.transaction.on_commit") as on_commit:
				post_save.send(
					Shayari,
					instance=shayari,
					using="default",
					created=False,
					raw=False,
					update_fields=frozenset({"content"}),
				)
				on_commit.assert_not_called()

	def test_replacement_and_model_deletion_are_deferred_until_commit(self):
		shayari = Shayari(pk=73, featured_image="new.png")
		query = MagicMock()
		query.values_list.return_value.first.return_value = ("old.png",)
		base_manager = Shayari._base_manager
		with patch.object(base_manager, "using", return_value=SimpleNamespace(filter=MagicMock(return_value=query))):
			pre_save.send(
				Shayari,
				instance=shayari,
				using="default",
				raw=False,
				update_fields=None,
			)
		with patch("common.image_lifecycle.transaction.on_commit") as on_commit:
			post_save.send(
				Shayari,
				instance=shayari,
				using="default",
				created=False,
				raw=False,
				update_fields=None,
			)
			old_file_callback = on_commit.call_args.args[0]
			storage = Shayari._meta.get_field("featured_image").storage
			with patch.object(storage, "delete") as delete:
				delete.assert_not_called()
				old_file_callback()
				delete.assert_called_once_with("old.png")

		with patch("common.image_lifecycle.transaction.on_commit") as on_commit:
			post_delete.send(Shayari, instance=shayari, using="default")
			self.assertTrue(on_commit.called)

	def test_file_deletion_is_deferred_to_commit(self):
		storage = MagicMock()
		with patch("common.image_lifecycle.transaction.on_commit") as on_commit:
			schedule_file_deletion(storage, "old-image.png", using="default")
		storage.delete.assert_not_called()
		callback = on_commit.call_args.args[0]
		callback()
		storage.delete.assert_called_once_with("old-image.png")

	def test_rollback_dropped_delete_callback_preserves_old_file(self):
		storage = MagicMock()
		with patch("common.image_lifecycle.transaction.on_commit") as on_commit:
			schedule_file_deletion(storage, "old-image.png", using="default")
		# Django drops on_commit callbacks when the enclosing transaction rolls back.
		storage.delete.assert_not_called()
		on_commit.assert_called_once()

	def test_orphan_reconciliation_removes_old_unreferenced_upload_only(self):
		storage = MagicMock()
		storage.listdir.return_value = ([], ["rolled-back.png", "referenced.png", "recent.png"])
		old_time = timezone.now() - timedelta(days=2)
		storage.get_modified_time.side_effect = lambda name: (
			timezone.now() if name.endswith("recent.png") else old_time
		)
		queryset = MagicMock()
		queryset.values_list.return_value = ["profile-images/referenced.png"]
		manager = MagicMock()
		manager.exclude.return_value = queryset
		model = SimpleNamespace(_base_manager=manager)
		deleted = reconcile_unreferenced_images(
			storage,
			model,
			"profile_image",
			"profile-images",
			24 * 60 * 60,
		)
		self.assertEqual(deleted, ["profile-images/rolled-back.png"])
		storage.delete.assert_called_once_with("profile-images/rolled-back.png")

	def test_failed_model_save_cleans_up_newly_stored_image(self):
		storage = MagicMock()

		class SaveParent:
			def save(self, *args, **kwargs):
				image._committed = True
				raise RuntimeError("database write failed")

		class SaveTarget(ImageLifecycleMixin, SaveParent):
			image_lifecycle_fields = ("image",)

			def __init__(self):
				self.image = SimpleNamespace(
					_committed=False,
					name="new-image.png",
					storage=storage,
				)

		target = SaveTarget()
		image = target.image
		with self.assertRaisesRegex(RuntimeError, "database write failed"):
			target.save()
		storage.delete.assert_called_once_with("new-image.png")
