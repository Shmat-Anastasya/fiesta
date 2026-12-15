from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Min, Prefetch, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

import calendar
from datetime import date, timedelta

from accounts.models import Account, SpecialistProfile, UserProfile
from catalog.models import CategoryPriceField, Photo
from catalog.views import TILES, experience_phrase, price_annotations, rule_covers

from .forms import AddSpecialistForm, BookingForm, ProjectForm, ReplyForm, ReviewForm
from .models import Booking, Favorite, Project, Review, RoleCandidate


def _customer(request):
    if request.user.role != Account.Role.CUSTOMER:
        messages.error(request, "Эта страница только для пользователя")
        return None
    try:
        return request.user.user_profile
    except UserProfile.DoesNotExist:
        messages.error(request, "Эта страница только для пользователя")
        return None


@login_required
@require_POST
def toggle_favorite(request, pk):
    customer = _customer(request)
    specialist = get_object_or_404(SpecialistProfile, pk=pk)
    wants_json = request.headers.get("x-requested-with") == "fetch"
    if customer is None:
        if wants_json:
            return JsonResponse({"ok": False}, status=403)
        return redirect(specialist)
    favorite = Favorite.objects.filter(customer=customer, specialist=specialist)
    if favorite.exists():
        favorite.delete()
        is_favorite = False
    else:
        Favorite.objects.create(customer=customer, specialist=specialist)
        is_favorite = True
    if wants_json:
        return JsonResponse({"ok": True, "favorite": is_favorite})
    next_url = request.POST.get("next") or ""
    if next_url == "favorites":
        return redirect("favorites")
    if next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect(specialist)


@login_required
def favorites(request):
    customer = _customer(request)
    if customer is None:
        return redirect("cabinet")
    items = (
        Favorite.objects.filter(customer=customer)
        .select_related("specialist", "specialist__category")
        .prefetch_related(
            Prefetch(
                "specialist__photos",
                queryset=Photo.objects.filter(kind=Photo.Kind.MAIN),
                to_attr="main_photo_list",
            )
        )
        .annotate(
            **price_annotations("specialist__"),
            hour_price=Min(
                "specialist__prices__amount",
                filter=Q(
                    specialist__prices__price_field__kind=CategoryPriceField.Kind.HOUR
                ),
            ),
            rating_value=Avg(
                "specialist__reviews__rating",
                filter=Q(specialist__reviews__is_hidden=False),
            ),
            review_count=Count(
                "specialist__reviews",
                filter=Q(specialist__reviews__is_hidden=False),
                distinct=True,
            ),
        )
        .order_by("-created_at")
    )
    for item in items:
        item.specialist.effective_price = item.effective_price
        item.specialist.hour_price = item.hour_price
        item.specialist.rating_value = item.rating_value
        item.specialist.review_count = item.review_count
    return render(
        request,
        "projects/favorites.html",
        {"items": items, "section": "favorites", "favorite_ids": []},
    )


@login_required
def projects(request):
    customer = _customer(request)
    if customer is None:
        return redirect("cabinet")
    form = ProjectForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        project = form.save(commit=False)
        project.owner = customer
        project.save()
        messages.success(request, "Проект создан")
        return redirect("project_detail", pk=project.pk)
    tab = request.GET.get("tab", "all")
    items = customer.projects.annotate(
        team_count=Count("role_candidates", distinct=True)
    ).order_by("-pk")
    if tab == Project.Status.IN_PROGRESS:
        items = items.filter(status=Project.Status.IN_PROGRESS)
    elif tab == Project.Status.COMPLETED:
        items = items.filter(status=Project.Status.COMPLETED)
    else:
        tab = "all"
    for project in items:
        project.date_label = (
            f"{project.event_date.day} {MONTHS_GEN[project.event_date.month - 1]} "
            f"{project.event_date.year}"
        )
    return render(
        request,
        "projects/projects.html",
        {"form": form, "projects": items, "tab": tab, "section": "projects"},
    )


@login_required
def project_detail(request, pk):
    customer = _customer(request)
    if customer is None:
        return redirect("cabinet")
    project = get_object_or_404(Project, pk=pk, owner=customer)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "complete":
            project.status = Project.Status.COMPLETED
            project.save(update_fields=["status"])
            messages.success(request, "Проект завершён")
        elif action == "remove":
            if project.status == Project.Status.IN_PROGRESS:
                project.role_candidates.filter(pk=request.POST.get("candidate")).delete()
        elif action == "review":
            result = _save_review(request, customer, project)
            if request.headers.get("x-requested-with") == "fetch":
                if result == "ok":
                    return JsonResponse({"ok": True})
                return JsonResponse({"ok": False, "error": result}, status=400)
            if result == "ok":
                messages.success(request, "Отзыв сохранён")
            else:
                messages.error(request, result)
        return redirect("project_detail", pk=project.pk)
    team = (
        project.role_candidates.select_related("specialist", "specialist__category")
        .prefetch_related(
            Prefetch(
                "specialist__photos",
                queryset=Photo.objects.filter(kind=Photo.Kind.MAIN),
                to_attr="main_photo_list",
            )
        )
        .annotate(
            **price_annotations("specialist__"),
            hour_price=Min(
                "specialist__prices__amount",
                filter=Q(
                    specialist__prices__price_field__kind=CategoryPriceField.Kind.HOUR
                ),
            ),
            rating_value=Avg(
                "specialist__reviews__rating",
                filter=Q(specialist__reviews__is_hidden=False),
            ),
            review_count=Count(
                "specialist__reviews",
                filter=Q(specialist__reviews__is_hidden=False),
                distinct=True,
            ),
        )
    )
    for member in team:
        member.specialist.effective_price = member.effective_price
        member.specialist.hour_price = member.hour_price
        member.specialist.rating_value = member.rating_value
        member.specialist.review_count = member.review_count
    reviewed = set(project.reviews.values_list("specialist_id", flat=True))
    return render(
        request,
        "projects/project_detail.html",
        {
            "project": project,
            "team": team,
            "reviewed": reviewed,
            "review_form": ReviewForm(),
            "favorite_ids": set(
                customer.favorites.values_list("specialist_id", flat=True)
            ),
            "section": "projects",
        },
    )


def _save_review(request, customer, project):
    if project.status != Project.Status.COMPLETED:
        return "Отзыв можно оставить после завершения проекта"
    specialist = get_object_or_404(
        SpecialistProfile,
        pk=request.POST.get("specialist"),
        role_candidates__project=project,
    )
    if Review.objects.filter(
        author=customer, specialist=specialist, project=project
    ).exists():
        return "Отзыв этому специалисту уже оставлен"
    form = ReviewForm(request.POST)
    if not form.is_valid():
        return "Проверьте оценку и текст отзыва"
    review = form.save(commit=False)
    review.author = customer
    review.specialist = specialist
    review.project = project
    review.save()
    return "ok"


@login_required
@require_POST
def add_to_project(request, pk):
    customer = _customer(request)
    specialist = get_object_or_404(SpecialistProfile, pk=pk)
    if customer is None:
        return redirect(specialist)
    form = AddSpecialistForm(request.POST, owner=customer)
    if not form.is_valid():
        messages.error(request, "Выберите проект или заполните данные нового")
        return redirect(specialist)
    project = form.cleaned_data["project"]
    if project is None:
        project = Project.objects.create(
            owner=customer,
            title=form.cleaned_data["title"],
            event_type=form.cleaned_data["event_type"],
            event_date=form.cleaned_data["event_date"],
            description="",
        )
    role_title = specialist.category.name
    taken = project.role_candidates.filter(category=specialist.category).exists()
    if not taken:
        taken = project.role_candidates.filter(role_title__iexact=role_title).exists()
    if taken:
        messages.error(request, "В этом проекте уже есть специалист этой категории")
        return redirect(specialist)
    RoleCandidate.objects.create(
        project=project,
        role_title=role_title,
        category=specialist.category,
        specialist=specialist,
        status=RoleCandidate.Status.SELECTED,
    )
    messages.success(request, "Специалист выбран в проект")
    return redirect("project_detail", pk=project.pk)


@login_required
def specialist_reviews(request):
    if request.user.role != Account.Role.SPECIALIST:
        messages.error(request, "Эта страница только для специалиста")
        return redirect("cabinet")
    profile = request.user.specialist_profile
    if request.method == "POST":
        review = get_object_or_404(Review, pk=request.POST.get("review"), specialist=profile)
        form = ReplyForm(request.POST, instance=review)
        if form.is_valid():
            form.save()
            messages.success(request, "Ответ сохранён")
        return redirect("specialist_reviews")
    reviews = profile.reviews.filter(is_hidden=False).select_related("author", "project")
    return render(
        request,
        "projects/specialist_reviews.html",
        {"reviews": reviews, "section": "reviews"},
    )


MONTHS = [
    "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
]
MONTHS_GEN = [
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
]
WEEKDAYS = [
    "понедельник", "вторник", "среда", "четверг",
    "пятница", "суббота", "воскресенье",
]


def _shift_month(base, offset):
    month = base.month - 1 + offset
    year = base.year + month // 12
    month = month % 12 + 1
    return date(year, month, 1)


def _date_label(day):
    return f"{day.day} {MONTHS_GEN[day.month - 1]} {day.year}, {WEEKDAYS[day.weekday()]}"


def _busy_dates(specialist, start, end):
    busy = set(
        specialist.bookings.filter(
            status=Booking.Status.ACCEPTED,
            date__gte=start,
            date__lte=end,
        ).values_list("date", flat=True)
    )
    rules = specialist.availability_rules.filter(
        start_date__lte=end
    ).prefetch_related("exceptions")
    for rule in rules:
        taken = {item.date for item in rule.exceptions.all()}
        day = max(start, rule.start_date)
        while day <= end:
            if rule_covers(rule, day, taken):
                busy.add(day)
            day += timedelta(days=1)
    return busy


def _month_grid(year, month, today, busy, selected):
    weeks = []
    for week in calendar.Calendar(firstweekday=0).monthdatescalendar(year, month):
        cells = []
        for day in week:
            if day.month != month:
                cells.append(None)
            elif day < today:
                cells.append({"num": day.day, "state": "past", "iso": day.isoformat()})
            elif day in busy:
                cells.append({"num": day.day, "state": "busy", "iso": day.isoformat()})
            elif day == selected:
                cells.append({"num": day.day, "state": "selected", "iso": day.isoformat()})
            else:
                cells.append({"num": day.day, "state": "free", "iso": day.isoformat()})
        weeks.append(cells)
    return {"title": f"{MONTHS[month - 1]} {year}", "weeks": weeks}


def _experience_line(specialist):
    if not specialist.career_start:
        return ""
    today = date.today()
    years = today.year - specialist.career_start.year
    if (today.month, today.day) < (
        specialist.career_start.month,
        specialist.career_start.day,
    ):
        years -= 1
    return experience_phrase(years)


@login_required
def booking_wizard(request, pk):
    customer = _customer(request)
    specialist = get_object_or_404(
        SpecialistProfile.objects.select_related("category"),
        pk=pk,
        category__is_hidden=False,
    )
    if customer is None:
        return redirect(specialist)

    today = date.today()
    first_month = date(today.year, today.month, 1)
    limit = _shift_month(first_month, 11)

    base = first_month
    raw_month = request.GET.get("month", "")
    try:
        if raw_month:
            year, month = (int(part) for part in raw_month.split("-"))
            base = date(year, month, 1)
    except (TypeError, ValueError):
        base = first_month
    base = min(max(base, first_month), limit)

    end = _shift_month(base, 2) - timedelta(days=1)
    busy = _busy_dates(specialist, today, end)

    raw_date = request.POST.get("date", "") or request.GET.get("date", "")
    selected = None
    try:
        if raw_date:
            selected = date.fromisoformat(raw_date)
    except ValueError:
        selected = None
    if selected is not None and (selected < today or selected in busy):
        selected = None

    form = BookingForm(specialist=specialist, owner=customer)
    if request.method == "POST":
        form = BookingForm(request.POST, specialist=specialist, owner=customer)
        if selected is None:
            messages.error(request, "Выберите свободную дату в календаре")
        elif not form.is_valid():
            messages.error(request, "Проверьте поля заявки")
        else:
            data = form.cleaned_data
            project = data["project"]
            if data["mode"] == BookingForm.MODE_PROJECT and project is None:
                project = Project.objects.create(
                    owner=customer,
                    title=data["title"],
                    event_type=data["event_type"],
                    event_date=selected,
                    description="",
                )
            if project and (
                project.role_candidates.filter(category=specialist.category).exists()
                or project.role_candidates.filter(
                    role_title__iexact=specialist.category.name
                ).exists()
            ):
                messages.error(
                    request, "В этом проекте уже есть специалист этой категории"
                )
            elif Booking.objects.filter(
                customer=customer,
                specialist=specialist,
                date=selected,
                status__in=[Booking.Status.PENDING, Booking.Status.ACCEPTED],
            ).exists():
                messages.error(
                    request, "У вас уже есть заявка этому специалисту на эту дату"
                )
            else:
                Booking.objects.create(
                    customer=customer,
                    specialist=specialist,
                    project=project,
                    service=data["service"],
                    date=selected,
                    message=data["message"],
                )
                messages.success(request, "Заявка на бронирование отправлена")
                return redirect("bookings")

    step = 2 if selected is not None and (
        request.method == "POST" or request.GET.get("step") == "2"
    ) else 1
    next_month = _shift_month(base, 1)
    context = {
        "specialist": specialist,
        "category_label": TILES.get(
            specialist.category.name, ("", "", specialist.category.name, "")
        )[2],
        "experience_line": _experience_line(specialist),
        "photo": specialist.photos.filter(kind=Photo.Kind.MAIN).first(),
        "calendars": [
            _month_grid(base.year, base.month, today, busy, selected),
            _month_grid(next_month.year, next_month.month, today, busy, selected),
        ],
        "prev_month": (
            _shift_month(base, -1).strftime("%Y-%m") if base > first_month else None
        ),
        "next_month": (
            _shift_month(base, 1).strftime("%Y-%m") if base < limit else None
        ),
        "month": base.strftime("%Y-%m"),
        "selected": selected,
        "selected_label": _date_label(selected) if selected else "",
        "step": step,
        "form": form,
    }
    return render(request, "projects/booking.html", context)


@login_required
def bookings(request):
    if request.user.role == Account.Role.SPECIALIST:
        profile = request.user.specialist_profile
        if request.method == "POST":
            booking = get_object_or_404(
                Booking,
                pk=request.POST.get("booking"),
                specialist=profile,
                status=Booking.Status.PENDING,
            )
            action = request.POST.get("action")
            conflict = booking.project_id and (
                booking.project.role_candidates.filter(
                    category=profile.category
                ).exclude(specialist=profile).exists()
            )
            if action == "accept" and not conflict:
                booking.status = Booking.Status.ACCEPTED
                booking.decided_at = timezone.now()
                booking.save(update_fields=["status", "decided_at"])
                if booking.project_id:
                    RoleCandidate.objects.get_or_create(
                        project=booking.project,
                        role_title=profile.category.name,
                        specialist=profile,
                        defaults={
                            "category": profile.category,
                            "status": RoleCandidate.Status.ACCEPTED,
                            "decided_at": timezone.now(),
                        },
                    )
                messages.success(request, "Бронь принята")
            elif action == "accept":
                messages.error(
                    request, "В этом проекте уже есть специалист вашей категории"
                )
            elif action == "decline":
                booking.status = Booking.Status.DECLINED
                booking.decided_at = timezone.now()
                booking.save(update_fields=["status", "decided_at"])
                messages.success(request, "Бронь отклонена")
            return redirect("bookings")
        items = profile.bookings.select_related(
            "customer", "service", "project", "project__event_type"
        )
        return render(
            request,
            "projects/bookings.html",
            {"items": items, "section": "bookings", "incoming": True},
        )

    customer = _customer(request)
    if customer is None:
        return redirect("cabinet")
    if request.method == "POST":
        booking = get_object_or_404(
            Booking,
            pk=request.POST.get("booking"),
            customer=customer,
            status=Booking.Status.PENDING,
        )
        if request.POST.get("action") == "cancel":
            booking.status = Booking.Status.CANCELLED
            booking.decided_at = timezone.now()
            booking.save(update_fields=["status", "decided_at"])
            messages.success(request, "Бронь отменена")
        return redirect("bookings")
    items = customer.bookings.select_related(
        "specialist", "specialist__category", "service", "project", "project__event_type"
    ).prefetch_related(
        Prefetch(
            "specialist__photos",
            queryset=Photo.objects.filter(kind=Photo.Kind.MAIN),
            to_attr="main_photo_list",
        )
    )
    return render(
        request,
        "projects/bookings.html",
        {"items": items, "section": "bookings", "incoming": False},
    )
