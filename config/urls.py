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

from config.views import (
    custom_400_view,
    custom_403_view,
    custom_404_view,
    custom_500_view,
)

urlpatterns: list[Any] = [
    path("favicon.ico", RedirectView.as_view(url=static_tag("img/favicon.ico"), permanent=True)),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("api/v1/", include("config.api_urls")),
    path("", include("orders.urls")),
    # Демо-маршрути для візуальної перевірки універсальної сторінки помилок:
    path("preview/400/", custom_400_view, name="preview-400"),
    path("preview/403/", custom_403_view, name="preview-403"),
    path("preview/404/", custom_404_view, name="preview-404"),
    path("preview/500/", custom_500_view, name="preview-500"),
    path("", include("wines.urls")),
    # Обслуговування завантажених медіа-файлів (фото пляшок) у dev та Railway
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]

# Глобальні обробники помилок Django (універсальний шаблон templates/errors.html)
handler400 = "config.views.custom_400_view"
handler403 = "config.views.custom_403_view"
handler404 = "config.views.custom_404_view"
handler500 = "config.views.custom_500_view"

