"""Shared OpenAPI annotations for the DRF exception handler and audit middleware."""

from drf_spectacular.utils import (
    OpenApiParameter, OpenApiResponse, extend_schema, extend_schema_field,
)
from rest_framework import serializers


@extend_schema_field({"oneOf": [{"type": "object"}, {"type": "array", "items": {}}]})
class ErrorDetailsField(serializers.JSONField):
    pass


class ApiErrorSerializer(serializers.Serializer):
    status_code = serializers.IntegerField()
    code = serializers.CharField(help_text="Machine-readable error code.")
    detail = serializers.CharField()
    errors = ErrorDetailsField(
        help_text="Field errors or extra details, a list of validation messages, or {}."
    )
    request_id = serializers.CharField(allow_null=True, help_text="Matches X-Request-ID.")
    order_id = serializers.CharField(required=False, help_text="Existing active order ID.")


ERRORS = {
    400: "Invalid input or validation failure.",
    401: "Missing or invalid credentials or token.",
    403: "Insufficient permissions.",
    404: "Resource not found or outside your scope.",
    409: "Operation conflicts with the current state.",
    415: "A multipart/form-data image upload is required.",
    500: "Unexpected server error.",
}


def operation(tag, summary, role, success, *, request=None, errors=(), description=""):
    """Describe one operation, including failures shared across access levels."""
    statuses = {500: ERRORS[500]}
    if role != "Public":
        statuses[401] = ERRORS[401]
        if role != "Authenticated":
            statuses[403] = ERRORS[403]
    if isinstance(errors, dict):
        statuses.update(errors)
    else:
        statuses.update({code: ERRORS[code] for code in errors})

    return extend_schema(
        tags=[tag],
        summary=summary,
        description=f"**Access:** {role}. {description}".strip(),
        request=request,
        responses={
            **success,
            **{
                code: OpenApiResponse(ApiErrorSerializer, description=message)
                for code, message in statuses.items()
            },
        },
        parameters=[
            OpenApiParameter(
                "X-Request-ID", str, OpenApiParameter.HEADER, response=True,
                description="Request identifier assigned by the audit middleware.",
            )
        ],
    )
