from rest_framework import serializers

from .models import Table
from .models import WaiterCall

class TableListSerializer(serializers.ModelSerializer):

    has_active_session = serializers.BooleanField(
        read_only=True
    )

    class Meta:
        model = Table
        fields = [
            "id",
            "number",
            "capacity",
            "has_active_session",
        ]


class TableSelectionSerializer(serializers.Serializer):
    table_id = serializers.IntegerField(min_value=1)
    join_code = serializers.CharField(
        required=False, write_only=True, allow_blank=True, trim_whitespace=False,
        style={"input_type": "password"},
    )


class WaiterCallSerializer(serializers.ModelSerializer):

    table_number = serializers.IntegerField(
        source="table_session.table.number",
        read_only=True,
    )

    class Meta:
        model = WaiterCall
        fields = (
            "id",
            "table_session",
            "table_number",
            "requested_by",
            "status",
            "created_at",
            "resolved_at",
        )

        read_only_fields = fields
