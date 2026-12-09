"""Цифры для /metrics и /stats: всё из PrintJob, без отдельного хранилища."""
import importlib.util
import logging
import math
from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Sum
from django.db.models.functions import TruncHour
from django.utils import timezone

from core.models import PrintJob

log = logging.getLogger("core")
DONE = PrintJob.Status.DONE
QUANTILES = (0.5, 0.95)


def percentile(values, q):
    """Ближайший ранг по отсортированному списку; None для пустого."""
    if not values:
        return None
    return values[max(0, math.ceil(q * len(values)) - 1)]


def tags_printed(since=None):
    qs = PrintJob.objects.filter(status=DONE)
    if since:
        qs = qs.filter(created_at__gte=since)
    return qs.aggregate(n=Sum("tags"))["n"] or 0


def jobs_by_status():
    counts = dict(PrintJob.objects.values_list("status").annotate(n=Count("id")).order_by())
    return {s: counts.get(s, 0) for s in PrintJob.Status.values}


def render_seconds(last=1000):
    """Квантили по последним заданиям, сумма и число по всем."""
    qs = PrintJob.objects.filter(status=DONE, duration_ms__isnull=False)
    agg = qs.aggregate(total=Sum("duration_ms"), n=Count("id"))
    ms = sorted(qs.order_by("-created_at").values_list("duration_ms", flat=True)[:last])
    return {
        "quantiles": {q: (v / 1000 if (v := percentile(ms, q)) is not None else None) for q in QUANTILES},
        "sum": (agg["total"] or 0) / 1000,
        "count": agg["n"],
    }


def queue_depth():
    """Длина очереди celery в Redis; None, если Redis не настроен или недоступен."""
    if not settings.REDIS_URL:
        return None
    import redis

    try:
        return redis.Redis.from_url(settings.REDIS_URL, socket_timeout=1, socket_connect_timeout=1).llen("celery")
    except redis.RedisError:
        log.warning("stats: redis недоступен")
        return None


def stale():
    """Устаревшие ценники (core.pricing от api); None, пока его нет в сборке."""
    if importlib.util.find_spec("core.pricing") is None:
        return None
    from core import pricing

    rows = pricing.stale()
    return {"products": len(rows), "tags": sum(r.get("copies", 0) for r in rows)}


def tags_by_hour(hours=24):
    now = timezone.localtime()
    start = (now - timedelta(hours=hours - 1)).replace(minute=0, second=0, microsecond=0)
    got = dict(PrintJob.objects.filter(status=DONE, created_at__gte=start)
               .annotate(h=TruncHour("created_at")).values_list("h").annotate(n=Sum("tags")).order_by())
    got = {timezone.localtime(h).replace(tzinfo=None): n for h, n in got.items()}
    slots = [start + timedelta(hours=i) for i in range(hours)]
    return [(h, got.get(h.replace(tzinfo=None), 0)) for h in slots]


def top_templates(limit=5):
    return list(PrintJob.objects.filter(status=DONE, template__isnull=False)
                .values("template__slug", "template__name")
                .annotate(tags=Sum("tags"), jobs=Count("id")).order_by("-tags")[:limit])
