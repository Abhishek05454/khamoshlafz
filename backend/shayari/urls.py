from django.urls import path

from .views import (
    CategoryDetailView,
    CategoryListCreateView,
    FeaturedShayariListView,
    MyShayariListView,
    PublicShayariListView,
    ShayariDetailView,
    ShayariPublicationView,
    TagDetailView,
    TagListCreateView,
)

app_name = "shayari"

urlpatterns = [
    path("categories/", CategoryListCreateView.as_view(), name="category-list"),
    path("categories/<int:pk>/", CategoryDetailView.as_view(), name="category-detail"),
    path("tags/", TagListCreateView.as_view(), name="tag-list"),
    path("tags/<int:pk>/", TagDetailView.as_view(), name="tag-detail"),
    path("shayari/", PublicShayariListView.as_view(), name="shayari-list-create"),
    path("shayari/featured/", FeaturedShayariListView.as_view(), name="featured-shayari-list"),
    path("shayari/my/", MyShayariListView.as_view(), name="my-shayari-list"),
    path(
        "shayari/<int:pk>/publish/",
        ShayariPublicationView.as_view(),
        {"action": "publish"},
        name="shayari-publish",
    ),
    path(
        "shayari/<int:pk>/unpublish/",
        ShayariPublicationView.as_view(),
        {"action": "unpublish"},
        name="shayari-unpublish",
    ),
    path("shayari/<int:pk>/", ShayariDetailView.as_view(), name="shayari-detail"),
]