import uuid

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, TemplateView

from .forms import VaultUserCreationForm


class SignUpView(CreateView):
    """CBV реєстрації нового користувача маркетплейсу"""

    form_class = VaultUserCreationForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("login")

    def form_valid(self, form: VaultUserCreationForm) -> HttpResponse:
        response = super().form_valid(form)
        messages.success(
            self.request,
            "Ваш акаунт успішно зареєстровано! Будь ласка, увійдіть до системи.",
        )
        return response


class ProfileView(LoginRequiredMixin, TemplateView):
    """Особистий кабінет користувача з інформацією про роль та статус підписки"""

    template_name = "accounts/profile.html"

    def get_context_data(self, **kwargs: object) -> dict[str, object]:
        context = super().get_context_data(**kwargs)
        user = self.request.user
        profile = getattr(user, "profile", None)
        context["profile"] = profile
        return context


class DeleteAccountView(LoginRequiredMixin, View):
    """
    GDPR-сумісне безпечне видалення (анонімізація) облікового запису користувачем.
    Деактивує вхід, стирає персональні дані, але зберігає фінансову історію магазину.
    """

    template_name = "accounts/delete_confirm.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        return render(request, self.template_name)

    def post(self, request: HttpRequest) -> HttpResponse:
        user = request.user
        random_suffix = uuid.uuid4().hex[:8]

        # Анонімізація даних згідно з GDPR
        user.username = f"deleted_user_{random_suffix}"
        user.email = f"anonymized_{random_suffix}@vault.local"
        user.first_name = ""
        user.last_name = ""
        user.is_active = False
        user.set_unusable_password()
        user.save()

        # Очищення профілю
        profile = getattr(user, "profile", None)
        if profile:
            profile.phone = ""
            profile.is_subscribed = False
            profile.winery_name = ""
            profile.bio = ""
            profile.save()

        # Завершення сесії
        logout(request)
        messages.info(
            request,
            "Ваш акаунт було деактивовано, а персональні дані анонімізовано згідно з GDPR.",
        )
        return redirect("index")
