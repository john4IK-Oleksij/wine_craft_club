from typing import Any

from django import forms

from .models import Wine, WineStory


class WineForm(forms.ModelForm):
    """Форма додавання та редагування пляшки сомельє"""

    class Meta:
        model = Wine
        fields = (
            "title",
            "winery",
            "region",
            "year",
            "wine_type",
            "grape",
            "price",
            "stock",
            "tasting_notes",
            "rating",
            "image",
        )
        widgets = {
            "title": forms.TextInput(
                attrs={"class": "vault-form-input", "placeholder": "Назва винного витвору"}
            ),
            "winery": forms.TextInput(
                attrs={"class": "vault-form-input", "placeholder": "Шато / Винний дім"}
            ),
            "region": forms.TextInput(
                attrs={"class": "vault-form-input", "placeholder": "Регіон походження"}
            ),
            "year": forms.NumberInput(
                attrs={"class": "vault-form-input", "placeholder": "Рік врожаю"}
            ),
            "wine_type": forms.Select(attrs={"class": "vault-form-input"}),
            "grape": forms.TextInput(
                attrs={"class": "vault-form-input", "placeholder": "Сорти винограду"}
            ),
            "price": forms.NumberInput(
                attrs={"class": "vault-form-input", "step": "0.01", "placeholder": "Ціна в євро"}
            ),
            "stock": forms.NumberInput(
                attrs={
                    "class": "vault-form-input",
                    "min": "0",
                    "placeholder": "Кількість пляшок на складі",
                }
            ),
            "tasting_notes": forms.Textarea(
                attrs={
                    "class": "vault-form-input vault-form-textarea",
                    "placeholder": "Дегустаційні нотатки: аромат, смак, післясмак",
                }
            ),
            "rating": forms.NumberInput(
                attrs={
                    "class": "vault-form-input",
                    "min": "1",
                    "max": "100",
                    "placeholder": "Оцінка (1-100)",
                }
            ),
            "image": forms.FileInput(
                attrs={
                    "class": "vault-form-input",
                    "accept": ".jpg,.jpeg,.png,.webp",
                }
            ),
        }


class WineStoryForm(forms.ModelForm):
    """Форма публікації та редагування експертної статті Головного Сомельє"""

    class Meta:
        model = WineStory
        fields = (
            "title",
            "category",
            "summary",
            "content",
            "cover_image",
            "featured_wine",
            "is_published",
        )
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "vault-form__input",
                    "placeholder": "Захоплюючий заголовок статті від Метра...",
                }
            ),
            "category": forms.Select(attrs={"class": "vault-form__select"}),
            "summary": forms.Textarea(
                attrs={
                    "class": "vault-form__textarea",
                    "rows": 3,
                    "placeholder": "Короткий анонс для карток та вітрини (до 300 символів)...",
                }
            ),
            "content": forms.Textarea(
                attrs={
                    "class": "vault-form__textarea",
                    "rows": 10,
                    "placeholder": (
                        "Повний текст експертної статті, таємниці виноробства "
                        "та дегустаційні факти..."
                    ),
                }
            ),
            "cover_image": forms.FileInput(
                attrs={
                    "class": "vault-form__input",
                    "accept": ".jpg,.jpeg,.png,.webp",
                }
            ),
            "featured_wine": forms.Select(attrs={"class": "vault-form__select"}),
            "is_published": forms.CheckboxInput(attrs={"class": "vault-form__checkbox"}),
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # У випадаючому списку показуємо виключно активні пляшки
        self.fields["featured_wine"].queryset = (
            Wine.objects.filter(is_active=True).select_related("sommelier")
        )
        self.fields["featured_wine"].empty_label = "— Без рекомендованої пляшки —"


