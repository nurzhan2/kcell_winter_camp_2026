import logging

import anthropic
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema, inline_serializer
from rest_framework import permissions, serializers, status
from rest_framework.decorators import api_view, parser_classes, permission_classes, throttle_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from core.models import Product
from core.serializers import DraftPreviewSerializer, ErrorsSerializer
from core.services import ai
from core.services import lint as qa

log = logging.getLogger("smart")
MAX_IMAGE = 5 * 2**20  # лимит Anthropic на картинку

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


class AIRateThrottle(UserRateThrottle):
    """Каждый вызов generate тратит платные токены: лимит на пользователя, DEFAULT_THROTTLE_RATES["ai"]."""
    scope = "ai"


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


@extend_schema(summary="Статус ИИ-генерации", description="enabled=false, если не задан PRICETAGS_AI_KEY: кнопку в редакторе прячем.",
               responses={200: inline_serializer("AIStatus", {
                   "enabled": serializers.BooleanField(), "model": serializers.CharField(allow_null=True),
                   "max_iterations": serializers.IntegerField()})})
@api_view(["GET"])
def ai_status(request):
    return Response(ai.status())


@extend_schema(
    summary="Сгенерировать шаблон ИИ",
    description="Текст и/или фото образца (PNG/JPEG/WEBP/PDF) -> шаблон. Модель проверяет себя: validate + lint, "
                "найденные проблемы уходят ей обратно на исправление (до 3 итераций), остаток дочинивает autofix. "
                "В БД ничего не пишется: шаблон открывается в редакторе как черновик. 503, если ИИ выключен. "
                "Нужен вход; лимит AI_RATE (по умолчанию 20/hour) на пользователя, сверх него 429.",
    request={"application/json": inline_serializer("GenerateJson", {"prompt": serializers.CharField()}),
             "multipart/form-data": inline_serializer("GenerateForm", {
                 "prompt": serializers.CharField(required=False), "image": serializers.FileField(required=False)})},
    examples=[OpenApiExample("распродажа", request_only=True, value={
        "prompt": "красный ценник распродажи 60x40 мм со старой зачёркнутой ценой, новой ценой и QR, "
                  "текст на казахском и русском"})],
    responses={200: inline_serializer("GenerateResult", {
        "template": serializers.JSONField(), "lint": LINT, "iterations": serializers.IntegerField(),
        "log": serializers.ListField(child=serializers.CharField()),
        "steps": serializers.ListField(child=serializers.DictField())}),
        400: ERRORS, 403: OpenApiResponse(description="нужен вход"),
        422: ERRORS, 429: OpenApiResponse(ErrorsSerializer, "лимит генераций, см. Retry-After"),
        502: ERRORS, 503: ERRORS})
@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
@throttle_classes([AIRateThrottle])
@parser_classes([JSONParser, MultiPartParser, FormParser])
def generate(request):
    if not ai.enabled():
        return Response({"errors": ["ИИ-генерация выключена: на сервере не задан PRICETAGS_AI_KEY"]},
                        status.HTTP_503_SERVICE_UNAVAILABLE)
    prompt = (request.data.get("prompt") or "").strip()
    image = request.FILES.get("image")
    if image and image.size > MAX_IMAGE:
        raise ValidationError({"errors": [f"фото больше {MAX_IMAGE // 2**20} МБ"]})
    try:
        result = ai.generate_template(prompt or None, image.read() if image else None)
    except ValueError as e:
        raise ValidationError({"errors": [str(e)]})
    except ai.AIError as e:
        return Response({"errors": [str(e)]}, status.HTTP_422_UNPROCESSABLE_ENTITY)
    except anthropic.APIError as e:
        log.warning("anthropic: %s", e)
        return Response({"errors": [f"сервис ИИ недоступен: {e.__class__.__name__}"]}, status.HTTP_502_BAD_GATEWAY)
    return Response(result)
