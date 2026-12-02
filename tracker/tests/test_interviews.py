from datetime import timedelta

from django.utils import timezone

from core.testing import ApiTestCase, make_app, make_interview
from tracker.models import Interview


class InterviewTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.app = make_app(self.alice, job_title="Dev", company_name="Zoho")

    def create(self, **overrides):
        data = {"application": self.app.id, "scheduled_at": "2026-12-20T10:30:00Z"}
        data.update(overrides)
        return self.post("/api/interviews/", data)

    def test_create_with_defaults(self):
        r = self.create()
        self.assertEqual(r.status_code, 201)
        body = r.json()
        self.assertEqual((body["kind"], body["status"]), ("technical", "scheduled"))
        self.assertEqual(body["application_title"], "Dev")
        self.assertEqual(body["company_name"], "Zoho")
        self.assertEqual(body["scheduled_at"], "2026-12-20T10:30:00Z")

    def test_create_with_details(self):
        r = self.create(kind="hr", interviewer="Priya", location="https://meet.example.com/x", notes="Bring ID")
        self.assertEqual((r.json()["kind"], r.json()["interviewer"]), ("hr", "Priya"))

    def test_scheduled_time_with_an_offset_is_stored_in_utc(self):
        r = self.create(scheduled_at="2026-12-20T16:00:00+05:30")
        self.assertEqual(r.json()["scheduled_at"], "2026-12-20T10:30:00Z")

    def test_application_is_required(self):
        r = self.post("/api/interviews/", {"scheduled_at": "2026-12-20T10:30:00Z"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("application", r.json()["errors"])

    def test_scheduled_time_is_required_and_must_be_valid(self):
        self.assertEqual(self.post("/api/interviews/", {"application": self.app.id}).status_code, 400)
        self.assertEqual(self.create(scheduled_at="tomorrow-ish").status_code, 400)

    def test_invalid_choices(self):
        self.assertEqual(self.create(kind="chat").status_code, 400)
        self.assertEqual(self.create(status="maybe").status_code, 400)

    def test_cannot_attach_to_someone_elses_application(self):
        theirs = make_app(self.bob)
        r = self.create(application=theirs.id)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Interview.objects.count(), 0)

    def test_update(self):
        i = make_interview(self.app)
        r = self.patch(f"/api/interviews/{i.id}/", {"status": "completed", "notes": "Went well"})
        self.assertEqual(r.status_code, 200)
        i.refresh_from_db()
        self.assertEqual((i.status, i.notes), ("completed", "Went well"))

    def test_cannot_move_an_interview_to_another_application(self):
        i = make_interview(self.app)
        other = make_app(self.alice, job_title="Other")
        r = self.patch(f"/api/interviews/{i.id}/", {"application": other.id})
        self.assertEqual(r.status_code, 400)
        self.assertIn("application", r.json()["errors"])

    def test_sending_the_same_application_on_update_is_fine(self):
        i = make_interview(self.app)
        self.assertEqual(self.patch(f"/api/interviews/{i.id}/", {"application": self.app.id}).status_code, 200)

    def test_delete(self):
        i = make_interview(self.app)
        self.assertEqual(self.delete(f"/api/interviews/{i.id}/").status_code, 204)
        self.assertEqual(Interview.objects.count(), 0)

    def test_retrieve_and_missing(self):
        i = make_interview(self.app)
        self.assertEqual(self.get(f"/api/interviews/{i.id}/").status_code, 200)
        self.assertEqual(self.get("/api/interviews/99999/").status_code, 404)

    def test_list_filters(self):
        other = make_app(self.alice, job_title="Other")
        soon = make_interview(self.app, kind="phone")
        done = make_interview(self.app, kind="hr", status="completed", scheduled_at=timezone.now() - timedelta(days=2))
        cancelled = make_interview(other, status="cancelled")
        got = lambda **p: sorted(r["id"] for r in self.get("/api/interviews/", **p).json()["results"])
        self.assertEqual(got(application=other.id), [cancelled.id])
        self.assertEqual(got(status="completed"), [done.id])
        self.assertEqual(got(kind="phone"), [soon.id])
        self.assertEqual(got(upcoming="true"), [soon.id])
        self.assertEqual(got(upcoming="false"), sorted([done.id, cancelled.id]))
        self.assertEqual(self.get("/api/interviews/", kind="x").status_code, 400)

    def test_ordering_defaults_to_soonest_first(self):
        later = make_interview(self.app, scheduled_at=timezone.now() + timedelta(days=9))
        sooner = make_interview(self.app, scheduled_at=timezone.now() + timedelta(days=1))
        rows = self.get("/api/interviews/").json()["results"]
        self.assertEqual([r["id"] for r in rows], [sooner.id, later.id])
        rows = self.get("/api/interviews/", ordering="-scheduled_at").json()["results"]
        self.assertEqual([r["id"] for r in rows], [later.id, sooner.id])

    def test_search(self):
        make_interview(self.app, interviewer="Priya Nair")
        make_interview(self.app, interviewer="Tom")
        self.assertEqual(self.get("/api/interviews/", search="priya").json()["count"], 1)
        self.assertEqual(self.get("/api/interviews/", search="zoho").json()["count"], 2)

    def test_deleting_the_application_removes_its_interviews(self):
        make_interview(self.app)
        self.app.delete()
        self.assertEqual(Interview.objects.count(), 0)

    def test_application_count_follows_interviews(self):
        make_interview(self.app)
        self.assertEqual(self.get(f"/api/applications/{self.app.id}/").json()["interview_count"], 1)

    def test_isolation(self):
        theirs = make_interview(make_app(self.bob))
        self.assertEqual(self.get("/api/interviews/").json()["count"], 0)
        url = f"/api/interviews/{theirs.id}/"
        self.assertEqual(self.get(url).status_code, 404)
        self.assertEqual(self.patch(url, {"notes": "x"}).status_code, 404)
        self.assertEqual(self.delete(url).status_code, 404)
        self.assertTrue(Interview.objects.filter(pk=theirs.pk).exists())
