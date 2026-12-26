from drf_spectacular.utils import extend_schema_view
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response

from accounts.permissions import IsChef
from config.schema import operation

from .serializers import OrderSerializer
from .eta_services import update_estimated_ready_at


class ETAUpdateSerializer(serializers.Serializer):

    remaining_minutes = serializers.IntegerField(
        min_value=1,
        max_value=1440,
    )


@extend_schema_view(
    patch=operation(
        "Order workflow", "Update the estimated ready time", "CHEF", {200: OrderSerializer},
        request=ETAUpdateSerializer, errors=(400, 404, 409),
        description="Set minutes remaining for an IN_PREP order in an active session.",
    ),
)
class OrderETAUpdateView(APIView):

    permission_classes = [IsChef]

    def patch(self, request, pk):

        serializer = ETAUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order = update_estimated_ready_at(
            chef=request.user,
            order_id=pk,
            **serializer.validated_data,
        )

        return Response(OrderSerializer(order).data)
