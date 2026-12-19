from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, cast

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db.models import QuerySet
from django.forms import BaseModelForm
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import generic

from config.emails import (
    notify_buyer_question_answered,
    notify_sommelier_new_question,
)

from .forms import WineAnswerForm, WineForm, WineQuestionForm, WineStoryForm
from .mixins import (
    ActiveSommelierRequiredMixin,
    ChiefSommelierRequiredMixin,
    OwnedWineMixin,
)
from .models import Wine, WineQuestion, WineStory


class MarketplaceIndexView(generic.ListView):
    """Головна публічна вітрина маркетплейсу авторських вин для гостей"""

    model = Wine
    template_name = "index.html"
    context_object_name = "wines"
    paginate_by = 6

    def get_queryset(self) -> QuerySet[Wine]:
        return (
            Wine.objects.filter(is_active=True)
            .select_related("sommelier", "sommelier__profile")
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

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        wine = cast(Wine, context["object"])

        # Питання та відповіді щодо пляшки (Ітерація 5.3)
        context["answered_questions"] = (
            wine.questions.filter(is_answered=True).order_by("-created_at")
        )
        context["question_form"] = WineQuestionForm()

        # Якщо автор вина переглядає свою пляшку — передаємо невідповідні запитання
        user = self.request.user
        if user.is_authenticated and wine.sommelier == user:
            context["pending_questions"] = (
                wine.questions.filter(is_answered=False).order_by("-created_at")
            )
            context["answer_form"] = WineAnswerForm()

        return context


class WineCreateView(ActiveSommelierRequiredMixin, generic.CreateView):
    """Додавання нової пляшки до своєї колекції (заблоковано при Soft Lock)"""

    model = Wine
    form_class = WineForm
    template_name = "wines/wine_form.html"

    def form_valid(self, form: BaseModelForm[Any]) -> HttpResponse:
        # Безпека: автор-сомельє призначається строго сервером з сесії
        wine = cast(Wine, form.instance)
        wine.sommelier = cast(User, self.request.user)
        return super().form_valid(form)


class WineUpdateView(ActiveSommelierRequiredMixin, generic.UpdateView):
    """Редагування пляшки у власному льоху (заблоковано при Soft Lock)"""

    model = Wine
    form_class = WineForm
    template_name = "wines/wine_form.html"


class WineDeleteView(ActiveSommelierRequiredMixin, generic.DeleteView):
    """Списання вина з власного льоху (заблоковано при Soft Lock)"""

    model = Wine
    template_name = "wines/wine_confirm_delete.html"
    success_url = reverse_lazy("wine-list")


# ==============================================================================
# ІТЕРАЦІЯ 5.3: ЗАПИТАННЯ ПОКУПЦЯ ДО СОМЕЛЬЄ («Покупець ➔ Сомельє»)
# ==============================================================================


class WineQuestionCreateView(generic.View):
    """Покупець надсилає запитання щодо вінтажу або дегустації (Ітерація 5.3)"""

    def post(self, request: HttpRequest, slug: str) -> HttpResponse:
        wine = get_object_or_404(Wine, slug=slug)
        form = WineQuestionForm(request.POST)

        if form.is_valid():
            question = cast(WineQuestion, form.save(commit=False))
            question.wine = wine
            if request.user.is_authenticated:
                question.sender = cast(User, request.user)
            question.save()
            notify_sommelier_new_question(question)

            messages.success(
                request,
                f"Ваше запитання щодо «{wine.title}» успішно надіслано сомельє "
                f"{wine.sommelier.username}! Відповідь надійде на вказаний email.",
            )
        else:
            messages.error(
                request,
                "Будь ласка, перевірте правильність заповнення форми запитання.",
            )

        return redirect(wine.get_absolute_url())


class WineQuestionAnswerView(LoginRequiredMixin, generic.View):
    """Сомельє відповідає на запитання покупця щодо своєї пляшки"""

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        question = get_object_or_404(
            WineQuestion,
            pk=pk,
            wine__sommelier=request.user,
        )
        form = WineAnswerForm(request.POST, instance=question)

        if form.is_valid():
            ans = cast(WineQuestion, form.save(commit=False))
            ans.is_answered = True
            ans.answered_at = datetime.now(timezone.utc)
            ans.is_read_by_buyer = False
            ans.save()
            notify_buyer_question_answered(ans)
            messages.success(request, "Вашу відповідь успішно збережено та опубліковано!")
        else:
            messages.error(request, "Не вдалося зберегти відповідь. Перевірте текст.")

        return redirect(question.wine.get_absolute_url())



class CellarOverviewView(PermissionRequiredMixin, generic.ListView):
    """Зведений реєстр для Головного сомельє / Куратора винного дому"""

    model = Wine
    template_name = "wines/cellar_overview.html"
    permission_required = "wines.view_all_wines"
    paginate_by = 15

    def get_queryset(self) -> QuerySet[Wine]:
        return (
            Wine.objects.select_related("sommelier__profile")
            .order_by("-created_at")
        )


class WineToggleActiveView(LoginRequiredMixin, generic.View):
    """Швидке призупинення або відновлення продажу вина Куратором (СТОП-продаж)"""

    def post(self, request: HttpRequest, slug: str) -> HttpResponse:
        user = request.user
        profile = getattr(user, "profile", None)
        is_chief_or_admin = bool(getattr(user, "is_superuser", False)) or bool(
            profile and profile.is_chief_sommelier
        )
        if not is_chief_or_admin and not user.has_perm("wines.change_wine"):
            messages.error(request, "Дія призупинення продажу доступна виключно Куратору.")
            return redirect("index")

        wine = get_object_or_404(Wine, slug=slug)
        wine.is_active = not wine.is_active
        wine.save(update_fields=["is_active"])

        if wine.is_active:
            messages.success(
                request, f"Вино «{wine.title}» повернуто до продажу на вітрині."
            )
        else:
            messages.warning(
                request, f"Вино «{wine.title}» знято з продажу (СТОП-продаж активовано)."
            )

        next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")
        if next_url:
            return redirect(next_url)
        return redirect("cellar-overview")


class WineMasterRatingView(LoginRequiredMixin, generic.View):
    """Встановлення або оновлення оцінки Метра (1-100) безпосередньо Куратором"""

    def post(self, request: HttpRequest, slug: str) -> HttpResponse:
        user = request.user
        profile = getattr(user, "profile", None)
        is_chief_or_admin = bool(getattr(user, "is_superuser", False)) or bool(
            profile and profile.is_chief_sommelier
        )
        if not is_chief_or_admin:
            messages.error(request, "Оцінювати якість вин має право лише Головний Сомельє.")
            return redirect("index")

        wine = get_object_or_404(Wine, slug=slug)
        raw_rating = request.POST.get("master_rating", "").strip()

        if not raw_rating or not raw_rating.isdigit():
            messages.error(request, "Оцінка Метра має бути цілим числом від 1 до 100.")
        else:
            rating_val = int(raw_rating)
            if 1 <= rating_val <= 100:
                wine.master_rating = rating_val
                wine.save(update_fields=["master_rating"])
                messages.success(
                    request,
                    f"Оцінку Метра ({rating_val}/100) для вина «{wine.title}» успішно зафіксовано!",
                )
            else:
                messages.error(request, "Оцінка Метра повинна бути в діапазоні від 1 до 100.")

        next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")
        if next_url:
            return redirect(next_url)
        return redirect("cellar-overview")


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

    def form_valid(self, form: BaseModelForm[Any]) -> HttpResponse:
        story = cast(WineStory, form.instance)
        story.author = cast(User, self.request.user)
        messages.success(
            self.request,
            f"Статтю «{story.title}» успішно додано до реєстру винних історій!",
        )
        return super().form_valid(form)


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

    def form_valid(self, form: BaseModelForm[Any]) -> HttpResponse:
        story = cast(WineStory, form.instance)
        messages.success(
            self.request,
            f"Зміни до статті «{story.title}» збережено.",
        )
        return super().form_valid(form)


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



def custom_404_view(
    request: HttpRequest,
    exception: Exception | None = None,
) -> HttpResponse:
    """Атмосферна сторінка 404 (Втрачено в глибинах льоху) на базі 404-1.png"""
    return render(request, "404.html", status=404)


def custom_500_view(request: HttpRequest) -> HttpResponse:
    """Атмосферна сторінка 500 (Внутрішній збій під склепінням)"""
    return render(request, "500.html", status=500)


