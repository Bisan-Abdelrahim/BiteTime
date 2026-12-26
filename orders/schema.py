"""OpenAPI shapes for stored modification JSON and cross-field validation."""

from rest_framework import serializers

from .serializers import (
    OrderItemCreateSerializer,
    OrderModificationCreateSerializer,
    OrderModificationSerializer,
)


class AddedItemSerializer(OrderItemCreateSerializer):
    unit_price_at_time = serializers.CharField(help_text="Snapshot price as a decimal string.")


class StoredChangesSerializer(OrderModificationCreateSerializer):
    add_items = AddedItemSerializer(many=True)


class ModificationResultSerializer(OrderModificationSerializer):
    changes = StoredChangesSerializer(read_only=True)


def order_constraints(result, **kwargs):
    """Expose validation rules that cannot be inferred from individual DRF fields."""
    schemas = result.get("components", {}).get("schemas", {})
    if "OrderCreateRequest" in schemas:
        schemas["OrderCreateRequest"]["properties"]["items"]["minItems"] = 1
    if "OrderItemUpdateRequest" in schemas:
        schemas["OrderItemUpdateRequest"]["anyOf"] = [
            {"required": [field]} for field in ("quantity", "special_instructions")
        ]
    modification = "OrderModificationCreateRequest"
    if modification in schemas:
        schemas[modification]["anyOf"] = [
            {"required": [field], "properties": {field: {"type": "array", "minItems": 1, "items": {}}}}
            for field in ("add_items", "update_items", "remove_item_ids")
        ]
        # All three arrays are individually optional, but the body itself is mandatory.
        for path in result["paths"].values():
            body = path.get("post", {}).get("requestBody", {})
            media = body.get("content", {}).get("application/json", {})
            if media.get("schema", {}).get("$ref") == f"#/components/schemas/{modification}":
                body["required"] = True
    return result
