from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import User


class StyledLoginForm(AuthenticationForm):
    username = forms.CharField(
        label="Логин или e-mail",
        widget=forms.TextInput(attrs={"placeholder": "Логин или e-mail", "class": "pill-input", "autocomplete": "username"}),
    )
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={"placeholder": "Пароль", "class": "pill-input", "autocomplete": "current-password"}),
    )

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Неверный логин или пароль.",
        "email_not_verified": "E-mail не подтверждён. Проверьте почту или запросите новое письмо.",
    }

    def clean(self):
        # Позволяем вводить e-mail вместо username.
        raw = (self.cleaned_data.get("username") or "").strip()
        if raw and "@" in raw:
            u = User.objects.filter(email__iexact=raw).order_by("-is_email_verified", "-id").first()
            if u:
                self.cleaned_data["username"] = u.username
                # Подменим значение поля, чтобы Django-логика взяла верный username.
                if hasattr(self, "data") and hasattr(self.data, "_mutable"):
                    self.data._mutable = True
                    self.data["username"] = u.username
        return super().clean()

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        # Блокируем логин непдтверждённых, кроме staff/superuser (админам не мешаем).
        if not user.is_email_verified and not (user.is_staff or user.is_superuser):
            self.email_unverified_user = user
            raise forms.ValidationError(
                self.error_messages["email_not_verified"],
                code="email_not_verified",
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


class SignupForm(forms.Form):
    """Регистрация с подтверждением e-mail. Логин = e-mail (уникален)."""
    first_name = forms.CharField(
        label="Имя", max_length=64,
        widget=forms.TextInput(attrs={"class": "pill-input", "placeholder": "Имя"}),
    )
    last_name = forms.CharField(
        label="Фамилия", max_length=64,
        widget=forms.TextInput(attrs={"class": "pill-input", "placeholder": "Фамилия"}),
    )
    email = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(attrs={"class": "pill-input", "placeholder": "you@example.com", "autocomplete": "email"}),
    )
    password1 = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={"class": "pill-input", "placeholder": "Пароль", "autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="Повторите пароль",
        widget=forms.PasswordInput(attrs={"class": "pill-input", "placeholder": "Повторите пароль", "autocomplete": "new-password"}),
    )
    agree = forms.BooleanField(
        label="Я согласен с документами",
        error_messages={"required": "Нужно согласие с политикой и офертой"},
    )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        qs = User.objects.filter(email__iexact=email)
        if qs.exists():
            existing = qs.first()
            if existing.is_email_verified:
                raise ValidationError("Пользователь с таким e-mail уже зарегистрирован")
            # Разрешаем повторную регистрацию поверх непдтверждённого пользователя —
            # view сам решит: обновить и переслать письмо.
        return email

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password1")
        p2 = cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Пароли не совпадают")
        if p1:
            try:
                validate_password(p1)
            except ValidationError as e:
                self.add_error("password1", e)
        return cleaned


class PasswordResetRequestForm(forms.Form):
    """Форма «Забыли пароль» — только e-mail."""
    email = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(attrs={"class": "pill-input", "placeholder": "you@example.com", "autocomplete": "email"}),
    )

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


class SetNewPasswordForm(forms.Form):
    """Ввод нового пароля по одноразовой ссылке."""
    new_password1 = forms.CharField(
        label="Новый пароль",
        widget=forms.PasswordInput(attrs={"class": "pill-input", "placeholder": "Новый пароль", "autocomplete": "new-password"}),
    )
    new_password2 = forms.CharField(
        label="Повторите пароль",
        widget=forms.PasswordInput(attrs={"class": "pill-input", "placeholder": "Повторите пароль", "autocomplete": "new-password"}),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("new_password1")
        p2 = cleaned.get("new_password2")
        if p1 and p2 and p1 != p2:
            self.add_error("new_password2", "Пароли не совпадают")
        if p1:
            try:
                validate_password(p1, user=self.user)
            except ValidationError as e:
                self.add_error("new_password1", e)
        return cleaned

    def save(self):
        self.user.set_password(self.cleaned_data["new_password1"])
        self.user.save(update_fields=["password"])
        return self.user
