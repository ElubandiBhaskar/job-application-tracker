"""
Search, filtering and ordering for each list endpoint. Every function starts from the
logged-in user's own rows, which is the whole access-control story: there is no way to
ask for somebody else's record because it was never in the queryset.
"""
from functools import reduce
from operator import or_

from django.db.models import Count, F, Q
from django.utils import timezone

from core.api import parse_bool, parse_choice, parse_choices, parse_date, parse_int

from .models import Company, Interview, JobApplication


def search(queryset, request, fields):
    """
    ?search=react remote  ->  every word must appear in at least one of the fields
    (case-insensitive), the same behaviour people expect from a search box.
    """
    words = request.GET.get("search", "").split()
    if not words:
        return queryset
    for word in words:
        queryset = queryset.filter(reduce(or_, (Q(**{f"{field}__icontains": word}) for field in fields)))
    return queryset


def order(queryset, request, allowed, default):
    """
    ?ordering=-applied_date. Unknown fields are ignored. Empty values always sort last
    (MySQL puts NULLs first on ascending order) and `id` is added as a tie-breaker, so
    rows with equal values can't repeat or vanish between pages.
    """
    requested = request.GET.get("ordering", "").strip()
    field = requested.lstrip("-")
    if field not in allowed:
        requested = default
        field = default.lstrip("-")
    descending = requested.startswith("-")
    expression = F(field)
    first = expression.desc(nulls_last=True) if descending else expression.asc(nulls_last=True)
    return queryset.order_by(first, F("id").desc() if descending else F("id").asc())


# --- companies -------------------------------------------------------------------


def company_queryset(user):
    return Company.objects.filter(owner=user).annotate(application_count=Count("applications"))


def company_list(user, request):
    qs = search(company_queryset(user), request, ["name", "location", "industry", "notes"])
    industry = request.GET.get("industry", "").strip()
    if industry:
        qs = qs.filter(industry__iexact=industry)
    return order(qs, request, {"name", "created_at", "application_count"}, "name")


# --- applications ----------------------------------------------------------------


def application_queryset(user):
    return (
        JobApplication.objects.filter(owner=user)
        .select_related("company")
        .annotate(interview_count=Count("interviews"))
    )


def application_list(user, request):
    qs = search(
        application_queryset(user), request,
        ["job_title", "company__name", "location", "source", "notes"],
    )

    statuses = parse_choices(request, "status", JobApplication.Status.choices)
    if statuses:
        qs = qs.filter(status__in=statuses)

    work_mode = parse_choice(request, "work_mode", JobApplication.WorkMode.choices)
    if work_mode:
        qs = qs.filter(work_mode=work_mode)

    company = parse_int(request, "company")
    if company is not None:
        qs = qs.filter(company_id=company)

    source = request.GET.get("source", "").strip()
    if source:
        qs = qs.filter(source__iexact=source)

    applied_after = parse_date(request, "applied_after")
    if applied_after:
        qs = qs.filter(applied_date__gte=applied_after)
    applied_before = parse_date(request, "applied_before")
    if applied_before:
        qs = qs.filter(applied_date__lte=applied_before)

    # active=true: still in play (not accepted / rejected / withdrawn); false: the closed ones
    active = parse_bool(request, "active")
    if active is True:
        qs = qs.exclude(status__in=JobApplication.CLOSED_STATUSES)
    elif active is False:
        qs = qs.filter(status__in=JobApplication.CLOSED_STATUSES)

    return order(
        qs, request,
        {"updated_at", "created_at", "applied_date", "job_title", "company__name", "status"},
        "-updated_at",
    )


# --- interviews ------------------------------------------------------------------


def interview_queryset(user):
    return Interview.objects.filter(application__owner=user).select_related("application__company")


def interview_list(user, request):
    qs = search(
        interview_queryset(user), request,
        ["interviewer", "location", "notes", "application__job_title", "application__company__name"],
    )
    application = parse_int(request, "application")
    if application is not None:
        qs = qs.filter(application_id=application)
    status = parse_choice(request, "status", Interview.Status.choices)
    if status:
        qs = qs.filter(status=status)
    kind = parse_choice(request, "kind", Interview.Kind.choices)
    if kind:
        qs = qs.filter(kind=kind)

    upcoming = parse_bool(request, "upcoming")
    if upcoming is not None:
        soon = Q(status=Interview.Status.SCHEDULED, scheduled_at__gte=timezone.now())
        qs = qs.filter(soon) if upcoming else qs.exclude(soon)

    return order(qs, request, {"scheduled_at", "created_at"}, "scheduled_at")
