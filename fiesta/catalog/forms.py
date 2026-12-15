from django.core.exceptions import ValidationError
from django.forms import (
    CharField,
    ChoiceField,
    DateField,
    DateInput,
    DecimalField,
    EmailField,
    Form,
    IntegerField,
    Textarea,
    ModelChoiceField,
    ModelForm,
    RadioSelect,
)

from accounts.models import SpecialistProfile

from .models import Category, ServicePackage


class CatalogFilterForm(Form):
    category = ModelChoiceField(
        label="Категория",
        required=False,
        queryset=Category.objects.none(),
        empty_label="Все категории",
    )
    price_mode = ChoiceField(
        label="Цена",
        required=False,
        choices=[
            ("", "Любая"),
            ("service", "За всю услугу"),
            ("hour", "За час"),
        ],
    )
    price_max = DecimalField(
        label="До, бел. руб.",
        required=False,
        min_value=0,
        decimal_places=2,
        max_digits=10,
    )
    event_date = DateField(label="Дата мероприятия", required=False)
    sort = ChoiceField(
        label="Сортировка",
        required=False,
        choices=[
            ("", "Без сортировки"),
            ("rating", "По рейтингу"),
            ("price", "По цене, сначала дешевле"),
            ("price_desc", "По цене, сначала дороже"),
        ],
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(is_hidden=False)
        for field in self.fields.values():
            field.widget.attrs["class"] = "input"
        self.fields["price_mode"].widget = RadioSelect()
        self.fields["price_mode"].choices = self.fields["price_mode"].choices
        self.fields["event_date"].widget = DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date", "class": "input"},
        )
        self.fields["event_date"].input_formats = ["%Y-%m-%d"]
        self.fields["sort"].widget.attrs["aria-label"] = "Сортировка"


class QuestionnaireForm(ModelForm):
    class Meta:
        model = SpecialistProfile
        fields = ["category", "description", "career_start"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(is_hidden=False)
        self.fields["category"].empty_label = None
        self.fields["description"].widget.attrs["maxlength"] = 2000
        self.fields["career_start"].widget = DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date", "class": "input"},
        )
        self.fields["career_start"].input_formats = ["%Y-%m-%d"]
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "input")

    def clean_description(self):
        text = self.cleaned_data["description"]
        if len(text) > 2000:
            self.add_error("description", "Описание не длиннее 2000 символов")
        return text


class ServicePackageForm(ModelForm):
    class Meta:
        model = ServicePackage
        fields = ["title", "hours", "season_from", "season_to", "description", "included"]
        labels = {
            "title": "Название услуги",
            "hours": "Длительность, часов",
            "season_from": "Цена от, BYN",
            "season_to": "Цена до, BYN",
            "description": "Описание",
            "included": "Что входит",
        }
        widgets = {
            "description": Textarea(attrs={"rows": 4}),
            "included": Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["title"].widget.attrs["placeholder"] = "Например, «Мини-съёмка»"
        self.fields["hours"].widget.attrs["placeholder"] = "Необязательно"
        self.fields["included"].widget.attrs["placeholder"] = "Каждый пункт с новой строки"
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "input")

    def clean(self):
        data = super().clean()
        low = data.get("season_from")
        high = data.get("season_to")
        if low is not None and low < 0:
            self.add_error("season_from", "Цена не может быть меньше нуля")
        if low is not None and high is not None and high < low:
            self.add_error("season_to", "Цена «до» не может быть меньше цены «от»")
        return data


class PortfolioForm(Form):
    album_title = CharField(label="Название альбома", max_length=50)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["album_title"].widget.attrs["class"] = "input"

    def clean_album_title(self):
        title = self.cleaned_data["album_title"].strip()
        if "/" in title:
            raise ValidationError("Название не должно содержать «/»")
        return title


class QuestionForm(Form):
    name = CharField(label="Имя", max_length=100)
    email = EmailField(label="Электронная почта", required=False)
    event_date = DateField(label="Дата мероприятия", required=False)
    guests = IntegerField(
        label="Количество гостей", required=False, min_value=1, max_value=10000
    )
    text = CharField(label="Сообщение", widget=Textarea(attrs={"rows": 4}))

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["name"].widget.attrs["placeholder"] = "Введите имя"
        self.fields["email"].widget.attrs["placeholder"] = "Электронная почта"
        self.fields["guests"].widget.attrs["placeholder"] = "Количество гостей"
        self.fields["text"].widget.attrs["placeholder"] = "Введите сообщение"
        self.fields["event_date"].widget = DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date", "aria-label": "Дата мероприятия"},
        )
        self.fields["event_date"].input_formats = ["%Y-%m-%d"]
        for field in self.fields.values():
            field.widget.attrs["class"] = "input"

    def clean_email(self):
        email = self.cleaned_data.get("email", "")
        if self.user is not None and self.user.is_authenticated:
            return self.user.email
        if not email:
            raise ValidationError("Укажите почту, чтобы специалист мог ответить")
        return email
