from django.shortcuts import get_object_or_404
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, SAFE_METHODS, BasePermission, IsAdminUser, IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from rest_framework.views import APIView

from common.image_utils import validate_bcp47_language
from .models import Category, Shayari, Tag
from .serializers import CategorySerializer, ShayariSerializer, TagSerializer


class PublicReadAdminWritePermission(BasePermission):
	def has_permission(self, request, view):
		if request.method in SAFE_METHODS:
			return True
		return bool(request.user and request.user.is_authenticated and request.user.is_staff)


class CategoryPagination(PageNumberPagination):
	page_size = 20
	page_size_query_param = "page_size"
	max_page_size = 100


class CategoryListCreateView(generics.ListCreateAPIView):
	queryset = Category.objects.order_by("name", "id")
	serializer_class = CategorySerializer
	permission_classes = (PublicReadAdminWritePermission,)
	pagination_class = CategoryPagination


class CategoryDetailView(generics.RetrieveUpdateDestroyAPIView):
	queryset = Category.objects.all()
	serializer_class = CategorySerializer
	permission_classes = (PublicReadAdminWritePermission,)


class TagListCreateView(generics.ListCreateAPIView):
	queryset = Tag.objects.order_by("name", "id")
	serializer_class = TagSerializer
	permission_classes = (PublicReadAdminWritePermission,)
	pagination_class = CategoryPagination


class TagDetailView(generics.RetrieveUpdateDestroyAPIView):
	queryset = Tag.objects.all()
	serializer_class = TagSerializer
	permission_classes = (PublicReadAdminWritePermission,)


class ShayariPagination(PageNumberPagination):
	page_size = 20
	page_size_query_param = "page_size"
	max_page_size = 100


class PublicShayariListView(generics.ListCreateAPIView):
	serializer_class = ShayariSerializer
	pagination_class = ShayariPagination

	def get_permissions(self):
		if self.request.method in SAFE_METHODS:
			return [PublicReadAdminWritePermission()]
		return [IsAuthenticated()]

	def get_queryset(self):
		queryset = (
			Shayari.objects.filter(status=Shayari.Status.PUBLISHED)
			.select_related("category")
			.prefetch_related("tags")
		)

		search = self.request.query_params.get("search", "").strip()
		if search:
			queryset = queryset.filter(Q(title__icontains=search) | Q(content__icontains=search))

		category_value = self.request.query_params.get("category", "").strip()
		if category_value:
			if not category_value.isdecimal():
				raise ValidationError({"category": "Use a valid category ID."})
			queryset = queryset.filter(category_id=int(category_value))

		tag_values = []
		for value in self.request.query_params.getlist("tag"):
			tag_values.extend(part.strip() for part in value.split(",") if part.strip())
		if tag_values:
			if any(not value.isdecimal() for value in tag_values):
				raise ValidationError({"tag": "Use one or more valid tag IDs."})
			queryset = queryset.filter(tags__id__in={int(value) for value in tag_values}).distinct()

		language = self.request.query_params.get("language", "").strip()
		if language:
			try:
				validate_bcp47_language(language)
			except DjangoValidationError as error:
				raise ValidationError({"language": error.messages}) from error
			queryset = queryset.filter(language__iexact=language)

		ordering = self.request.query_params.get("ordering", "newest").strip().lower() or "newest"
		if ordering == "newest":
			return queryset.order_by("-published_at", "-id")
		if ordering == "oldest":
			return queryset.order_by("published_at", "id")
		raise ValidationError({"ordering": "Use 'newest' or 'oldest'."})

	def perform_create(self, serializer):
		serializer.save(author=self.request.user, status=Shayari.Status.DRAFT)


class FeaturedShayariListView(PublicShayariListView):
	http_method_names = ["get", "head", "options"]

	def get_permissions(self):
		return [AllowAny()]

	def get_queryset(self):
		return super().get_queryset().exclude(featured_image="")


class MyShayariListView(generics.ListAPIView):
	serializer_class = ShayariSerializer
	permission_classes = (IsAuthenticated,)
	pagination_class = ShayariPagination

	def get_queryset(self):
		return (
			Shayari.objects.filter(author=self.request.user)
			.select_related("category")
			.prefetch_related("tags")
			.order_by("-created_at", "-id")
		)


class ShayariDetailView(generics.GenericAPIView):
	serializer_class = ShayariSerializer

	def get_permissions(self):
		if self.request.method in SAFE_METHODS:
			return [PublicReadAdminWritePermission()]
		return [IsAuthenticated()]

	def get_queryset(self):
		queryset = Shayari.objects.select_related("category").prefetch_related("tags")
		if self.request.method in SAFE_METHODS:
			return queryset.filter(status=Shayari.Status.PUBLISHED)
		return queryset.filter(author=self.request.user)

	def get_object(self):
		return get_object_or_404(self.get_queryset(), pk=self.kwargs["pk"])

	def get(self, request, *args, **kwargs):
		return Response(self.get_serializer(self.get_object()).data)

	def patch(self, request, *args, **kwargs):
		instance = self.get_object()
		serializer = self.get_serializer(instance, data=request.data, partial=True)
		serializer.is_valid(raise_exception=True)
		serializer.save()
		return Response(serializer.data)

	def delete(self, request, *args, **kwargs):
		self.get_object().delete()
		return Response(status=status.HTTP_204_NO_CONTENT)


class ShayariPublicationView(APIView):
	permission_classes = (IsAuthenticated,)

	def post(self, request, pk, action):
		shayari = get_object_or_404(Shayari, pk=pk, author=request.user)
		if action == "publish":
			shayari.status = Shayari.Status.PUBLISHED
		else:
			shayari.status = Shayari.Status.DRAFT
		shayari.save(update_fields={"status"})
		return Response(ShayariSerializer(shayari, context={"request": request}).data)
