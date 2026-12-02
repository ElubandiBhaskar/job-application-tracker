"""The JSON API: applications, companies, interviews, history and dashboard stats."""
from datetime import date

from django.db import IntegrityError, transaction
from django.db.models import Count, ProtectedError
from django.db.models.functions import TruncMonth
from django.shortcuts import get_object_or_404
from django.utils import timezone

from core.api import ApiError, api, json_body, paginate, validate

from . import queries
from .forms import ApplicationForm, CompanyForm, InterviewForm
from .models import Company, Interview, JobApplication, StatusHistory
from .serializers import (
    application_form_values,
    application_to_dict,
    company_form_values,
    company_to_dict,
    history_to_dict,
    interview_form_values,
    interview_to_dict,
)


# ---------------------------------------------------------------------- companies


@api("GET", "POST")
def companies(request):
    if request.method == "GET":
        return paginate(request, queries.company_list(request.user, request), company_to_dict)

    form = CompanyForm(json_body(request), owner=request.user)
    cleaned = validate(form)
    try:
        company = Company.objects.create(owner=request.user, **cleaned)
    except IntegrityError:
        # a double click slipped past the duplicate check in the form
        raise ApiError(400, "Please fix the highlighted fields.", {"name": ["You already have a company with this name."]})
    return company_to_dict(queries.company_queryset(request.user).get(pk=company.pk)), 201


@api("GET", "PATCH", "PUT", "DELETE")
def company_detail(request, pk):
    company = get_object_or_404(queries.company_queryset(request.user), pk=pk)

    if request.method == "GET":
        return company_to_dict(company)

    if request.method == "DELETE":
        try:
            company.delete()
        except ProtectedError:
            count = company.applications.count()
            raise ApiError(
                409,
                f"{company.name} still has {count} application{'s' if count != 1 else ''}. "
                "Delete or move them first.",
            )
        return None

    data = {**company_form_values(company), **json_body(request)}
    cleaned = validate(CompanyForm(data, owner=request.user, instance=company))
    for field, value in cleaned.items():
        setattr(company, field, value)
    company.save()
    return company_to_dict(queries.company_queryset(request.user).get(pk=company.pk))


# ------------------------------------------------------------------ applications


def _save_new_company(company):
    """Create a company that the form built but hasn't saved, tolerating a race."""
    if company.pk is not None:
        return company
    try:
        with transaction.atomic():
            company.save()
        return company
    except IntegrityError:
        # two requests created the same company at once; use the one that won
        return Company.objects.get(owner=company.owner, name__iexact=company.name)


@api("GET", "POST")
def applications(request):
    if request.method == "GET":
        return paginate(request, queries.application_list(request.user, request), application_to_dict)

    cleaned = validate(ApplicationForm(json_body(request), owner=request.user))
    with transaction.atomic():
        company = _save_new_company(cleaned["company"])
        status = cleaned["status"] or JobApplication.Status.APPLIED
        applied_date = cleaned["applied_date"]
        # anything past the wishlist means you applied, so don't leave the date blank
        if applied_date is None and status != JobApplication.Status.WISHLIST:
            applied_date = timezone.now().date()
        app = JobApplication.objects.create(
            owner=request.user,
            company=company,
            job_title=cleaned["job_title"],
            job_url=cleaned["job_url"],
            location=cleaned["location"],
            work_mode=cleaned["work_mode"] or JobApplication.WorkMode.ONSITE,
            status=status,
            source=cleaned["source"],
            salary_min=cleaned["salary_min"],
            salary_max=cleaned["salary_max"],
            applied_date=applied_date,
            notes=cleaned["notes"],
        )
        StatusHistory.objects.create(application=app, from_status="", to_status=app.status)
    return application_to_dict(queries.application_queryset(request.user).get(pk=app.pk)), 201


@api("GET", "PATCH", "PUT", "DELETE")
def application_detail(request, pk):
    app = get_object_or_404(queries.application_queryset(request.user), pk=pk)

    if request.method == "GET":
        return application_to_dict(app)

    if request.method == "DELETE":
        app.delete()
        return None

    payload = json_body(request)
    data = application_form_values(app)
    if "company_name" in payload and "company" not in payload:
        data.pop("company")  # the client is naming a company, not keeping the current one
    data.update(payload)
    cleaned = validate(ApplicationForm(data, owner=request.user, instance=app))

    with transaction.atomic():
        old_status = app.status
        if cleaned.get("company") is not None:
            app.company = _save_new_company(cleaned["company"])
        for field in ("job_title", "job_url", "location", "source", "salary_min", "salary_max", "notes"):
            setattr(app, field, cleaned[field])
        app.work_mode = cleaned["work_mode"] or app.work_mode
        app.status = cleaned["status"] or app.status
        app.applied_date = cleaned["applied_date"]
        if old_status == JobApplication.Status.WISHLIST and app.status != old_status and not app.applied_date:
            app.applied_date = timezone.now().date()
        app.save()
        if app.status != old_status:
            StatusHistory.objects.create(application=app, from_status=old_status, to_status=app.status)
    return application_to_dict(queries.application_queryset(request.user).get(pk=app.pk))


@api("GET")
def application_history(request, pk):
    app = get_object_or_404(JobApplication.objects.filter(owner=request.user), pk=pk)
    return {"results": [history_to_dict(h) for h in app.history.all()]}


# -------------------------------------------------------------------- interviews


@api("GET", "POST")
def interviews(request):
    if request.method == "GET":
        return paginate(request, queries.interview_list(request.user, request), interview_to_dict)

    cleaned = validate(InterviewForm(json_body(request), owner=request.user))
    interview = Interview.objects.create(
        application=cleaned["application"],
        kind=cleaned["kind"] or Interview.Kind.TECHNICAL,
        status=cleaned["status"] or Interview.Status.SCHEDULED,
        scheduled_at=cleaned["scheduled_at"],
        location=cleaned["location"],
        interviewer=cleaned["interviewer"],
        notes=cleaned["notes"],
    )
    return interview_to_dict(queries.interview_queryset(request.user).get(pk=interview.pk)), 201


@api("GET", "PATCH", "PUT", "DELETE")
def interview_detail(request, pk):
    interview = get_object_or_404(queries.interview_queryset(request.user), pk=pk)

    if request.method == "GET":
        return interview_to_dict(interview)

    if request.method == "DELETE":
        interview.delete()
        return None

    data = {**interview_form_values(interview), **json_body(request)}
    cleaned = validate(InterviewForm(data, owner=request.user, instance=interview))
    interview.kind = cleaned["kind"] or interview.kind
    interview.status = cleaned["status"] or interview.status
    interview.scheduled_at = cleaned["scheduled_at"]
    interview.location = cleaned["location"]
    interview.interviewer = cleaned["interviewer"]
    interview.notes = cleaned["notes"]
    interview.save()
    return interview_to_dict(queries.interview_queryset(request.user).get(pk=interview.pk))


# ------------------------------------------------------------------------- stats

MONTHS_BACK = 6


@api("GET")
def stats(request):
    apps = JobApplication.objects.filter(owner=request.user)

    counts = dict(apps.values_list("status").annotate(n=Count("id")))
    by_status = {value: counts.get(value, 0) for value, _ in JobApplication.Status.choices}
    total = sum(by_status.values())
    closed = sum(by_status[s] for s in JobApplication.CLOSED_STATUSES)

    upcoming = (
        queries.interview_queryset(request.user)
        .filter(status=Interview.Status.SCHEDULED, scheduled_at__gte=timezone.now())
        .order_by("scheduled_at", "id")
    )
    recent = apps.select_related("company").order_by("-created_at", "-id")[:5]

    return {
        "total": total,
        "active": total - closed,
        "offers": by_status["offer"] + by_status["accepted"],
        "by_status": by_status,
        "upcoming_interview_count": upcoming.count(),
        "upcoming_interviews": [interview_to_dict(i) for i in upcoming[:5]],
        "recent_applications": [
            {
                "id": a.id,
                "job_title": a.job_title,
                "company_name": a.company.name,
                "status": a.status,
                "applied_date": a.applied_date,
            }
            for a in recent
        ],
        "monthly": _monthly(apps),
    }


def _monthly(applications):
    """Applications per month for the last few months, zero-filled."""
    today = timezone.now().date()
    months = []
    year, month = today.year, today.month
    for _ in range(MONTHS_BACK):
        months.append(date(year, month, 1))
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    months.reverse()

    rows = (
        applications.filter(applied_date__gte=months[0])
        .annotate(month=TruncMonth("applied_date"))
        .values("month")
        .annotate(n=Count("id"))
    )
    found = {row["month"]: row["n"] for row in rows}
    return [{"month": m.strftime("%Y-%m"), "count": found.get(m, 0)} for m in months]
