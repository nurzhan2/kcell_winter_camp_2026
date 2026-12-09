from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.models import Product
from core.serializers import DraftPreviewSerializer, ErrorsSerializer
from core.services import lint as qa

ERRORS = OpenApiResponse(ErrorsSerializer, "шаблон не прошёл валидацию: {\"errors\": [...]}")
ISSUES = inline_serializer("LintIssue", many=True, fields={
    "level": serializers.ChoiceField(["error", "warning", "info"]),
    "code": serializers.CharField(),
    "element_id": serializers.CharField(allow_null=True),
    "message": serializers.CharField(),
    "fix": serializers.DictField(allow_null=True),
})
LINT = inline_serializer("LintResult", {
    "score": serializers.IntegerField(), "grade": serializers.CharField(), "issues": ISSUES,
})
SALE_RED = OpenApiExample("красный ценник с маленьким QR", request_only=True, value={"template": {
    "slug": "sale-red", "name": "Распродажа", "width_mm": 60, "height_mm": 40, "background": "#e0245e",
    "elements": [
        {"id": "price", "type": "text", "x": 3, "y": 25, "w": 38, "h": 11,
         "template": "{price_with_tariff|money} {currency|symbol}", "font_size": 16, "weight": 800,
         "color": "#ffffff", "fit": "shrink"},
        {"id": "qr-bg", "type": "rect", "x": 43, "y": 19, "w": 15, "h": 15, "fill": "#ffffff"},
        {"id": "qr", "type": "qr", "x": 44, "y": 20, "w": 13, "h": 13, "bind": "qr_data"},
    ]}})


def _template_and_product(request):
    ser = DraftPreviewSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    pid = ser.validated_data.get("product")
    product = get_object_or_404(Product, pk=pid).data if pid else None
    return ser.validated_template(), product


@extend_schema(summary="Проверка качества ценника",
               description="Печатные правила поверх валидации: размер и тихая зона QR, кегль цены и текста, "
                           "контраст WCAG, наложения, поля реза, текст на казахском, переполнение. "
                           "Без product текст меряется по самому длинному товару каталога.",
               request=DraftPreviewSerializer, examples=[SALE_RED], responses={200: LINT, 400: ERRORS})
@api_view(["POST"])
def lint(request):
    tpl, product = _template_and_product(request)
    return Response(qa.lint_template(tpl, product))


@extend_schema(summary="Автоисправление ценника",
               description="Применяет все fix из lint (до 3 проходов: правка может открыть новую проблему) "
                           "и возвращает исправленный шаблон и новую оценку. В БД ничего не пишется.",
               request=DraftPreviewSerializer, examples=[SALE_RED],
               responses={200: inline_serializer("AutofixResult", {
                   "template": serializers.JSONField(), "lint": LINT, "before": LINT}), 400: ERRORS})
@api_view(["POST"])
def autofix(request):
    tpl, product = _template_and_product(request)
    fixed, result = qa.autofix(tpl, product)
    return Response({"template": fixed, "lint": result, "before": qa.lint_template(tpl, product)})
