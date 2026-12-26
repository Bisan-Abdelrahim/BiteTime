from django.shortcuts import get_object_or_404

from drf_spectacular.utils import extend_schema_view
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response

from accounts.permissions import IsCustomer, IsWaiter
from config.schema import operation

from .models import OrderModification
from .schema import ModificationResultSerializer
from .selectors import get_orders_for_user

from .serializers import (
    OrderModificationSerializer,
    OrderModificationCreateSerializer,
)

from .modification_services import (
    submit_modification,
    decide_modification,
)


@extend_schema_view(
    get=operation(
        "Order modifications", "List order changes", "CUSTOMER member or assigned WAITER",
        {200: ModificationResultSerializer(many=True)}, errors=(404,),
    ),
    post=operation(
        "Order modifications", "Submit order changes", "CUSTOMER member or assigned WAITER",
        {201: ModificationResultSerializer}, request=OrderModificationCreateSerializer,
        description="For a PLACED order, supply at least one addition, update or removal. "
                    "Updates require quantity or instructions. Customer changes apply immediately. "
                    "Waiter proposals require approval from the order owner.",
        errors={400: "Invalid changes.", 404: "Order not found.",
                409: "Closed session, order no longer PLACED or another proposal pending."},
    ),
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


@extend_schema_view(
    patch=operation(
        "Order modifications", "Approve and apply a waiter proposal", "CUSTOMER who placed the order",
        {200: ModificationResultSerializer}, errors=(400, 404, 409),
        description="Revalidate pending changes before applying them to a PLACED order.",
    ),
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


@extend_schema_view(
    patch=operation(
        "Order modifications", "Reject a waiter proposal", "CUSTOMER who placed the order",
        {200: ModificationResultSerializer}, errors=(404, 409),
        description="Reject a pending proposal on a PLACED order in an active session.",
    ),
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
