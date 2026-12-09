import uuid

from django.db import models


class Product(models.Model):
    id = models.SlugField(max_length=100, primary_key=True)
    name = models.CharField(max_length=255)
    currency = models.CharField(max_length=3, default="KZT")
    qr_data = models.CharField(max_length=500, blank=True, db_index=True)
    data = models.JSONField(default=dict)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @classmethod
    def from_dict(cls, d):
        obj, _ = cls.objects.update_or_create(
            id=d["id"],
            defaults={"name": d.get("name", ""), "currency": d.get("currency", "KZT"),
                      "qr_data": d.get("qr_data", ""), "data": d},
        )
        return obj


class Template(models.Model):
    slug = models.SlugField(max_length=100, unique=True)
    name = models.CharField(max_length=255)
    version = models.PositiveIntegerField(default=1)
    data = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def as_dict(self):
        # data всегда отдаём с актуальными slug/name/version
        return {**self.data, "slug": self.slug, "name": self.name, "version": self.version}


class PrintJob(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued"
        RUNNING = "running"
        DONE = "done"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    template = models.ForeignKey(Template, null=True, on_delete=models.SET_NULL, related_name="jobs")
    template_version = models.PositiveIntegerField()
    request = models.JSONField()
    status = models.CharField(max_length=10, choices=Status, default=Status.QUEUED, db_index=True)
    pages = models.PositiveIntegerField(null=True)
    tags = models.PositiveIntegerField(default=0)
    duration_ms = models.PositiveIntegerField(null=True)
    file = models.FileField(upload_to="jobs/", blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
