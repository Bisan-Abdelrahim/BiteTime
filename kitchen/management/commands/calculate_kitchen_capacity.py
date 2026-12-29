from django.core.management.base import BaseCommand

from kitchen.capacity import calculate_kitchen_capacity


class Command(BaseCommand):

    help = "Calculate kitchen workload and identify overloaded stations."

    def handle(self, *args, **options):

        results = calculate_kitchen_capacity()

        self.stdout.write("Kitchen Capacity Report")
        self.stdout.write("-" * 40)

        for station in results:

            self.stdout.write(f"Station: {station['name']}")
            self.stdout.write(f"Queued Orders: {station['queued']}")
            self.stdout.write(f"In Prep Orders: {station['in_prep']}")

            self.stdout.write(
                f"Backlog: {station['backlog']:.2f} minutes"
            )

            delay = station["average_delay"]

            self.stdout.write(
                "Average Delay: "
                + (
                    f"{delay:.2f} minutes"
                    if delay is not None
                    else "N/A"
                )
            )

            self.stdout.write(
                f"Backlog Limit: {station['limit']} minutes"
            )

            if station["overloaded"]:

                self.stdout.write(
                    self.style.ERROR("Status: OVERLOADED")
                )

            else:

                self.stdout.write(
                    self.style.SUCCESS("Status: NORMAL")
                )

            self.stdout.write("-" * 40)