from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from core import views

router = DefaultRouter()
router.register("products", views.ProductViewSet)
router.register("templates", views.TemplateViewSet)
router.register("print-jobs", views.PrintJobViewSet)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz", views.healthz, name="healthz"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
    path("api/print/", views.print_pdf, name="print"),
    path("api/print/preview/", views.print_preview, name="print-preview"),
    path("api/", include(router.urls)),
    path("editor/", TemplateView.as_view(template_name="editor/index.html"), name="editor"),
    path("m/sw.js", views.service_worker, name="sw"),
    path("m/", TemplateView.as_view(template_name="mobile/index.html"), name="mobile"),
    path("", TemplateView.as_view(template_name="core/landing.html"), name="landing"),
]
