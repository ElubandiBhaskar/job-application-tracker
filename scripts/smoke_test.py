"""
End-to-end check against a RUNNING server, using only the standard library.

    python scripts/smoke_test.py http://127.0.0.1:8000

It registers two throw-away users, drives the real HTTP API (sessions + CSRF, exactly like
the browser does) and exits with a non-zero code if anything is off.
"""
import json
import sys
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
PASSWORD = "Smoke-test-pass-2026!"
failures = []
checks = 0


class Client:
    def __init__(self):
        self.jar = CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def cookie(self, name):
        return next((c.value for c in self.jar if c.name == name), "")

    def call(self, method, path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(BASE + path, data=body, method=method)
        req.add_header("Content-Type", "application/json")
        req.add_header("X-CSRFToken", self.cookie("csrftoken"))
        try:
            with self.opener.open(req) as resp:
                raw = resp.read()
                return resp.status, (json.loads(raw) if raw else None)
        except urllib.error.HTTPError as err:
            raw = err.read()
            try:
                return err.code, json.loads(raw)
            except ValueError:
                return err.code, None

    def page(self, path):
        try:
            with self.opener.open(BASE + path) as resp:
                return resp.status, resp.geturl()
        except urllib.error.HTTPError as err:
            return err.code, path


def check(label, condition, extra=""):
    global checks
    checks += 1
    if condition:
        print(f"  ok   {label}")
    else:
        print(f"  FAIL {label} {extra}")
        failures.append(label)


def main():
    stamp = int(time.time() * 1000)
    a, b = Client(), Client()
    a.page("/login/")  # picks up the CSRF cookie
    b.page("/login/")

    print("accounts")
    s, body = a.call("POST", "/api/auth/register/", {
        "first_name": "Smoke", "email": f"smoke-a-{stamp}@example.com",
        "password": PASSWORD, "password_confirm": PASSWORD})
    check("register user A", s == 201, (s, body))
    s, _ = a.call("GET", "/api/auth/me/")
    check("registration signs you in", s == 200)
    s, _ = a.call("POST", "/api/auth/register/", {
        "first_name": "Dup", "email": f"SMOKE-A-{stamp}@example.com",
        "password": PASSWORD, "password_confirm": PASSWORD})
    check("duplicate email (other case) is refused", s == 400)
    s, _ = b.call("POST", "/api/auth/register/", {
        "first_name": "Other", "email": f"smoke-b-{stamp}@example.com",
        "password": PASSWORD, "password_confirm": PASSWORD})
    check("register user B", s == 201)
    s, _ = a.call("POST", "/api/auth/register/", {
        "first_name": "Weak", "email": f"weak-{stamp}@example.com",
        "password": "12345678", "password_confirm": "12345678"})
    check("weak password refused", s == 400)

    print("applications")
    s, app = a.call("POST", "/api/applications/", {
        "job_title": "Python Developer", "company_name": "Smoke Co", "status": "applied",
        "salary_min": 100, "salary_max": 200})
    check("create application (company auto-created)", s == 201 and app["company_name"] == "Smoke Co", (s, app))
    app_id = app["id"]
    s, _ = a.call("POST", "/api/applications/", {"job_title": "x", "company_name": "y", "salary_min": 9, "salary_max": 1})
    check("salary range validated", s == 400)
    s, other = a.call("POST", "/api/applications/", {"job_title": "Designer", "company_name": "smoke co", "status": "wishlist"})
    check("company name reused ignoring case", s == 201 and other["company"] == app["company"])
    s, body = a.call("GET", "/api/applications/?search=python")
    check("search", s == 200 and body["count"] == 1)
    s, body = a.call("GET", "/api/applications/?status=wishlist&status=applied")
    check("multi-status filter", s == 200 and body["count"] == 2)
    s, body = a.call("GET", "/api/applications/?ordering=-applied_date")
    check("wishlist (no date) sorts last", s == 200 and body["results"][-1]["status"] == "wishlist")
    s, body = a.call("PATCH", f"/api/applications/{other['id']}/", {"status": "applied"})
    check("leaving the wishlist sets the applied date", s == 200 and body["applied_date"])
    s, _ = a.call("PATCH", f"/api/applications/{app_id}/", {"status": "interviewing"})
    s, hist = a.call("GET", f"/api/applications/{app_id}/history/")
    check("status history recorded", s == 200 and [h["to_status"] for h in hist["results"]] == ["applied", "interviewing"])

    print("interviews")
    s, iv = a.call("POST", "/api/interviews/", {
        "application": app_id, "kind": "technical", "scheduled_at": "2030-01-01T10:00:00Z"})
    check("create interview", s == 201, (s, iv))
    s, body = a.call("GET", f"/api/applications/{app_id}/")
    check("interview count on the application", body["interview_count"] == 1)
    s, body = a.call("GET", "/api/stats/")
    check("dashboard numbers", s == 200 and body["total"] == 2 and body["upcoming_interview_count"] == 1, body)

    print("isolation")
    s, _ = b.call("GET", f"/api/applications/{app_id}/")
    check("B cannot read A's application (404)", s == 404)
    s, _ = b.call("PATCH", f"/api/applications/{app_id}/", {"job_title": "hacked"})
    check("B cannot edit it (404)", s == 404)
    s, _ = b.call("DELETE", f"/api/interviews/{iv['id']}/")
    check("B cannot delete A's interview (404)", s == 404)
    s, body = b.call("GET", "/api/applications/")
    check("B's list is empty", s == 200 and body["count"] == 0)
    s, _ = b.call("POST", "/api/interviews/", {"application": app_id, "scheduled_at": "2030-01-01T10:00:00Z"})
    check("B cannot attach an interview to A's application", s == 400)

    print("companies")
    s, _ = a.call("DELETE", f"/api/companies/{app['company']}/")
    check("company with applications can't be deleted (409)", s == 409)

    print("session and csrf")
    s, _ = a.call("POST", "/api/auth/logout/")
    check("logout", s == 204)
    s, _ = a.call("GET", "/api/applications/")
    check("API closed after logout (401)", s == 401)
    status, url = a.page("/applications/")
    check("pages redirect to login after logout", "/login/" in url, url)
    fresh = Client()  # no CSRF cookie at all
    s, _ = fresh.call("POST", "/api/auth/login/", {"email": "x@example.com", "password": "x"})
    check("write without CSRF token is refused (403)", s == 403)
    s, body = a.call("POST", "/api/auth/login/", {"email": f"smoke-a-{stamp}@example.com", "password": PASSWORD, "next": "https://evil.example.com/"})
    check("login works and an off-site next is ignored", s == 200 and body["next"] == "/", (s, body))

    print(f"\n{checks - len(failures)}/{checks} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
