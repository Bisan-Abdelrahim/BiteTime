import json
import logging

from django.utils import timezone

from rest_framework.exceptions import (
    APIException,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler, set_rollback


logger = logging.getLogger("bitetime.audit")


class Conflict(APIException):

    status_code = 409
    default_detail = "Operation conflict."
    default_code = "conflict"


STATUS_CODES = {
    400: "bad_request",
    401: "not_authenticated",
    403: "permission_denied",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    429: "throttled",
    500: "internal_server_error",
}


def custom_exception_handler(exc, context):

    response = exception_handler(exc, context)

    request = context.get("request")
    request_id = getattr(request, "request_id", None)

    if response is None:

        set_rollback()

        logger.error(json.dumps({
            "timestamp": timezone.now().isoformat(),
            "event": "unhandled_exception",
            "request_id": request_id,
            "exception_type": type(exc).__name__,
            "status_code": 500,
        }))

        return Response(
            {
                "status_code": 500,
                "code": "internal_server_error",
                "detail": "An unexpected error occurred.",
                "errors": {},
                "request_id": request_id,
            },
            status=500,
        )

    data = response.data

    code = getattr(
        exc,
        "default_code",
        STATUS_CODES.get(response.status_code, "api_error"),
    )

    if hasattr(exc, "get_codes"):

        exception_code = exc.get_codes()

        if isinstance(exception_code, str):
            code = exception_code

    if isinstance(exc, ValidationError):

        code = "validation_error"
        detail = "Validation failed."
        errors = data

    elif isinstance(data, dict):

        detail = data.get("detail", "Request failed.")

        if isinstance(data.get("code"), str):
            code = data["code"]

        errors = {
            key: value
            for key, value in data.items()
            if key not in ("detail", "code")
        }

    else:

        detail = "Request failed."
        errors = data

    payload = {
        "status_code": response.status_code,
        "code": code,
        "detail": str(detail),
        "errors": errors,
        "request_id": request_id,
    }

    if isinstance(data, dict) and "order_id" in data:
        payload["order_id"] = data["order_id"]

    response.data = payload

    return response