from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import User


class StyledLoginForm(AuthenticationForm):
    username = forms.CharField(
        label="Логин",
        widget=forms.TextInput(attrs={"placeholder": "Логин", "class": "pill-input"}),
    )
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={"placeholder": "Пароль", "class": "pill-input"}),
    )


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "patronymic", "email", "phone", "bio", "avatar"]
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "pill-input"}),
            "last_name": forms.TextInput(attrs={"class": "pill-input"}),
            "patronymic": forms.TextInput(attrs={"class": "pill-input"}),
            "email": forms.EmailInput(attrs={"class": "pill-input"}),
            "phone": forms.TextInput(attrs={"class": "pill-input"}),
            "bio": forms.Textarea(attrs={"class": "pill-input", "rows": 3}),
        }


class PasswordChangeSimpleForm(forms.Form):
    old_password = forms.CharField(
        label="Текущий пароль",
        widget=forms.PasswordInput(attrs={"class": "pill-input"}),
    )
    new_password1 = forms.CharField(
        label="Новый пароль",
        widget=forms.PasswordInput(attrs={"class": "pill-input"}),
    )
    new_password2 = forms.CharField(
        label="Повторите новый пароль",
        widget=forms.PasswordInput(attrs={"class": "pill-input"}),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        if not self.user.check_password(cleaned.get("old_password") or ""):
            raise forms.ValidationError("Текущий пароль введён неверно")
        if cleaned.get("new_password1") != cleaned.get("new_password2"):
            raise forms.ValidationError("Пароли не совпадают")
        if not cleaned.get("new_password1"):
            raise forms.ValidationError("Пароль не может быть пустым")
        return cleaned

    def save(self):
        self.user.set_password(self.cleaned_data["new_password1"])
        self.user.save()
        return self.user
