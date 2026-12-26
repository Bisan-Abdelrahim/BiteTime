"""Response shapes assembled by the table and session views."""

from rest_framework import serializers

from orders.serializers import OrderSerializer
from .models import TableSession


class AssignedWaiterSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class TableSelectionResultSerializer(serializers.Serializer):
    message = serializers.CharField()
    table_id = serializers.IntegerField()
    table_number = serializers.IntegerField()
    session_id = serializers.IntegerField()
    join_code = serializers.CharField(min_length=10, max_length=10)
    waiter = AssignedWaiterSerializer()
    is_new_session = serializers.BooleanField()


class SessionSummarySerializer(serializers.Serializer):
    session_id = serializers.IntegerField()
    table_number = serializers.IntegerField()
    status = serializers.ChoiceField(choices=TableSession.Status.choices)
    assigned_waiter = serializers.IntegerField(allow_null=True)
    total_amount = serializers.CharField(help_text="Decimal total excluding cancelled orders.")
    orders = OrderSerializer(many=True)


class ClosedSessionSerializer(serializers.Serializer):
    session_id = serializers.IntegerField()
    status = serializers.ChoiceField(choices=[TableSession.Status.CLOSED])
    closed_at = serializers.DateTimeField(allow_null=True)
    closed_by = serializers.IntegerField(allow_null=True)
