from django.core.validators import validate_slug
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.extensions import OpenApiSerializerExtension
from rest_framework import serializers

from core.models import PrintJob, Product, Template
from core.services import render, validation


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ["id", "name", "currency", "qr_data", "data"]


class TemplateSerializer(serializers.Serializer):
    """Тело запроса и ответа = JSON шаблона как есть (см. CONTRACT.md, раздел 1)."""

    def to_representation(self, t):
        return {**t.as_dict(), "updated_at": t.updated_at}

    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError({"errors": ["ожидается JSON-объект шаблона"]})
        data = {k: v for k, v in data.items() if k not in ("version", "updated_at")}
        errors = []
        try:
            validate_slug(data.get("slug") or "")
        except DjangoValidationError:
            errors.append("slug: обязателен, только латиница, цифры, - и _")
        errors += validation.validate_template(data)
        if errors:
            raise serializers.ValidationError({"errors": errors})
        return data

    def create(self, data):
        return Template.objects.create(slug=data["slug"], name=data.get("name") or data["slug"], data=data)

    def update(self, t, data):
        if data != t.data:
            t.data, t.name, t.version = data, data.get("name") or t.slug, t.version + 1
            t.save()
        return t


ELEMENT_SCHEMA = {
    "type": "object",
    "required": ["id", "type", "x", "y", "w", "h"],
    "properties": {
        "id": {"type": "string"},
        "type": {"type": "string", "enum": ["text", "rect", "circle", "qr", "image", "line"]},
        "x": {"type": "number", "description": "мм от левого края ценника"},
        "y": {"type": "number", "description": "мм от верхнего края"},
        "w": {"type": "number"}, "h": {"type": "number"},
        "bind": {"type": "string", "description": "путь в товаре: installment.months"},
        "template": {"type": "string", "description": "{price_with_tariff|money} {currency|symbol}"},
        "font_size": {"type": "number", "description": "pt"},
        "weight": {"type": "integer"},
        "align": {"type": "string", "enum": ["left", "center", "right"]},
        "valign": {"type": "string", "enum": ["top", "middle", "bottom"]},
        "color": {"type": "string"}, "fill": {"type": "string"},
        "fit": {"type": "string", "enum": ["shrink"]},
        "src": {"type": "string"}, "radius_mm": {"type": "number"},
    },
    "additionalProperties": True,
}

TEMPLATE_SCHEMA = {
    "type": "object",
    "description": "JSON шаблона ценника. Размеры в мм (число) или строкой: \"85mm\", \"8.5cm\".",
    "required": ["slug", "name", "width_mm", "height_mm", "elements"],
    "properties": {
        "slug": {"type": "string", "pattern": "^[-a-zA-Z0-9_]+$"},
        "name": {"type": "string"},
        "version": {"type": "integer", "readOnly": True, "description": "растёт на 1 при каждом изменении"},
        "width_mm": {"oneOf": [{"type": "number"}, {"type": "string"}]},
        "height_mm": {"oneOf": [{"type": "number"}, {"type": "string"}]},
        "background": {"type": "string"},
        "border": {"type": "object", "additionalProperties": True},
        "elements": {"type": "array", "items": ELEMENT_SCHEMA},
        "updated_at": {"type": "string", "format": "date-time", "readOnly": True},
    },
    "additionalProperties": True,
}


class TemplateSerializerSchema(OpenApiSerializerExtension):
    target_class = "core.serializers.TemplateSerializer"

    def map_serializer(self, auto_schema, direction):
        return TEMPLATE_SCHEMA


class ErrorsSerializer(serializers.Serializer):
    errors = serializers.ListField(child=serializers.CharField())


class PrintItemSerializer(serializers.Serializer):
    product = serializers.CharField()
    copies = serializers.IntegerField(min_value=1, max_value=100000, default=1)


class PrintSerializer(serializers.Serializer):
    template = serializers.SlugField()
    items = PrintItemSerializer(many=True, allow_empty=False)
    page = serializers.ChoiceField(list(render.PAGES), default="A4")
    margin_mm = serializers.FloatField(min_value=0, max_value=50, default=8)
    gap_mm = serializers.FloatField(min_value=0, max_value=50, default=2)
    cut_marks = serializers.BooleanField(default=True)


class PrintJobSerializer(serializers.ModelSerializer):
    template = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = PrintJob
        fields = ["id", "status", "template", "template_version", "pages", "tags", "duration_ms",
                  "download_url", "error", "created_at"]

    def get_download_url(self, job) -> str | None:
        if job.status != PrintJob.Status.DONE:
            return None
        url = f"/api/print-jobs/{job.id}/download/"
        req = self.context.get("request")
        return req.build_absolute_uri(url) if req else url
