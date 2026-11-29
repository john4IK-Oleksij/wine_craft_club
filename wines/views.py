from __future__ import annotations

from typing import Any, cast

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db.models import QuerySet
from django.forms import BaseModelForm
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse_lazy
from django.views import generic

from .forms import WineForm, WineStoryForm
from .mixins import ChiefSommelierRequiredMixin, OwnedWineMixin
from .models import Wine, WineStory


class MarketplaceIndexView(generic.ListView):
    """Головна публічна вітрина маркетплейсу авторських вин для гостей"""

    model = Wine
    template_name = "index.html"
    context_object_name = "wines"
    paginate_by = 6

    def get_queryset(self) -> QuerySet[Wine]:
        return (
            Wine.objects.filter(is_active=True)
            .select_related("sommelier")
            .order_by("-rating", "-created_at")
        )

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["stories"] = (
            WineStory.objects.filter(is_published=True)
            .select_related("author", "featured_wine")
            .order_by("-created_at")[:3]
        )
        return context


class WineListView(OwnedWineMixin, generic.ListView):
    """Каталог особистого винного льоху сомельє"""

    template_name = "wines/wine_list.html"
    paginate_by = 9


class WineDetailView(generic.DetailView):
    """Детальна дегустаційна картка пляшки (публічна для покупців та сомельє)"""

    model = Wine
    template_name = "wines/wine_detail.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"
    query_pk_and_slug = True


class WineCreateView(OwnedWineMixin, generic.CreateView):
    """Додавання нової пляшки до своєї колекції"""

    model = Wine
    form_class = WineForm
    template_name = "wines/wine_form.html"

    def form_valid(self, form: BaseModelForm[Wine]) -> HttpResponse:
        # Безпека: автор-сомельє призначається строго сервером з сесії
        form.instance.sommelier = cast(User, self.request.user)
        return super().form_valid(form)  # pyright: ignore[reportUnknownMemberType]


class WineUpdateView(OwnedWineMixin, generic.UpdateView):
    """Редагування пляшки у власному льоху"""

    model = Wine
    form_class = WineForm
    template_name = "wines/wine_form.html"


class WineDeleteView(OwnedWineMixin, generic.DeleteView):
    """Списання вина з власного льоху"""

    model = Wine
    template_name = "wines/wine_confirm_delete.html"
    success_url = reverse_lazy("wine-list")


class CellarOverviewView(PermissionRequiredMixin, generic.ListView):
    """Зведений реєстр для Головного сомельє / Куратора винного дому"""

    model = Wine
    template_name = "wines/cellar_overview.html"
    permission_required = "wines.view_all_wines"
    paginate_by = 15


# ==============================================================================
# ІТЕРАЦІЯ 4: «А ЧИ ВИ ЗНАЛИ?..» (WineStory) — ЕКСПЕРТНИЙ БЛОГ МЕТРА
# ==============================================================================


class BlogArticleView(generic.View):
    """
    Сторінка блогу («А чи ви знали?..»):
    - Відображає одну повну статтю.
    - Внизу сторінки — блок «Дивитися більше статей» із плитками та пагінацією (по 3 на сторінку).
    """

    template_name = "stories/blog.html"

    def get(self, request: HttpRequest, slug: str | None = None) -> HttpResponse:
        user = request.user
        base_qs = WineStory.objects.select_related("author", "featured_wine")

        # Визначаємо права на перегляд чернеток (тільки для Метра або Адміна)
        is_chief_or_admin = False
        if user.is_authenticated:
            profile = getattr(user, "profile", None)
            is_super = bool(getattr(user, "is_superuser", False))
            is_chief_or_admin = is_super or bool(profile and profile.is_chief_sommelier)

        # Отримуємо головну статтю для читання
        if slug:
            if is_chief_or_admin:
                story = get_object_or_404(base_qs, slug=slug)
            else:
                story = get_object_or_404(base_qs, slug=slug, is_published=True)
        else:
            # Якщо зайшли на /blog/ без слага — показуємо найсвіжішу опубліковану статтю
            story = base_qs.filter(is_published=True).order_by("-created_at").first()

        # Отримуємо інші статті для блоку "Дивитися більше статей" (по 3 на сторінку)
        other_qs = base_qs.filter(is_published=True).order_by("-created_at")
        if story:
            other_qs = other_qs.exclude(pk=story.pk)

        paginator = Paginator(other_qs, 3)
        page_number = request.GET.get("page", 1)
        other_stories_page = paginator.get_page(page_number)

        context: dict[str, Any] = {
            "story": story,
            "other_stories": other_stories_page,
            "page_obj": other_stories_page,
            "paginator": paginator,
            "is_paginated": other_stories_page.has_other_pages(),
        }
        return render(request, self.template_name, context)


class WineStoryCreateView(ChiefSommelierRequiredMixin, generic.CreateView):
    """Публікація нової експертної статті Метром"""

    model = WineStory
    form_class = WineStoryForm
    template_name = "stories/story_form.html"

    def form_valid(self, form: BaseModelForm[WineStory]) -> HttpResponse:
        form.instance.author = cast(User, self.request.user)
        messages.success(
            self.request,
            f"Статтю «{form.instance.title}» успішно додано до реєстру винних історій!",
        )
        return super().form_valid(form)  # pyright: ignore[reportUnknownMemberType]


class WineStoryUpdateView(ChiefSommelierRequiredMixin, generic.UpdateView):
    """Редагування статті Головним Сомельє"""

    model = WineStory
    form_class = WineStoryForm
    template_name = "stories/story_form.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self) -> QuerySet[WineStory]:
        user = self.request.user
        if getattr(user, "is_superuser", False):
            return WineStory.objects.all()
        return WineStory.objects.filter(author=user)

    def form_valid(self, form: BaseModelForm[WineStory]) -> HttpResponse:
        messages.success(
            self.request,
            f"Зміни до статті «{form.instance.title}» збережено.",
        )
        return super().form_valid(form)  # pyright: ignore[reportUnknownMemberType]


class WineStoryDeleteView(ChiefSommelierRequiredMixin, generic.DeleteView):
    """Видалення статті Головним Сомельє"""

    model = WineStory
    template_name = "stories/story_confirm_delete.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"
    success_url = reverse_lazy("blog")

    def get_queryset(self) -> QuerySet[WineStory]:
        user = self.request.user
        if getattr(user, "is_superuser", False):
            return WineStory.objects.all()
        return WineStory.objects.filter(author=user)

    def delete(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        messages.success(request, "Статтю успішно вилучено з публікацій.")
        return super().delete(request, *args, **kwargs)



def custom_404_view(request, exception=None) -> HttpResponse:
    """Атмосферна сторінка 404 (Втрачено в глибинах льоху) на базі 404-1.png"""
    return render(request, "404.html", status=404)


def custom_500_view(request) -> HttpResponse:
    """Атмосферна сторінка 500 (Внутрішній збій під склепінням)"""
    return render(request, "500.html", status=500)


