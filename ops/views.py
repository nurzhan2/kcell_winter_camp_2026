from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema, inline_serializer
from rest_framework import permissions, serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.models import Template
from core.serializers import TemplateSerializer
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
