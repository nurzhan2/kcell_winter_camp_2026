from rest_framework import serializers

from core.models import Subscriber, Ticket


class SubscriberSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subscriber
        fields = ["id", "phone", "name", "balance", "created_at"]
        read_only_fields = ["balance"]


class TopUpSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=1)


class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ["id", "subscriber", "title", "status", "created_at"]
