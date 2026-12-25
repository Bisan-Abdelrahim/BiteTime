from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response

from accounts.permissions import IsChef

from .serializers import OrderSerializer
from .eta_services import update_estimated_ready_at


class ETAUpdateSerializer(serializers.Serializer):

    remaining_minutes = serializers.IntegerField(
        min_value=1,
        max_value=1440,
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