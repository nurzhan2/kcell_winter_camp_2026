from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema, inline_serializer
from rest_framework import permissions, serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.models import Template
from core.serializers import TemplateSerializer
from ops import stats
from ops.diff import diff_templates
from ops.models import TemplateVersion
from ops.serializers import VersionSerializer

DIFF = inline_serializer("TemplateDiff", {
    "from": serializers.IntegerField(), "to": serializers.IntegerField(),
    "props": serializers.DictField(), "added": serializers.ListField(), "removed": serializers.ListField(),
    "changed": serializers.ListField(),
})


def version_or_404(slug, n):
    return get_object_or_404(TemplateVersion.objects.select_related("template"), template__slug=slug, n=n)


@extend_schema(summary="История версий шаблона", description="Снапшот пишется при каждом росте version.",
               responses={200: VersionSerializer(many=True)})
@api_view(["GET"])
def versions(request, slug):
    t = get_object_or_404(Template, slug=slug)
    return Response(VersionSerializer(t.versions.all(), many=True).data)


@extend_schema(summary="Diff двух версий",
               description="Элементы сравниваются по id: added / removed / changed {поле: [было, стало]}, "
                           "props: свойства шаблона (размер, фон, рамка). По умолчанию to = текущая версия.",
               parameters=[OpenApiParameter("to", int)],
               responses={200: DIFF, 404: OpenApiResponse(description="версия не найдена")})
@api_view(["GET"])
def diff(request, slug, n):
    old = version_or_404(slug, n)
    to = request.query_params.get("to") or old.template.version
    if not str(to).isdigit():
        raise ValidationError({"errors": ["to: номер версии"]})
    new = version_or_404(slug, int(to))
    return Response({"from": old.n, "to": new.n, **diff_templates(old.data, new.data)})


@extend_schema(summary="Восстановить версию",
               description="Содержимое версии n становится новой версией шаблона (история не переписывается). Нужен вход.",
               request=None, responses={200: TemplateSerializer, 403: OpenApiResponse(description="нужен вход")})
@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def restore(request, slug, n):
    with transaction.atomic():
        t = get_object_or_404(Template.objects.select_for_update(), slug=slug)
        v = version_or_404(slug, n)
        data = {k: val for k, val in v.data.items() if k not in ("version", "updated_at")}
        if data != t.data:
            t.data, t.name, t.version = data, data.get("name") or t.slug, t.version + 1
            t.save()
    return Response(TemplateSerializer(t).data)


def chart(hours, w=720, h=200, pad=24):
    """Столбики ценников по часам для SVG: координаты считаем здесь, в шаблоне только рисуем."""
    peak = max((n for _, n in hours), default=0)
    top = peak or 1
    step = (w - pad) / len(hours)
    bars = []
    for i, (hour, n) in enumerate(hours):
        bh = (h - pad) * n / top
        bars.append({"x": round(pad + i * step + 2, 1), "y": round(h - pad - bh, 1), "w": round(step - 4, 1),
                     "h": round(bh, 1), "n": n, "label": hour.strftime("%H:00"), "tick": i % 3 == 0,
                     "cx": round(pad + i * step + step / 2, 1)})
    return {"w": w, "h": h, "base": h - pad, "max": peak, "bars": bars}


def plural(n, one, few, many):
    if n % 10 == 1 and n % 100 != 11:
        return one
    return few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many


def ms(v):
    return None if v is None else round(v * 1000)


def stats_page(request):
    midnight = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    r = stats.render_seconds()
    top = stats.top_templates()
    best = max((t["tags"] for t in top), default=0) or 1
    for t in top:
        t["pct"] = round(100 * t["tags"] / best)
    hours = stats.tags_by_hour()
    return render(request, "ops/stats.html", {
        "total": stats.tags_printed(),
        "today": stats.tags_printed(since=midnight),
        "jobs": stats.jobs_by_status(),
        "p50": ms(r["quantiles"][0.5]), "p95": ms(r["quantiles"][0.95]), "renders": r["count"],
        "queue": stats.queue_depth(), "redis": bool(settings.REDIS_URL),
        "stale": (st := stats.stale()),
        "stale_word": plural(st["products"], "товар", "товара", "товаров") if st else "",
        "chart": chart(hours), "day_total": sum(n for _, n in hours),
        "top": top,
    })
