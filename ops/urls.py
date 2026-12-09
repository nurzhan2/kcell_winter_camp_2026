from django.urls import path

from ops import metrics, views

urlpatterns = [
    path("metrics", metrics.metrics, name="metrics"),
    path("stats/", views.stats_page, name="stats"),
    path("api/templates/<slug:slug>/versions/", views.versions, name="template-versions"),
    path("api/templates/<slug:slug>/versions/<int:n>/diff/", views.diff, name="template-version-diff"),
    path("api/templates/<slug:slug>/versions/<int:n>/restore/", views.restore, name="template-version-restore"),
]
