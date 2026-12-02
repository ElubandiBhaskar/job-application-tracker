from django.core.cache import cache
from django.test import Client, TestCase, override_settings

from accounts.models import User
from core.testing import PASSWORD, ApiTestCase, make_user


class RegisterTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client()

    def register(self, **overrides):
        data = {
            "first_name": "Maya", "last_name": "Rao", "email": "maya@example.com",
            "password": PASSWORD, "password_confirm": PASSWORD,
        }
        data.update(overrides)
        return self.client.post("/api/auth/register/", data, content_type="application/json")

    def test_registers_and_logs_in(self):
        r = self.register()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["user"]["email"], "maya@example.com")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

    def test_password_is_stored_hashed_and_never_returned(self):
        r = self.register()
        self.assertNotIn("password", r.json()["user"])
        user = User.objects.get(email="maya@example.com")
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.password.startswith("pbkdf2_"))

    def test_email_is_lowercased(self):
        self.register(email="Maya@Example.COM")
        self.assertTrue(User.objects.filter(email="maya@example.com").exists())

    def test_duplicate_email_in_any_case_is_rejected(self):
        self.register()
        r = self.register(email="MAYA@example.com")
        self.assertEqual(r.status_code, 400)
        self.assertIn("email", r.json()["errors"])

    def test_first_name_is_required(self):
        r = self.register(first_name="  ")
        self.assertEqual(r.status_code, 400)
        self.assertIn("first_name", r.json()["errors"])

    def test_invalid_email(self):
        r = self.register(email="not-an-email")
        self.assertEqual(r.status_code, 400)
        self.assertIn("email", r.json()["errors"])

    def test_weak_passwords_are_rejected(self):
        for bad in ["short1", "password123", "1234567890", "maya@example.com"]:
            r = self.register(password=bad, password_confirm=bad)
            self.assertEqual(r.status_code, 400, bad)
            self.assertIn("password", r.json()["errors"], bad)
        self.assertEqual(User.objects.count(), 0)

    def test_password_confirmation_must_match(self):
        r = self.register(password_confirm="Different-pass-2026!")
        self.assertEqual(r.status_code, 400)
        self.assertIn("password_confirm", r.json()["errors"])

    def test_cannot_grant_yourself_admin_rights(self):
        self.register(is_staff=True, is_superuser=True)
        user = User.objects.get(email="maya@example.com")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_rejects_bad_json(self):
        r = self.client.post("/api/auth/register/", "{nope", content_type="application/json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/auth/register/", "[1,2]", content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_get_is_not_allowed(self):
        self.assertEqual(self.client.get("/api/auth/register/").status_code, 405)


class LoginTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = make_user("alice@example.com")

    def login(self, email="alice@example.com", password=PASSWORD, **extra):
        return self.client.post(
            "/api/auth/login/", {"email": email, "password": password, **extra}, content_type="application/json"
        )

    def test_login_success_starts_a_session(self):
        r = self.login()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["user"]["email"], "alice@example.com")
        self.assertEqual(r.json()["next"], "/")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

    def test_email_is_case_insensitive(self):
        self.assertEqual(self.login(email="ALICE@Example.com").status_code, 200)

    def test_wrong_password_and_unknown_email_look_identical(self):
        wrong = self.login(password="nope-nope-nope")
        unknown = self.login(email="nobody@example.com")
        self.assertEqual(wrong.status_code, 401)
        self.assertEqual(unknown.status_code, 401)
        self.assertEqual(wrong.json(), unknown.json())

    def test_inactive_user_cannot_log_in(self):
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.login().status_code, 401)

    def test_missing_fields(self):
        r = self.client.post("/api/auth/login/", {"email": ""}, content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_next_to_a_page_on_this_site_is_kept(self):
        self.assertEqual(self.login(next="/applications/?status=offer").json()["next"], "/applications/?status=offer")

    def test_next_to_another_site_is_ignored(self):
        for target in ["https://evil.example.com/", "//evil.example.com/", "javascript:alert(1)"]:
            self.client.logout()
            self.assertEqual(self.login(next=target).json()["next"], "/", target)

    @override_settings(AUTH_THROTTLE=(3, 60))
    def test_too_many_attempts_are_throttled(self):
        for _ in range(3):
            self.assertEqual(self.login(password="wrong-wrong-1").status_code, 401)
        r = self.login()
        self.assertEqual(r.status_code, 429)
        self.assertIn("Too many", r.json()["detail"])

    @override_settings(AUTH_THROTTLE=(2, 60))
    def test_registration_shares_the_throttle(self):
        self.login(password="x-wrong-pass-1")
        self.login(password="x-wrong-pass-1")
        r = self.client.post("/api/auth/register/", {}, content_type="application/json")
        self.assertEqual(r.status_code, 429)


class SessionTests(ApiTestCase):
    def test_logout_ends_the_session(self):
        self.assertEqual(self.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(self.get("/api/auth/me/").status_code, 401)

    def test_logout_requires_login(self):
        self.client.logout()
        self.assertEqual(self.post("/api/auth/logout/").status_code, 401)

    def test_me_requires_login(self):
        self.client.logout()
        r = self.get("/api/auth/me/")
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.json()["detail"], "Please log in to continue.")

    def test_me_returns_profile(self):
        user = self.get("/api/auth/me/").json()["user"]
        self.assertEqual(user["email"], "alice@example.com")
        self.assertEqual(user["first_name"], "Alice")
        self.assertNotIn("is_staff", user)

    def test_profile_update_changes_names_only(self):
        r = self.patch("/api/auth/me/", {"first_name": "Alicia", "last_name": "Z", "email": "x@example.com", "is_staff": True})
        self.assertEqual(r.status_code, 200)
        self.alice.refresh_from_db()
        self.assertEqual((self.alice.first_name, self.alice.last_name), ("Alicia", "Z"))
        self.assertEqual(self.alice.email, "alice@example.com")
        self.assertFalse(self.alice.is_staff)

    def test_partial_profile_update_keeps_the_other_name(self):
        self.alice.last_name = "Smith"
        self.alice.save()
        self.patch("/api/auth/me/", {"first_name": "Al"})
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.last_name, "Smith")

    def test_first_name_cannot_be_blank(self):
        self.assertEqual(self.patch("/api/auth/me/", {"first_name": ""}).status_code, 400)

    def test_unsupported_method(self):
        self.assertEqual(self.client.delete("/api/auth/me/").status_code, 405)


class ChangePasswordTests(ApiTestCase):
    NEW = "Brand-new-pass-77!"

    def change(self, **overrides):
        data = {"current_password": PASSWORD, "new_password": self.NEW, "new_password_confirm": self.NEW}
        data.update(overrides)
        return self.post("/api/auth/change-password/", data)

    def test_success_changes_the_password(self):
        self.assertEqual(self.change().status_code, 200)
        self.alice.refresh_from_db()
        self.assertTrue(self.alice.check_password(self.NEW))
        self.assertFalse(self.alice.check_password(PASSWORD))

    def test_current_session_stays_signed_in(self):
        self.change()
        self.assertEqual(self.get("/api/auth/me/").status_code, 200)

    def test_other_devices_are_signed_out(self):
        other = Client()
        other.post("/api/auth/login/", {"email": "alice@example.com", "password": PASSWORD}, content_type="application/json")
        self.assertEqual(other.get("/api/auth/me/").status_code, 200)
        self.change()
        self.assertEqual(other.get("/api/auth/me/").status_code, 401)

    def test_wrong_current_password(self):
        r = self.change(current_password="not-my-password")
        self.assertEqual(r.status_code, 400)
        self.assertIn("current_password", r.json()["errors"])

    def test_weak_new_password(self):
        r = self.change(new_password="12345678", new_password_confirm="12345678")
        self.assertEqual(r.status_code, 400)
        self.assertIn("new_password", r.json()["errors"])

    def test_confirmation_mismatch(self):
        r = self.change(new_password_confirm="Something-else-77!")
        self.assertEqual(r.status_code, 400)
        self.assertIn("new_password_confirm", r.json()["errors"])

    def test_requires_login(self):
        self.client.logout()
        self.assertEqual(self.change().status_code, 401)


class CsrfTests(TestCase):
    def test_write_without_token_is_refused(self):
        client = Client(enforce_csrf_checks=True)
        r = client.post("/api/auth/login/", {"email": "a@b.co", "password": "x"}, content_type="application/json")
        self.assertEqual(r.status_code, 403)
        self.assertIn("security token", r.json()["detail"])

    def test_write_with_the_token_header_works(self):
        make_user("alice@example.com")
        client = Client(enforce_csrf_checks=True)
        client.get("/login/")  # sets the csrftoken cookie
        token = client.cookies["csrftoken"].value
        r = client.post(
            "/api/auth/login/", {"email": "alice@example.com", "password": PASSWORD},
            content_type="application/json", HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(r.status_code, 200)

    def test_session_cookie_is_http_only(self):
        make_user("alice@example.com")
        client = Client()
        client.post("/api/auth/login/", {"email": "alice@example.com", "password": PASSWORD}, content_type="application/json")
        self.assertTrue(client.cookies["sessionid"]["httponly"])
        self.assertEqual(client.cookies["sessionid"]["samesite"], "Lax")


class UserModelTests(TestCase):
    def test_create_user_needs_an_email(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(email="", password="x")

    def test_create_user_lowercases_email(self):
        user = User.objects.create_user(email="Bob@Example.com", password="x", first_name="Bob")
        self.assertEqual(user.email, "bob@example.com")
        self.assertFalse(user.is_staff)

    def test_create_superuser(self):
        user = User.objects.create_superuser(email="root@example.com", password="x", first_name="Root")
        self.assertTrue(user.is_staff and user.is_superuser)

    def test_superuser_flags_cannot_be_turned_off(self):
        with self.assertRaises(ValueError):
            User.objects.create_superuser(email="r@example.com", password="x", is_staff=False)


class PageTests(ApiTestCase):
    PAGES = ["/", "/applications/", "/applications/new/", "/applications/1/", "/applications/1/edit/", "/companies/", "/account/"]

    def test_pages_render_when_logged_in(self):
        for url in self.PAGES:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertContains(r, "Job Tracker")

    def test_top_bar_shows_the_name(self):
        self.assertContains(self.client.get("/"), "Alice")

    def test_pages_redirect_to_login_when_logged_out(self):
        self.client.logout()
        for url in self.PAGES:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertTrue(r["Location"].startswith("/login/?next="), url)

    def test_login_and_register_pages_are_public(self):
        self.client.logout()
        for url in ["/login/", "/register/"]:
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_signed_in_users_skip_the_login_page(self):
        self.assertRedirects(self.client.get("/login/"), "/", fetch_redirect_response=False)

    def test_login_page_sets_the_csrf_cookie(self):
        self.client.logout()
        self.assertIn("csrftoken", self.client.get("/login/").cookies)

    @override_settings(DEBUG=False)
    def test_unknown_page_gets_the_friendly_404(self):
        r = self.client.get("/nope/")
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "Page not found", status_code=404)

    @override_settings(DEBUG=False)
    def test_unknown_api_path_gets_json_404(self):
        r = self.client.get("/api/nope/")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json(), {"detail": "Not found."})
