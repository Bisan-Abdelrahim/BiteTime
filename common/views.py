from rest_framework.generics import UpdateAPIView
from rest_framework.parsers import MultiPartParser


class ImageUploadView(UpdateAPIView):
    parser_classes = [MultiPartParser]
    http_method_names = ["patch", "options"]

    def patch(self, request, *args, **kwargs):
        # Replace the single image field. Partial validation would skip a missing file.
        return self.update(request, *args, **kwargs)
