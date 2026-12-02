"""
Tiny helpers for writing JSON endpoints with plain Django views.

    @api("GET", "POST")
    def things(request):
        if request.method == "POST":
            data = json_body(request)
            ...
            return {"id": 1}, 201
        return {"results": []}

A view returns a dict (200), a (dict, status) tuple, or None (204). Raise ApiError for
anything that should become an error response; every error has the same shape:
    {"detail": "Human readable message", "errors": {"field": ["message", ...]}}
"""
import json
from functools import wraps

from django.core.paginator import EmptyPage, Paginator
from django.http import Http404, HttpResponse, JsonResponse


class ApiError(Exception):
    def __init__(self, status, detail="", errors=None):
        super().__init__(detail)
        self.status = status
        self.detail = detail
        self.errors = errors or {}


def error_response(status, detail="", errors=None):
    body = {"detail": detail}
    if errors:
        body["errors"] = errors
    return JsonResponse(body, status=status)


def api(*methods, auth=True):
    """Restrict a view to some HTTP methods, require login, and turn results into JSON."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method not in methods:
                response = error_response(405, "Method not allowed.")
                response["Allow"] = ", ".join(methods)
                return response
            if auth and not request.user.is_authenticated:
                return error_response(401, "Please log in to continue.")
            try:
                result = view(request, *args, **kwargs)
            except ApiError as exc:
                return error_response(exc.status, exc.detail, exc.errors)
            except Http404:
                return error_response(404, "Not found.")
            if isinstance(result, HttpResponse):
                return result
            if result is None:
                return HttpResponse(status=204)
            if isinstance(result, tuple):
                data, status = result
                return JsonResponse(data, status=status)
            return JsonResponse(result)

        return wrapper

    return decorator


def json_body(request):
    """The request body as a dict, or a 400 if it isn't a JSON object."""
    try:
        data = json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError):
        raise ApiError(400, "The request body is not valid JSON.")
    if not isinstance(data, dict):
        raise ApiError(400, "The request body must be a JSON object.")
    return data


def form_errors(form):
    """Django form errors as {"field": ["message"]}; non-field errors go under "detail"."""
    errors = {}
    for field, messages in form.errors.get_json_data().items():
        key = "non_field" if field == "__all__" else field
        errors[key] = [m["message"] for m in messages]
    return errors


def validate(form):
    """Run a form and raise a 400 with its messages when it isn't valid."""
    if not form.is_valid():
        raise ApiError(400, "Please fix the highlighted fields.", form_errors(form))
    return form.cleaned_data


# --- query-string helpers -------------------------------------------------------


def parse_bool(request, name):
    """?name=true / false (also 1, 0, yes, no). Missing or empty means "not asked"."""
    raw = request.GET.get(name, "").strip().lower()
    if raw == "":
        return None
    if raw in ("true", "1", "yes"):
        return True
    if raw in ("false", "0", "no"):
        return False
    raise ApiError(400, f"Invalid value for {name}.", {name: ["Use true or false."]})


def parse_int(request, name):
    raw = request.GET.get(name, "").strip()
    if raw == "":
        return None
    try:
        return int(raw)
    except ValueError:
        raise ApiError(400, f"Invalid value for {name}.", {name: ["Enter a whole number."]})


def parse_date(request, name):
    from datetime import date

    raw = request.GET.get(name, "").strip()
    if raw == "":
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise ApiError(400, f"Invalid value for {name}.", {name: ["Use the format YYYY-MM-DD."]})


def parse_choices(request, name, choices):
    """?name=a&name=b -> ["a", "b"], each checked against the allowed values."""
    allowed = {value for value, _ in choices}
    values = [v for v in request.GET.getlist(name) if v != ""]
    bad = [v for v in values if v not in allowed]
    if bad:
        raise ApiError(400, f"Invalid value for {name}.", {name: [f"'{bad[0]}' is not a valid choice."]})
    return values


def parse_choice(request, name, choices):
    values = parse_choices(request, name, choices)
    return values[-1] if values else None


# --- pagination -----------------------------------------------------------------

DEFAULT_PAGE_SIZE = 10
MAX_PAGE_SIZE = 100


def paginate(request, queryset, serialize):
    """
    Return the dict the front end expects:
        {"count", "page", "page_size", "total_pages", "next", "previous", "results"}
    A page number past the end is a 404, like a missing object.
    """
    size = parse_int(request, "page_size") or DEFAULT_PAGE_SIZE
    size = max(1, min(size, MAX_PAGE_SIZE))
    number = parse_int(request, "page") or 1

    paginator = Paginator(queryset, size)
    try:
        page = paginator.page(number)
    except EmptyPage:
        raise ApiError(404, "Invalid page.")

    return {
        "count": paginator.count,
        "page": page.number,
        "page_size": size,
        "total_pages": paginator.num_pages,
        "next": page.next_page_number() if page.has_next() else None,
        "previous": page.previous_page_number() if page.has_previous() else None,
        "results": [serialize(obj) for obj in page.object_list],
    }
