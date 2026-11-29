from __future__ import annotations

from django import forms

from .models import Order


class AddToCartForm(forms.Form):
    """Форма додавання пляшки вина до кошика з вибором кількості"""

    quantity = forms.IntegerField(
        min_value=1,
        initial=1,
        label="Кількість",
        widget=forms.NumberInput(
            attrs={
                "class": "vault-form__input vault-form__input--qty",
                "min": "1",
                "value": "1",
            }
        ),
    )


class CheckoutForm(forms.ModelForm):
    """Форма оформлення замовлення покупця та вибору доставки"""

    class Meta:
        model = Order
        fields = (
            "buyer_name",
            "buyer_email",
            "buyer_phone",
            "delivery_method",
            "city",
            "destination",
            "notes",
        )
        widgets = {
            "buyer_name": forms.TextInput(
                attrs={
                    "class": "vault-form__input",
                    "placeholder": "Тарас Шевченко",
                }
            ),
            "buyer_email": forms.EmailInput(
                attrs={
                    "class": "vault-form__input",
                    "placeholder": "buyer@example.com",
                }
            ),
            "buyer_phone": forms.TextInput(
                attrs={
                    "class": "vault-form__input",
                    "placeholder": "+38 (050) 123-45-67",
                }
            ),
            "delivery_method": forms.Select(
                attrs={
                    "class": "vault-form__select",
                }
            ),
            "city": forms.TextInput(
                attrs={
                    "class": "vault-form__input",
                    "placeholder": "Київ, Львів, Одеса...",
                }
            ),
            "destination": forms.TextInput(
                attrs={
                    "class": "vault-form__input",
                    "placeholder": "Відділення №12 / Поштомат №5432 / вул. Хрещатик, 1",
                }
            ),
            "notes": forms.Textarea(
                attrs={
                    "class": "vault-form__textarea",
                    "rows": 3,
                    "placeholder": "Особливі побажання до пакування чи доставки (опціонально)...",
                }
            ),
        }
