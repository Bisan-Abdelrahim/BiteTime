from drf_spectacular.utils import extend_schema_view
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.permissions import IsCustomer
from config.schema import operation

from .serializers import (
    OrderCreateSerializer,
    OrderSerializer,
)
from .services import create_order
from .selectors import get_orders_for_user

ORDER_VISIBILITY = (
    "CUSTOMER sees joined sessions, WAITER sees assigned sessions, "
    "CHEF sees QUEUED, IN_PREP and READY orders, and ADMIN sees all orders."
)


@extend_schema_view(
    get=operation(
        "Orders", "List visible orders", "Authenticated", {200: OrderSerializer(many=True)},
        description=ORDER_VISIBILITY,
    ),
    post=operation(
        "Orders", "Place a shared order", "CUSTOMER in the active session",
        {201: OrderSerializer}, request=OrderCreateSerializer,
        description="Supply at least one available item. Prices are captured on creation.",
        errors={
            400: "Invalid or unavailable items.", 404: "Active session not found.",
            409: "An active shared order exists. Its ID is returned as order_id.",
        },
    ),
)
class OrderListCreateView(generics.ListCreateAPIView):

    def get_permissions(self):

        if self.request.method == "POST":
            return [IsCustomer()]

        return [IsAuthenticated()]

    def get_queryset(self):
        return get_orders_for_user(self.request.user)

    def get_serializer_class(self):

        if self.request.method == "POST":
            return OrderCreateSerializer

        return OrderSerializer

    def create(self, request, *args, **kwargs):

        serializer = self.get_serializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        order = create_order(
            customer=request.user,
            **serializer.validated_data,
        )

        return Response(
            OrderSerializer(order).data,
            status=status.HTTP_201_CREATED,
        )

@extend_schema_view(
    get=operation(
        "Orders", "Get an order", "Authenticated", {200: OrderSerializer},
        description=ORDER_VISIBILITY, errors=(404,),
    ),
)
class OrderDetailView(generics.RetrieveAPIView):

    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return get_orders_for_user(self.request.user)
