
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from .selectors import get_menu_items
from .serializers import MenuItemSerializer
from rest_framework.parsers import MultiPartParser, FormParser

from accounts.permissions import IsAdmin

from .models import MenuItem
from .serializers import MenuThumbnailSerializer


class MenuListView(generics.ListAPIView):

    serializer_class = MenuItemSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return get_menu_items()

class MenuThumbnailUploadView(generics.UpdateAPIView):

    queryset = MenuItem.objects.all()

    serializer_class = MenuThumbnailSerializer

    permission_classes = [IsAdmin]

    parser_classes = [MultiPartParser, FormParser]

    http_method_names = ["patch", "options"]