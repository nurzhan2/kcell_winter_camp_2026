from django.db import transaction
from django.db.models import Count, F
from django.shortcuts import render
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.models import Subscriber, Ticket
from core.serializers import SubscriberSerializer, TicketSerializer, TopUpSerializer


class SubscriberViewSet(viewsets.ModelViewSet):
    queryset = Subscriber.objects.all().order_by("id")
    serializer_class = SubscriberSerializer
    filterset_fields = ["phone"]

    @action(detail=True, methods=["post"])
    def topup(self, request, pk=None):
        sub = self.get_object()
        data = TopUpSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        # F() чтобы два одновременных пополнения не затёрли друг друга
        with transaction.atomic():
            Subscriber.objects.filter(pk=sub.pk).update(balance=F("balance") + data.validated_data["amount"])
        sub.refresh_from_db()
        return Response(SubscriberSerializer(sub).data)


class TicketViewSet(viewsets.ModelViewSet):
    queryset = Ticket.objects.select_related("subscriber")
    serializer_class = TicketSerializer
    filterset_fields = ["status", "subscriber"]

    @action(detail=False)
    def stats(self, request):
        rows = Ticket.objects.values("status").annotate(n=Count("id")).order_by()
        return Response({r["status"]: r["n"] for r in rows})


def ticket_list(request):
    tickets = Ticket.objects.select_related("subscriber")[:100]
    return render(request, "core/tickets.html", {"tickets": tickets})
