
from drf_spectacular.utils import extend_schema_view
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from accounts.permissions import IsAdmin
from common.views import ImageUploadView
from config.schema import operation

from .models import MenuItem
from .selectors import get_menu_items
from .serializers import MenuItemSerializer, MenuThumbnailSerializer


@extend_schema_view(
    get=operation(
        "Menu", "Browse the menu", "Authenticated", {200: MenuItemSerializer(many=True)},
        description="Lists items in active categories, including unavailable dishes. "
                    "Only available items can be ordered.",
    ),
)
class MenuListView(generics.ListAPIView):

    serializer_class = MenuItemSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return get_menu_items()


@extend_schema_view(
    patch=operation(
        "Menu", "Replace a menu thumbnail", "ADMIN",
        {200: MenuThumbnailSerializer}, request=MenuThumbnailSerializer, errors=(400, 404, 415),
        description="Upload an image up to 5 MiB as the multipart thumbnail field.",
    ),
)
class MenuThumbnailUploadView(ImageUploadView):

    queryset = MenuItem.objects.all()

    serializer_class = MenuThumbnailSerializer

    permission_classes = [IsAdmin]
