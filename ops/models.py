from django.db import models

from core.models import Template


class TemplateVersion(models.Model):
    template = models.ForeignKey(Template, on_delete=models.CASCADE, related_name="versions")
    n = models.PositiveIntegerField()
    data = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-n"]
        constraints = [models.UniqueConstraint(fields=["template", "n"], name="uniq_template_version")]

    def __str__(self):
        return f"{self.template.slug} v{self.n}"
