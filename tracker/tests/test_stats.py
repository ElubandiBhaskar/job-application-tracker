from datetime import timedelta

from django.utils import timezone

from core.testing import ApiTestCase, make_app, make_interview


class StatsTests(ApiTestCase):
    def stats(self):
        r = self.get("/api/stats/")
        self.assertEqual(r.status_code, 200)
        return r.json()

    def test_empty_account(self):
        s = self.stats()
        self.assertEqual((s["total"], s["active"], s["offers"], s["upcoming_interview_count"]), (0, 0, 0, 0))
        self.assertEqual(s["recent_applications"], [])
        self.assertEqual(s["upcoming_interviews"], [])
        self.assertTrue(all(v == 0 for v in s["by_status"].values()))
        self.assertEqual(len(s["by_status"]), 8)

    def test_counts_by_status(self):
        for status in ["applied", "applied", "offer", "rejected", "wishlist"]:
            make_app(self.alice, status=status)
        s = self.stats()
        self.assertEqual(s["total"], 5)
        self.assertEqual((s["by_status"]["applied"], s["by_status"]["offer"], s["by_status"]["rejected"]), (2, 1, 1))

    def test_active_excludes_closed_applications(self):
        for status in ["applied", "interviewing", "accepted", "rejected", "withdrawn"]:
            make_app(self.alice, status=status)
        self.assertEqual(self.stats()["active"], 2)

    def test_offers_include_accepted(self):
        for status in ["offer", "accepted", "applied"]:
            make_app(self.alice, status=status)
        self.assertEqual(self.stats()["offers"], 2)

    def test_upcoming_interviews_are_scheduled_and_in_the_future(self):
        app = make_app(self.alice)
        soon = make_interview(app, scheduled_at=timezone.now() + timedelta(days=1))
        make_interview(app, scheduled_at=timezone.now() - timedelta(days=1))
        make_interview(app, status="completed")
        make_interview(app, status="cancelled")
        s = self.stats()
        self.assertEqual(s["upcoming_interview_count"], 1)
        self.assertEqual([i["id"] for i in s["upcoming_interviews"]], [soon.id])

    def test_upcoming_list_is_limited_to_five_but_the_count_is_not(self):
        app = make_app(self.alice)
        for n in range(7):
            make_interview(app, scheduled_at=timezone.now() + timedelta(days=n + 1))
        s = self.stats()
        self.assertEqual(s["upcoming_interview_count"], 7)
        self.assertEqual(len(s["upcoming_interviews"]), 5)
        times = [i["scheduled_at"] for i in s["upcoming_interviews"]]
        self.assertEqual(times, sorted(times))

    def test_recent_applications_newest_first_max_five(self):
        made = [make_app(self.alice, job_title=f"Job {n}") for n in range(7)]
        recent = self.stats()["recent_applications"]
        self.assertEqual(len(recent), 5)
        self.assertEqual(recent[0]["id"], made[-1].id)
        self.assertEqual(set(recent[0]), {"id", "job_title", "company_name", "status", "applied_date"})

    def test_monthly_is_six_zero_filled_months_ending_now(self):
        today = timezone.now().date()
        make_app(self.alice, applied_date=today)
        make_app(self.alice, applied_date=today)
        make_app(self.alice, applied_date=today.replace(day=1) - timedelta(days=40))
        make_app(self.alice, status="wishlist", applied_date=None)
        make_app(self.alice, applied_date=today.replace(day=1) - timedelta(days=400))  # too old to show
        monthly = self.stats()["monthly"]
        self.assertEqual(len(monthly), 6)
        self.assertEqual(monthly[-1]["month"], today.strftime("%Y-%m"))
        self.assertEqual(monthly[-1]["count"], 2)
        self.assertEqual(sum(m["count"] for m in monthly), 3)
        months = [m["month"] for m in monthly]
        self.assertEqual(months, sorted(months))

    def test_monthly_crosses_the_year_boundary(self):
        from datetime import datetime
        from unittest import mock

        from tracker import api
        from tracker.models import JobApplication

        # only the month arithmetic is under test, so just the clock is replaced
        with mock.patch.object(api, "timezone") as clock:
            clock.now.return_value = datetime(2027, 2, 10)
            months = [m["month"] for m in api._monthly(JobApplication.objects.none())]
        self.assertEqual(months, ["2026-09", "2026-10", "2026-11", "2026-12", "2027-01", "2027-02"])

    def test_other_users_are_not_counted(self):
        make_interview(make_app(self.bob))
        make_app(self.alice)
        s = self.stats()
        self.assertEqual((s["total"], s["upcoming_interview_count"]), (1, 0))
        self.assertEqual(len(s["recent_applications"]), 1)
