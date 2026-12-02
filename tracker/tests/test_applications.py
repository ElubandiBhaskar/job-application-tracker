from datetime import timedelta

from django.utils import timezone

from core.testing import ApiTestCase, make_app, make_company, make_interview
from tracker.models import Company, JobApplication, StatusHistory


def ids(response):
    return [row["id"] for row in response.json()["results"]]


class CreateTests(ApiTestCase):
    def create(self, **overrides):
        data = {"job_title": "Python Developer", "company_name": "Zoho"}
        data.update(overrides)
        return self.post("/api/applications/", data)

    def test_minimal_create_fills_defaults(self):
        r = self.create()
        self.assertEqual(r.status_code, 201)
        body = r.json()
        self.assertEqual(body["company_name"], "Zoho")
        self.assertEqual(body["status"], "applied")
        self.assertEqual(body["work_mode"], "onsite")
        self.assertEqual(body["applied_date"], timezone.now().date().isoformat())
        self.assertEqual(body["interview_count"], 0)
        self.assertEqual(JobApplication.objects.get().owner, self.alice)

    def test_company_is_created_from_the_name(self):
        self.create()
        self.assertEqual(Company.objects.filter(owner=self.alice, name="Zoho").count(), 1)

    def test_existing_company_is_reused_ignoring_case(self):
        self.create()
        self.create(job_title="Another role", company_name="zoho")
        self.assertEqual(Company.objects.filter(owner=self.alice).count(), 1)
        self.assertEqual(JobApplication.objects.count(), 2)

    def test_company_by_id(self):
        company = make_company(self.alice, "Freshworks")
        r = self.post("/api/applications/", {"job_title": "Dev", "company": company.id})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["company_name"], "Freshworks")

    def test_company_and_company_name_together_is_an_error(self):
        company = make_company(self.alice)
        r = self.create(company=company.id)
        self.assertEqual(r.status_code, 400)
        self.assertIn("company", r.json()["errors"])

    def test_a_company_is_required(self):
        r = self.post("/api/applications/", {"job_title": "Dev"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("company", r.json()["errors"])

    def test_cannot_use_someone_elses_company(self):
        theirs = make_company(self.bob, "Secret Inc")
        r = self.post("/api/applications/", {"job_title": "Dev", "company": theirs.id})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(JobApplication.objects.count(), 0)

    def test_company_id_that_does_not_exist(self):
        for value in [999999, "abc"]:
            r = self.post("/api/applications/", {"job_title": "Dev", "company": value})
            self.assertEqual(r.status_code, 400, value)

    def test_same_company_name_can_exist_for_two_users(self):
        make_company(self.bob, "Zoho")
        self.assertEqual(self.create().status_code, 201)

    def test_history_row_is_written(self):
        app_id = self.create(status="screening").json()["id"]
        entry = StatusHistory.objects.get(application_id=app_id)
        self.assertEqual((entry.from_status, entry.to_status), ("", "screening"))

    def test_wishlist_has_no_applied_date(self):
        self.assertIsNone(self.create(status="wishlist").json()["applied_date"])

    def test_given_applied_date_is_kept(self):
        self.assertEqual(self.create(applied_date="2026-01-15").json()["applied_date"], "2026-01-15")

    def test_null_applied_date_for_a_live_application_defaults_to_today(self):
        self.assertEqual(self.create(applied_date=None).json()["applied_date"], timezone.now().date().isoformat())

    def test_title_is_required_and_trimmed(self):
        self.assertEqual(self.create(job_title="   ").status_code, 400)
        self.assertEqual(self.create(job_title="  Dev  ").json()["job_title"], "Dev")

    def test_field_length_limits(self):
        self.assertEqual(self.create(job_title="x" * 201).status_code, 400)
        self.assertEqual(self.create(company_name="x" * 151).status_code, 400)

    def test_invalid_choices(self):
        self.assertEqual(self.create(status="hired").status_code, 400)
        self.assertEqual(self.create(work_mode="moon").status_code, 400)

    def test_job_url_must_be_a_url(self):
        r = self.create(job_url="not a url")
        self.assertEqual(r.status_code, 400)
        self.assertIn("job_url", r.json()["errors"])
        self.assertEqual(self.create(job_url="https://example.com/jobs/1").status_code, 201)

    def test_salary_rules(self):
        self.assertEqual(self.create(salary_min=900, salary_max=100).status_code, 400)
        self.assertEqual(self.create(salary_min=-5).status_code, 400)
        self.assertEqual(self.create(salary_max=3_000_000_000).status_code, 400)
        self.assertEqual(self.create(salary_min="abc").status_code, 400)
        ok = self.create(salary_min=100, salary_max=100)
        self.assertEqual(ok.status_code, 201)

    def test_applied_date_cannot_be_in_the_future(self):
        later = (timezone.now().date() + timedelta(days=5)).isoformat()
        r = self.create(applied_date=later)
        self.assertEqual(r.status_code, 400)
        self.assertIn("applied_date", r.json()["errors"])

    def test_applied_date_must_be_a_date(self):
        self.assertEqual(self.create(applied_date="yesterday").status_code, 400)

    def test_failed_validation_creates_nothing(self):
        self.create(company_name="Ghost Co", salary_min=10, salary_max=1)
        self.assertFalse(Company.objects.filter(name="Ghost Co").exists())
        self.assertEqual(JobApplication.objects.count(), 0)

    def test_owner_and_id_in_the_body_are_ignored(self):
        r = self.create(owner=self.bob.id, id=9999)
        self.assertEqual(r.status_code, 201)
        app = JobApplication.objects.get()
        self.assertEqual(app.owner, self.alice)
        self.assertNotEqual(app.id, 9999)

    def test_emoji_and_non_latin_text_survive(self):
        r = self.create(job_title="डेवलपर 🚀", notes="ありがとう")
        self.assertEqual(r.status_code, 201)
        app = JobApplication.objects.get()
        self.assertEqual((app.job_title, app.notes), ("डेवलपर 🚀", "ありがとう"))


class UpdateTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.app = make_app(self.alice, job_title="Dev", company_name="Zoho")
        self.url = f"/api/applications/{self.app.id}/"

    def test_patch_changes_only_what_was_sent(self):
        r = self.patch(self.url, {"job_title": "Senior Dev"})
        self.assertEqual(r.status_code, 200)
        self.app.refresh_from_db()
        self.assertEqual(self.app.job_title, "Senior Dev")
        self.assertEqual(self.app.company.name, "Zoho")
        self.assertEqual(self.app.status, "applied")

    def test_put_behaves_like_patch(self):
        self.assertEqual(self.call("PUT", self.url, {"notes": "hello"}).status_code, 200)
        self.app.refresh_from_db()
        self.assertEqual(self.app.notes, "hello")

    def test_status_change_writes_history(self):
        self.patch(self.url, {"status": "interviewing"})
        rows = list(self.app.history.values_list("from_status", "to_status"))
        self.assertEqual(rows, [("", "applied"), ("applied", "interviewing")])

    def test_no_history_when_status_is_unchanged(self):
        self.patch(self.url, {"status": "applied", "notes": "x"})
        self.assertEqual(self.app.history.count(), 1)

    def test_leaving_the_wishlist_sets_the_applied_date(self):
        wish = make_app(self.alice, job_title="Wish", status="wishlist", applied_date=None)
        r = self.patch(f"/api/applications/{wish.id}/", {"status": "applied"})
        self.assertEqual(r.json()["applied_date"], timezone.now().date().isoformat())

    def test_leaving_the_wishlist_keeps_an_existing_date(self):
        wish = make_app(self.alice, job_title="Wish", status="wishlist", applied_date="2026-02-01")
        r = self.patch(f"/api/applications/{wish.id}/", {"status": "applied"})
        self.assertEqual(r.json()["applied_date"], "2026-02-01")

    def test_applied_date_can_be_cleared(self):
        self.app.applied_date = "2026-02-01"
        self.app.save()
        r = self.patch(self.url, {"applied_date": None})
        self.assertIsNone(r.json()["applied_date"])

    def test_moving_to_another_company_by_name(self):
        r = self.patch(self.url, {"company_name": "Razorpay"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["company_name"], "Razorpay")
        self.assertTrue(Company.objects.filter(owner=self.alice, name="Razorpay").exists())

    def test_sending_the_same_company_name_keeps_the_company(self):
        before = Company.objects.count()
        r = self.patch(self.url, {"company_name": "ZOHO"})
        self.assertEqual(r.json()["company_name"], "Zoho")
        self.assertEqual(Company.objects.count(), before)

    def test_moving_to_another_company_by_id(self):
        other = make_company(self.alice, "Postman")
        self.assertEqual(self.patch(self.url, {"company": other.id}).json()["company_name"], "Postman")

    def test_cannot_move_to_someone_elses_company(self):
        theirs = make_company(self.bob, "Theirs")
        self.assertEqual(self.patch(self.url, {"company": theirs.id}).status_code, 400)

    def test_salary_is_checked_against_the_stored_value(self):
        self.app.salary_min = 500
        self.app.save()
        r = self.patch(self.url, {"salary_max": 100})
        self.assertEqual(r.status_code, 400)
        self.assertIn("salary_max", r.json()["errors"])

    def test_invalid_values_leave_the_record_untouched(self):
        self.patch(self.url, {"job_title": "Changed", "status": "bogus"})
        self.app.refresh_from_db()
        self.assertEqual(self.app.job_title, "Dev")

    def test_owner_cannot_be_changed(self):
        self.patch(self.url, {"owner": self.bob.id})
        self.app.refresh_from_db()
        self.assertEqual(self.app.owner, self.alice)

    def test_response_includes_the_interview_count(self):
        make_interview(self.app)
        self.assertEqual(self.patch(self.url, {"notes": "n"}).json()["interview_count"], 1)

    def test_blank_title_is_rejected_on_update(self):
        self.assertEqual(self.patch(self.url, {"job_title": ""}).status_code, 400)


class RetrieveDeleteTests(ApiTestCase):
    def test_retrieve(self):
        app = make_app(self.alice, job_title="Dev", company_name="Zoho")
        r = self.get(f"/api/applications/{app.id}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["job_title"], "Dev")
        self.assertEqual(set(r.json()), {
            "id", "company", "company_name", "job_title", "job_url", "location", "work_mode", "status",
            "source", "salary_min", "salary_max", "applied_date", "notes", "interview_count",
            "created_at", "updated_at",
        })

    def test_missing_id_is_404(self):
        self.assertEqual(self.get("/api/applications/99999/").status_code, 404)

    def test_delete_removes_interviews_and_history_but_keeps_the_company(self):
        app = make_app(self.alice)
        make_interview(app)
        r = self.delete(f"/api/applications/{app.id}/")
        self.assertEqual(r.status_code, 204)
        self.assertEqual(JobApplication.objects.count(), 0)
        self.assertEqual(StatusHistory.objects.count(), 0)
        self.assertEqual(Company.objects.count(), 1)

    def test_history_endpoint(self):
        app = make_app(self.alice)
        self.patch(f"/api/applications/{app.id}/", {"status": "offer"})
        rows = self.get(f"/api/applications/{app.id}/history/").json()["results"]
        self.assertEqual([(h["from_status"], h["to_status"]) for h in rows], [("", "applied"), ("applied", "offer")])

    def test_wrong_method_on_detail(self):
        app = make_app(self.alice)
        self.assertEqual(self.post(f"/api/applications/{app.id}/", {}).status_code, 405)


class ListTests(ApiTestCase):
    def test_pagination_shape(self):
        for i in range(12):
            make_app(self.alice, job_title=f"Job {i}")
        body = self.get("/api/applications/").json()
        self.assertEqual((body["count"], body["page"], body["page_size"], body["total_pages"]), (12, 1, 10, 2))
        self.assertEqual((body["previous"], body["next"]), (None, 2))
        self.assertEqual(len(body["results"]), 10)
        page2 = self.get("/api/applications/", page=2).json()
        self.assertEqual((len(page2["results"]), page2["next"], page2["previous"]), (2, None, 1))

    def test_page_size_is_capped(self):
        make_app(self.alice)
        self.assertEqual(self.get("/api/applications/", page_size=5000).json()["page_size"], 100)
        self.assertEqual(self.get("/api/applications/", page_size=0).json()["page_size"], 10)

    def test_page_past_the_end_is_404(self):
        make_app(self.alice)
        self.assertEqual(self.get("/api/applications/", page=5).status_code, 404)

    def test_empty_list_is_fine(self):
        body = self.get("/api/applications/").json()
        self.assertEqual((body["count"], body["results"], body["total_pages"]), (0, [], 1))

    def test_bad_page_value(self):
        self.assertEqual(self.get("/api/applications/", page="abc").status_code, 400)

    def test_default_order_is_most_recently_updated(self):
        a = make_app(self.alice, job_title="A")
        b = make_app(self.alice, job_title="B")
        JobApplication.objects.filter(pk=a.pk).update(updated_at=timezone.now() + timedelta(hours=1))
        self.assertEqual(ids(self.get("/api/applications/")), [a.id, b.id])

    def test_applied_date_ordering_puts_empty_dates_last_both_ways(self):
        old = make_app(self.alice, job_title="Old", applied_date="2026-01-01")
        new = make_app(self.alice, job_title="New", applied_date="2026-03-01")
        none = make_app(self.alice, job_title="None", status="wishlist", applied_date=None)
        self.assertEqual(ids(self.get("/api/applications/", ordering="-applied_date")), [new.id, old.id, none.id])
        self.assertEqual(ids(self.get("/api/applications/", ordering="applied_date")), [old.id, new.id, none.id])

    def test_order_by_company_name_and_title(self):
        b = make_app(self.alice, job_title="Zed", company_name="Beta")
        a = make_app(self.alice, job_title="Alpha", company_name="Alpha Co")
        self.assertEqual(ids(self.get("/api/applications/", ordering="company__name")), [a.id, b.id])
        self.assertEqual(ids(self.get("/api/applications/", ordering="job_title")), [a.id, b.id])

    def test_unknown_ordering_is_ignored(self):
        make_app(self.alice)
        self.assertEqual(self.get("/api/applications/", ordering="owner__password").status_code, 200)

    def test_paging_is_stable_when_values_tie(self):
        for i in range(25):
            make_app(self.alice, job_title=f"Job {i}", applied_date="2026-02-02")
        seen = []
        for page in (1, 2, 3):
            seen += ids(self.get("/api/applications/", ordering="-applied_date", page=page))
        self.assertEqual(len(seen), 25)
        self.assertEqual(len(set(seen)), 25)

    def test_search_title_company_location_source_notes(self):
        make_app(self.alice, job_title="Django Developer", company_name="Zoho")
        make_app(self.alice, job_title="Designer", company_name="Figma", location="Berlin")
        make_app(self.alice, job_title="Analyst", company_name="Bank", source="Referral")
        make_app(self.alice, job_title="Clerk", company_name="Shop", notes="Great remote culture")
        titles = lambda q: sorted(r["job_title"] for r in self.get("/api/applications/", search=q).json()["results"])
        self.assertEqual(titles("django"), ["Django Developer"])
        self.assertEqual(titles("figma"), ["Designer"])
        self.assertEqual(titles("berlin"), ["Designer"])
        self.assertEqual(titles("referral"), ["Analyst"])
        self.assertEqual(titles("CULTURE"), ["Clerk"])

    def test_search_words_must_all_match(self):
        make_app(self.alice, job_title="Django Developer", company_name="Zoho")
        make_app(self.alice, job_title="Django Tester", company_name="Zoho")
        self.assertEqual(self.get("/api/applications/", search="django zoho").json()["count"], 2)
        self.assertEqual(self.get("/api/applications/", search="django developer").json()["count"], 1)
        self.assertEqual(self.get("/api/applications/", search="django banana").json()["count"], 0)

    def test_search_treats_sql_and_wildcards_as_plain_text(self):
        make_app(self.alice, job_title="Developer")
        for text in ["'; DROP TABLE tracker_jobapplication; --", "%", "_", "\\"]:
            self.assertEqual(self.get("/api/applications/", search=text).json()["count"], 0, text)
        self.assertEqual(JobApplication.objects.count(), 1)

    def test_filter_by_status_single_and_multiple(self):
        make_app(self.alice, status="applied")
        make_app(self.alice, status="offer")
        make_app(self.alice, status="rejected")
        r = self.client.get("/api/applications/?status=offer")
        self.assertEqual(r.json()["count"], 1)
        r = self.client.get("/api/applications/?status=offer&status=rejected")
        self.assertEqual(r.json()["count"], 2)

    def test_invalid_status_filter_is_a_400(self):
        r = self.get("/api/applications/", status="hired")
        self.assertEqual(r.status_code, 400)
        self.assertIn("status", r.json()["errors"])

    def test_filter_by_work_mode_company_and_source(self):
        remote = make_app(self.alice, work_mode="remote", company_name="A", source="LinkedIn")
        make_app(self.alice, work_mode="onsite", company_name="B", source="Referral")
        self.assertEqual(ids(self.get("/api/applications/", work_mode="remote")), [remote.id])
        self.assertEqual(ids(self.get("/api/applications/", company=remote.company_id)), [remote.id])
        self.assertEqual(ids(self.get("/api/applications/", source="linkedin")), [remote.id])
        self.assertEqual(self.get("/api/applications/", work_mode="moon").status_code, 400)
        self.assertEqual(self.get("/api/applications/", company="x").status_code, 400)

    def test_filter_by_applied_date_range(self):
        jan = make_app(self.alice, applied_date="2026-01-10")
        make_app(self.alice, applied_date="2026-03-10")
        self.assertEqual(ids(self.get("/api/applications/", applied_before="2026-02-01")), [jan.id])
        self.assertEqual(self.get("/api/applications/", applied_after="2026-02-01").json()["count"], 1)
        self.assertEqual(self.get("/api/applications/", applied_after="soon").status_code, 400)

    def test_active_filter(self):
        live = make_app(self.alice, status="interviewing")
        make_app(self.alice, status="rejected")
        make_app(self.alice, status="accepted")
        make_app(self.alice, status="withdrawn")
        self.assertEqual(ids(self.get("/api/applications/", active="true")), [live.id])
        self.assertEqual(self.get("/api/applications/", active="false").json()["count"], 3)
        self.assertEqual(self.get("/api/applications/", active="maybe").status_code, 400)

    def test_filters_combine(self):
        make_app(self.alice, status="applied", work_mode="remote", job_title="Python Dev")
        make_app(self.alice, status="applied", work_mode="onsite", job_title="Python Dev")
        make_app(self.alice, status="offer", work_mode="remote", job_title="Python Dev")
        r = self.get("/api/applications/", status="applied", work_mode="remote", search="python")
        self.assertEqual(r.json()["count"], 1)

    def test_list_includes_interview_counts(self):
        app = make_app(self.alice)
        make_interview(app)
        make_interview(app)
        self.assertEqual(self.get("/api/applications/").json()["results"][0]["interview_count"], 2)


class IsolationTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.theirs = make_app(self.bob, job_title="Bob's job", company_name="Bob Corp")
        make_app(self.alice, job_title="Alice's job")

    def test_list_only_shows_my_applications(self):
        rows = self.get("/api/applications/").json()["results"]
        self.assertEqual([r["job_title"] for r in rows], ["Alice's job"])

    def test_search_cannot_reach_other_users(self):
        self.assertEqual(self.get("/api/applications/", search="Bob").json()["count"], 0)

    def test_other_users_application_is_a_404_for_every_action(self):
        url = f"/api/applications/{self.theirs.id}/"
        self.assertEqual(self.get(url).status_code, 404)
        self.assertEqual(self.patch(url, {"job_title": "hacked"}).status_code, 404)
        self.assertEqual(self.delete(url).status_code, 404)
        self.assertEqual(self.get(url + "history/").status_code, 404)
        self.theirs.refresh_from_db()
        self.assertEqual(self.theirs.job_title, "Bob's job")

    def test_forbidden_looks_exactly_like_missing(self):
        mine_missing = self.get("/api/applications/999999/")
        theirs = self.get(f"/api/applications/{self.theirs.id}/")
        self.assertEqual(mine_missing.status_code, theirs.status_code)
        self.assertEqual(mine_missing.json(), theirs.json())

    def test_every_endpoint_needs_login(self):
        self.client.logout()
        for path in ["/api/applications/", "/api/applications/1/", "/api/applications/1/history/",
                     "/api/companies/", "/api/companies/1/", "/api/interviews/", "/api/interviews/1/", "/api/stats/"]:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 401, path)
            self.assertEqual(r.json()["detail"], "Please log in to continue.")
        self.assertEqual(self.post("/api/applications/", {"job_title": "x", "company_name": "y"}).status_code, 401)
