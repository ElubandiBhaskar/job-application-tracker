"""Helpers shared by the test suites."""
import json
from datetime import timedelta

from django.core.cache import cache
from django.test import Client, TestCase
from django.utils import timezone

from accounts.models import User
from tracker.models import Company, Interview, JobApplication, StatusHistory

PASSWORD = "Str0ng-pass-2026!"


def make_user(email="alice@example.com", first_name="Alice", **extra):
    return User.objects.create_user(email=email, password=PASSWORD, first_name=first_name, **extra)


def make_company(owner, name="Acme", **extra):
    return Company.objects.create(owner=owner, name=name, **extra)


def make_app(owner, company=None, **extra):
    name = extra.pop("company_name", None)
    if company is None:
        name = name or f"Co {Company.objects.count()}"
        company, _ = Company.objects.get_or_create(owner=owner, name=name)
    extra.setdefault("job_title", "Developer")
    extra.setdefault("status", JobApplication.Status.APPLIED)
    app = JobApplication.objects.create(owner=owner, company=company, **extra)
    StatusHistory.objects.create(application=app, from_status="", to_status=app.status)
    return app


def make_interview(app, **extra):
    extra.setdefault("scheduled_at", timezone.now() + timedelta(days=3))
    return Interview.objects.create(application=app, **extra)


class ApiTestCase(TestCase):
    """A logged-in client for alice and a second user, bob, for the "can't see it" tests."""

    def setUp(self):
        cache.clear()  # the login throttle counts live in the cache
        self.alice = make_user("alice@example.com", "Alice")
        self.bob = make_user("bob@example.com", "Bob")
        self.client.force_login(self.alice)

    def call(self, method, path, data=None, client=None):
        client = client or self.client
        body = json.dumps(data) if data is not None else None
        return client.generic(method, path, body, content_type="application/json")

    def get(self, path, **params):
        return self.client.get(path, params)

    def post(self, path, data=None, client=None):
        return self.call("POST", path, data if data is not None else {}, client)

    def patch(self, path, data):
        return self.call("PATCH", path, data)

    def delete(self, path):
        return self.client.delete(path)

    def as_bob(self):
        client = Client()
        client.force_login(self.bob)
        return client
