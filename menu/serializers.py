
from rest_framework import serializers

from common.validators import validate_image_size

from .models import Category, Allergen, MenuItem


class CategorySerializer(serializers.ModelSerializer):

    class Meta:
        model = Category
        fields = ("id", "name", "description")


class AllergenSerializer(serializers.ModelSerializer):

    class Meta:
        model = Allergen
        fields = ("id", "name")


class MenuItemSerializer(serializers.ModelSerializer):

    category = CategorySerializer(read_only=True)

    allergens = AllergenSerializer(
        many=True,
        read_only=True,
    )

    class Meta:
        model = MenuItem

        fields = (
            "id",
            "name",
            "description",
            "category",
            "price",
            "estimated_prep_minutes",
            "is_available",
            "allergens",
            "thumbnail",
        )

        read_only_fields = fields


class MenuThumbnailSerializer(serializers.ModelSerializer):

    thumbnail = serializers.ImageField(
        required=True,
        validators=[validate_image_size],
    )

    class Meta:
        model = MenuItem
        fields = ("thumbnail",)
