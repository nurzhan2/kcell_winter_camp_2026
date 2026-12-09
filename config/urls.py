from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from core.views import SubscriberViewSet, TicketViewSet, ticket_list

router = DefaultRouter()
router.register("subscribers", SubscriberViewSet)
router.register("tickets", TicketViewSet)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include(router.urls)),
    path("", ticket_list),
]
