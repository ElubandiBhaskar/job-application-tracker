"""
Validation for everything the API accepts. Plain Django forms: they give us field-level
messages, type conversion and cross-field checks without any extra library.

Updates are PATCH-style. The view starts from the stored values, overlays what the client
sent, and validates the merged result, so cross-field rules (salary range, company) always
see the whole picture.
"""
from datetime import timedelta

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Company, Interview, JobApplication

MAX_SALARY = 2_000_000_000


class CompanyForm(forms.Form):
    name = forms.CharField(max_length=150, strip=True, error_messages={"required": "Enter the company name."})
    website = forms.URLField(max_length=200, required=False)
    location = forms.CharField(max_length=150, strip=True, required=False)
    industry = forms.CharField(max_length=100, strip=True, required=False)
    notes = forms.CharField(required=False, strip=False)

    def __init__(self, *args, owner, instance=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner
        self.instance = instance

    def clean_name(self):
        name = self.cleaned_data["name"]
        duplicates = Company.objects.filter(owner=self.owner, name__iexact=name)
        if self.instance:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise ValidationError("You already have a company with this name.")
        return name


class ApplicationForm(forms.Form):
    """
    Send either `company` (the id of one of your companies) or `company_name`. With a name,
    the company is matched ignoring case and created if it is new, so the "add application"
    form can stay a single text box.
    """

    company = forms.ModelChoiceField(
        queryset=Company.objects.none(),
        required=False,
        error_messages={"invalid_choice": "Choose one of your own companies."},
    )
    company_name = forms.CharField(max_length=150, strip=True, required=False)
    job_title = forms.CharField(max_length=200, strip=True, error_messages={"required": "Enter the job title."})
    job_url = forms.URLField(max_length=500, required=False)
    location = forms.CharField(max_length=150, strip=True, required=False)
    work_mode = forms.ChoiceField(choices=JobApplication.WorkMode.choices, required=False)
    status = forms.ChoiceField(choices=JobApplication.Status.choices, required=False)
    source = forms.CharField(max_length=100, strip=True, required=False)
    salary_min = forms.IntegerField(min_value=0, max_value=MAX_SALARY, required=False)
    salary_max = forms.IntegerField(min_value=0, max_value=MAX_SALARY, required=False)
    applied_date = forms.DateField(required=False)
    notes = forms.CharField(required=False, strip=False)

    def __init__(self, *args, owner, instance=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner
        self.instance = instance
        self.fields["company"].queryset = Company.objects.filter(owner=owner)

    def clean_applied_date(self):
        value = self.cleaned_data.get("applied_date")
        # a day of slack: someone ahead of UTC can already be on "tomorrow"
        if value and value > timezone.now().date() + timedelta(days=1):
            raise ValidationError("Applied date can't be in the future.")
        return value

    def clean(self):
        cleaned = super().clean()
        name = cleaned.get("company_name")
        company = cleaned.get("company")

        if name and company:
            self.add_error("company", "Send either company or company_name, not both.")
        elif name:
            existing = Company.objects.filter(owner=self.owner, name__iexact=name).first()
            # not saved yet: the company is only created once the whole form is valid
            cleaned["company"] = existing or Company(owner=self.owner, name=name)
        elif self.instance is None and not company and "company" not in self.errors:
            self.add_error("company", "Choose a company or type a company name.")

        low, high = cleaned.get("salary_min"), cleaned.get("salary_max")
        if low is not None and high is not None and low > high:
            self.add_error("salary_max", "Maximum salary can't be lower than the minimum.")
        return cleaned


class InterviewForm(forms.Form):
    application = forms.ModelChoiceField(
        queryset=JobApplication.objects.none(),
        error_messages={
            "required": "Choose the application this interview belongs to.",
            "invalid_choice": "Choose one of your own applications.",
        },
    )
    kind = forms.ChoiceField(choices=Interview.Kind.choices, required=False)
    status = forms.ChoiceField(choices=Interview.Status.choices, required=False)
    scheduled_at = forms.DateTimeField(error_messages={
        "required": "Enter the interview date and time.",
        "invalid": "Enter a valid date and time.",
    })
    location = forms.CharField(max_length=200, strip=True, required=False)
    interviewer = forms.CharField(max_length=150, strip=True, required=False)
    notes = forms.CharField(required=False, strip=False)

    def __init__(self, *args, owner, instance=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance = instance
        self.fields["application"].queryset = JobApplication.objects.filter(owner=owner)

    def clean_application(self):
        application = self.cleaned_data["application"]
        if self.instance and application.pk != self.instance.application_id:
            raise ValidationError("An interview can't be moved to a different application.")
        return application
