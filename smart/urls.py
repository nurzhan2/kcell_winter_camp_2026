from django.urls import path

from smart import views

urlpatterns = [
    path("templates/lint/", views.lint, name="template-lint"),
    path("templates/autofix/", views.autofix, name="template-autofix"),
]
