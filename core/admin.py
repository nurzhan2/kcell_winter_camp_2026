from django.contrib import admin

from core.models import Subscriber, Ticket


@admin.register(Subscriber)
class SubscriberAdmin(admin.ModelAdmin):
    list_display = ["phone", "name", "balance"]
    search_fields = ["phone", "name"]


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ["id", "subscriber", "title", "status", "created_at"]
    list_filter = ["status"]
