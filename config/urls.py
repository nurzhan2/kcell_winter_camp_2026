from django.contrib import admin
from django.urls import path
from django.views.generic import TemplateView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
    path("editor/", TemplateView.as_view(template_name="editor/index.html"), name="editor"),
    path("m/", TemplateView.as_view(template_name="mobile/index.html"), name="mobile"),
    path("", TemplateView.as_view(template_name="core/landing.html"), name="landing"),
]
