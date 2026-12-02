from core.testing import ApiTestCase, make_app, make_company
from tracker.models import Company


class CompanyTests(ApiTestCase):
    def test_create(self):
        r = self.post("/api/companies/", {"name": "Zoho", "industry": "Software", "location": "Chennai", "website": "https://zoho.com"})
        self.assertEqual(r.status_code, 201)
        body = r.json()
        self.assertEqual((body["name"], body["industry"], body["application_count"]), ("Zoho", "Software", 0))
        self.assertEqual(Company.objects.get().owner, self.alice)

    def test_name_is_required_and_trimmed(self):
        self.assertEqual(self.post("/api/companies/", {"name": "  "}).status_code, 400)
        self.assertEqual(self.post("/api/companies/", {"name": "  Zoho "}).json()["name"], "Zoho")

    def test_name_length_and_website(self):
        self.assertEqual(self.post("/api/companies/", {"name": "x" * 151}).status_code, 400)
        r = self.post("/api/companies/", {"name": "A", "website": "nope nope"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("website", r.json()["errors"])

    def test_duplicate_name_is_rejected_ignoring_case(self):
        make_company(self.alice, "Google")
        r = self.post("/api/companies/", {"name": "google"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("already have", r.json()["errors"]["name"][0])

    def test_the_database_enforces_the_same_rule(self):
        from django.db import IntegrityError, transaction

        make_company(self.alice, "Google")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Company.objects.create(owner=self.alice, name="GOOGLE")

    def test_two_users_can_have_the_same_company_name(self):
        make_company(self.bob, "Google")
        self.assertEqual(self.post("/api/companies/", {"name": "Google"}).status_code, 201)

    def test_rename(self):
        c = make_company(self.alice, "Old")
        r = self.patch(f"/api/companies/{c.id}/", {"name": "New"})
        self.assertEqual(r.json()["name"], "New")

    def test_rename_to_an_existing_name_is_rejected(self):
        make_company(self.alice, "Taken")
        c = make_company(self.alice, "Mine")
        self.assertEqual(self.patch(f"/api/companies/{c.id}/", {"name": "taken"}).status_code, 400)

    def test_saving_with_its_own_name_is_fine(self):
        c = make_company(self.alice, "Mine")
        r = self.patch(f"/api/companies/{c.id}/", {"name": "MINE", "industry": "Tech"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["industry"], "Tech")

    def test_application_count(self):
        c = make_company(self.alice, "Zoho")
        make_app(self.alice, c)
        make_app(self.alice, c, job_title="Other")
        self.assertEqual(self.get(f"/api/companies/{c.id}/").json()["application_count"], 2)
        self.assertEqual(self.get("/api/companies/").json()["results"][0]["application_count"], 2)

    def test_delete(self):
        c = make_company(self.alice, "Empty")
        self.assertEqual(self.delete(f"/api/companies/{c.id}/").status_code, 204)
        self.assertEqual(Company.objects.count(), 0)

    def test_delete_is_refused_while_applications_exist(self):
        c = make_company(self.alice, "Zoho")
        make_app(self.alice, c)
        r = self.delete(f"/api/companies/{c.id}/")
        self.assertEqual(r.status_code, 409)
        self.assertIn("still has 1 application.", r.json()["detail"])
        make_app(self.alice, c, job_title="Two")
        self.assertIn("2 applications", self.delete(f"/api/companies/{c.id}/").json()["detail"])
        self.assertEqual(Company.objects.count(), 1)

    def test_list_is_sorted_by_name_and_paginated(self):
        for name in ["Charlie", "alpha", "Bravo"]:
            make_company(self.alice, name)
        body = self.get("/api/companies/").json()
        self.assertEqual([c["name"] for c in body["results"]], ["alpha", "Bravo", "Charlie"])
        self.assertEqual(body["count"], 3)

    def test_ordering_by_application_count(self):
        busy, quiet = make_company(self.alice, "Busy"), make_company(self.alice, "Quiet")
        make_app(self.alice, busy)
        make_app(self.alice, busy, job_title="B")
        rows = self.get("/api/companies/", ordering="-application_count").json()["results"]
        self.assertEqual([c["name"] for c in rows], ["Busy", "Quiet"])

    def test_search_and_industry_filter(self):
        make_company(self.alice, "Zoho", industry="Software", location="Chennai")
        make_company(self.alice, "Swiggy", industry="Consumer tech", location="Bengaluru")
        names = lambda **p: [c["name"] for c in self.get("/api/companies/", **p).json()["results"]]
        self.assertEqual(names(search="chen"), ["Zoho"])
        self.assertEqual(names(search="swig"), ["Swiggy"])
        self.assertEqual(names(industry="software"), ["Zoho"])

    def test_isolation(self):
        theirs = make_company(self.bob, "Secret")
        make_company(self.alice, "Mine")
        self.assertEqual([c["name"] for c in self.get("/api/companies/").json()["results"]], ["Mine"])
        url = f"/api/companies/{theirs.id}/"
        self.assertEqual(self.get(url).status_code, 404)
        self.assertEqual(self.patch(url, {"name": "x"}).status_code, 404)
        self.assertEqual(self.delete(url).status_code, 404)
        self.assertTrue(Company.objects.filter(pk=theirs.pk, name="Secret").exists())
