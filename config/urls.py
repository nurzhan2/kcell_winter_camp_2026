from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from core.views import SubscriberViewSet, TicketViewSet, ticket_list

router = DefaultRouter()
router.register("subscribers", SubscriberViewSet)
router.register("tickets", TicketViewSet)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
    path("api/", include(router.urls)),
    path("editor/", TemplateView.as_view(template_name="editor/index.html"), name="editor"),
    path("m/", TemplateView.as_view(template_name="mobile/index.html"), name="mobile"),
    path("dashboard/", ticket_list, name="dashboard"),
    path("", TemplateView.as_view(template_name="core/landing.html"), name="landing"),
]
