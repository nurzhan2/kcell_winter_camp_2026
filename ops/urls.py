from django.urls import path

from ops import views

urlpatterns = [
    path("api/templates/<slug:slug>/versions/", views.versions, name="template-versions"),
    path("api/templates/<slug:slug>/versions/<int:n>/diff/", views.diff, name="template-version-diff"),
    path("api/templates/<slug:slug>/versions/<int:n>/restore/", views.restore, name="template-version-restore"),
]
