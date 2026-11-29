"""
RFC 9457 Problem Details for HTTP APIs exception handler.
Complies with RFC 9457 standard for standardized JSON error responses.
"""

from typing import Any

from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import exception_handler


class RFC9457Renderer(JSONRenderer):
    media_type = "application/problem+json"


def rfc9457_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """
    Форматує всі помилки API у стандартизований RFC 9457 Problem Details:
    application/problem+json
    {
        "type": "about:blank",
        "title": "Bad Request",
        "status": 400,
        "detail": "Опис проблеми",
        "instance": "/api/v1/...",
        "errors": { ... }
    }
    """
    response = exception_handler(exc, context)
    if response is None:
        return None

    request = context.get("request")
    path = getattr(request, "path", None)

    status_code: int = response.status_code
    title: str = getattr(response, "status_text", "Error")

    detail: str = "An error occurred."
    errors: Any = None

    if isinstance(response.data, dict):
        if "detail" in response.data:
            detail = str(response.data["detail"])
        else:
            errors = response.data
            detail = "Validation failed for provided parameters."
    elif isinstance(response.data, list):
        errors = response.data
        detail = "Validation failed for provided data."
    elif response.data:
        detail = str(response.data)

    problem_data: dict[str, Any] = {
        "type": "about:blank",
        "title": title,
        "status": status_code,
        "detail": detail,
    }
    if path:
        problem_data["instance"] = path
    if errors is not None:
        problem_data["errors"] = errors

    response.data = problem_data
    response.accepted_renderer = RFC9457Renderer()
    response.accepted_media_type = "application/problem+json"
    response.renderer_context = context
    response.render()
    response["Content-Type"] = "application/problem+json"
    return response
