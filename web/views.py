"""
The pages. Each one is a plain HTML template; the JavaScript in static/js/pages/ fetches
the data from the JSON API and fills it in. Pages behind login redirect to /login/ with a
?next= so people land where they were headed.
"""
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie


def protected(template, active):
    @ensure_csrf_cookie
    @login_required
    def view(request, **kwargs):
        return render(request, template, {"active": active, **kwargs})

    return view


def public(template):
    @ensure_csrf_cookie
    def view(request):
        if request.user.is_authenticated:
            return redirect("/")
        return render(request, template)

    return view


def not_found(request, exception=None):
    if request.path.startswith("/api/"):
        return JsonResponse({"detail": "Not found."}, status=404)
    return render(request, "web/404.html", status=404)
