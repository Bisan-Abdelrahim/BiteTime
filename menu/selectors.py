
from .models import MenuItem


def get_menu_items():

    return (
        MenuItem.objects
        .filter(category__is_active=True)
        .select_related("category")
        .prefetch_related("allergens")
        .order_by("category__name", "name")
    )
