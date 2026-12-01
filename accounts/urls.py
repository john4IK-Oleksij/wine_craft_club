from typing import Any

from django.contrib.auth.views import LogoutView
from django.urls import path

from .forms import VaultAuthenticationForm
from .views import (
    ChiefInquiryCreateView,
    ChiefInquiryDetailView,
    DeleteAccountView,
    MaitreInquiryResolutionView,
    MaitreModerationDashboardView,
    MaitreReinstateSommelierView,
    MaitreToggleSommelierSuspensionView,
    ProfileView,
    RateLimitedLoginView,
    SignUpView,
)

urlpatterns: list[Any] = [
    path(
        "login/",
        RateLimitedLoginView.as_view(authentication_form=VaultAuthenticationForm),
        name="login",
    ),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("signup/", SignUpView.as_view(), name="signup"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("profile/delete/", DeleteAccountView.as_view(), name="account-delete"),
    # Ітерація 5: Апеляції та кабінет модератора Метра
    path("appeal/", ChiefInquiryCreateView.as_view(), name="inquiry-create"),
    path("appeal/<int:pk>/", ChiefInquiryDetailView.as_view(), name="inquiry-detail"),
    path("moderation/", MaitreModerationDashboardView.as_view(), name="maitre-dashboard"),
    path(
        "moderation/inquiry/<int:pk>/resolve/",
        MaitreInquiryResolutionView.as_view(),
        name="inquiry-resolve",
    ),
    path(
        "moderation/sommelier/<int:pk>/reinstate/",
        MaitreReinstateSommelierView.as_view(),
        name="sommelier-reinstate",
    ),
    path(
        "moderation/sommelier/<int:pk>/toggle-suspension/",
        MaitreToggleSommelierSuspensionView.as_view(),
        name="sommelier-toggle-suspension",
    ),
]

