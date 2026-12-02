from django import forms
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError

from .models import User


class RegisterForm(forms.Form):
    first_name = forms.CharField(max_length=60, strip=True, error_messages={"required": "Enter your first name."})
    last_name = forms.CharField(max_length=150, strip=True, required=False)
    email = forms.EmailField(max_length=254, error_messages={"required": "Enter your email address."})
    password = forms.CharField(strip=False, error_messages={"required": "Choose a password."})
    password_confirm = forms.CharField(strip=False, error_messages={"required": "Type the password again."})

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password")
        if password and cleaned.get("password_confirm") and password != cleaned["password_confirm"]:
            self.add_error("password_confirm", "Passwords do not match.")
        elif password:
            candidate = User(
                email=cleaned.get("email", ""),
                first_name=cleaned.get("first_name", ""),
                last_name=cleaned.get("last_name", ""),
            )
            try:
                password_validation.validate_password(password, candidate)
            except ValidationError as exc:
                self.add_error("password", exc)
        return cleaned


class LoginForm(forms.Form):
    email = forms.CharField(max_length=254)
    password = forms.CharField(strip=False)


class ProfileForm(forms.Form):
    first_name = forms.CharField(max_length=60, strip=True, error_messages={"required": "Enter your first name."})
    last_name = forms.CharField(max_length=150, strip=True, required=False)


class ChangePasswordForm(forms.Form):
    current_password = forms.CharField(strip=False, error_messages={"required": "Enter your current password."})
    new_password = forms.CharField(strip=False, error_messages={"required": "Choose a new password."})
    new_password_confirm = forms.CharField(strip=False, error_messages={"required": "Type the new password again."})

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_current_password(self):
        value = self.cleaned_data["current_password"]
        if not self.user.check_password(value):
            raise ValidationError("Current password is incorrect.")
        return value

    def clean(self):
        cleaned = super().clean()
        new = cleaned.get("new_password")
        if new and cleaned.get("new_password_confirm") and new != cleaned["new_password_confirm"]:
            self.add_error("new_password_confirm", "Passwords do not match.")
        elif new:
            try:
                password_validation.validate_password(new, self.user)
            except ValidationError as exc:
                self.add_error("new_password", exc)
        return cleaned
