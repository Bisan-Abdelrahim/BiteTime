from rest_framework import serializers


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class RefreshTokenSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class TokenPairSerializer(RefreshTokenSerializer):
    access = serializers.CharField()


class LogoutResultSerializer(serializers.Serializer):
    detail = serializers.CharField()
