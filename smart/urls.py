from django.urls import path, re_path

from smart import views

urlpatterns = [
    path("templates/lint/", views.lint, name="template-lint"),
    path("templates/autofix/", views.autofix, name="template-autofix"),
    path("templates/generate/", views.generate, name="template-generate"),
    re_path(r"^ai/status/?$", views.ai_status, name="ai-status"),
]
