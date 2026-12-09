import json
import math
import logging
import time

from django.conf import settings
from django.contrib.staticfiles import finders
from django.db import connection, transaction
from django.db.models import Sum
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (OpenApiExample, OpenApiParameter, OpenApiResponse, extend_schema,
                                   extend_schema_view, inline_serializer)
from rest_framework import filters, mixins, permissions, serializers, status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.exceptions import NotFound, Throttled, ValidationError
from rest_framework.parsers import BaseParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_handler

from core import pricing, sync
from core.models import PrintJob, Product, Template
from core.serializers import DraftPreviewSerializer, ErrorsSerializer, ReprintSerializer, StaleSerializer, PrintJobSerializer, PrintSerializer, ProductSerializer, TemplateSerializer
from core.services import pdf, render
from core.tasks import build_document, load_items, render_print_job

log = logging.getLogger("core")

TPL_EXAMPLE = OpenApiExample("mini-qr", value={
    "slug": "mini-qr", "name": "Мини: название + QR", "width_mm": 25, "height_mm": 28,
    "border": {"color": "#b5b5b5", "style": "dashed", "radius_mm": 2},
    "elements": [
        {"id": "title", "type": "text", "x": 1, "y": 1, "w": 23, "h": 6, "bind": "name",
         "font_size": 6, "align": "center", "fit": "shrink"},
        {"id": "qr", "type": "qr", "x": 4, "y": 9, "w": 17, "h": 17, "bind": "qr_data", "color": "#8b2fc9"},
    ],
}, request_only=True)
PRINT_EXAMPLE = OpenApiExample("4 ценника AirPods", value={
    "template": "full-installment", "items": [{"product": "apple-airpods-5-white", "copies": 4}],
    "page": "A4", "margin_mm": 8, "gap_mm": 2, "cut_marks": True,
}, request_only=True)
ERRORS = OpenApiResponse(ErrorsSerializer, "ошибки валидации: {\"errors\": [...]}")
NOT_FOUND = OpenApiResponse(description="шаблон или товар не найден")
TOO_LARGE = OpenApiResponse(ErrorsSerializer, "ценников больше лимита")
PRINT_ERRORS = {400: ERRORS, 404: NOT_FOUND, 413: TOO_LARGE}


def flatten(detail, prefix=""):
    if isinstance(detail, dict):
        return [e for k, v in detail.items()
                for e in flatten(v, prefix if k in ("errors", "non_field_errors") else f"{prefix}{k}: ")]
    if isinstance(detail, list):
        return [e for v in detail for e in flatten(v, prefix)]
    return [f"{prefix}{detail}"]


def exception_handler(exc, ctx):
    # все 400 в одном формате {"errors": [...]}
    resp = drf_handler(exc, ctx)
    if resp is not None and isinstance(exc, ValidationError):
        resp.data = {"errors": flatten(resp.data)}
    elif resp is not None and isinstance(exc, Throttled):
        wait = f", повторите через {math.ceil(exc.wait / 60)} мин" if exc.wait else ""
        resp.data = {"errors": [f"слишком много запросов{wait}"]}
    return resp


def html_response(html):
    return HttpResponse(html, content_type="text/html; charset=utf-8")


class CSVParser(BaseParser):
    media_type = "text/csv"

    def parse(self, stream, media_type=None, parser_context=None):
        return stream.read()  # bytes: кодировку определит sync.decode


def found(qs, msg, **kw):
    """get_object_or_404, но 404 в общем формате {"errors": [...]} и без имени модели."""
    obj = qs.filter(**kw).first()
    if obj is None:
        raise NotFound({"errors": [msg]})
    return obj


def product_or_first(pid):
    p = found(Product.objects, f"товар не найден: {pid}", pk=pid) if pid else Product.objects.first()
    if p is None:
        raise ValidationError({"errors": ["нет товаров, запустите manage.py seed"]})
    return p.data


@extend_schema_view(list=extend_schema(summary="Товары", description="Каталог из samples/products.json (manage.py seed). ?search= по названию."))
class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["name", "id"]

    @extend_schema(summary="Товар по QR", description="Для сканера в мобилке: qr_data из ценника -> товар.",
                   parameters=[OpenApiParameter("qr", str, required=True,
                                                examples=[OpenApiExample("AirPods", "https://activ.kz/shop/shorturl/pdf8dn/")])],
                   responses={200: ProductSerializer, 400: ERRORS, 404: NOT_FOUND})
    @action(detail=False)
    def lookup(self, request):
        qr = request.query_params.get("qr", "").strip()
        if not qr:
            raise ValidationError({"errors": ["параметр qr обязателен"]})
        # сканер может вернуть ссылку без завершающего слеша
        p = found(Product.objects, "товар с таким QR не найден", qr_data__in=[qr, qr.rstrip("/"), qr.rstrip("/") + "/"])
        st = pricing.stale(ids={p.pk})
        return Response({**ProductSerializer(p).data,
                         "stale": {"old": st[0]["old"], "new": st[0]["new"]} if st else None})

    @extend_schema(
        summary="Синхронизация с учётной системой",
        description="Выгрузка из 1С: JSON-массив товаров, CSV (text/csv) или файл в поле file (.csv/.json). "
                    "Upsert по id, пустые ячейки CSV не трогают поле, колонки через точку: installment.months. "
                    "CSV: ; или , кодировка UTF-8 или Windows-1251. При любой ошибке ничего не пишется. Нужен вход.",
        request={"application/json": {"type": "array", "items": {"type": "object"}},
                 "text/csv": {"type": "string"},
                 "multipart/form-data": inline_serializer("ProductSyncFile", {"file": serializers.FileField()})},
        examples=[OpenApiExample("JSON", request_only=True, media_type="application/json", value=[
            {"id": "apple-airpods-5-white", "price_with_tariff": 89990, "price_without_tariff": 89990}]),
                  OpenApiExample("CSV из 1С", request_only=True, media_type="text/csv", value=(
                      "id;name;price_with_tariff;price_without_tariff;installment.monthly_payment;installment.months\n"
                      "apple-airpods-5-white;Apple AirPods 5;89 990;89 990;7 499;12"))],
        responses={200: inline_serializer("ProductSyncResult", {
            "created": serializers.IntegerField(), "updated": serializers.IntegerField(),
            "unchanged": serializers.IntegerField(),
            "price_changed": serializers.ListField(child=serializers.DictField())}),
            400: ERRORS, 403: OpenApiResponse(description="нужен вход"), 413: TOO_LARGE})
    @action(detail=False, methods=["post"], parser_classes=[JSONParser, CSVParser, MultiPartParser],
            permission_classes=[permissions.IsAuthenticated])
    def sync(self, request):
        f = request.FILES.get("file")
        if f is not None:
            raw = f.read()
            rows = sync.parse_csv(sync.decode(raw)) if not f.name.lower().endswith(".json") else None
            if rows is None:
                try:
                    rows = json.loads(sync.decode(raw))
                except json.JSONDecodeError as e:
                    raise ValidationError({"errors": [f"{f.name}: не JSON ({e})"]})
        elif isinstance(request.data, bytes):
            rows = sync.parse_csv(sync.decode(request.data))
        else:
            rows = request.data
        if isinstance(rows, list) and len(rows) > settings.SYNC_LIMIT:
            return Response({"errors": [f"слишком много строк: {len(rows)}, лимит {settings.SYNC_LIMIT}"]},
                            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
        result, errors = sync.apply(rows)
        if errors:
            raise ValidationError({"errors": errors})
        log.info("products sync created=%s updated=%s price_changed=%s",
                 result["created"], result["updated"], len(result["price_changed"]))
        return Response(result)

    @extend_schema(summary="Устаревшие ценники",
                   description="Товары, у которых цена (с тарифом, без тарифа, рассрочка) изменилась после "
                               "последней печати: старая и новая цена, сколько ценников висит, когда напечатаны.",
                   responses={200: StaleSerializer(many=True)})
    @action(detail=False)
    def stale(self, request):
        return Response(StaleSerializer(pricing.stale(), many=True).data)

    @extend_schema(summary="Перепечатать все устаревшие",
                   description="Одно задание печати: каждый устаревший товар в том количестве, сколько висит.",
                   request=ReprintSerializer,
                   examples=[OpenApiExample("full-installment", {"template": "full-installment"}, request_only=True)],
                   responses={202: inline_serializer("ReprintQueued", {
                       "id": serializers.UUIDField(), "status": serializers.CharField(),
                       "products": serializers.IntegerField(), "tags": serializers.IntegerField()}),
                       400: ERRORS, 404: NOT_FOUND, 413: TOO_LARGE})
    @action(detail=False, methods=["post"], url_path="stale/reprint")
    def reprint(self, request):
        ser = ReprintSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        t = found(Template.objects, f"шаблон не найден: {ser.validated_data['template']}", slug=ser.validated_data["template"])
        items = [(r["_data"], r["copies"]) for r in pricing.stale()]
        if not items:
            raise ValidationError({"errors": ["устаревших ценников нет"]})
        tags = sum(c for _, c in items)
        if tags > settings.PRINT_JOB_LIMIT:
            return Response({"errors": [f"слишком много ценников: {tags}, лимит {settings.PRINT_JOB_LIMIT}"]},
                            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
        req = {"template": t.slug, "items": [{"product": d["id"], "copies": c} for d, c in items],
               "page": "A4", "margin_mm": 8, "gap_mm": 2, "cut_marks": True}
        job = queue_job(t, items, req)
        return Response({"id": str(job.id), "status": job.status, "products": len(items), "tags": tags},
                        status.HTTP_202_ACCEPTED, headers={"Location": f"/api/print-jobs/{job.id}/"})


@extend_schema_view(
    list=extend_schema(summary="Шаблоны ценников"),
    create=extend_schema(summary="Создать шаблон", examples=[TPL_EXAMPLE],
                         responses={201: TemplateSerializer, 400: ERRORS, 409: ERRORS}),
    retrieve=extend_schema(summary="Шаблон"),
    update=extend_schema(summary="Заменить шаблон (version += 1)", examples=[TPL_EXAMPLE],
                         responses={200: TemplateSerializer, 400: ERRORS}),
    partial_update=extend_schema(summary="Изменить часть шаблона (version += 1)",
                                 examples=[OpenApiExample("ширина", value={"width_mm": "3cm"}, request_only=True)],
                                 responses={200: TemplateSerializer, 400: ERRORS}),
    destroy=extend_schema(summary="Удалить шаблон"),
)
class TemplateViewSet(viewsets.ModelViewSet):
    queryset = Template.objects.all()
    serializer_class = TemplateSerializer
    lookup_field = "slug"
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_permissions(self):
        # превью черновика ничего не пишет: доступно всем, как и чтение
        if self.action == "draft_preview":
            return [permissions.AllowAny()]
        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        ser = TemplateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        if Template.objects.filter(slug=ser.validated_data["slug"]).exists():
            return Response({"errors": [f"шаблон {ser.validated_data['slug']} уже есть"]}, status.HTTP_409_CONFLICT)
        t = ser.save()
        return Response(TemplateSerializer(t).data, status.HTTP_201_CREATED)

    def update(self, request, *args, partial=False, **kwargs):
        t = self.get_object()
        data = {**t.data, **request.data} if partial else dict(request.data)
        data["slug"] = t.slug  # slug неизменяемый, он в URL и в истории заданий
        ser = TemplateSerializer(t, data=data)
        ser.is_valid(raise_exception=True)
        return Response(TemplateSerializer(ser.save()).data)

    @extend_schema(summary="Импорт шаблона из .json", description="Новый slug -> 201, существующий -> 200 и version += 1.",
                   request={"multipart/form-data": inline_serializer("TemplateImport", {"file": serializers.FileField()})},
                   responses={200: TemplateSerializer, 201: TemplateSerializer, 400: ERRORS})
    @action(detail=False, methods=["post"], url_path="import", parser_classes=[MultiPartParser])
    def import_file(self, request):
        f = request.FILES.get("file")
        if f is None:
            raise ValidationError({"errors": ["нужен файл в поле file"]})
        try:
            data = json.loads(f.read().decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValidationError({"errors": [f"{f.name}: не JSON ({e})"]})
        old = Template.objects.filter(slug=data.get("slug") if isinstance(data, dict) else None).first()
        ser = TemplateSerializer(old, data=data)
        ser.is_valid(raise_exception=True)
        t = ser.save()
        return Response(TemplateSerializer(t).data, status.HTTP_200_OK if old else status.HTTP_201_CREATED)

    @extend_schema(summary="Превью черновика без сохранения",
                   description="Редактор шлёт текущий JSON шаблона: version не растёт, в БД ничего не пишется. "
                               "Ошибки: 400 {\"errors\": [\"elements[2] (title): ...\"]}.",
                   request=DraftPreviewSerializer,
                   examples=[OpenApiExample("черновик", request_only=True, value={
                       "template": TPL_EXAMPLE.value, "product": "apple-airpods-5-white"})],
                   responses={(200, "text/html"): OpenApiTypes.STR, 400: ERRORS, 404: NOT_FOUND})
    @action(detail=False, methods=["post"], url_path="preview", url_name="draft-preview")
    def draft_preview(self, request):
        ser = DraftPreviewSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        tpl = ser.validated_template()
        return html_response(render.render_document_html(tpl, [(product_or_first(ser.validated_data.get("product")), 1)],
                                                         cut_marks=False))

    @extend_schema(summary="HTML одного ценника", description="Для iframe в редакторе. Без product берётся первый товар.",
                   parameters=[OpenApiParameter("product", str, examples=[OpenApiExample("AirPods", "apple-airpods-5-white")])],
                   responses={(200, "text/html"): OpenApiTypes.STR, 404: NOT_FOUND})
    @action(detail=True)
    def preview(self, request, slug=None):
        t = self.get_object()
        p = product_or_first(request.query_params.get("product"))
        return html_response(render.render_document_html(t.as_dict(), [(p, 1)], cut_marks=False))


def prepare(request, limit):
    """Общая часть /api/print/, /api/print/preview/ и /api/print-jobs/."""
    ser = PrintSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    req = ser.validated_data
    total = sum(i["copies"] for i in req["items"])
    if total > limit:
        return None, None, None, Response(
            {"errors": [f"слишком много ценников: {total}, лимит {limit}"]}, status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
    t = found(Template.objects, f"шаблон не найден: {req['template']}", slug=req["template"])
    return req, t, load_items(req["items"]), None


def build_or_400(tpl, items, req):
    try:
        return build_document(tpl, items, req), None
    except ValueError as e:
        return None, Response({"errors": [str(e)]}, status.HTTP_400_BAD_REQUEST)


@extend_schema(summary="Печать в PDF (синхронно)", request=PrintSerializer, examples=[PRINT_EXAMPLE],
               description="До PRINT_SYNC_LIMIT ценников (200). Ценники раскладываются по листам A4, "
                           "лишние переносятся на следующие. Заголовки X-Pages, X-Tags, X-Duration-Ms.",
               responses={(200, "application/pdf"): OpenApiTypes.BINARY, **PRINT_ERRORS})
@api_view(["POST"])
def print_pdf(request):
    start = time.monotonic()
    req, t, items, err = prepare(request, settings.PRINT_SYNC_LIMIT)
    if err:
        return err
    built, err = build_or_400(t.as_dict(), items, req)
    if err:
        return err
    html, pages, tags = built
    data = pdf.html_to_pdf(html)
    ms = int((time.monotonic() - start) * 1000)
    # история без файла: нужна для «ценник устарел» (что и по какой цене напечатано)
    PrintJob.objects.create(template=t, template_version=t.version, status=PrintJob.Status.DONE,
                            pages=pages, tags=tags, duration_ms=ms, request=snapshot(req, t, items))
    log.info("print template=%s v%s tags=%s pages=%s duration_ms=%s", t.slug, t.version, tags, pages, ms)
    resp = HttpResponse(data, content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{t.slug}.pdf"'
    resp["X-Pages"], resp["X-Tags"], resp["X-Duration-Ms"] = pages, tags, ms
    return resp


@extend_schema(summary="Превью листов в HTML", request=PrintSerializer, examples=[PRINT_EXAMPLE],
               description="То же тело, что у /api/print/, но без PDF: HTML всех листов для просмотра в браузере.",
               responses={(200, "text/html"): OpenApiTypes.STR, **PRINT_ERRORS})
@api_view(["POST"])
def print_preview(request):
    req, t, items, err = prepare(request, settings.PRINT_SYNC_LIMIT)
    if err:
        return err
    built, err = build_or_400(t.as_dict(), items, req)
    return err or html_response(built[0])


def snapshot(req, t, items):
    return {**req, "_template": t.as_dict(), "_items": items}


def queue_job(t, items, req):
    job = PrintJob.objects.create(template=t, template_version=t.version, tags=sum(c for _, c in items),
                                  request=snapshot(req, t, items))
    transaction.on_commit(lambda: render_print_job.delay(str(job.id)))
    return job


@extend_schema_view(
    list=extend_schema(summary="История заданий печати"),
    retrieve=extend_schema(summary="Статус задания", description="status: queued | running | done | failed."),
    create=extend_schema(
        summary="Печать в PDF (асинхронно, Celery)", request=PrintSerializer, examples=[PRINT_EXAMPLE],
        description="Для больших тиражей (до PRINT_JOB_LIMIT = 10000). Шаблон и товары фиксируются снимком, "
                    "задание помнит версию шаблона.",
        responses={202: inline_serializer("PrintJobCreated", {"id": serializers.UUIDField(),
                                                              "status": serializers.CharField()}), **PRINT_ERRORS}),
    download=extend_schema(summary="Скачать PDF задания",
                           responses={(200, "application/pdf"): OpenApiTypes.BINARY, 409: ERRORS}),
)
class PrintJobViewSet(mixins.CreateModelMixin, mixins.RetrieveModelMixin, mixins.ListModelMixin,
                      viewsets.GenericViewSet):
    queryset = PrintJob.objects.select_related("template")
    serializer_class = PrintJobSerializer
    filterset_fields = ["status"]

    def create(self, request, *args, **kwargs):
        req, t, items, err = prepare(request, settings.PRINT_JOB_LIMIT)
        if err:
            return err
        job = queue_job(t, items, req)
        return Response({"id": str(job.id), "status": job.status}, status.HTTP_202_ACCEPTED,
                        headers={"Location": f"/api/print-jobs/{job.id}/"})

    @action(detail=True)
    def download(self, request, pk=None):
        job = self.get_object()
        if job.status != PrintJob.Status.DONE:
            return Response({"errors": [f"задание в статусе {job.status}"]}, status.HTTP_409_CONFLICT)
        if not job.file:
            return Response({"errors": ["синхронная печать: PDF не сохранялся"]}, status.HTTP_404_NOT_FOUND)
        return FileResponse(job.file.open("rb"), content_type="application/pdf", filename=f"{job.id}.pdf")


@extend_schema(summary="Цифры для лендинга",
               description="a: напечатано ценников, b: страниц, c: шаблонов, d: товаров, stale: устаревших товаров.",
               responses={200: inline_serializer("LandingStats", {k: serializers.IntegerField() for k in "abcd"})})
@api_view(["GET"])
def landing_stats(request):
    done = PrintJob.objects.filter(status=PrintJob.Status.DONE).aggregate(tags=Sum("tags"), pages=Sum("pages"))
    return Response({"a": done["tags"] or 0, "b": done["pages"] or 0, "c": Template.objects.count(),
                     "d": Product.objects.count(), "stale": len(pricing.stale())})


def healthz(request):
    res, ok = {}, True
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
        res["db"] = "ok"
    except Exception:
        log.exception("healthz: db")
        res["db"], ok = "error", False
    if settings.REDIS_URL:
        import redis

        try:
            redis.Redis.from_url(settings.REDIS_URL, socket_timeout=1, socket_connect_timeout=1).ping()
            res["redis"] = "ok"
        except Exception:
            log.exception("healthz: redis")
            res["redis"], ok = "error", False
    else:
        res["redis"] = "skipped"
    return JsonResponse(res, status=200 if ok else 503)


def service_worker(request):
    # sw.js лежит в static, но scope ему нужен /m/
    path = finders.find("mobile/sw.js")
    if not path:
        raise Http404
    resp = FileResponse(open(path, "rb"), content_type="application/javascript")
    resp["Service-Worker-Allowed"] = "/m/"
    resp["Cache-Control"] = "no-cache"
    return resp
