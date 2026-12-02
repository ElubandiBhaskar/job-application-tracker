"""Register, log in, log out, profile and password change."""
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.utils.http import url_has_allowed_host_and_scheme

from core import throttle
from core.api import ApiError, api, json_body, validate

from .forms import ChangePasswordForm, LoginForm, ProfileForm, RegisterForm
from .models import User


def user_to_dict(user):
    return {
        "id": user.id,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "date_joined": user.date_joined,
    }


def safe_next(request, candidate):
    """Only ever send people to a page on this site after login."""
    if candidate and url_has_allowed_host_and_scheme(
        candidate, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return candidate
    return "/"


@api("POST", auth=False)
def register(request):
    throttle.check(request)
    data = json_body(request)
    cleaned = validate(RegisterForm(data))
    user = User.objects.create_user(
        email=cleaned["email"],
        password=cleaned["password"],
        first_name=cleaned["first_name"],
        last_name=cleaned["last_name"],
    )
    login(request, user)
    return {"user": user_to_dict(user), "next": "/"}, 201


@api("POST", auth=False)
def login_view(request):
    throttle.check(request)
    data = json_body(request)
    form = LoginForm(data)
    if not form.is_valid():
        raise ApiError(400, "Enter your email and password.", {
            "email": ["Enter your email address."] if "email" in form.errors else [],
            "password": ["Enter your password."] if "password" in form.errors else [],
        })
    user = authenticate(request, email=form.cleaned_data["email"].strip().lower(), password=form.cleaned_data["password"])
    if user is None:
        # same message whether the email is unknown or the password is wrong
        raise ApiError(401, "Incorrect email or password.")
    login(request, user)
    return {"user": user_to_dict(user), "next": safe_next(request, str(data.get("next") or ""))}


@api("POST")
def logout_view(request):
    logout(request)
    return None


@api("GET", "PATCH")
def me(request):
    if request.method == "PATCH":
        data = json_body(request)
        merged = {"first_name": request.user.first_name, "last_name": request.user.last_name, **data}
        cleaned = validate(ProfileForm(merged))
        # only these two fields can ever change here; email and privileges are not editable
        request.user.first_name = cleaned["first_name"]
        request.user.last_name = cleaned["last_name"]
        request.user.save(update_fields=["first_name", "last_name"])
    return {"user": user_to_dict(request.user)}


@api("POST")
def change_password(request):
    form = ChangePasswordForm(json_body(request), user=request.user)
    cleaned = validate(form)
    request.user.set_password(cleaned["new_password"])
    request.user.save(update_fields=["password"])
    # Django ends every other session for this user (their stored password hash no longer
    # matches) and keeps this one alive.
    update_session_auth_hash(request, request.user)
    return {"detail": "Password changed. Other devices have been signed out."}
