from django.shortcuts import get_object_or_404

from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response

from accounts.permissions import IsCustomer, IsWaiter

from .models import OrderModification
from .selectors import get_orders_for_user

from .serializers import (
    OrderModificationSerializer,
    OrderModificationCreateSerializer,
)

from .modification_services import (
    submit_modification,
    decide_modification,
)


class OrderModificationListCreateView(generics.ListAPIView):

    permission_classes = [IsCustomer | IsWaiter]
    serializer_class = OrderModificationSerializer

    def get_queryset(self):

        order = get_object_or_404(
            get_orders_for_user(self.request.user),
            pk=self.kwargs["order_id"],
        )

        return OrderModification.objects.filter(
            order=order
        ).order_by("-created_at")

    def post(self, request, order_id):

        serializer = OrderModificationCreateSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        modification = submit_modification(
            user=request.user,
            order_id=order_id,
            changes=serializer.validated_data,
        )

        return Response(
            OrderModificationSerializer(modification).data,
            status=status.HTTP_201_CREATED,
        )


class OrderModificationApproveView(APIView):

    permission_classes = [IsCustomer]

    def patch(self, request, order_id, modification_id):

        modification = decide_modification(
            customer=request.user,
            order_id=order_id,
            modification_id=modification_id,
            approved=True,
        )

        return Response(
            OrderModificationSerializer(modification).data
        )


class OrderModificationRejectView(APIView):

    permission_classes = [IsCustomer]

    def patch(self, request, order_id, modification_id):

        modification = decide_modification(
            customer=request.user,
            order_id=order_id,
            modification_id=modification_id,
            approved=False,
        )

        return Response(
            OrderModificationSerializer(modification).data
        )