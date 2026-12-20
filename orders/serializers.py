from rest_framework import serializers

from .models import Order, OrderItem


class OrderItemCreateSerializer(serializers.Serializer):
    menu_item_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    quantity = serializers.IntegerField(min_value=1, max_value=2**31 - 1, default=1)
    special_instructions = serializers.CharField(allow_blank=True, default="")


class OrderCreateSerializer(serializers.Serializer):
    table_session_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    items = OrderItemCreateSerializer(many=True, allow_empty=False)


class OrderItemSerializer(serializers.ModelSerializer):
    menu_item_name = serializers.CharField(source="menu_item.name", read_only=True)
    subtotal = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = (
            "id", "menu_item", "menu_item_name", "quantity",
            "unit_price_at_time", "special_instructions", "subtotal",
        )
        read_only_fields = fields


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = (
            "id", "customer", "table_session", "table_number", "status",
            "placed_at", "prep_started_at", "estimated_ready_at", "completed_at",
            "items",
        )
        read_only_fields = fields
