from django.db.models import Prefetch
from django.utils import timezone

from orders.models import Order, OrderItem

from .models import KitchenStation


def calculate_kitchen_capacity():

    now = timezone.now()
    stations = {}

    for station in KitchenStation.objects.all():

        stations[station.pk] = {
            "name": station.name,
            "limit": station.backlog_limit_minutes,
            "queued": 0,
            "in_prep": 0,
            "backlog": 0.0,
            "delays": [],
        }

    stations[None] = {
        "name": "Main Kitchen (Unassigned)",
        "limit": 45,
        "queued": 0,
        "in_prep": 0,
        "backlog": 0.0,
        "delays": [],
    }

    orders = Order.objects.filter(
        status__in=[
            Order.Status.QUEUED,
            Order.Status.IN_PREP,
        ]
    ).prefetch_related(
        Prefetch(
            "items",
            queryset=OrderItem.objects.select_related(
                "menu_item"
            ),
        )
    )

    for order in orders:

        station_prep_times = {}

        for item in order.items.all():

            station_id = item.menu_item.station_id

            prep_minutes = item.menu_item.estimated_prep_minutes

            station_prep_times[station_id] = max(
                station_prep_times.get(station_id, 0),
                prep_minutes,
            )

        for station_id, prep_minutes in station_prep_times.items():

            metrics = stations[station_id]

            if order.status == Order.Status.QUEUED:

                metrics["queued"] += 1
                metrics["backlog"] += prep_minutes

            else:

                metrics["in_prep"] += 1

                elapsed_minutes = 0

                if order.prep_started_at:

                    elapsed_minutes = max(
                        0,
                        (
                            now - order.prep_started_at
                        ).total_seconds() / 60,
                    )

                metrics["backlog"] += max(
                    0,
                    prep_minutes - elapsed_minutes,
                )

                if order.estimated_ready_at:

                    delay = max(
                        0,
                        (
                            now - order.estimated_ready_at
                        ).total_seconds() / 60,
                    )

                    metrics["delays"].append(delay)

    results = []

    for metrics in stations.values():

        delays = metrics.pop("delays")

        metrics["average_delay"] = (
            sum(delays) / len(delays)
            if delays
            else None
        )

        metrics["overloaded"] = (
            metrics["backlog"] > metrics["limit"]
        )

        results.append(metrics)

    return results