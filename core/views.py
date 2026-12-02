from django.http import HttpResponse

from .api import error_response


def csrf_failure(request, reason=""):
    """JSON for API calls, a short plain message for everything else."""
    message = "Your session security token is missing or out of date. Reload the page and try again."
    if request.path.startswith("/api/"):
        return error_response(403, message)
    return HttpResponse(message, status=403, content_type="text/plain")
