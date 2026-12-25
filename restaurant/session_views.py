from decimal import Decimal

from django.shortcuts import get_object_or_404

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response

from accounts.permissions import IsCustomer, IsWaiter

from orders.models import Order
from orders.selectors import get_orders_for_user
from orders.serializers import OrderSerializer

from .models import TableSession
from .session_services import close_table_session


class SessionSummaryView(APIView):

    permission_classes = [IsCustomer | IsWaiter]

    def get(self, request, session_id):

        sessions = TableSession.objects.select_related("table")

        if request.user.role == "CUSTOMER":
            sessions = sessions.filter(customers=request.user)

        else:
            sessions = sessions.filter(
                assigned_waiter=request.user
            )

        session = get_object_or_404(
            sessions,
            pk=session_id,
        )

        orders = list(
            get_orders_for_user(request.user).filter(
                table_session=session
            )
        )

        total = sum(
            (
                item.subtotal
                for order in orders
                if order.status != Order.Status.CANCELLED
                for item in order.items.all()
            ),
            Decimal("0.00"),
        )

        return Response({
            "session_id": session.pk,
            "table_number": session.table.number,
            "status": session.status,
            "assigned_waiter": session.assigned_waiter_id,
            "total_amount": str(total),
            "orders": OrderSerializer(
                orders,
                many=True,
            ).data,
        })


class CloseSessionSerializer(serializers.Serializer):

    payment_confirmed = serializers.BooleanField()

    def validate_payment_confirmed(self, value):

        if not value:
            raise serializers.ValidationError(
                "Payment must be confirmed first."
            )

        return value


class SessionCloseView(APIView):

    permission_classes = [IsWaiter]

    def patch(self, request, session_id):

        serializer = CloseSessionSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        session = close_table_session(
            waiter=request.user,
            session_id=session_id,
        )

        return Response({
            "session_id": session.pk,
            "status": session.status,
            "closed_at": session.closed_at,
            "closed_by": session.closed_by_id,
        })