from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied, ValidationError
from django.forms import ModelForm
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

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
