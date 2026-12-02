"""Turn model objects into the plain dicts the API returns."""


def company_to_dict(company):
    count = getattr(company, "application_count", None)
    if count is None:
        count = company.applications.count()
    return {
        "id": company.id,
        "name": company.name,
        "website": company.website,
        "location": company.location,
        "industry": company.industry,
        "notes": company.notes,
        "application_count": count,
        "created_at": company.created_at,
        "updated_at": company.updated_at,
    }


def application_to_dict(app):
    count = getattr(app, "interview_count", None)
    if count is None:
        count = app.interviews.count()
    return {
        "id": app.id,
        "company": app.company_id,
        "company_name": app.company.name,
        "job_title": app.job_title,
        "job_url": app.job_url,
        "location": app.location,
        "work_mode": app.work_mode,
        "status": app.status,
        "source": app.source,
        "salary_min": app.salary_min,
        "salary_max": app.salary_max,
        "applied_date": app.applied_date,
        "notes": app.notes,
        "interview_count": count,
        "created_at": app.created_at,
        "updated_at": app.updated_at,
    }


def interview_to_dict(interview):
    app = interview.application
    return {
        "id": interview.id,
        "application": interview.application_id,
        "application_title": app.job_title,
        "company_name": app.company.name,
        "kind": interview.kind,
        "status": interview.status,
        "scheduled_at": interview.scheduled_at,
        "location": interview.location,
        "interviewer": interview.interviewer,
        "notes": interview.notes,
        "created_at": interview.created_at,
        "updated_at": interview.updated_at,
    }


def history_to_dict(entry):
    return {
        "id": entry.id,
        "from_status": entry.from_status,
        "to_status": entry.to_status,
        "changed_at": entry.changed_at,
    }


def application_form_values(app):
    """The stored values in the shape ApplicationForm expects (used to merge a PATCH)."""
    return {
        "company": app.company_id,
        "job_title": app.job_title,
        "job_url": app.job_url,
        "location": app.location,
        "work_mode": app.work_mode,
        "status": app.status,
        "source": app.source,
        "salary_min": app.salary_min,
        "salary_max": app.salary_max,
        "applied_date": app.applied_date.isoformat() if app.applied_date else None,
        "notes": app.notes,
    }


def company_form_values(company):
    return {
        "name": company.name,
        "website": company.website,
        "location": company.location,
        "industry": company.industry,
        "notes": company.notes,
    }


def interview_form_values(interview):
    return {
        "application": interview.application_id,
        "kind": interview.kind,
        "status": interview.status,
        "scheduled_at": interview.scheduled_at.isoformat(),
        "location": interview.location,
        "interviewer": interview.interviewer,
        "notes": interview.notes,
    }
