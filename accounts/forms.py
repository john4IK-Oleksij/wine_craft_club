from typing import Any

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError

User = get_user_model()


class VaultUserCreationForm(UserCreationForm):
    """Форма реєстрації нового покупця клубу зі суворою валідацією"""

    email = forms.EmailField(
        required=True,
        label="Електронна пошта",
        widget=forms.EmailInput(attrs={"placeholder": "your.email@example.com"}),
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
            if name != "is_subscribed":
                field.widget.attrs.update({"class": "vault-form-input"})
            else:
                field.widget.attrs.update({"class": "vault-form-checkbox"})

    def clean_email(self) -> str:
        email = self.cleaned_data.get("email", "").strip().lower()
        if User.objects.filter(email=email).exists():
            raise ValidationError("Користувач із такою електронною поштою вже зареєстрований.")
        return email

    def save(self, commit: bool = True) -> Any:
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
            profile = getattr(user, "profile", None)
            if profile:
                profile.is_subscribed = self.cleaned_data.get("is_subscribed", False)
                profile.save()
        return user


class VaultAuthenticationForm(AuthenticationForm):
    """Форма входу до Винного Склепу зі стилізацією"""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({"class": "vault-form-input"})
