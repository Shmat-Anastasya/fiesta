import re

from django.contrib.auth import authenticate
from django.contrib.auth.forms import PasswordResetForm as DjangoPasswordResetForm
from django.contrib.auth.forms import SetPasswordForm as DjangoSetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.forms import (
    CharField,
    DateInput,
    EmailField,
    FileInput,
    Form,
    ModelChoiceField,
    ModelForm,
    PasswordInput,
)

from catalog.models import Category

from .models import Account, SpecialistProfile, UserProfile

NAME_RE = re.compile(r"^[A-Za-zА-Яа-яЁё]+([ \-][A-Za-zА-Яа-яЁё]+)*$")
LETTER_RE = re.compile(r"[A-Za-zА-Яа-яЁё]")
DIGIT_RE = re.compile(r"\d")

PHONE_OPERATOR_CODES = ("25", "29", "33", "44", "17")


def clean_by_phone(value, required=False):
    """Маска +375 XX XXX XXXX. Возвращает нормализованный номер.
    Пустое значение допустимо, только если required=False."""
    digits = re.sub(r"\D", "", value or "")
    if digits.startswith("375"):
        digits = digits[3:]
    elif digits.startswith("80"):
        digits = digits[2:]
    if not digits:
        if required:
            raise ValidationError("Укажите номер телефона")
        return ""
    if len(digits) != 9:
        raise ValidationError("Введите номер полностью: +375 XX XXX XXXX")
    if digits[:2] not in PHONE_OPERATOR_CODES:
        raise ValidationError("Такого кода оператора не бывает (25, 29, 33, 44, 17)")
    return f"+375 {digits[:2]} {digits[2:5]} {digits[5:]}"


def password_rule_errors(password, email=None):
    """Общие правила пароля: буквы+цифры, не совпадает с почтой.
    Длину (8+) проверяет Django MinimumLengthValidator отдельно."""
    errors = []
    if not (LETTER_RE.search(password) and DIGIT_RE.search(password)):
        errors.append("Пароль должен содержать и буквы, и цифры")
    if email and password.strip().lower() == email.strip().lower():
        errors.append("Пароль не должен совпадать с почтой")
    return errors


class LoginForm(Form):
    email = EmailField(label="Электронная почта")
    password = CharField(label="Пароль", widget=PasswordInput)

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "input"
        self.fields["email"].widget.attrs["placeholder"] = "Электронная почта"
        self.fields["password"].widget.attrs["placeholder"] = "Введите пароль"

    def clean(self):
        cleaned = super().clean()
        email = cleaned.get("email")
        password = cleaned.get("password")
        if email and password:
            user = authenticate(self.request, username=email, password=password)
            if user is None:
                self.add_error("password", "Неверная почта или пароль")
            self.user = user
        return cleaned


class StyledPasswordResetForm(DjangoPasswordResetForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        email = self.fields["email"]
        email.label = "Электронная почта"
        email.widget.attrs["class"] = "input"
        email.widget.attrs["placeholder"] = "Электронная почта"


class StyledSetPasswordForm(DjangoSetPasswordForm):
    def __init__(self, user, *args, **kwargs):
        super().__init__(user, *args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "input"
            field.help_text = ""
        self.fields["new_password1"].label = "Введите пароль"
        self.fields["new_password1"].widget.attrs["placeholder"] = "Введите пароль"
        self.fields["new_password2"].label = "Подтвердите пароль"
        self.fields["new_password2"].widget.attrs["placeholder"] = "Подтвердите пароль"

    def clean_new_password1(self):
        password = self.cleaned_data["new_password1"]
        errors = password_rule_errors(password, self.user.email)
        if errors:
            raise ValidationError(errors)
        return password


class CustomerRegistrationForm(Form):
    first_name = CharField(label="Имя", max_length=100)
    email = EmailField(label="Электронная почта")
    password1 = CharField(label="Введите пароль", widget=PasswordInput)
    password2 = CharField(label="Подтвердить пароль", widget=PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "input"
        self.fields["first_name"].widget.attrs["placeholder"] = "Введите имя"
        self.fields["email"].widget.attrs["placeholder"] = "Электронная почта"
        self.fields["password1"].widget.attrs["placeholder"] = "Введите пароль"
        self.fields["password2"].widget.attrs["placeholder"] = "Подтвердите пароль"

    def clean_first_name(self):
        name = self.cleaned_data["first_name"].strip()
        if not (2 <= len(name) <= 50) or not NAME_RE.match(name):
            raise ValidationError("Только буквы, дефис и пробел (2–50 символов)")
        return name

    def clean_email(self):
        email = Account.objects.normalize_email(self.cleaned_data["email"])
        if Account.objects.filter(email__iexact=email).exists():
            raise ValidationError("Такая почта уже зарегистрирована")
        return email

    def clean_password1(self):
        password = self.cleaned_data["password1"]
        errors = []
        try:
            validate_password(password)
        except ValidationError as exc:
            errors.extend(exc.messages)
        errors.extend(
            password_rule_errors(password, self.cleaned_data.get("email"))
        )
        if errors:
            raise ValidationError(list(dict.fromkeys(errors)))
        return password

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "Пароли не совпадают")
        return cleaned

    def save(self):
        account = Account.objects.create_user(
            self.cleaned_data["email"],
            self.cleaned_data["password1"],
            role=Account.Role.CUSTOMER,
        )
        UserProfile.objects.create(
            account=account,
            first_name=self.cleaned_data["first_name"],
            last_name="",
            patronymic="",
            phone="",
            city="Минск",
        )
        return account


class SpecialistRegistrationForm(CustomerRegistrationForm):
    category = ModelChoiceField(label="Категория", queryset=Category.objects.none())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(is_hidden=False)
        self.fields["category"].empty_label = "Выберите категорию"
        self.fields["category"].widget.attrs["class"] = "input"
        self.order_fields(["first_name", "category", "email", "password1", "password2"])

    def save(self):
        account = Account.objects.create_user(
            self.cleaned_data["email"],
            self.cleaned_data["password1"],
            role=Account.Role.SPECIALIST,
        )
        SpecialistProfile.objects.create(
            account=account,
            first_name=self.cleaned_data["first_name"],
            last_name="",
            patronymic="",
            phone="",
            city="Минск",
            category=self.cleaned_data["category"],
        )
        return account


class ProfileForm(ModelForm):
    email = EmailField(label="Электронная почта")

    class Meta:
        fields = [
            "first_name",
            "last_name",
            "patronymic",
            "birth_date",
            "phone",
            "photo",
            "instagram",
            "telegram",
            "pinterest",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].initial = self.instance.account.email
        self.fields["phone"].label = "Номер телефона"
        self.fields["phone"].widget.attrs.update(
            {
                "data-phone-mask": "1",
                "inputmode": "tel",
                "autocomplete": "tel",
                "placeholder": "+375 44 741 0212",
            }
        )
        for field in self.fields.values():
            field.widget.attrs["class"] = "input"
        self.fields["birth_date"].widget = DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date", "class": "input"},
        )
        self.fields["birth_date"].input_formats = ["%Y-%m-%d"]
        self.fields["photo"].widget = FileInput(
            attrs={
                "class": "avatar-file",
                "accept": ".jpg,.jpeg,.png,image/jpeg,image/png",
            }
        )

    def clean_email(self):
        email = Account.objects.normalize_email(self.cleaned_data["email"])
        taken = Account.objects.filter(email__iexact=email).exclude(
            pk=self.instance.account_id
        )
        if taken.exists():
            raise ValidationError("Такая почта уже зарегистрирована")
        return email

    def clean_phone(self):
        return clean_by_phone(self.cleaned_data.get("phone"))

    def save(self, commit=True):
        profile = super().save(commit=commit)
        if commit:
            account = profile.account
            email = self.cleaned_data["email"]
            if account.email != email:
                account.email = email
                account.save(update_fields=["email"])
        return profile


class UserProfileForm(ProfileForm):
    class Meta(ProfileForm.Meta):
        model = UserProfile


class SpecialistProfileForm(ProfileForm):
    class Meta(ProfileForm.Meta):
        model = SpecialistProfile
