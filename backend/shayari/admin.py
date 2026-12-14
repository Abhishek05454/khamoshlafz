from django.contrib import admin
from .models import Category, Shayari, Tag


@admin.register(Shayari)
class ShayariAdmin(admin.ModelAdmin):
	list_select_related = ("author", "category")
	list_display = ("slug", "author", "status", "language", "category", "published_at")
	list_filter = ("status", "language", "category")
	search_fields = ("title", "content", "slug", "author__username")
	prepopulated_fields = {"slug": ("title",)}


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
	search_fields = ("name",)


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
	search_fields = ("name",)
