import json
import logging
import time

from uuid import uuid4

from django.utils import timezone


logger = logging.getLogger("bitetime.audit")


ORDER_EVENTS = {
    "order-queue": "order_queued",
    "order-start-prep": "order_preparation_started",
    "order-mark-ready": "order_ready",
    "order-serve": "order_served",
    "order-cancel": "order_cancelled",
    "order-eta-update": "order_eta_updated",
}


class AuditLoggingMiddleware:

    def __init__(self, get_response):

        self.get_response = get_response

    def __call__(self, request):

        if not request.path_info.startswith("/api/"):
            return self.get_response(request)

        request_id = uuid4().hex
        request.request_id = request_id

        started_at = time.perf_counter()

        logger.info(json.dumps({
            "timestamp": timezone.now().isoformat(),
            "event": "request_received",
            "request_id": request_id,
            "method": request.method,
        }))

        response = self.get_response(request)

        duration = (
            time.perf_counter() - started_at
        ) * 1000

        user = getattr(request, "user", None)

        authenticated = bool(
            user and user.is_authenticated
        )

        match = getattr(request, "resolver_match", None)

        route = (
            match.url_name
            if match and match.url_name
            else "unresolved"
        )

        route_kwargs = match.kwargs if match else {}

        log_data = {
            "timestamp": timezone.now().isoformat(),
            "event": "response_sent",
            "request_id": request_id,
            "method": request.method,
            "route": route,
            "user_id": user.pk if authenticated else None,
            "role": (
                getattr(user, "role", None)
                if authenticated
                else None
            ),
            "status_code": response.status_code,
            "duration_ms": round(duration, 2),
        }

        response_data = getattr(response, "data", None)

        if route.startswith("order-"):

            log_data["order_id"] = (
                route_kwargs.get("order_id")
                or route_kwargs.get("pk")
            )

        if 200 <= response.status_code < 300:

            if (
                route == "order-list-create"
                and request.method == "POST"
                and response.status_code == 201
            ):
                log_data["operation"] = "order_created"

                if isinstance(response_data, dict):
                    log_data["order_id"] = response_data.get("id")

            elif route in ORDER_EVENTS:

                log_data["operation"] = ORDER_EVENTS[route]

                if isinstance(response_data, dict):
                    log_data["order_status"] = response_data.get(
                        "status"
                    )

        response["X-Request-ID"] = request_id

        logger.info(json.dumps(log_data))

        return response