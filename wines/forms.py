from typing import Any

from django import forms

from .models import Wine, WineQuestion, WineStory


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
            "rating": forms.TextInput(
                attrs={
                    "class": "vault-form-input vault-rating-input",
                    "inputmode": "numeric",
                    "maxlength": "3",
                    "autocomplete": "off",
                    "placeholder": "від 1-100",
                }
            ),
            "image": forms.FileInput(
                attrs={
                    "class": "vault-form-input",
                    "accept": ".jpg,.jpeg,.png,.webp,.jfif",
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
                    "accept": ".jpg,.jpeg,.png,.webp,.jfif",
                }
            ),
            "featured_wine": forms.Select(attrs={"class": "vault-form__select"}),
            "is_published": forms.CheckboxInput(attrs={"class": "vault-form__checkbox"}),
        }
        help_texts = {
            "content": (
                "Порада: розділяйте смислові абзаци порожнім рядком (подвійний Enter). "
                "Кожен такий блок автоматично відображатиметься як окремий абзац."
            ),
            "is_published": (
                "✓ Якщо позначено: стаття одразу публікується у відкритому "
                "доступі для всіх гостей.\n"
                "☐ Якщо знято: стаття зберігається як приватна чернетка "
                "(видима лише вам для редагування)."
            ),
        }
        labels = {
            "is_published": "Опублікувати у відкритому доступі для всіх відвідувачів (не чернетка)",
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # У випадаючому списку показуємо виключно активні пляшки
        self.fields["featured_wine"].queryset = (
            Wine.objects.filter(is_active=True).select_related("sommelier")
        )
        self.fields["featured_wine"].empty_label = "— Без рекомендованої пляшки —"


class WineQuestionForm(forms.ModelForm):
    """Форма запитання покупця до автора-сомельє (Ітерація 5)"""

    class Meta:
        model = WineQuestion
        fields = ("sender_name", "sender_email", "question")
        widgets = {
            "sender_name": forms.TextInput(
                attrs={
                    "class": "vault-form__input",
                    "placeholder": "Ваше ім'я або дегустаційний псевдонім",
                }
            ),
            "sender_email": forms.EmailInput(
                attrs={
                    "class": "vault-form__input",
                    "placeholder": "your.email@example.com",
                }
            ),
            "question": forms.Textarea(
                attrs={
                    "class": "vault-form__textarea",
                    "rows": 4,
                    "placeholder": (
                        "Запитайте автора про особливості вінтажу, правила декантації, "
                        "температуру подачі чи гастрономічний пейринг..."
                    ),
                }
            ),
        }


class WineAnswerForm(forms.ModelForm):
    """Форма відповіді автора-сомельє на запитання покупця"""

    class Meta:
        model = WineQuestion
        fields = ("answer",)
        widgets = {
            "answer": forms.Textarea(
                attrs={
                    "class": "vault-form__textarea",
                    "rows": 4,
                    "placeholder": "Ваша вичерпна професійна відповідь поціновувачу...",
                }
            ),
        }



