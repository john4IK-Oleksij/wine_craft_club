"""
Main URL configuration for Wine Vault project.
"""

from typing import Any

from django.conf import settings
from django.contrib import admin
from django.templatetags.static import static as static_tag
from django.urls import include, path, re_path
from django.views.generic.base import RedirectView
from django.views.static import serve

from wines.views import custom_404_view, custom_500_view

urlpatterns: list[Any] = [
    path("favicon.ico", RedirectView.as_view(url=static_tag("img/favicon.ico"), permanent=True)),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("api/v1/", include("config.api_urls")),
    path("", include("orders.urls")),
    # Демо-маршрути для візуальної перевірки сторінок помилок у dev-режимі:
    path("preview/404/", custom_404_view, name="preview-404"),
    path("preview/500/", custom_500_view, name="preview-500"),
    path("", include("wines.urls")),
    # Обслуговування завантажених медіа-файлів (фото пляшок) у dev та Railway
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]

# Глобальні обробники помилок Django
handler404 = "wines.views.custom_404_view"
handler500 = "wines.views.custom_500_view"

