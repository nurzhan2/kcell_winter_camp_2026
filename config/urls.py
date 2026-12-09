import os

from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path, re_path
from django.views.static import serve
from django.views.decorators.csrf import ensure_csrf_cookie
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
    path("api/landing-stats/", views.landing_stats, name="landing-stats"),
    path("api/print/preview/", views.print_preview, name="print-preview"),
    path("api/", include("smart.urls")),  # раньше router: иначе /api/templates/lint/ = шаблон со slug lint
    path("", include("ops.urls")),
    path("api/", include(router.urls)),
    path("login/", auth_views.LoginView.as_view(template_name="core/login.html", redirect_authenticated_user=True),
         name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    # csrftoken в cookie нужен fetch-запросам залогиненного пользователя
    path("editor/", ensure_csrf_cookie(TemplateView.as_view(template_name="editor/index.html")), name="editor"),
    path("m/sw.js", views.service_worker, name="sw"),
    path("m/", ensure_csrf_cookie(TemplateView.as_view(template_name="mobile/index.html")), name="mobile"),
    path("", TemplateView.as_view(template_name="core/landing.html"), name="landing"),
]

# gunicorn сам статику не отдаёт; для демо в compose хватит django serve (без лишних зависимостей)
if os.getenv("SERVE_STATIC") == "1":
    urlpatterns.insert(0, re_path(r"^static/(?P<path>.*)$", serve, {"document_root": settings.STATIC_ROOT}))
    # тот же sw.js, но с заголовком Service-Worker-Allowed (под gunicorn; runserver отдаёт /static/ сам)
    urlpatterns.insert(0, path("static/mobile/sw.js", views.service_worker))
