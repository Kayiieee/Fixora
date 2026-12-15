from base64 import b64decode
from binascii import Error as Base64Error
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import URLValidator
from django.forms import ModelForm
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .demo import demo_administrator_credentials
from .models import Role, User
from .permissions import has_role


def application_home(request):
    if request.user.is_authenticated and has_role(request.user, Role.ADMINISTRATOR):
        return redirect("operations-dashboard")
    return redirect("administrator_login")


class AdministratorLoginForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not has_role(user, Role.ADMINISTRATOR):
            raise ValidationError(self.error_messages["invalid_login"], code="invalid_login")


class AdministratorLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = AdministratorLoginForm
    next_page = "operations-dashboard"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["demo_account"] = demo_administrator_credentials()
        context["show_reviewer_demo_accounts"] = _reviewer_access_enabled()
        apk = _android_apk_path()
        context["android_apk_available"] = bool(_android_apk_url() or (apk is not None and apk.is_file()))
        return context


def _reviewer_access_enabled():
    return settings.SHOW_REVIEWER_DEMO_ACCOUNTS and bool(
        settings.REVIEWER_ACCESS.get("code") and settings.REVIEWER_ACCESS.get("accounts")
    )


@never_cache
@require_safe
def reviewer_demo_accounts(request):
    if not _reviewer_access_enabled():
        raise Http404
    scheme, _, value = request.headers.get("Authorization", "").partition(" ")
    username, password = "", ""
    if scheme.lower() == "basic":
        try:
            username, _, password = b64decode(value, validate=True).decode("utf-8").partition(":")
        except (Base64Error, UnicodeDecodeError):
            pass
    if username != "reviewer" or not constant_time_compare(password, settings.REVIEWER_ACCESS["code"]):
        return HttpResponse(
            status=401,
            headers={"WWW-Authenticate": 'Basic realm="Fixora reviewer access", charset="UTF-8"'},
        )
    response = render(request, "accounts/reviewer_demo_accounts.html", {
        "accounts": settings.REVIEWER_ACCESS["accounts"],
    })
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def _android_apk_url():
    url = settings.ANDROID_APK_URL
    if not url:
        return None
    try:
        URLValidator(schemes=["https"])(url)
    except ValidationError:
        return None
    return url


def _android_apk_path():
    if settings.ANDROID_APK_PATH:
        return settings.BASE_DIR / Path(settings.ANDROID_APK_PATH)
    if settings.DEBUG:
        return settings.BASE_DIR.parent / "mobile/build/app/outputs/flutter-apk/app-debug.apk"
    return None


@require_safe
def download_android_apk(request):
    if url := _android_apk_url():
        return redirect(url)
    apk = _android_apk_path()
    if apk is None or not apk.is_file():
        raise Http404("The Android APK is unavailable.")
    try:
        file = apk.open("rb")
    except OSError as error:
        raise Http404("The Android APK is unavailable.") from error
    return FileResponse(
        file, as_attachment=True, filename="Fixora.apk",
        content_type="application/vnd.android.package-archive",
    )


class ProfileForm(ModelForm):
    class Meta:
        model = User
        fields = ("display_name",)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def administrator_profile(request):
    if not has_role(request.user, Role.ADMINISTRATOR):
        raise PermissionDenied
    form = ProfileForm(
        request.POST if request.method == "POST" else None, instance=request.user
    )
    if request.method == "POST" and form.is_valid():
        form.save(commit=False).save(update_fields=["display_name"])
        return redirect("administrator_profile")
    return render(request, "accounts/profile.html", {"form": form})
