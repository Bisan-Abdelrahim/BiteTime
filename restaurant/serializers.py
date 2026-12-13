from rest_framework import serializers

from .models import Table


class TableListSerializer(serializers.ModelSerializer):

    has_active_session = serializers.BooleanField(
        read_only=True
    )

class TableSelectionSerializer(serializers.Serializer):
    table_id = serializers.IntegerField(min_value=1)

    class Meta:
        model = Table
        fields = [
            "id",
            "number",
            "capacity",
            "has_active_session",
        ]