from typing import Any

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError

from .models import ChiefInquiry, Role

User = get_user_model()


class VaultUserCreationForm(UserCreationForm):
    """Форма реєстрації нового користувача клубу (Покупець або Винороб)"""

    ACCOUNT_TYPE_CHOICES = (
        (Role.BUYER, "Я покупець (хочу замовляти ексклюзивні вина)"),
        (Role.SOMMELIER, "Я автор-винороб / сомельє (хочу продавати свої врожаї)"),
    )

    account_type = forms.ChoiceField(
        choices=ACCOUNT_TYPE_CHOICES,
        initial=Role.BUYER,
        widget=forms.RadioSelect(attrs={"class": "vault-role-radio"}),
        label="Оберіть вашу роль у клубі",
    )
    email = forms.EmailField(
        required=True,
        label="Електронна пошта",
        widget=forms.EmailInput(attrs={"placeholder": "your.email@example.com"}),
    )
    winery_name = forms.CharField(
        required=False,
        max_length=150,
        label="Назва вашого шато / виноробні",
        widget=forms.TextInput(
            attrs={"placeholder": "Наприклад: Château Margaux або Виноробня Князя Трубецького"}
        ),
        help_text="Обов'язкове поле для авторів вин та сомельє",
    )
    is_subscribed = forms.BooleanField(
        required=False,
        initial=True,
        label="Отримувати щотижневі винні дайджести та персональні пропозиції клубу",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name not in ("is_subscribed", "account_type"):
                field.widget.attrs.update({"class": "vault-form-input"})
            elif name == "is_subscribed":
                field.widget.attrs.update({"class": "vault-form-checkbox"})

    def clean_email(self) -> str:
        email = self.cleaned_data.get("email", "").strip().lower()
        if User.objects.filter(email=email).exists():
            raise ValidationError("Користувач із такою електронною поштою вже зареєстрований.")
        return email

    def clean(self) -> dict[str, Any]:
        cleaned_data = super().clean()
        if cleaned_data is None:
            cleaned_data = {}
        account_type = cleaned_data.get("account_type")
        winery_name = cleaned_data.get("winery_name", "").strip()

        if account_type == Role.SOMMELIER and not winery_name:
            self.add_error(
                "winery_name",
                "Для реєстрації винороба обов'язково вкажіть назву вашого шато чи виноробні.",
            )
        return cleaned_data

    def save(self, commit: bool = True) -> Any:
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
            profile = getattr(user, "profile", None)
            if profile:
                account_type = self.cleaned_data.get("account_type", Role.BUYER)
                profile.role = account_type
                if account_type == Role.SOMMELIER:
                    profile.winery_name = self.cleaned_data.get("winery_name", "").strip()
                    profile.is_subscribed = False
                    # Захист від спаму: новий сомельє очікує верифікації Метра у «Модерації»
                    profile.is_suspended = True
                    profile.suspension_reason = "Очікує верифікації Метра"
                else:
                    profile.winery_name = ""
                    profile.is_subscribed = self.cleaned_data.get("is_subscribed", False)
                profile.save()
        return user


class VaultAuthenticationForm(AuthenticationForm):
    """Форма входу до Винного Склепу зі стилізацією"""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({"class": "vault-form-input"})


class ProfileUpdateForm(forms.Form):
    """Форма редагування контактних даних в особистому кабінеті"""

    email = forms.EmailField(
        required=False,
        label="Електронна пошта",
        widget=forms.EmailInput(
            attrs={"class": "vault-form-input", "placeholder": "your.email@example.com"}
        ),
    )
    phone = forms.CharField(
        required=False,
        max_length=30,
        label="Контактний телефон",
        widget=forms.TextInput(
            attrs={"class": "vault-form-input", "placeholder": "+380501112233"}
        ),
    )
    winery_name = forms.CharField(
        required=False,
        max_length=150,
        label="Виноробня / Шато",
        widget=forms.TextInput(
            attrs={"class": "vault-form-input", "placeholder": "Назва вашого шато або льоху"}
        ),
    )
    is_subscribed = forms.BooleanField(
        required=False,
        label="Отримувати щотижневі винні дайджести",
        widget=forms.CheckboxInput(attrs={"class": "vault-form-checkbox"}),
    )

    def __init__(self, *args: Any, user: Any = None, **kwargs: Any) -> None:
        self._user = user
        super().__init__(*args, **kwargs)

    def clean_email(self) -> str:
        email = self.cleaned_data.get("email", "").strip().lower()
        if email and self._user is not None:
            qs = User.objects.filter(email=email).exclude(pk=self._user.pk)
            if qs.exists():
                raise ValidationError(
                    "Ця електронна пошта вже використовується іншим обліковим записом."
                )
        return email


class ChiefInquiryForm(forms.ModelForm):
    """Форма подання апеляції або запиту сомельє до Метра (Ітерація 5)"""

    class Meta:
        model = ChiefInquiry
        fields = ("subject", "message")
        widgets = {
            "subject": forms.TextInput(
                attrs={
                    "class": "vault-form__input",
                    "placeholder": (
                        "Тема апеляції (наприклад: Щодо призупинення ліцензії "
                        "після дегустації)"
                    ),
                }
            ),
            "message": forms.Textarea(
                attrs={
                    "class": "vault-form__textarea",
                    "rows": 6,
                    "placeholder": (
                        "Детально опишіть обставини, технологію вінтажу або аргументи "
                        "для зняття обмежень Головним Сомельє..."
                    ),
                }
            ),
        }


class MaitreResolutionForm(forms.Form):
    """Форма резолюції Головного Сомельє щодо апеляції"""

    resolution = forms.ChoiceField(
        choices=(
            ("resolve", "Задовольнити апеляцію та зняти блокування"),
            ("reject", "Відхилити апеляцію (залишити ліцензію замороженою)"),
        ),
        widget=forms.Select(attrs={"class": "vault-form__select"}),
        label="Рішення Метра",
    )
    maitre_response = forms.CharField(
        widget=forms.Textarea(
            attrs={
                "class": "vault-form__textarea",
                "rows": 4,
                "placeholder": "Офіційний висновок або коментар Головного Сомельє...",
            }
        ),
        label="Коментар / Відповідь",
        required=True,
    )

