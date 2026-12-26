from rest_framework import serializers


class ShiftResultSerializer(serializers.Serializer):
    message = serializers.CharField()
    shift_id = serializers.IntegerField()


class StartedShiftSerializer(ShiftResultSerializer):
    started_at = serializers.DateTimeField()


class EndedShiftSerializer(ShiftResultSerializer):
    ended_at = serializers.DateTimeField()
