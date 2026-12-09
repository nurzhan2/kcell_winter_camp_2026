from django.db.models.signals import post_save
from django.dispatch import receiver

from core.models import Template
from ops.models import TemplateVersion


def snapshot(t):
    last = t.versions.order_by("-n").values_list("n", flat=True).first()
    if last is None or t.version > last:
        TemplateVersion.objects.create(template=t, n=t.version, data=t.as_dict())


@receiver(post_save, sender=Template)
def on_template_save(sender, instance, raw=False, **kw):
    if not raw:
        snapshot(instance)
