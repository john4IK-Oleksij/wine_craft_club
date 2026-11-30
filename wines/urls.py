from django.urls import path
from django.urls.resolvers import URLPattern

from . import views

urlpatterns: list[URLPattern] = [
    # Публічна частина для гостей та поціновувачів вин
    path("", views.MarketplaceIndexView.as_view(), name="index"),
    path("wines/<slug:slug>/", views.WineDetailView.as_view(), name="wine-detail"),
    path("wine/<int:pk>/", views.WineDetailView.as_view(), name="wine-detail"),
    path(
        "wines/<slug:slug>/question/",
        views.WineQuestionCreateView.as_view(),
        name="wine-question",
    ),
    path(
        "wines/questions/<int:pk>/answer/",
        views.WineQuestionAnswerView.as_view(),
        name="wine-answer",
    ),

    # Блог Головного Сомельє («А чи ви знали?..» — Ітерація 4)
    path("blog/", views.BlogArticleView.as_view(), name="blog"),
    path("blog/new/", views.WineStoryCreateView.as_view(), name="story-create"),
    path("blog/<slug:slug>/", views.BlogArticleView.as_view(), name="blog-detail"),
    path("blog/<slug:slug>/edit/", views.WineStoryUpdateView.as_view(), name="story-update"),
    path("blog/<slug:slug>/delete/", views.WineStoryDeleteView.as_view(), name="story-delete"),
    # Псевдонім для зворотної сумісності
    path("stories/create/", views.WineStoryCreateView.as_view(), name="story-create-alias"),
    path("stories/new/", views.WineStoryCreateView.as_view(), name="story-new-alias"),
    path("stories/<slug:slug>/", views.BlogArticleView.as_view(), name="story-detail"),

    # Особистий льох сомельє (CRUD на базі OwnedWineMixin)
    path("cellar/", views.WineListView.as_view(), name="wine-list"),
    path("cellar/new/", views.WineCreateView.as_view(), name="wine-create"),
    path("cellar/<int:pk>/edit/", views.WineUpdateView.as_view(), name="wine-update"),
    path("cellar/<int:pk>/delete/", views.WineDeleteView.as_view(), name="wine-delete"),
    # Зведена відомість та управління для Головного сомельє / Куратора
    path("overview/", views.CellarOverviewView.as_view(), name="cellar-overview"),
    path(
        "wines/<slug:slug>/toggle-active/",
        views.WineToggleActiveView.as_view(),
        name="wine-toggle-active",
    ),
    path(
        "wines/<slug:slug>/master-rating/",
        views.WineMasterRatingView.as_view(),
        name="wine-master-rating",
    ),
]

