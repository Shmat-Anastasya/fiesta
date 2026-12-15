from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import (
    LogoutView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .forms import (
    CustomerRegistrationForm,
    LoginForm,
    SpecialistProfileForm,
    SpecialistRegistrationForm,
    UserProfileForm,
)
from .models import Account, SpecialistProfile, UserProfile


def login_view(request):
    if request.user.is_authenticated:
        return redirect("cabinet")
    form = LoginForm(request, request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.user)
        if form.user.is_staff:
            return redirect("/admin/")
        return redirect("cabinet")
    return render(request, "accounts/login.html", {"form": form})


def register_customer(request):
    return _register(request, CustomerRegistrationForm, "Регистрация пользователя")


def register_specialist(request):
    return _register(request, SpecialistRegistrationForm, "Регистрация специалиста")


def _register(request, form_class, title):
    if request.user.is_authenticated:
        return redirect("cabinet")
    form = form_class(request.POST or None)
    if request.method == "POST" and form.is_valid():
        account = form.save()
        login(request, account)
        return redirect("cabinet")
    return render(
        request,
        "accounts/register.html",
        {"form": form, "title": title, "page_title": title},
    )


def _profile(user):
    if user.role == Account.Role.CUSTOMER:
        try:
            return user.user_profile
        except UserProfile.DoesNotExist:
            return None
    try:
        return user.specialist_profile
    except SpecialistProfile.DoesNotExist:
        return None


@login_required
def cabinet(request):
    profile = _profile(request.user)
    if profile is None:
        return render(
            request,
            "accounts/cabinet.html",
            {"form": None, "profile": None, "section": "main"},
        )
    form_class = (
        UserProfileForm
        if request.user.role == Account.Role.CUSTOMER
        else SpecialistProfileForm
    )
    form = form_class(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Данные сохранены")
        return redirect("cabinet")
    return render(
        request,
        "accounts/cabinet.html",
        {"form": form, "profile": profile, "section": "main"},
    )


def email_check(request):
    email = Account.objects.normalize_email(request.GET.get("email", "")).strip()
    taken = bool(email) and Account.objects.filter(email__iexact=email).exists()
    return JsonResponse({"taken": taken})


class DemoPasswordResetView(PasswordResetView):
    def form_valid(self, form):
        if not settings.PASSWORD_RESET_DEMO:
            return super().form_valid(form)
        self.request.session.pop("reset_link", None)
        user = next(iter(form.get_users(form.cleaned_data["email"])), None)
        if user is not None:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            path = reverse("password_reset_confirm", args=[uid, token])
            self.request.session["reset_link"] = self.request.build_absolute_uri(path)
        return redirect(self.get_success_url())


class DemoPasswordResetDoneView(PasswordResetDoneView):
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["demo"] = settings.PASSWORD_RESET_DEMO
        context["reset_link"] = self.request.session.pop("reset_link", None)
        return context


logout_view = LogoutView.as_view()
